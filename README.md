# Arstech marketing site

Static HTML, CSS, and JavaScript. Page sources live in `src/pages/`; `build.py` assembles the shared layout and partials into the published HTML. Edit the sources, then rebuild.

## Local preview

```sh
python3 build.py
python3 -m http.server 4173 --bind 127.0.0.1
```

Open http://127.0.0.1:4173. No Node runtime is required to serve the site.

## Dated articles

An article is `src/pages/blog/<slug>/index.html` with a `date` in its front matter, or a slot in `src/schedule.txt`. It is published on its date (Asia/Jakarta) and appears in no output before then. `BUILD_DATE=YYYY-MM-DD python3 build.py` builds as if it were that day, and `python3 build.py --due` lists the articles due by today (dated on or before it). Publishing is described in `deploy/README.md`.

## Verification

```sh
npm ci
npx playwright install chromium
npm test
npm run test:build
npm run check
```

Playwright starts a local server when one is not already running. `tests/landing.spec.cjs` and `tests/landing-id.spec.cjs` cover the English and Indonesian home pages at five viewport widths: services and their illustrations, the working-method tabs, the contact draft, the mobile menu, the ASCII orbit, reduced motion, JavaScript-disabled fallbacks and the language switch. `tests/pages.spec.cjs` covers the work pages, the blog list and an article: no sideways scroll, no errors or failed requests. `tests/ascii-geometry.spec.cjs` checks the orbit icons. `tests/build_test.py` covers the publish-date rule, stale output, links, JSON-LD and the redesigned pages.

## Redesign

The live branch is `main` (D-008). The 2026-12-26 redesign of the four pages (`/`, `/id/`, `/work/`, `/id/karya/`) is built from `src/pages/`, `src/partials/` and `src/layout.html`. The base stylesheet remains in `assets/css/styles.css`; `assets/css/studio.css` defines the revised typography, layout, diagram, and motion; `assets/css/new.css` adds the redesign sections and is loaded by the four pages only. The scripts are dependency-free: `assets/js/main.js` (header, forms, reveal), `assets/js/ascii.js`, `assets/js/flow.js` with `assets/js/scenes.js` (home only), started by `assets/js/start.js`. Manrope is self-hosted under the included SIL Open Font License.

`assets/js/ascii.js` renders the enlarged hero orbit, its four independently rotating 3D icons, and the process layers as shaded character art. It uses local geometry and Canvas, without Three.js or remote media. The owner selected [OVONE on 21st](https://21st.dev/community/ascii/ovone-57f212a0-1b1b-479a-92b2-40132e966d31) as the visual reference; this implementation uses its own geometry and renderer.

Contact submission opens an email draft. The visitor must send it in their email app. There is no form delivery backend. Placeholder WhatsApp links have been removed from the rendered page.

The Dockerfile builds the source inside the image and serves the generated output through Nginx. The redesign does not require a deployment change.

## Company positioning

The company story describes two years of work that grew into Arstech, as provided by the owner. The mission is to become an AI Native Company and contribute to technology through research, development, and real-world implementation.

AI-native positioning means treating AI as a part of the company’s own processes and products. The website frames this as an ambition, alongside practical customer services. Background research: [Microsoft WorkLab on AI-native organizations](https://www.microsoft.com/en-us/worklab/what-can-ai-native-startups-teach-the-rest-of-us), and [Anthropic’s Advolve example](https://claude.com/customers/advolve). These sources inform the definition, not claims about Arstech’s results.
