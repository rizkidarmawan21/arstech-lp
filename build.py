#!/usr/bin/env python3
"""
Build the Arstech static site.

Reads the pages in src/pages/, wraps each in src/layout.html with the shared
header and footer partials, and writes plain HTML to the repository root.
It also writes sitemap.xml and build-manifest.json.

Blog articles are dated. An article is published on its date (Asia/Jakarta,
UTC+7). Before that day it appears in no output: no page, no list card, no
JSON-LD, no sitemap entry, no related link. Its date comes from the front
matter (date: YYYY-MM-DD) or from a slot in src/schedule.txt, never both.

    python3 build.py                         build for today
    BUILD_DATE=2027-03-02 python3 build.py   build as if it were that day
    python3 build.py --check                 fail if committed output differs from src/
    python3 build.py --due                   print the URLs of articles published on or before today, write nothing
    python3 build.py --root DIR              read src/ from DIR and write there

--due lists every article due by today, not only today's, so a missed run is
repaired by the next one. With --root it reads an untrusted clone: symlinks,
paths outside DIR, non-regular files and files over 1 MB are refused.

Commit the generated files along with the source: the deploy copies the built
HTML, it does not build it.
"""

import argparse
import json
import os
import posixpath
import re
import stat
import sys
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SITE = "https://arstech.my.id"
JAKARTA = timezone(timedelta(hours=7))
WORDS_PER_MINUTE = 200
# The offer line ends at this moment. From the build day that starts at PROMO_END (Asia/Jakarta) the build drops the
# lines from the HTML, and layout.html hides them in the browser from the same instant, whatever the device time zone.
PROMO_END = datetime(2027, 2, 1, tzinfo=JAKARTA)
PROMO_LINE = re.compile(r'^<p class="promo">[^\n]*</p>\n', re.M)
SCHEDULE_WEEKDAYS = (1, 3)  # Tuesday, Thursday
MANIFEST = "build-manifest.json"
SCHEDULE = "schedule.txt"
OG_IMAGE = f"{SITE}/assets/og-card.png?v=redesign-20261226"
DEFAULT_ROBOTS = "index, follow, max-image-preview:large"
LANGS = ("en", "id")
HOME_PAGES = ("index.html", "id/index.html")
OUTPUT_DIRS = ("id", "work", "blog")  # generated pages live here, next to the root index.html
# Pages are English at / and Indonesian at /id/. Blog articles are Indonesian.
DEFAULT_OG_ALT = {
    "en": (
        "Arstech: a digital partner that finds the problem first, then solves it. "
        "Navy social card with the Arstech name."
    ),
    "id": (
        "Arstech: partner digital yang menemukan masalah lebih dulu, lalu menyelesaikannya. "
        "Kartu sosial biru tua dengan nama Arstech."
    ),
}
SKIP_LABEL = {"en": "Skip to content", "id": "Langsung ke isi"}
MONTHS_ID = [
    "Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli",
    "Agustus", "September", "Oktober", "November", "Desember",
]
ARTICLE_KEYS = {"lang", "title", "description", "tag", "card_title", "card_summary", "date", "updated", "related"}
ARTICLE_REQUIRED = ("lang", "title", "description", "tag", "card_title", "card_summary")
PAGE_REQUIRED = ("title", "description", "canonical", "jsonld", "lastmod")
SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
ISO_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
ENTITY_AMP = re.compile(r"&(?!#\d+;|#[xX][0-9a-fA-F]+;|[A-Za-z][A-Za-z0-9]*;)")
PLACEHOLDER = re.compile(r"\{\{(\w+)\}\}")
MAX_INPUT_BYTES = 1024 * 1024

ASSET_PATH = re.compile(r"[a-z0-9/._-]+(\?v=[a-z0-9._-]+)?")
ORG = {
    "@type": "Organization",
    "@id": f"{SITE}/#organization",
    "name": "Arstech",
    "url": f"{SITE}/",
    "logo": f"{SITE}/assets/img/arstech-logo-512.png",
    "email": "info@arstech.my.id",
    "slogan": "Built to Innovate.",
    "sameAs": ["https://www.instagram.com/arstechid/"],
    "areaServed": {"@type": "Country", "name": "Indonesia"},
}
ORG_REF = {"@id": f"{SITE}/#organization"}
BLOG = {
    "@type": "Blog",
    "@id": f"{SITE}/blog/#blog",
    "name": "Artikel Arstech",
    "url": f"{SITE}/blog/",
    "inLanguage": "id",
    "publisher": ORG_REF,
}
BLOG_REF = {"@id": f"{SITE}/blog/#blog"}


@dataclass
class Article:
    slug: str
    path: Path
    meta: dict
    body: str
    published_on: date
    updated_on: date
    related: list

    @property
    def canonical(self):
        return f"{SITE}/blog/{self.slug}/"


def parse_iso(value, where):
    if not ISO_DATE.fullmatch(value):
        sys.exit(f"{where}: expected a date as YYYY-MM-DD")
    try:
        return date.fromisoformat(value)
    except ValueError:
        sys.exit(f"{where}: not a real calendar date")


def read_source(root, path):
    """Read one input file. The clone may be untrusted: refuse a symlink on the way to the file, a path that
    resolves outside root, a file that is not regular, and a file over MAX_INPUT_BYTES. Returns None if absent.
    Errors name the path, never its content."""
    current = root
    for part in path.relative_to(root).parts:
        current = current / part
        if current.is_symlink():
            sys.exit(f"{current.relative_to(root).as_posix()}: symlinks are refused")
    shown = path.relative_to(root).as_posix()
    if not path.exists():
        return None
    if not path.resolve().is_relative_to(root):
        sys.exit(f"{shown}: resolves outside the site root")
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode):
        sys.exit(f"{shown}: not a regular file")
    if info.st_size > MAX_INPUT_BYTES:
        sys.exit(f"{shown}: larger than 1 MB")
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        sys.exit(f"{shown}: not UTF-8 text")


def jakarta_today(now=None):
    return (now or datetime.now(JAKARTA)).astimezone(JAKARTA).date()


def build_date(check, manifest_as_of):
    """BUILD_DATE wins. --check without it reuses the manifest's as_of, so a day passing does not fail the check."""
    raw = os.environ.get("BUILD_DATE", "")
    if raw:
        return parse_iso(raw, "BUILD_DATE")
    if check:
        if manifest_as_of is None:
            sys.exit(f"--check needs {MANIFEST} for its as_of date, or BUILD_DATE")
        return manifest_as_of
    return jakarta_today()


def read_manifest(root):
    text = read_source(root, root / MANIFEST)
    if text is None:
        return None
    try:
        data = json.loads(text)
        as_of = parse_iso(data["as_of"], MANIFEST)
        files = data["files"]
        if not isinstance(files, list) or not all(isinstance(f, str) for f in files):
            raise TypeError("files must be a list of paths")
    except (ValueError, KeyError, TypeError) as err:
        sys.exit(f"{MANIFEST}: not a valid manifest ({err})")
    return {"as_of": as_of, "files": files}


def parse_page(text, path):
    """Split a page into its front matter (a dict) and its body."""
    if not text.startswith("---\n"):
        sys.exit(f"{path}: missing front matter block")
    try:
        end = text.index("\n---\n", 4)
    except ValueError:
        sys.exit(f"{path}: front matter is not closed with ---")

    meta, key = {}, None
    for line in text[4:end].split("\n"):
        # continuation of a block scalar, indented by two spaces
        if key is not None and line.startswith("  "):
            meta[key].append(line[2:])
            continue
        if ":" not in line:
            continue
        k, v = line.split(":", 1)
        k, v = k.strip(), v.strip()
        if v in ("|", ">"):
            meta[k] = []
            key = k
        else:
            meta[k] = v
            key = None

    for k, v in list(meta.items()):
        if isinstance(v, list):
            meta[k] = "\n".join(v).strip()

    return meta, text[end + 5:].lstrip("\n")


def read_schedule(root):
    """Return the start date and the slugs in order, from src/schedule.txt."""
    path = root / "src" / SCHEDULE
    rel = path.relative_to(root).as_posix()
    text = read_source(root, path)
    if text is None:
        sys.exit(f"{rel}: missing")
    start, slugs = None, []
    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        where = f"{rel}:{number}"
        if not line or line.startswith("#"):
            continue
        if line.startswith("start:"):
            if start is not None:
                sys.exit(f"{where}: more than one start line")
            start = parse_iso(line[len("start:"):].strip(), where)
        elif SLUG.fullmatch(line):
            if line in slugs:
                sys.exit(f"{where}: a slug is listed twice")
            slugs.append(line)
        else:
            sys.exit(f"{where}: expected 'start: YYYY-MM-DD' or a slug")
    if start is None:
        sys.exit(f"{rel}: no 'start: YYYY-MM-DD' line")
    return start, slugs


def schedule_dates(start, slugs):
    """The nth slug gets the nth Tuesday or Thursday on or after start."""
    dates, day = [], start
    while len(dates) < len(slugs):
        if day.weekday() in SCHEDULE_WEEKDAYS:
            dates.append(day)
        day += timedelta(days=1)
    return dict(zip(slugs, dates))


def load_articles(root):
    start, slugs = read_schedule(root)
    slots = schedule_dates(start, slugs)
    articles = {}
    for path in sorted((root / "src" / "pages" / "blog").glob("*/index.html")):
        slug = path.parent.name
        if not SLUG.fullmatch(slug):
            sys.exit(f"{path}: the folder name must be a lowercase slug")
        meta, body = parse_page(read_source(root, path), path)
        unknown = set(meta) - ARTICLE_KEYS
        if unknown:
            sys.exit(f"{path}: {len(unknown)} front matter key(s) not allowed in an article")
        for key in ARTICLE_REQUIRED:
            if not meta.get(key):
                sys.exit(f"{path}: front matter is missing '{key}'")
        if ("date" in meta) == (slug in slots):
            sys.exit(f"{path}: give the date in the front matter or as a slot in {SCHEDULE}, not both, not neither")
        published_on = parse_iso(meta["date"], path) if "date" in meta else slots[slug]
        updated_on = parse_iso(meta["updated"], path) if "updated" in meta else published_on
        if updated_on < published_on:
            sys.exit(f"{path}: updated is before the publish date")
        related = [s.strip() for s in meta.get("related", "").split(",") if s.strip()]
        articles[slug] = Article(slug, path, meta, body, published_on, updated_on, related)

    for slug in slots:
        if slug not in articles:
            sys.exit(f"{SCHEDULE}: '{slug}' has no source at src/pages/blog/{slug}/index.html")
    for article in articles.values():
        for other in article.related:
            if other == article.slug or other not in articles:
                sys.exit(f"{article.path}: related must name another existing article")
    return articles


def esc(text):
    """HTML-escape a front matter value. Entities already in it, like &amp;, are kept as they are."""
    text = ENTITY_AMP.sub("&amp;", text)
    return text.replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def json_ld(data):
    """A "<" becomes \\u003c, so no value can close the script tag early."""
    return json.dumps(data, ensure_ascii=False, indent=2).replace("<", "\\u003c")


def substitute(template, ctx, where):
    missing = set()

    def swap(match):
        if match.group(1) in ctx:
            return ctx[match.group(1)]
        missing.add(match.group(1))
        return match.group(0)

    out = PLACEHOLDER.sub(swap, template)
    if missing:
        sys.exit(f"{where}: unfilled placeholders: {sorted(missing)}")
    return out


def fill(body, values):
    """Fill body placeholders. Unknown ones stay and fail later, in finish_html."""
    return PLACEHOLDER.sub(lambda m: values.get(m.group(1), m.group(0)), body)


def word_count(html):
    text = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", html, flags=re.S | re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    return len([w for w in re.split(r"\s+", text) if w.strip()])


def human_date(day):
    return f"{day.day} {MONTHS_ID[day.month - 1]} {day.year}"


def render_related(article, articles, today):
    linked = [articles[slug] for slug in article.related if articles[slug].published_on <= today]
    if not linked:
        return ""
    items = "".join(
        f'<li><a href="../{other.slug}/">{esc(other.meta["card_title"])}</a></li>' for other in linked
    )
    return f"<h2>Baca juga</h2><ul>{items}</ul>"


def render_card(article):
    meta = article.meta
    return (
        f'    <a class="article-card" href="{article.slug}/">\n'
        f'      <span class="tag">{esc(meta["tag"])}</span>\n'
        f'      <h2>{esc(meta["card_title"])}</h2>\n'
        f'      <p>{esc(meta["card_summary"])}</p>\n'
        f'      <span class="article-card__more">Baca artikel</span>\n'
        f'    </a>'
    )


def item_list(listed):
    return {
        "@type": "ItemList",
        "itemListElement": [
            {"@type": "ListItem", "position": position, "url": article.canonical}
            for position, article in enumerate(listed, 1)
        ],
    }


def article_jsonld(article):
    meta = article.meta
    graph = [
        ORG,
        {
            "@type": "BlogPosting",
            "@id": f"{article.canonical}#post",
            "headline": meta["title"],
            "description": meta["description"],
            "image": OG_IMAGE,
            "inLanguage": meta["lang"],
            "datePublished": article.published_on.isoformat(),
            "dateModified": article.updated_on.isoformat(),
            "author": ORG_REF,
            "publisher": ORG_REF,
            "mainEntityOfPage": {"@type": "WebPage", "@id": article.canonical},
            "isPartOf": BLOG_REF,
        },
        BLOG,
        {
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Beranda", "item": f"{SITE}/id/"},
                {"@type": "ListItem", "position": 2, "name": "Artikel", "item": f"{SITE}/blog/"},
                {"@type": "ListItem", "position": 3, "name": meta["title"], "item": article.canonical},
            ],
        },
    ]
    return json_ld({"@context": "https://schema.org", "@graph": graph})


def check_lang(lang, where):
    if lang not in LANGS:
        sys.exit(f"{where}: lang must be one of {', '.join(LANGS)}, not '{lang}'")


def alternate_pairs(spec, where):
    """Front matter alternates, for example 'en=URL id=URL x-default=URL', as (code, URL) pairs."""
    pairs = []
    for pair in spec.split():
        code, sep, href = pair.partition("=")
        if not sep or code not in (*LANGS, "x-default") or not href.startswith(SITE + "/"):
            sys.exit(f"{where}: alternates must be code=URL pairs under {SITE}/")
        pairs.append((code, href))
    return pairs


def alternates_html(spec, where):
    """Alternates become hreflang links in the page head."""
    return "\n".join(
        f'<link rel="alternate" hreflang="{code}" href="{esc(href)}">' for code, href in alternate_pairs(spec, where)
    )


def asset_tags(names, base, where, kind):
    """Front matter styles and scripts: space-separated paths under assets/, with an optional ?v= value."""
    tags = []
    for name in names.split():
        if not ASSET_PATH.fullmatch(name) or ".." in name:
            sys.exit(f"{where}: {kind} must be paths under assets/, not '{name}'")
        if kind == "styles":
            tags.append(f'<link rel="stylesheet" href="{base}assets/{name}">')
        else:
            tags.append(f'<script src="{base}assets/{name}"></script>')
    return "\n".join(tags)


def switch_links(alternates, base):
    """Where the language switch goes: the same page in the other language, from the alternates.
    A page without an alternate (an article) goes to the home page of the other language."""
    targets = {"en": base or "./", "id": base + "id/"}
    for pair in alternates.split():
        code, sep, href = pair.partition("=")
        if code in targets and sep and href.startswith(SITE + "/"):
            path = href[len(SITE) + 1:]
            targets[code] = base + path if base + path else "./"
    return targets


def render_page(templates, base, head, body, where):
    """Fill the layout. Head values are escaped here; jsonld, alternates, styles and scripts are already HTML or JSON text."""
    lang = head["lang"]
    layout, header, footer = templates[lang]
    ctx = {key: esc(value) for key, value in head.items() if key not in ("jsonld", "alternates", "styles", "scripts")}
    nav = {"base": base, "home": head["home"], "lang_home": head["lang_home"],
           "switch_en": head["switch_en"], "switch_id": head["switch_id"]}
    ctx.update(
        jsonld=head["jsonld"],
        alternates=head["alternates"],
        styles=head["styles"],
        scripts=head["scripts"],
        base=base,
        promo_end=PROMO_END.isoformat(),
        content=body,
        header=substitute(header, nav, where),
        footer=substitute(footer, {
            **nav,
            "footer_href": esc(head["footer_href"]),
            "footer_label": esc(head["footer_label"]),
        }, where),
    )
    return substitute(layout, ctx, where)


def finish_html(html, section, where):
    leftover = sorted(set(PLACEHOLDER.findall(html)))
    if leftover:
        sys.exit(f"{where}: unfilled placeholders: {leftover}")

    # One h1 per page, always. The spec requires it and a page without one
    # has no primary heading for a crawler to anchor on.
    h1s = len(re.findall(r"<h1[\s>]", html))
    if h1s != 1:
        sys.exit(f"{where}: built page has {h1s} <h1> elements, expected exactly 1")

    # Mark the current section in the nav, then drop the helper attributes
    # so the output stays clean.
    if section:
        html, n = re.subn(
            r'<a class="nav-link"([^>]*\sdata-nav="' + re.escape(section) + r'")',
            r'<a class="nav-link is-active"\1 aria-current="page"',
            html,
        )
        if not n:
            sys.exit(f"{where}: section '{section}' matches no nav item")
    return re.sub(r'\s+data-nav="[^"]*"', "", html)


def render_article(article, articles, today, templates, base):
    meta = article.meta
    check_lang(meta["lang"], article.path)
    # Reading time comes from the real word count, so it can never be a guess.
    body = fill(article.body, {
        "tag": esc(meta["tag"]),
        "date": article.published_on.isoformat(),
        "date_human": human_date(article.published_on),
        "reading_time": str(max(1, round(word_count(article.body) / WORDS_PER_MINUTE))),
        "related": render_related(article, articles, today),
    })
    head = {
        "lang": meta["lang"],
        "title": meta["title"],
        "description": meta["description"],
        "canonical": article.canonical,
        "robots": DEFAULT_ROBOTS,
        "og_type": "article",
        "og_locale": "id_ID",
        "og_title": meta["title"],
        "og_description": meta["description"],
        "og_image": OG_IMAGE,
        "og_image_alt": DEFAULT_OG_ALT["id"],
        "alternates": "",
        "skip_label": SKIP_LABEL["id"],
        "footer_href": base + "id/",
        "footer_label": "Beranda",
        "home": base + "id/",
        "lang_home": base + "id/",
        "switch_en": switch_links("", base)["en"],
        "switch_id": base + "id/",
        "styles": "",
        "scripts": "",
        "jsonld": article_jsonld(article),
    }
    html = render_page(templates, base, head, body, article.path)
    return finish_html(html, "blog", article.path)


def check_links(outputs, unpublished):
    """A published page must not link to an article that is not published yet."""
    for rel, html in outputs.items():
        for href in re.findall(r'href="([^"]+)"', html):
            target = href.split("#")[0].split("?")[0]
            if target.startswith(SITE):
                target = target[len(SITE):]
            if not target or "://" in target or target.startswith(("mailto:", "tel:")):
                continue
            if target.startswith("/"):
                path = target.lstrip("/")
            else:
                path = posixpath.normpath(posixpath.join(posixpath.dirname(rel), target))
            found = re.match(r"blog/([a-z0-9-]+)(?:/|$)", path)
            if found and found.group(1) in unpublished:
                sys.exit(f"{rel}: links to unpublished article '{found.group(1)}'")


def build_sitemap(entries):
    """Each entry is (loc, lastmod, changefreq, priority, alternates); alternates are (code, URL) pairs."""
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        "<!--",
        "  Generated by build.py. Do not edit by hand: edit src/pages/ and rebuild.",
        "  Only pages that exist are listed. A sitemap full of 404s trains crawlers",
        "  to distrust the file.",
        "-->",
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">',
    ]
    for loc, lastmod, changefreq, priority, alternates in sorted(entries, key=lambda e: e[0]):
        lines += [
            "  <url>",
            f"    <loc>{loc}</loc>",
            f"    <lastmod>{lastmod.isoformat()}</lastmod>",
            f"    <changefreq>{changefreq}</changefreq>",
            f"    <priority>{priority}</priority>",
        ]
        lines += [
            f'    <xhtml:link rel="alternate" hreflang="{code}" href="{esc(href)}"/>' for code, href in alternates
        ]
        lines.append("  </url>")
    lines.append("</urlset>")
    return "\n".join(lines) + "\n"


def remove_stale(root, previous, produced):
    """Delete only blog .html files listed in the previous manifest and not produced now."""
    if previous is None:
        return []
    removed = []
    for rel in previous["files"]:
        norm = posixpath.normpath(rel)
        if norm in produced or not (norm.startswith("blog/") and norm.endswith(".html")):
            continue
        path = root / norm
        if not path.resolve().is_relative_to(root) or not path.is_file():
            continue
        path.unlink()
        if path.parent != root / "blog" and not any(path.parent.iterdir()):
            path.parent.rmdir()
        removed.append(norm)
    return removed


def read_or_none(path):
    return path.read_text(encoding="utf-8") if path.is_file() else None


def main(argv=None):
    parser = argparse.ArgumentParser(description="Build the Arstech static site.")
    parser.add_argument("--check", action="store_true", help="fail if the committed output differs from src/")
    parser.add_argument("--due", action="store_true", help="print the URLs of articles published on or before today, write nothing")
    parser.add_argument("--root", type=Path, default=ROOT, help="site root: reads src/ and writes there")
    args = parser.parse_args(argv)

    root = args.root.resolve()
    src = root / "src"
    pages_dir = src / "pages"
    manifest_path = root / MANIFEST
    previous = read_manifest(root)
    today = build_date(args.check, previous["as_of"] if previous else None)

    articles = load_articles(root)
    if args.due:
        for article in sorted(articles.values(), key=lambda a: a.slug):
            if article.published_on <= today:
                print(article.canonical)
        return

    if not pages_dir.is_dir():
        sys.exit("no pages found in src/pages")
    layout = (src / "layout.html").read_text(encoding="utf-8")
    templates = {
        lang: (
            layout,
            (src / "partials" / lang / "header.html").read_text(encoding="utf-8"),
            (src / "partials" / lang / "footer.html").read_text(encoding="utf-8"),
        )
        for lang in LANGS
    }

    # Snapshot the committed output before touching it, so --check can report
    # whether the repository was in sync with src/.
    # Every generated page, so a page that is new or gone shows up as drift too.
    generated_dirs = [root / d for d in OUTPUT_DIRS]
    candidates = [
        root / "index.html", root / "404.html", root / "sitemap.xml", manifest_path,
        *(p for d in generated_dirs if d.is_dir() for p in d.rglob("*.html")),
    ]
    before = {p.relative_to(root).as_posix(): read_or_none(p) for p in candidates} if args.check else {}

    listed = sorted(
        (a for a in articles.values() if a.published_on <= today),
        key=lambda a: (-a.published_on.toordinal(), a.slug),
    )
    unpublished = {a.slug for a in articles.values() if a.published_on > today}
    newest = max((a.published_on for a in listed), default=None)

    outputs = {}
    sitemap = []
    for article in listed:
        outputs[f"blog/{article.slug}/index.html"] = render_article(article, articles, today, templates, "../../")
        sitemap.append((article.canonical, article.updated_on, "monthly", "0.5", []))

    for page_file in sorted(pages_dir.rglob("*.html")):
        rel = page_file.relative_to(pages_dir)
        if rel.parts[0] == "blog" and len(rel.parts) == 3 and rel.name == "index.html":
            continue  # articles are handled above
        meta, body = parse_page(page_file.read_text(encoding="utf-8"), page_file)
        for key in PAGE_REQUIRED:
            if not meta.get(key):
                sys.exit(f"{page_file}: front matter is missing '{key}'")

        # A page with no body is always a mistake, never intentional. Without
        # this check an extraction bug ships a blank page that still builds
        # and still looks fine in the file listing.
        if len(body.strip()) < 50:
            sys.exit(
                f"{page_file}: body is empty or nearly empty "
                f"({len(body.strip())} chars after the front matter).\n"
                f"  The page source probably lost its content."
            )

        if today >= PROMO_END.date():
            body = PROMO_LINE.sub("", body)

        base = "../" * (len(rel.parts) - 1)
        if rel.as_posix() == "404.html":
            base = "/"  # nginx serves the 404 page at any depth, so its paths are absolute
        lang = meta.get("lang", "en")
        check_lang(lang, page_file)
        # Section links point at the home page of the language; on the home page itself they stay in the page.
        lang_home = (base or "./") if lang == "en" else base + "id/"
        switch = switch_links(meta.get("alternates", ""), base)
        lastmod = parse_iso(meta["lastmod"], page_file)
        if rel.as_posix() == "blog/index.html":
            body = fill(body, {"cards": "\n\n".join(render_card(a) for a in listed)})
            graph = json.loads(meta["jsonld"])
            graph["@graph"].append(item_list(listed))
            jsonld = json_ld(graph)
            if newest and newest > lastmod:
                lastmod = newest
        else:
            json.loads(meta["jsonld"])  # must parse; the text is kept as written
            jsonld = meta["jsonld"].replace("<", "\\u003c")

        head = {
            "lang": lang,
            "title": meta["title"],
            "description": meta["description"],
            "canonical": meta["canonical"],
            "robots": meta.get("robots", DEFAULT_ROBOTS),
            "og_type": meta.get("og_type", "website"),
            "og_locale": meta.get("og_locale", "en_US"),
            "og_title": meta.get("og_title", meta["title"]),
            "og_description": meta.get("og_description", meta["description"]),
            # One shared card by default. A page can point at its own with an
            # og_image front-matter field once it has one.
            "og_image": meta.get("og_image", OG_IMAGE),
            "og_image_alt": meta.get("og_image_alt", DEFAULT_OG_ALT[lang]),
            "alternates": alternates_html(meta.get("alternates", ""), page_file),
            "skip_label": SKIP_LABEL[lang],
            "footer_href": meta.get("footer_href", base + ("id/" if lang == "id" else "index.html")),
            "footer_label": meta.get("footer_label", "Beranda" if lang == "id" else "Home"),
            "home": "" if rel.as_posix() in HOME_PAGES else lang_home,
            "lang_home": lang_home,
            "switch_en": switch["en"],
            "switch_id": switch["id"],
            "styles": asset_tags(meta.get("styles", ""), base, page_file, "styles"),
            "scripts": asset_tags(meta.get("scripts", ""), base, page_file, "scripts"),
            "jsonld": jsonld,
        }
        html = render_page(templates, base, head, body, page_file)
        rel_out = rel.as_posix()
        outputs[rel_out] = finish_html(html, meta.get("section"), page_file)
        if meta.get("sitemap", "true").lower() != "false":
            sitemap.append((meta["canonical"], lastmod, meta.get("changefreq", "monthly"), meta.get("priority", "0.5"),
                            alternate_pairs(meta.get("alternates", ""), page_file)))

    check_links(outputs, unpublished)
    outputs["sitemap.xml"] = build_sitemap(sitemap)

    for rel_out in sorted(outputs):
        path = root / rel_out
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(outputs[rel_out], encoding="utf-8")
    removed = remove_stale(root, previous, set(outputs))
    manifest_path.write_text(
        json.dumps({"as_of": today.isoformat(), "files": sorted(outputs)}, indent=2) + "\n",
        encoding="utf-8",
    )

    print(f"built {len(outputs) - 1} page(s) for {today.isoformat()}:")
    for rel_out in sorted(outputs):
        if rel_out != "sitemap.xml":
            print(f"  {rel_out}")
    print(f"sitemap.xml: {len(sitemap)} url(s)")
    for rel_out in removed:
        print(f"removed stale output: {rel_out}")

    if args.check:
        drifted = [
            rel for rel in sorted(set(before) | set(outputs) | {MANIFEST})
            if before.get(rel) != read_or_none(root / rel)
        ]
        if drifted:
            print("\ncommitted output was out of date with src/:")
            for d in drifted:
                print(f"  {d}")
            print("It has been regenerated. Commit the result.")
            sys.exit(1)
        print("check ok: committed output matches src/")


if __name__ == "__main__":
    main()
