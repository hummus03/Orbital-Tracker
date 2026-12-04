# Prompt: add Orbital Tracker to my website

Copy everything below the line into your AI coding assistant, together with this kit folder. Replace
`{{SITE_URL}}` (e.g. `https://example.com`) and `{{PROJECT_PATH}}` (e.g. `/projects/orbital-tracker`) first, or
ask the assistant to work them out from your site's routing.

---

You're adding a portfolio project called **Orbital Tracker** to my personal website. Recruiters will read it,
so it must look polished and every claim must be true.

## Inputs (in the folder I've given you)

- `website-kit/PROJECT_FACTS.md`: the **only** source of facts. Verified against the code. Includes the media table with alt text.
- `website-kit/COPY.md`: taglines, short and long descriptions, bullets, captions, and words to avoid.
- `website-kit/CREDITS.md`: credits that must appear on the project page.
- `index.html`: a standalone showcase page. Use it as a reference for structure and tone; don't copy its styles over mine.
- `og-image.jpg` (1200×630), `card-square.jpg` (1080×1080).
- `media/video/*.mp4`, `*.webm`, `*-poster.jpg`; `media/web/*.jpg` (web-sized screenshots); `media/screenshots/*.png` (2× originals).

First, look at how my site is built (framework, routing, how other projects are listed, image/video handling,
existing components and styles) and follow those conventions. Don't add new dependencies unless the site
clearly needs one, and tell me if it does.

## 1. Project card (on my projects list / home page)

- Title "Orbital Tracker", the short description from COPY.md, and tags: Python, Flask, Skyfield (SGP4), Leaflet, Three.js.
- Image: `media/web/desktop-02-pass-predictor.jpg` (or the walkthrough poster), with its alt text from PROJECT_FACTS.md.
- Links: the project page (`{{PROJECT_PATH}}`) and the code (https://github.com/hummus03/Orbital-Tracker).
- Match the size, order and style of my other cards. No autoplaying video on the card.

## 2. Project page (`{{PROJECT_PATH}}`)

In this order:
1. Title, one tagline from COPY.md, buttons "View code" (GitHub) and, if my other projects have one, a "Live demo" button. **There is no live demo yet**, so leave it out (add a TODO comment), never link to a placeholder.
2. Hero video: `desktop-walkthrough` (see video rules), caption from COPY.md.
3. Long description from COPY.md.
4. "Pass predictor" section with the `feature-pass-predictor` video and the feature bullets.
5. "On a phone" section with the `phone-tour` video, shown narrow (max ~360 px wide) next to or under short text.
6. Screenshot gallery: the 6 desktop and 6 phone images from `media/web/`, each linking to its full-size PNG in `media/screenshots/`. Lazy-load everything below the fold. Set width and height on every image to avoid layout shift.
7. Tech stack list from PROJECT_FACTS.md.
8. "What I built / learned" bullets from COPY.md (first person, keep them modest).
9. Credits section from CREDITS.md: say there are no photos, the inputs are demo data, the on-screen data is real public data from 4 Dec 2026, and credit OpenStreetMap, CelesTrak, The Space Devs and JPL. Mention the pointer overlay in the desktop videos.

The page must work in my site's light and dark themes, and at 390 px wide with no horizontal scrolling.

## 3. Social preview tags

On the project page, set (using my site's head/SEO mechanism):

```html
<title>Orbital Tracker: live satellite tracking and pass prediction</title>
<meta name="description" content="A Flask app that tracks satellites from CelesTrak TLEs with SGP4, predicts passes over any location and charts recent launch outcomes.">
<link rel="canonical" href="{{SITE_URL}}{{PROJECT_PATH}}">
<meta property="og:type" content="website">
<meta property="og:url" content="{{SITE_URL}}{{PROJECT_PATH}}">
<meta property="og:title" content="Orbital Tracker">
<meta property="og:description" content="Live satellite tracking, pass prediction, 3D orbits and launch outcomes. Flask + Skyfield (SGP4), Leaflet, Three.js, Chart.js.">
<meta property="og:image" content="{{SITE_URL}}{{PROJECT_PATH}}/og-image.jpg">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="Orbital Tracker dashboard showing the ISS ground track on a world map and pass predictions for Greenwich.">
<meta name="twitter:card" content="summary_large_image">
```

`og:image` must be an absolute URL that is publicly reachable. Use `card-square.jpg` only where a square image
is required (e.g. some feeds); it's not an OG image.

## 4. Video rules

- Use `<video autoplay muted loop playsinline preload="metadata" poster="…-poster.jpg" width=… height=…>`.
- **MP4 source first**, then WebM: `<source src="….mp4" type="video/mp4">` then `<source src="….webm" type="video/webm">`.
- No audio track exists; never show unmute controls.
- Give each `<video>` an `aria-label` from the alt text in PROJECT_FACTS.md.
- With `prefers-reduced-motion: reduce`, don't autoplay: show the poster and native controls.
- Only the hero video should load eagerly. Others `preload="none"` or `metadata`, ideally started when scrolled into view.
- Don't re-encode, speed up, crop out the app UI or add effects. If you must resize, keep the aspect ratio (desktop 16:9, phone 780×1688).
- Total video weight is about 12 MB (MP4 + WebM together); serve the files with correct `Content-Type` and HTTP range support (most static hosts do).

## 5. Alt text rules

- Use the alt text from the table in PROJECT_FACTS.md. If you change it, keep it factual: say what is on screen, not marketing.
- Don't start with "Image of" or "Screenshot of" unless that's needed to make sense.
- Every image gets alt text; purely decorative images get `alt=""`.
- Keep the OpenStreetMap credit visible near the gallery or in the credits section.

## 6. Honesty rules (strict)

- Only state facts from PROJECT_FACTS.md. No invented metrics, users, stars, uptime, accuracy figures, awards or deployments.
- The app is **not deployed**. Don't write "live", "in production" or "used by".
- The launch figures in the screenshots (291 launches, 97.3 %) are Launch Library's numbers on 4 Dec 2026, not app metrics. Don't quote them as achievements.
- Say "passes overhead" / "passes above a minimum elevation", never "visible passes".
- Features not shown in the media (provider filter, geolocation, custom TLEs) may be mentioned only as "optional".
- Don't call the media "mockups" or add device frames, fake browser chrome, or illustrations. They're real captures; keep them that way.
- Don't add testimonials, logos of organisations, or "as seen on".
- If something you want to say isn't in the facts file, ask me instead of guessing.

## 7. Before you finish

- Check the card and the project page at 1280 px and 390 px wide, light and dark: no horizontal scroll, all videos play (muted), all images load, no console errors.
- Validate the OG tags with a preview tool once deployed.
- The GitHub repo is currently **private**. Remind me to make it public (or remove the code link) before publishing.
- Summarise what files you changed and anything you weren't sure about.
