#!/usr/bin/env python3
"""
Songbird Hills Golf Club: static site builder.

Reads body fragments from _pages/ and writes plain HTML into the site root.
There is no dependency to install and nothing to configure. Run:

    python3 build.py

The point of the script is the shared chrome. The previous site had fifteen
navigation destinations; keeping the header and the footer sitemap identical
across sixteen hand-edited files is how links rot. Here they are defined once.

Fragment format: an HTML comment holding "key: value" lines, then the body.

    <!--
    title: About SHGC
    slug: about.html
    desc: One sentence for search engines and link previews.
    hero_title: ...
    hero_sub: ...
    hero_img: ...
    -->
    <section class="band">...</section>
"""

import html
import pathlib
import re
import shutil
import sys

ROOT = pathlib.Path(__file__).resolve().parent
PAGES = ROOT / "_pages"

SITE_NAME = "Songbird Hills Golf Club"
SITE_ORIGIN = "https://www.golfsongbird.com"
PHONE_DISPLAY = "262-246-7050"
PHONE_HREF = "+12622467050"
EMAIL = "info@GolfSongbird.com"
ADDRESS_1 = "W259 N8700 Highway 164"
ADDRESS_2 = "Hartland, WI 53029"

# Verified from search results as a real booking page for this club.
# If the club books through a different provider, change this one constant.
BOOKING_URL = "https://www.chronogolf.com/club/songbird-hills-golf-club"

MAPS_URL = (
    "https://www.google.com/maps/search/?api=1&query="
    "Songbird+Hills+Golf+Club+W259+N8700+Highway+164+Hartland+WI+53029"
)

# ---------------------------------------------------------------------------
# Information architecture.
#
# Every label and every URL below comes from the previous site. Nothing was
# renamed and nothing was dropped. The only change is grouping: fifteen items
# cannot sit on one line at desktop width, so they are organised into five
# menus. The footer prints the same tree flat, so every destination is one
# click from every page even with JavaScript disabled.
# ---------------------------------------------------------------------------

NAV = [
    ("The Course", None, [
        ("About SHGC",   "about.html",             "The club, the clubhouse, the history"),
        ("The Front 9",  "front.html",             "Holes 1 through 9"),
        ("The Back 9",   "back.html",              "Holes 10 through 18"),
        ("Scorecard",    "download/scorecard.pdf", "Printable PDF"),
    ]),
    ("Play", None, [
        ("Green Fees &amp; Specials", "specials.html",        "Rates, twilight and league day"),
        ("Memberships",               "members.html",         "Season passes and privileges"),
        ("Club Leagues",              "leagues/index.html",   "Morning and afternoon leagues"),
        ("Junior Golf",               "junior.html",          "200 young golfers each season"),
        ("Adult Beginner Clinics",    "clinic/index.html",    "Start from scratch"),
        ("Events &amp; Scrambles",    "tournaments/index.html", "Open events on the calendar"),
    ]),
    ("Events", None, [
        ("Golf Outings",               "outings/index.html",    "Company, fundraiser, friends and family"),
        ("Outing Packages",            "outings/packages.html", "What is included at each level"),
        ("Party &amp; Meeting Facilities", "parties/index.html", "Banquet room and pavilion"),
    ]),
    ("News", None, [
        ("Club News",     "news/index.html",        "What is happening at the club"),
        ("@GolfSongbird", "golfsongbird/index.html", "Follow along"),
    ]),
    ("Contact", "contact.html", None),
]

FOOTER_COLUMNS = [
    ("The Course", [
        ("About SHGC",  "about.html"),
        ("The Front 9", "front.html"),
        ("The Back 9",  "back.html"),
        ("Scorecard (PDF)", "download/scorecard.pdf"),
    ]),
    ("Play", [
        ("Green Fees &amp; Specials", "specials.html"),
        ("Memberships",               "members.html"),
        ("Club Leagues",              "leagues/index.html"),
        ("Junior Golf",               "junior.html"),
        ("Adult Beginner Clinics",    "clinic/index.html"),
        ("Events &amp; Scrambles",    "tournaments/index.html"),
    ]),
    ("Events", [
        ("Golf Outings",    "outings/index.html"),
        ("Outing Packages", "outings/packages.html"),
        ("Party &amp; Meeting Facilities", "parties/index.html"),
    ]),
    ("More", [
        ("Club News",     "news/index.html"),
        ("@GolfSongbird", "golfsongbird/index.html"),
        ("Contact Us",    "contact.html"),
        ("Book a Tee Time", BOOKING_URL),
    ]),
]

# ---------------------------------------------------------------------------
# Icons.
#
# Drawn as plain geometry on a 24 unit grid at a single stroke weight, because
# this site has no build pipeline and no network access to pull an icon
# package. They are utility glyphs, not illustration. To swap in Phosphor or
# Tabler later, replace the sprite below and keep the same symbol ids.
# ---------------------------------------------------------------------------

ICONS = {
    "arrow-right": '<path d="M4 12h15M13 6l6 6-6 6"/>',
    "caret-down":  '<path d="M6 9.5l6 6 6-6"/>',
    "menu":        '<path d="M3.5 7h17M3.5 12h17M3.5 17h17"/>',
    "close":       '<path d="M6 6l12 12M18 6L6 18"/>',
    "sun":         '<circle cx="12" cy="12" r="4.2"/>'
                   '<path d="M12 2.5v2.2M12 19.3v2.2M4.2 4.2l1.6 1.6M18.2 18.2l1.6 1.6'
                   'M2.5 12h2.2M19.3 12h2.2M4.2 19.8l1.6-1.6M18.2 5.8l1.6-1.6"/>',
    "moon":        '<path d="M20 14.4A8.4 8.4 0 019.6 4a8.4 8.4 0 1010.4 10.4z"/>',
    "phone":       '<path d="M8.6 3.5H5.4A1.9 1.9 0 003.5 5.6C3.5 13.9 10.1 20.5 18.4 20.5a1.9 '
                   '1.9 0 001.9-1.9v-3.2l-4-1.4-2 2.2a13.7 13.7 0 01-6.1-6.1l2.2-2z"/>',
    "mail":        '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3.6 6.4l8.4 6 8.4-6"/>',
    "pin":         '<path d="M12 21s7-6.1 7-11a7 7 0 10-14 0c0 4.9 7 11 7 11z"/>'
                   '<circle cx="12" cy="10" r="2.6"/>',
    "clock":       '<circle cx="12" cy="12" r="8.6"/><path d="M12 7.2V12l3.2 2"/>',
    "check":       '<path d="M4.5 12.6l4.8 4.8L19.5 7.2"/>',
    "info":        '<circle cx="12" cy="12" r="8.6"/><path d="M12 11.2v5.2"/>'
                   '<path d="M12 7.8v.1" stroke-linecap="round"/>',
    "download":    '<path d="M12 3.5v11M7.6 10.4l4.4 4.4 4.4-4.4M4.5 19.5h15"/>',
    "flag":        '<path d="M6 21V3.8l11.5 4.3L6 12.4"/>',
    "users":       '<circle cx="9.2" cy="8.4" r="3.6"/>'
                   '<path d="M3 19.5c0-3.3 2.8-5.6 6.2-5.6s6.2 2.3 6.2 5.6"/>'
                   '<path d="M16.4 5.2a3.6 3.6 0 010 6.6M17.6 14.4c2.1.7 3.4 2.5 3.4 5.1"/>',
    "calendar":    '<rect x="3.4" y="5.2" width="17.2" height="15.4" rx="2"/>'
                   '<path d="M3.4 10h17.2M8.2 3.4v3.6M15.8 3.4v3.6"/>',
    "cup":         '<path d="M7 4.5h10v4.2a5 5 0 01-10 0z"/>'
                   '<path d="M17 5.6h2.2a2.2 2.2 0 010 4.4H17M7 5.6H4.8a2.2 2.2 0 000 4.4H7"/>'
                   '<path d="M12 13.7v4.1M8.6 19.5h6.8"/>',
    "utensils":    '<path d="M6.4 3.5v7.2a2.4 2.4 0 004.8 0V3.5M8.8 11v9.5"/>'
                   '<path d="M17.2 3.5c-1.5 1.4-2.2 3.2-2.2 5.4 0 1.7.7 2.7 2.2 3v8.6"/>',
}


def sprite() -> str:
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" style="display:none" aria-hidden="true">']
    for name, body in ICONS.items():
        parts.append(
            f'<symbol id="i-{name}" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
            f'stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round">{body}</symbol>'
        )
    parts.append("</svg>")
    return "".join(parts)


def icon(name: str, cls: str = "i") -> str:
    return f'<svg class="{cls}" aria-hidden="true" focusable="false"><use href="#i-{name}"/></svg>'


# ---------------------------------------------------------------------------
# Link helpers
# ---------------------------------------------------------------------------

def depth_of(slug: str) -> int:
    return slug.count("/")


def rel(target: str, slug: str) -> str:
    """Resolve an internal target relative to the page being written."""
    if target.startswith(("http://", "https://", "mailto:", "tel:", "#")):
        return target
    return "../" * depth_of(slug) + target


def is_current(target: str, slug: str) -> bool:
    return target == slug


# ---------------------------------------------------------------------------
# Chrome
# ---------------------------------------------------------------------------

def build_nav(slug: str) -> str:
    out = ['<nav class="nav" aria-label="Primary">']
    for i, (label, direct, children) in enumerate(NAV):
        if children is None:
            cur = ' aria-current="page"' if is_current(direct, slug) else ""
            out.append(
                f'<div class="nav__item">'
                f'<a class="nav__btn" href="{rel(direct, slug)}"{cur}>{label}</a></div>'
            )
            continue

        active = any(is_current(t, slug) for _, t, _ in children)
        cls = "nav__item nav__item--active" if active else "nav__item"
        mid = f"menu-{i}"
        out.append(f'<div class="{cls}">')
        out.append(
            f'<button class="nav__btn" type="button" data-menu-trigger '
            f'aria-expanded="false" aria-controls="{mid}">{label}'
            f'{icon("caret-down", "chev")}</button>'
        )
        out.append(f'<ul class="menu" id="{mid}">')
        for clabel, ctarget, cdesc in children:
            cur = ' aria-current="page"' if is_current(ctarget, slug) else ""
            out.append(
                f'<li><a href="{rel(ctarget, slug)}"{cur}>{clabel}'
                f'<small>{cdesc}</small></a></li>'
            )
        out.append("</ul></div>")
    out.append("</nav>")
    return "".join(out)


def build_drawer(slug: str) -> str:
    out = [
        '<div class="drawer" data-drawer data-open="false" aria-hidden="true">',
        '<div class="shell">',
        '<div class="drawer__top">',
        f'<span class="brand__name">{SITE_NAME.split(" Golf")[0]}<span>Hartland, Wisconsin</span></span>',
        '<button class="icon-btn" type="button" data-drawer-close aria-label="Close menu">',
        icon("close"),
        "</button></div>",
        f'<a class="btn btn--primary" href="{BOOKING_URL}" style="width:100%">'
        f'{icon("calendar")}Book a Tee Time</a>',
    ]
    for label, direct, children in NAV:
        out.append('<div class="drawer__group">')
        if children is None:
            cur = ' aria-current="page"' if is_current(direct, slug) else ""
            out.append(f'<ul><li><a href="{rel(direct, slug)}"{cur}>{label}</a></li></ul>')
        else:
            out.append(f"<h4>{label}</h4><ul>")
            for clabel, ctarget, _ in children:
                cur = ' aria-current="page"' if is_current(ctarget, slug) else ""
                out.append(f'<li><a href="{rel(ctarget, slug)}"{cur}>{clabel}</a></li>')
            out.append("</ul>")
        out.append("</div>")
    out.append("</div></div>")
    return "".join(out)


def build_header(slug: str) -> str:
    return f"""<header class="header">
<div class="shell header__inner">
  <a class="brand" href="{rel('index.html', slug)}">
    {icon('flag', 'brand__mark')}
    <span class="brand__name">Songbird Hills<span>Hartland, Wisconsin</span></span>
  </a>
  {build_nav(slug)}
  <div class="header__actions">
    <button class="icon-btn theme-toggle" type="button" data-theme-toggle
            aria-label="Switch between light and dark theme">
      {icon('moon', 'i i--moon')}{icon('sun', 'i i--sun')}
    </button>
    <a class="btn btn--primary btn--sm header__cta" href="{BOOKING_URL}">Book a Tee Time</a>
    <button class="icon-btn burger" type="button" data-drawer-open
            aria-expanded="false" aria-label="Open menu">{icon('menu')}</button>
  </div>
</div>
</header>
{build_drawer(slug)}"""


def build_footer(slug: str) -> str:
    cols = []
    for heading, links in FOOTER_COLUMNS:
        items = "".join(
            f'<li><a href="{rel(t, slug)}">{l}</a></li>' for l, t in links
        )
        cols.append(f"<div><h4>{heading}</h4><ul>{items}</ul></div>")

    return f"""<footer class="footer">
<div class="shell">
  <div class="footer__top">
    <div class="footer__brand">
      <a class="brand" href="{rel('index.html', slug)}" style="color:inherit">
        {icon('flag', 'brand__mark')}
        <span class="brand__name">Songbird Hills<span>Golf Club</span></span>
      </a>
      <p>A public par 70 in Hartland, Wisconsin. Open to everyone since 1992.</p>
      <p style="margin-top:1.25rem">
        <a href="{MAPS_URL}" rel="noopener">{ADDRESS_1}<br>{ADDRESS_2}</a><br>
        <a href="tel:{PHONE_HREF}">{PHONE_DISPLAY}</a><br>
        <a href="mailto:{EMAIL}">{EMAIL}</a>
      </p>
    </div>
    {''.join(cols)}
  </div>
  <div class="footer__bottom">
    <p>&copy; 1992 to 2026 {SITE_NAME}. All rights reserved.</p>
    <p>Golf Shop {PHONE_DISPLAY}. Rates and hours change with the season, so please
       call ahead to confirm.</p>
  </div>
</div>
</footer>"""


# ---------------------------------------------------------------------------
# Page assembly
# ---------------------------------------------------------------------------

def build_hero(meta: dict) -> str:
    if not meta.get("hero_title"):
        return ""

    short = meta.get("hero") != "full"
    cls = "hero hero--short" if short else "hero"
    sub = meta.get("hero_sub", "")
    img = meta.get("hero_img", "")
    alt = meta.get("hero_alt", "")

    actions = ""
    if not short:
        actions = f"""<div class="hero__actions">
        <a class="btn btn--light" href="{BOOKING_URL}">Book a Tee Time</a>
        <a class="btn btn--outline-light" href="{{{{base}}}}outings/index.html">Plan an Outing</a>
      </div>"""

    return f"""<section class="{cls}">
  <div class="hero__media">
    <!-- PLACEHOLDER PHOTOGRAPH. Replace with a club photo. See CONTENT-TODO.md. -->
    <img src="{img}" alt="{alt}" width="1920" height="{1080 if not short else 900}"
         {'fetchpriority="high"' if not short else 'loading="lazy"'} decoding="async">
  </div>
  <div class="shell hero__body">
    <h1>{meta['hero_title']}</h1>
    {f'<p class="hero__sub">{sub}</p>' if sub else ''}
    {actions}
  </div>
</section>"""


FRONTMATTER = re.compile(r"^\s*<!--(.*?)-->", re.S)


def parse(path: pathlib.Path):
    raw = path.read_text(encoding="utf-8")
    m = FRONTMATTER.match(raw)
    if not m:
        sys.exit(f"error: {path.name} is missing its metadata comment")

    meta = {}
    for line in m.group(1).strip().splitlines():
        line = line.strip()
        if not line or ":" not in line:
            continue
        k, v = line.split(":", 1)
        meta[k.strip()] = v.strip()

    return meta, raw[m.end():].strip()


def render(meta: dict, body: str) -> str:
    slug = meta["slug"]
    # Fragment metadata may carry HTML entities so the values can double as
    # markup elsewhere. Normalise to plain text before re-escaping, otherwise
    # "&amp;" would reach the title tag as "&amp;amp;".
    title = html.unescape(meta["title"])
    desc = html.unescape(meta.get("desc", ""))
    full_title = title if title == SITE_NAME else f"{title} | {SITE_NAME}"
    css = rel("assets/css/site.css", slug)
    js = rel("assets/js/site.js", slug)

    # Fragments write internal links as {{base}}path so a page can move between
    # the root and a subdirectory without every href needing to be rewritten.
    base = "../" * depth_of(slug)
    hero = build_hero(meta).replace("{{base}}", base)
    body = body.replace("{{base}}", base)

    return f"""<!doctype html>
<html lang="en" class="no-js">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(full_title, quote=False)}</title>
<meta name="description" content="{html.escape(desc, quote=True)}">
<meta name="theme-color" content="#1f4433" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="#101613" media="(prefers-color-scheme: dark)">

<meta property="og:type" content="website">
<meta property="og:site_name" content="{SITE_NAME}">
<meta property="og:title" content="{html.escape(full_title, quote=True)}">
<meta property="og:description" content="{html.escape(desc, quote=True)}">

<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,600;12..96,700;12..96,800&family=Instrument+Sans:wght@400;500;600&display=swap">
<link rel="stylesheet" href="{css}">

<script>
/* Set the stored theme before first paint so the page never flashes. */
(function(){{try{{var t=localStorage.getItem('shgc-theme');
if(t==='dark'||t==='light')document.documentElement.setAttribute('data-theme',t);}}catch(e){{}}
document.documentElement.classList.remove('no-js');}})();
</script>
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
{sprite()}
{build_header(slug)}
<main id="main">
{hero}
{body}
</main>
{build_footer(slug)}
<script src="{js}" defer></script>
</body>
</html>
"""


def main() -> None:
    if not PAGES.is_dir():
        sys.exit("error: _pages/ not found")

    slugs = []
    for frag in sorted(PAGES.glob("*.html")):
        meta, body = parse(frag)
        out = ROOT / meta["slug"]
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(render(meta, body), encoding="utf-8")
        print(f"  {meta['slug']:<28} {html.unescape(meta['title'])}")
        slugs.append(meta["slug"])

    # A sitemap matters more than usual on a redesign: it tells search engines
    # the old URLs are still the live ones rather than letting them decide the
    # pages have gone.
    urls = "".join(
        "  <url><loc>{}/{}</loc></url>\n".format(
            SITE_ORIGIN, "" if s == "index.html" else s
        )
        for s in sorted(slugs)
    )
    (ROOT / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"{urls}</urlset>\n",
        encoding="utf-8",
    )
    (ROOT / "robots.txt").write_text(
        f"User-agent: *\nAllow: /\n\nSitemap: {SITE_ORIGIN}/sitemap.xml\n",
        encoding="utf-8",
    )

    print(f"\n{len(slugs)} pages, plus sitemap.xml and robots.txt, written to {ROOT}")


if __name__ == "__main__":
    main()
