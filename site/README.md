# Songbird Hills Golf Club: website redesign

A complete replacement for golfsongbird.com. Plain static HTML, CSS and a small
amount of JavaScript. No framework, no npm install, no hosting requirements
beyond somewhere that serves files.

Every page, tab and hyperlink from the previous site is preserved at its
original URL. See "What was kept" below.

---

## Looking at it

```bash
cd site
python3 -m http.server 8000
```

Then open <http://localhost:8000>. Opening `index.html` from the filesystem
works too, though the relative links behave better over a server.

## Changing it

Page content lives in `_pages/`. The shared header, navigation, footer and
`<head>` live in `build.py`. After editing anything in `_pages/`, run:

```bash
python3 build.py
```

That regenerates the sixteen HTML files in the site root, plus `sitemap.xml`
and `robots.txt`.

The reason for the build step is the navigation. The old site had fifteen
destinations; keeping the header and footer in sync by hand across sixteen
files is how links quietly rot. Defining them once in `build.py` means adding a
page is a two-line change and every page picks it up.

If you would rather not run a script at all, the generated `.html` files are
completely standalone. You can edit them directly and delete `build.py` and
`_pages/`. You would just be back to updating the nav sixteen times.

---

## What is where

```
site/
  index.html  about.html  front.html  back.html  specials.html
  members.html  junior.html  contact.html        <- generated pages
  leagues/  outings/  parties/  clinic/
  tournaments/  news/  golfsongbird/             <- generated pages
  download/                                      <- put scorecard.pdf here
  assets/
    css/site.css        design system, one file, commented
    js/site.js          menus, theme toggle, scroll reveal, contact form
    img/                placeholder imagery, replace with real photos
  _pages/               page content, edit these
  tools/
    make_placeholders.py  regenerates assets/img, delete once real photos land
  build.py              the generator
  CONTENT-TODO.md       everything the club needs to supply
```

---

## What was kept

Every URL from the previous site still resolves, so bookmarks, search results
and anything printed on a scorecard keep working.

| Page | URL | Status |
| --- | --- | --- |
| Welcome | `/` | rebuilt |
| About SHGC | `/about.html` | rebuilt |
| The Front 9 | `/front.html` | rebuilt |
| The Back 9 | `/back.html` | rebuilt, now carries the full scorecard |
| Green Fees & Specials | `/specials.html` | rebuilt, rates need filling in |
| Memberships | `/members.html` | rebuilt, tiers need filling in |
| Club Leagues | `/leagues/index.html` | rebuilt |
| Junior Golf | `/junior.html` | rebuilt |
| Adult Beginner Clinics | `/clinic/index.html` | rebuilt |
| Events & Scrambles | `/tournaments/index.html` | rebuilt |
| Golf Outings | `/outings/index.html` | rebuilt |
| Outing Packages | `/outings/packages.html` | rebuilt |
| Party & Meeting Facilities | `/parties/index.html` | rebuilt |
| Club News | `/news/index.html` | rebuilt |
| @GolfSongbird | `/golfsongbird/index.html` | rebuilt |
| Scorecard PDF | `/download/scorecard.pdf` | **needs the file copied over** |
| Contact Us | `/contact.html` | new |

Contact was the one addition. The old site scattered the phone number and
address across page footers with no single place to send an enquiry.

**Navigation.** Fifteen labels will not fit on one line at desktop width, so
they are grouped into five menus: The Course, Play, Events, News, Contact. No
label was renamed and nothing was removed. The footer prints the whole tree
flat, so every destination stays one click away even with JavaScript off.

---

## Design notes

**Palette.** Deep forest green, bone, and one accent in burnt orange. The
accent is the only one on the site and it is used identically on every page.
Deliberately not the beige-and-brass scheme that every golf club site defaults
to.

**Type.** Bricolage Grotesque for headings, Instrument Sans for text, both from
Google Fonts. To self-host them (faster, and no third-party request), download
both families, drop them in `assets/fonts/`, and swap the `<link>` in
`build.py` for `@font-face` rules.

**Dark mode.** Fully supported. It follows the operating system by default and
the toggle in the header overrides that, remembered per browser.

**Motion.** Restrained: section reveals on scroll, hover states, a settle on
the hero image. All of it disables automatically for visitors who have reduced
motion turned on.

**Accessibility.** Skip link, visible focus rings, labelled form fields with
errors tied to their inputs, keyboard-operable menus, alt text on every image,
and text contrast checked against both light and dark backgrounds.

**Browsers.** Works in current Chrome, Safari, Firefox and Edge. With
JavaScript disabled the site is fully readable and navigable through the
footer; only the dropdown menus, the theme toggle and the reveal animations
need it.

---

## Publishing

Upload the contents of `site/` to the web host, excluding `_pages/`,
`build.py`, `tools/` and the markdown files. Those are source, not site.

There is no database and nothing server-side, so any static host works:
the existing host, Netlify, Cloudflare Pages, GitHub Pages or S3.

Before going live, work through `CONTENT-TODO.md`. The two items that matter
most are the scorecard PDF and the green fee figures.
