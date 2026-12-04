"""
Orbital Tracker Dashboard — TLEs from CelesTrak, propagation via Skyfield (SGP4).
"""
from __future__ import annotations

import re
import math
import time
from datetime import datetime, timedelta, timezone
from typing import Any

import requests
from flask import Flask, jsonify, render_template, request
from skyfield.api import EarthSatellite, load, wgs84

app = Flask(__name__)

CELESTRAK_GP = "https://celestrak.org/NORAD/elements/gp.php"
SESSION = requests.Session()
SESSION.headers.setdefault(
    "User-Agent",
    "OrbitalDashboard/1.0 (educational; contact: local)",
)

LAUNCH_LIB = "https://ll.thespacedevs.com/2.2.0"

# CelesTrak updates GP data about every 2 hours and asks clients not to re-download the
# same query repeatedly; cache search results briefly and retry transient connection drops.
_search_cache: dict[str, tuple[float, str]] = {}
SEARCH_CACHE_TTL_SEC = 1800.0
SEARCH_RETRIES = 3


def _celestrak_tle_by_name(q: str) -> str:
    key = q.lower()
    hit = _search_cache.get(key)
    if hit and time.monotonic() < hit[0]:
        return hit[1]
    last_exc: Exception | None = None
    for attempt in range(SEARCH_RETRIES):
        try:
            r = SESSION.get(CELESTRAK_GP, params={"NAME": q, "FORMAT": "tle"}, timeout=30)
            r.raise_for_status()
            _search_cache[key] = (time.monotonic() + SEARCH_CACHE_TTL_SEC, r.text)
            return r.text
        except (requests.ConnectionError, requests.Timeout) as e:
            last_exc = e
            time.sleep(0.5 * (attempt + 1))
    assert last_exc is not None
    raise last_exc

# Mission outcomes: avoid hammering Launch Library; second load within window is instant.
_outcomes_cache: dict[tuple[Any, ...], tuple[float, dict[str, Any]]] = {}
OUTCOMES_CACHE_TTL_SEC = 900.0


def _normalize_outcome(abbrev: str | None) -> str:
    a = (abbrev or "").strip().lower()
    if "partial" in a:
        return "partial"
    if "success" in a:
        return "success"
    if "fail" in a:
        return "failure"
    return "other"


def _fetch_previous_launches(
    max_launches: int,
    provider_sub: str | None,
    not_before: datetime | None = None,
) -> tuple[list[dict[str, Any]], bool]:
    """
    Paginate Launch Library `launch/previous` (newest first).

    Stops once launches are older than `not_before` (saves rate-limited API calls).
    Returns (launches, reached_cutoff); reached_cutoff is False when `max_launches`
    or the end of the data ran out before the window start was reached.
    """
    out: list[dict[str, Any]] = []
    reached_cutoff = not_before is None
    offset = 0
    limit = min(100, max_launches)
    while len(out) < max_launches:
        r = SESSION.get(
            f"{LAUNCH_LIB}/launch/previous/",
            params={"limit": limit, "offset": offset, "mode": "normal"},
            timeout=45,
        )
        r.raise_for_status()
        data = r.json()
        batch = data.get("results") or []
        if not batch:
            break
        for launch in batch:
            if not_before is not None and launch.get("net"):
                try:
                    net = datetime.fromisoformat(launch["net"].replace("Z", "+00:00"))
                except ValueError:
                    net = None
                if net is not None and net < not_before:
                    reached_cutoff = True
                    break
            prov = (launch.get("launch_service_provider") or {}).get("name") or ""
            if provider_sub and provider_sub.lower() not in prov.lower():
                continue
            out.append(launch)
            if len(out) >= max_launches:
                break
        if reached_cutoff or len(out) >= max_launches or not data.get("next"):
            break
        offset += limit
    return out, reached_cutoff

ts = load.timescale()
_eph = None


def _jpl_ephemeris():
    """Lazy-load DE421 for sun position (subsolar point). First call may download ~17 MB once."""
    global _eph
    if _eph is None:
        _eph = load("de421.bsp")
    return _eph


def parse_tle_blocks(text: str) -> list[dict[str, str]]:
    """Split CelesTrak TLE response into {name, line1, line2} records."""
    lines = [ln.strip() for ln in text.strip().splitlines() if ln.strip()]
    blocks: list[dict[str, str]] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("1 ") and i >= 1:
            name = lines[i - 1] if not lines[i - 1].startswith(("1 ", "2 ")) else "UNKNOWN"
            line1 = line
            if i + 1 < len(lines) and lines[i + 1].startswith("2 "):
                blocks.append({"name": name.strip(), "line1": line1, "line2": lines[i + 1]})
                i += 2
                continue
        i += 1
    return blocks


def norad_from_line1(line1: str) -> str | None:
    m = re.match(r"1\s+(\d{5})", line1)
    if not m:
        return None
    return str(int(m.group(1), 10))


def satellite_from_tle(line1: str, line2: str, name: str = "SAT") -> EarthSatellite:
    return EarthSatellite(line1, line2, name, ts)


def _tle_epoch_info(sat: EarthSatellite, stale_after_days: float = 14.0) -> dict[str, Any]:
    """TLE epoch from the SGP4 record; age vs UTC now. Older elements = less accurate propagation."""
    epoch_dt = sat.epoch.utc_datetime()
    if epoch_dt.tzinfo is None:
        epoch_dt = epoch_dt.replace(tzinfo=timezone.utc)
    now = datetime.now(timezone.utc)
    age_days = max(0.0, (now - epoch_dt).total_seconds() / 86400.0)
    epoch_iso = epoch_dt.replace(microsecond=0).isoformat().replace("+00:00", "Z")
    is_stale = age_days > stale_after_days
    return {
        "tle_epoch_utc": epoch_iso,
        "tle_age_days": round(age_days, 2),
        "tle_stale": is_stale,
        "tle_stale_after_days": stale_after_days,
    }


def _parse_zulu_iso(s: str) -> datetime:
    t = (s or "").strip().replace("Z", "+00:00")
    dt = datetime.fromisoformat(t)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _skyfield_utc_iso(time_obj: Any) -> str:
    dt = time_obj.utc_datetime()
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.replace(microsecond=0).isoformat().replace("+00:00", "Z")


@app.get("/api/subsolar")
def subsolar_point():
    """
    Approximate subsolar point (latitude/longitude where the sun is at zenith) now,
    from JPL DE421 via Skyfield. Useful with the map for day/night context.
    """
    try:
        eph = _jpl_ephemeris()
        earth = eph["earth"]
        sun = eph["sun"]
        t = ts.now()
        ra, dec, _ = earth.at(t).observe(sun).apparent().radec()
        gast_deg = float(t.gast) * 15.0
        # Sun's Greenwich hour angle is GAST - RA; the subsolar longitude is its negative.
        lon = (float(ra.degrees) - gast_deg + 180.0) % 360.0 - 180.0
        lat = float(dec.degrees)
        utc_iso = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
        return jsonify(
            {
                "latitude": round(lat, 4),
                "longitude": round(lon, 4),
                "time_utc": utc_iso,
                "source": "JPL DE421 (Skyfield)",
            }
        )
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/missions")
def missions():
    return render_template("missions.html")


@app.route("/orbit3d")
def orbit3d_page():
    return render_template("orbit3d.html")


@app.get("/api/launch-outcomes")
def launch_outcomes():
    """
    Aggregate recent orbital launch outcomes from Launch Library 2:
    monthly stacked counts, totals, and notable hold/fail strings.
    """
    try:
        months_back = min(max(int(request.args.get("months") or 36), 6), 60)
        max_launches = min(max(int(request.args.get("max_launches") or 400), 100), 2000)
        provider = (request.args.get("provider") or "").strip() or None
    except ValueError:
        return jsonify({"error": "Invalid numeric parameters."}), 400

    cache_key = (months_back, provider or "", max_launches)
    now_m = time.monotonic()
    if cache_key in _outcomes_cache:
        exp, payload = _outcomes_cache[cache_key]
        if now_m < exp:
            hit = dict(payload)
            hit["cached"] = True
            return jsonify(hit)

    now = datetime.now(timezone.utc)
    cutoff = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    for _ in range(months_back - 1):
        y = cutoff.year - 1 if cutoff.month == 1 else cutoff.year
        m = 12 if cutoff.month == 1 else cutoff.month - 1
        cutoff = cutoff.replace(year=y, month=m)

    try:
        launches, reached_cutoff = _fetch_previous_launches(max_launches, provider, cutoff)
    except requests.RequestException as e:
        return jsonify({"error": str(e)}), 502

    # If the launch cap ran out before the window start, earlier months would read as
    # zero launches. Start the chart at the first fully covered month instead.
    window_truncated = False
    coverage_start = cutoff
    if not reached_cutoff and launches:
        nets = []
        for launch in launches:
            try:
                nets.append(datetime.fromisoformat((launch.get("net") or "").replace("Z", "+00:00")))
            except ValueError:
                continue
        if nets and min(nets) > cutoff:
            oldest = min(nets)
            y, m = (oldest.year, oldest.month + 1) if oldest.month < 12 else (oldest.year + 1, 1)
            coverage_start = oldest.replace(year=y, month=m, day=1, hour=0, minute=0, second=0, microsecond=0)
            window_truncated = True
    effective_cutoff = coverage_start

    monthly: dict[str, dict[str, int]] = {}
    totals = {"success": 0, "failure": 0, "partial": 0, "other": 0}
    provider_counts: dict[str, dict[str, int]] = {}
    signals: list[dict[str, Any]] = []

    for launch in launches:
        st = _normalize_outcome((launch.get("status") or {}).get("abbrev"))
        net_s = launch.get("net")
        if not net_s:
            continue
        try:
            net = datetime.fromisoformat(net_s.replace("Z", "+00:00"))
        except ValueError:
            continue
        if net < effective_cutoff:
            continue
        key = net.strftime("%Y-%m")
        monthly.setdefault(key, {"success": 0, "failure": 0, "partial": 0, "other": 0})
        monthly[key][st] = monthly[key].get(st, 0) + 1
        totals[st] = totals.get(st, 0) + 1

        prov = (launch.get("launch_service_provider") or {}).get("name") or "Unknown"
        provider_counts.setdefault(prov, {"success": 0, "failure": 0, "partial": 0, "other": 0})
        provider_counts[prov][st] = provider_counts[prov].get(st, 0) + 1

        hr = (launch.get("holdreason") or "").strip()
        fr = (launch.get("failreason") or "").strip()
        if st in ("failure", "partial") or hr or fr:
            signals.append(
                {
                    "name": launch.get("name"),
                    "net": net_s,
                    "status": (launch.get("status") or {}).get("abbrev"),
                    "provider": prov,
                    "holdreason": hr or None,
                    "failreason": fr or None,
                }
            )

    signals.sort(key=lambda x: x.get("net") or "", reverse=True)
    signals = signals[:40]

    # Continuous month range for charts (fill zeros where no launches)
    filled: dict[str, dict[str, int]] = {}
    y, m = effective_cutoff.year, effective_cutoff.month
    end_y, end_m = now.year, now.month
    while (y, m) <= (end_y, end_m):
        key = f"{y:04d}-{m:02d}"
        filled[key] = dict(monthly.get(key, {}))
        for k in ("success", "failure", "partial", "other"):
            filled[key][k] = filled[key].get(k, 0)
        m += 1
        if m > 12:
            m = 1
            y += 1
    month_keys = sorted(filled.keys())
    monthly = filled
    top_providers = sorted(
        provider_counts.items(),
        key=lambda kv: sum(kv[1].values()),
        reverse=True,
    )[:12]

    attempted = sum(totals.values())
    success_rate = round(100.0 * totals["success"] / attempted, 1) if attempted else 0.0

    payload = {
        "source": "Launch Library 2 (The Space Devs)",
        "months_requested": months_back,
        "months_covered": len(month_keys),
        "window_truncated": window_truncated,
        "max_launches": max_launches,
        "coverage_start": effective_cutoff.strftime("%Y-%m"),
        "launch_count_used": attempted,
        "totals": totals,
        "attempted": attempted,
        "success_rate_pct": success_rate,
        "monthly": {k: monthly[k] for k in month_keys},
        "month_labels": month_keys,
        "top_providers": [{"name": n, **c} for n, c in top_providers],
        "signals": signals,
        "cached": False,
    }
    _outcomes_cache[cache_key] = (time.monotonic() + OUTCOMES_CACHE_TTL_SEC, payload)
    return jsonify(payload)


@app.get("/api/search")
def search():
    q = (request.args.get("q") or request.args.get("name") or "").strip()
    if len(q) < 2:
        return jsonify({"error": "Query must be at least 2 characters.", "satellites": []}), 400
    try:
        text = _celestrak_tle_by_name(q)
    except requests.RequestException as e:
        return jsonify({"error": str(e), "satellites": []}), 502

    blocks = parse_tle_blocks(text)
    out: list[dict[str, Any]] = []
    for b in blocks[:100]:
        nid = norad_from_line1(b["line1"])
        out.append(
            {
                "name": b["name"],
                "norad_id": nid,
                "line1": b["line1"],
                "line2": b["line2"],
            }
        )
    return jsonify({"count": len(out), "satellites": out})


@app.post("/api/position")
def position():
    data = request.get_json(silent=True) or {}
    line1 = (data.get("line1") or "").strip()
    line2 = (data.get("line2") or "").strip()
    name = (data.get("name") or "SAT").strip()
    if not line1.startswith("1 ") or not line2.startswith("2 "):
        return jsonify({"error": "Valid TLE line1 and line2 required."}), 400

    try:
        sat = satellite_from_tle(line1, line2, name)
    except Exception as e:
        return jsonify({"error": f"Invalid TLE: {e}"}), 400

    now = ts.now()
    try:
        geocentric = sat.at(now)
        sub = geocentric.subpoint()
    except Exception as e:
        return jsonify({"error": f"Propagation failed: {e}"}), 400

    lat = float(sub.latitude.degrees)
    lon = float(sub.longitude.degrees)
    alt_km = float(sub.elevation.km)
    utc_iso = datetime.now(timezone.utc).isoformat()
    meta = _tle_epoch_info(sat)

    return jsonify(
        {
            "name": name,
            "latitude": lat,
            "longitude": lon,
            "altitude_km": alt_km,
            "time_utc": utc_iso,
            **meta,
        }
    )


@app.post("/api/orbit")
def orbit_path():
    data = request.get_json(silent=True) or {}
    line1 = (data.get("line1") or "").strip()
    line2 = (data.get("line2") or "").strip()
    name = (data.get("name") or "SAT").strip()
    samples = min(max(int(data.get("samples") or 180), 24), 720)

    if not line1.startswith("1 ") or not line2.startswith("2 "):
        return jsonify({"error": "Valid TLE line1 and line2 required."}), 400

    try:
        sat = satellite_from_tle(line1, line2, name)
    except Exception as e:
        return jsonify({"error": f"Invalid TLE: {e}"}), 400

    no = getattr(sat.model, "no", None)
    if no and no > 0:
        period_min = 2.0 * math.pi / float(no)
    else:
        period_min = 95.0
    if period_min < 85 or period_min > 700:
        period_min = min(max(period_min, 85.0), 700.0)

    step = period_min / samples
    t0 = datetime.now(timezone.utc)
    points: list[dict[str, float]] = []
    for i in range(samples + 1):
        dt = t0 + timedelta(minutes=i * step)
        t = ts.from_datetime(dt)
        try:
            sub = sat.at(t).subpoint()
            points.append(
                {
                    "lat": float(sub.latitude.degrees),
                    "lon": float(sub.longitude.degrees),
                }
            )
        except Exception:
            continue

    if len(points) < 2:
        return jsonify({"error": "Could not compute orbit samples."}), 400

    return jsonify(
        {
            "name": name,
            "period_minutes_approx": round(period_min, 2),
            "point_count": len(points),
            "path": points,
        }
    )


@app.post("/api/orbit3d")
def orbit3d_vectors():
    """
    One-revolution geocentric position samples in km (Skyfield / SGP4).
    Suitable for a Three.js inertial view: Earth at origin, orbit as a polyline.
    """
    data = request.get_json(silent=True) or {}
    line1 = (data.get("line1") or "").strip()
    line2 = (data.get("line2") or "").strip()
    name = (data.get("name") or "SAT").strip()
    try:
        samples = min(max(int(data.get("samples") or 256), 64), 1024)
    except (TypeError, ValueError):
        samples = 256

    if not line1.startswith("1 ") or not line2.startswith("2 "):
        return jsonify({"error": "Valid TLE line1 and line2 required."}), 400

    try:
        sat = satellite_from_tle(line1, line2, name)
    except Exception as e:
        return jsonify({"error": f"Invalid TLE: {e}"}), 400

    no = getattr(sat.model, "no", None)
    if no and no > 0:
        period_min = 2.0 * math.pi / float(no)
    else:
        period_min = 95.0
    if period_min < 85 or period_min > 700:
        period_min = min(max(period_min, 85.0), 700.0)

    t0 = datetime.now(timezone.utc)
    points: list[dict[str, float]] = []
    for i in range(samples + 1):
        dt = t0 + timedelta(minutes=period_min * i / samples)
        t = ts.from_datetime(dt)
        try:
            r = sat.at(t).position.km
            points.append(
                {
                    "x": float(r[0]),
                    "y": float(r[1]),
                    "z": float(r[2]),
                }
            )
        except Exception:
            continue

    if len(points) < 2:
        return jsonify({"error": "Could not sample 3D orbit."}), 400

    try:
        r_now = sat.at(ts.now()).position.km
        sub_now = sat.at(ts.now()).subpoint()
        alt_km = float(sub_now.elevation.km)
    except Exception as e:
        return jsonify({"error": f"Current state failed: {e}"}), 400

    return jsonify(
        {
            "name": name,
            "earth_radius_km": 6371.0,
            "frame": "Geocentric ICRF/GCRS-style (Skyfield .position.km)",
            "period_minutes_approx": round(period_min, 2),
            "point_count": len(points),
            "points": points,
            "satellite_now_km": {
                "x": float(r_now[0]),
                "y": float(r_now[1]),
                "z": float(r_now[2]),
            },
            "satellite_altitude_km": round(alt_km, 2),
            **_tle_epoch_info(sat),
        }
    )


@app.post("/api/passes")
def predict_passes():
    """
    Rise / culminate / set times for the selected satellite relative to an observer,
    using Skyfield find_events (SGP4 + TLE). Respects min elevation above horizon.
    """
    data = request.get_json(silent=True) or {}
    line1 = (data.get("line1") or "").strip()
    line2 = (data.get("line2") or "").strip()
    name = (data.get("name") or "SAT").strip()
    try:
        lat = float(data.get("latitude") if data.get("latitude") is not None else data.get("lat"))
        lon = float(data.get("longitude") if data.get("longitude") is not None else data.get("lon"))
    except (TypeError, ValueError):
        return jsonify({"error": "Observer latitude and longitude (degrees) are required."}), 400

    if not (-90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0):
        return jsonify({"error": "latitude must be [-90, 90], longitude [-180, 180]."}), 400

    try:
        elev_m = float(data.get("elevation_m") or 0.0)
    except (TypeError, ValueError):
        return jsonify({"error": "elevation_m must be a number (meters above WGS84 ellipsoid)."}), 400
    elev_m = max(-500.0, min(elev_m, 9000.0))

    try:
        min_el = float(data.get("min_elevation_deg") if data.get("min_elevation_deg") is not None else 10.0)
    except (TypeError, ValueError):
        return jsonify({"error": "min_elevation_deg must be a number."}), 400
    min_el = max(0.0, min(min_el, 90.0))

    try:
        days = int(data.get("days") or 7)
    except (TypeError, ValueError):
        return jsonify({"error": "days must be an integer."}), 400
    days = min(max(days, 1), 14)

    try:
        max_passes = int(data.get("max_passes") or 20)
    except (TypeError, ValueError):
        return jsonify({"error": "max_passes must be an integer."}), 400
    max_passes = min(max(max_passes, 1), 50)

    if not line1.startswith("1 ") or not line2.startswith("2 "):
        return jsonify({"error": "Valid TLE line1 and line2 required."}), 400

    try:
        sat = satellite_from_tle(line1, line2, name)
    except Exception as e:
        return jsonify({"error": f"Invalid TLE: {e}"}), 400

    observer = wgs84.latlon(lat, lon, elevation_m=elev_m)
    t0 = ts.now()
    t1 = ts.from_datetime(t0.utc_datetime() + timedelta(days=days))
    try:
        event_times, event_codes = sat.find_events(observer, t0, t1, altitude_degrees=min_el)
    except Exception as e:
        return jsonify({"error": f"Pass search failed: {e}"}), 400

    diff = sat - observer
    passes_out: list[dict[str, Any]] = []
    i = 0
    while i + 2 < len(event_times) and len(passes_out) < max_passes:
        if int(event_codes[i]) != 0 or int(event_codes[i + 1]) != 1 or int(event_codes[i + 2]) != 2:
            i += 1
            continue
        tr, tc, tset = event_times[i], event_times[i + 1], event_times[i + 2]
        try:
            alt_r, az_r, _ = diff.at(tr).altaz()
            alt_c, az_c, _ = diff.at(tc).altaz()
            alt_s, az_s, _ = diff.at(tset).altaz()
        except Exception:
            i += 3
            continue
        passes_out.append(
            {
                "aos_utc": _skyfield_utc_iso(tr),
                "mid_utc": _skyfield_utc_iso(tc),
                "los_utc": _skyfield_utc_iso(tset),
                "max_elevation_deg": round(float(alt_c.degrees), 2),
                "azimuth_aos_deg": round(float(az_r.degrees), 1),
                "azimuth_mid_deg": round(float(az_c.degrees), 1),
                "azimuth_los_deg": round(float(az_s.degrees), 1),
            }
        )
        i += 3

    return jsonify(
        {
            "name": name,
            "observer": {"latitude": lat, "longitude": lon, "elevation_m": elev_m},
            "min_elevation_deg": min_el,
            "days_searched": days,
            "pass_count": len(passes_out),
            "passes": passes_out,
        }
    )


@app.post("/api/pass-ground-track")
def pass_ground_track():
    """
    Sub-satellite path between AOS and LOS (from /api/passes) for map overlay.
    """
    data = request.get_json(silent=True) or {}
    line1 = (data.get("line1") or "").strip()
    line2 = (data.get("line2") or "").strip()
    name = (data.get("name") or "SAT").strip()
    aos_s = (data.get("aos_utc") or "").strip()
    los_s = (data.get("los_utc") or "").strip()
    try:
        samples = min(max(int(data.get("samples") or 96), 16), 400)
    except (TypeError, ValueError):
        samples = 96

    if not line1.startswith("1 ") or not line2.startswith("2 "):
        return jsonify({"error": "Valid TLE line1 and line2 required."}), 400
    if not aos_s or not los_s:
        return jsonify({"error": "aos_utc and los_utc (ISO, e.g. …Z) are required."}), 400

    try:
        sat = satellite_from_tle(line1, line2, name)
    except Exception as e:
        return jsonify({"error": f"Invalid TLE: {e}"}), 400

    try:
        dt_aos = _parse_zulu_iso(aos_s)
        dt_los = _parse_zulu_iso(los_s)
    except ValueError:
        return jsonify({"error": "Could not parse aos_utc / los_utc as ISO datetimes."}), 400

    if dt_los <= dt_aos:
        return jsonify({"error": "los_utc must be after aos_utc."}), 400

    span = (dt_los - dt_aos).total_seconds()
    if span > 3 * 3600:
        return jsonify({"error": "Pass segment longer than 3 hours; check times."}), 400

    points: list[dict[str, float]] = []
    for i in range(samples + 1):
        frac = i / samples
        dt = dt_aos + timedelta(seconds=frac * span)
        t = ts.from_datetime(dt)
        try:
            sub = sat.at(t).subpoint()
            points.append(
                {
                    "lat": float(sub.latitude.degrees),
                    "lon": float(sub.longitude.degrees),
                }
            )
        except Exception:
            continue

    if len(points) < 2:
        return jsonify({"error": "Could not sample ground track for this interval."}), 400

    return jsonify(
        {
            "name": name,
            "aos_utc": aos_s,
            "los_utc": los_s,
            "point_count": len(points),
            "path": points,
        }
    )


if __name__ == "__main__":
    # Local development only. In production run a WSGI server instead, e.g.:
    #   gunicorn -w 1 --threads 8 -b 0.0.0.0:8000 app:app
    # Debug mode (interactive debugger) is opt-in via FLASK_DEBUG=1 and binds to localhost.
    import os

    debug = os.environ.get("FLASK_DEBUG") == "1"
    app.run(debug=debug, host="127.0.0.1" if debug else "0.0.0.0", port=int(os.environ.get("PORT", 5000)))
