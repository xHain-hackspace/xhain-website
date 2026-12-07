# Design rules: xHain website

Binding rules for visual design and accessibility, for humans and coding agents.
Design tokens live in `assets/css/_variables.scss`. Site content is German and English;
code comments are English.

## Principles

1. **Usability first.** The site must be fully usable by people with disabilities:
   screen readers, keyboard only, zoom, color vision deficiency.
2. **No generic "AI-style" design.** No stock gradients on buttons, no glassmorphism,
   no emojis as icons, no heavy shadows. Plain and distinctive is better.
3. **Type and navigation must be intuitive and easy to recognize.**
4. **Agree on larger changes before making them.**

## Colors

| Variable | Value | Use |
|---|---|---|
| `$base-gradient` | `rgb(0, 84, 30)` → `rgb(0, 88, 104)` | page background |
| `$base-color` | `#005643` | fallback without gradient |
| `$header-color` / `$header-rgb` | `#0a261a` | header, code boxes, panels |
| `$font-color` | `#e0e0e0` | body text |
| `$secondary-color` / `$link-color` | `#aed919` | links, accents, calendar |

**Contrast (WCAG 2.1 AA, at least 4.5:1 for text):**

| Foreground | on gradient (worst spot) |
|---|---|
| Text `#e0e0e0` | 6.1:1 ✓ |
| Links `#aed919` | 4.9:1 ✓ |
| White | 8.1:1 ✓ |

Check new colors against **both ends** of the gradient before using them.
Do not use orange `$main-color` (`#FD6B58`) for text on green: contrast is below 3:1.

## Typography

| Role | Font | Size |
|---|---|---|
| Body text | Open Sans (self-hosted, `static/fonts/`) | 18px, 20px from 1800px viewport width |
| Headings, navigation | PoliticsHead | h2 2em (≤ 600px: 1.55em), h3 1.35em |

- **Self-host fonts only**, no Google Fonts link (privacy).
- Body line length: about 75–80 characters (`$content-width: calc(36em + 40px)`).
- Line height in content (`main`): 1.6, identical on all pages (WCAG 1.4.12 recommends at least 1.5).
- `hyphens: auto` for paragraphs and list items (long German words).
- h2: line above as `border-top`, never `text-decoration: overline` (it repeats on every wrapped line).

## Layout

| Area | Width |
|---|---|
| Header, footer | 960px, 1080px from 1800px |
| Content (reading column) | `$content-width`, centered; text, headings and images share one edge |
| Calendar | 95% (needs room for 7 columns) |

Tested widths: 375, 1280, 1440 (MacBook Retina), 1920, 2880px.
No horizontal scrolling at 375px.

## Header

- Height 108px (`$header-height`), ≤ 400px: 88px.
- Front page: black at 70% opacity over the hero image; while scrolling past the hero it
  blends over 100px to `$header-color` at 100% (`main.js`: `MIN_ALPHA`, `MAX_ALPHA`, `FADE`).
- Subpages: `$header-color` at 100%.
- Hard bottom edge with a light shadow. No gradient at the bottom edge (tried and rejected).

## Navigation

- **Primary group** (Vorbeikommen, Mitmachen, Unterstützen): outlined pill buttons, hover fills lime.
- **Calendar**: the only colored item (lime, with an SVG calendar icon).
- **Secondary group** (FAQ, language): quiet text links, separated by a divider.
- Current page: `aria-current="page"`, visibly marked.
- Links opening a new tab: screen reader hint (`.visually-hidden`: "öffnet in neuem Tab" / "opens in new tab").
- Mobile: a real `<button>` with `aria-expanded`, rows at least 44px tall.
- Mobile menu opens as a downward "wipe" (0.35s): height grows while a mask with a soft
  edge (alpha 1 → 0) slides along. State is the class `.is-open`, never inline `display`.
- Mobile menu closes on: toggle button, link inside the menu, tap outside, Escape key
  (focus then returns to the button).
- Closed: `visibility: hidden`, so Tab and screen readers cannot reach the links.
- Without JavaScript the menu is open (`<noscript>` in `head.html`).
- Focus is always visible (`:focus-visible`); never remove it.
- GSAP Flip was considered for the mobile menu and declined: about 90 KB, not open source,
  CSS already covers the effect.

## Links

- In content (`main`) **always underlined**: color must not be the only cue (WCAG 1.4.1).
- Hover: white + underline.

## Images

- **Every image needs an alt text.** Empty alt (`![](…)`) only for pure decoration.
- Content images (plans, maps, informative graphics) also get a **factual text description
  right after the image, for screen readers only** (`.visually-hidden`).
  No visible `<details>` block: it confuses sighted visitors (rejected).
- Alt text short (one sentence) and mentions that a description follows.
- Structure the description with headings (h3/h4 depending on context) so screen reader
  users can jump to the part they need or skip the whole block.
- Plans are written as a **route description from the viewpoint of someone entering**:
  start at the entrance door, "straight ahead", "right", "left" from there. Include first aid
  kits, fire extinguishers and emergency exits.
- Linked images: alt text describes the link target, not just the picture.
- Space map: shortcode `{{< spacemap >}}` (`layouts/shortcodes/spacemap.html`).
  When the plan image changes, update the DE and EN description.
- Always set `width` and `height` (prevents layout shift while loading).

## Page structure (screen readers)

- Every page has **exactly one h1**. Front page: visually hidden h1 with the site title.
  Articles must not use `#` (h1) in the text; start at `##`.
- **Skip link** ("Zum Inhalt springen" / "Skip to content") as the first tab stop (`baseof.html`).
- Footer headings are h2 (`.footer-title`); every footer nav is labelled by its heading.
- Buttons without visible text need an `aria-label` in the page language (`i18n/`).
- Disclosure widgets report their state with `aria-expanded`.
- Texts for assistive technology live in `i18n/de.yaml` and `i18n/en.yaml`, not hard-coded in templates.

## Street map

- MapLibre on the front page and contact page (`#map`, `assets/js/map.js`). Requires WebGL:
  it stays blank in headless or automation browsers without WebGL; verify in Firefox/Safari/Chrome.
- Without JavaScript: static image with alt text inside `<noscript>`.

## Motion

- Transitions short (0.15s), color/background only. Exception: mobile menu (0.35s).
- Infinite animations only when they serve a purpose. The only one so far: the scroll hint arrow.
- Animate only `transform` and `opacity`; never more than 3 flashes per second (WCAG 2.3.1).
- `prefers-reduced-motion: reduce` disables transitions, animations and smooth scrolling
  (infinite animations also get `animation-iteration-count: 1`, otherwise they flicker).
- Scroll-linked effects (header color, scroll hint opacity) are computed in `main.js` from the
  scroll position, not time-based, so they keep working under reduced motion.

## Hero (front page)

- Arrow at the bottom center (`.scroll-hint`): signals that content follows below the photo.
  Without it visitors thought the page had not finished loading.
- Look: the bare symbol, no circle. White down arrow (shaft + head), very bold, sharp corners
  (`stroke-linecap: butt`, `stroke-linejoin: miter`), lime glow as a halo behind it
  (`::before` with `radial-gradient` + `filter: blur`, not a colored `drop-shadow`, so the
  arrow edges stay white) and a thin dark outline. Bounces gently (2s).
- Decorative only: not clickable (`pointer-events: none`), `aria-hidden="true"`.
- Positioned with `100svh` so it is not hidden behind the mobile browser toolbar.
- Fades out linearly while scrolling: opacity is tied to the scroll position and reaches 0 once
  the faded top edge of the content has passed the arrow (`main.js`: `CONTENT_FADE` must equal
  the mask height in `_frontpage.scss`).
- With "reduce motion" enabled (macOS: Accessibility → Display) the bounce stops. Turn the
  setting off briefly to review the animation.

## Automated checks

```bash
python3 tests/check_site.py
```

Builds the site into a temp folder and checks every page: exactly one h1, alt texts, skip link,
menu button with `aria-expanded`, link names, duplicate ids, dead internal links, map and space
map markup, required CSS/JS rules, font files, matching i18n keys DE/EN. Per-page expectations:
`tests/site-checks.json`. Python standard library only. Exit code 0 = OK.
Console output is German ("Ergebnis: OK").

Not covered (check by hand): visual appearance, animation, map (WebGL), contrast.

## Checklist before every pull request

- [ ] `python3 tests/check_site.py` reports "Ergebnis: OK"
- [ ] Viewed at 375px and 1440px
- [ ] New colors: contrast ≥ 4.5:1
- [ ] New images: alt text; content images also get a text description
- [ ] Keyboard operable (Tab, Enter, visible focus)
- [ ] DE and EN kept in sync
