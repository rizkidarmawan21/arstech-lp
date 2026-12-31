"""
Tests for build.py: the publish-date rule, stale output, links and JSON-LD.

Each test copies the repository to a temporary folder, adds fixture articles
there, and builds with BUILD_DATE set, so the test day is fixed. Only the
standard library is used.

    python3 tests/build_test.py
"""

import importlib.util
import json
import os
import posixpath
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SITE = "https://arstech.my.id"
IGNORED_DIRS = {".git", "node_modules", "test-results", "playwright-report", "__pycache__", "tests"}

FUTURE = "fixture-future"        # dated 2027-03-02 in its front matter
LINKER = "fixture-linker"        # published 2026-09-19, related to FUTURE
SCHED_A = "fixture-sched-a"      # first schedule slot: 2027-03-02 (Tuesday)
SCHED_B = "fixture-sched-b"      # second schedule slot: 2027-03-04 (Thursday)


def url(slug):
    return f"{SITE}/blog/{slug}/"


def article_source(slug, front, related=""):
    return (
        "---\n"
        f"lang: id\n"
        f"title: Judul {slug}\n"
        f"description: Deskripsi {slug}.\n"
        f"tag: Uji\n"
        f"card_title: Kartu {slug}\n"
        f"card_summary: Ringkasan {slug}.\n"
        f"{front}"
        + (f"related: {related}\n" if related else "")
        + "---\n"
        '<article class="article">\n'
        '  <header class="article__head">\n'
        '    <div class="article__meta">\n'
        '      <span class="tag">{{tag}}</span>\n'
        '      <time datetime="{{date}}">{{date_human}}</time>\n'
        '      <span>{{reading_time}} menit baca</span>\n'
        "    </div>\n"
        f'    <h1 class="article__title">Judul {slug}</h1>\n'
        "  </header>\n"
        '  <div class="prose">\n'
        f"    <p>Isi fixture {slug}, cukup panjang supaya tidak dianggap halaman kosong oleh build.</p>\n"
        "    {{related}}\n"
        "  </div>\n"
        "</article>\n"
    )


def run_build(root, build_date=None, args=()):
    env = {k: v for k, v in os.environ.items() if k != "BUILD_DATE"}
    if build_date is not None:
        env["BUILD_DATE"] = build_date
    return subprocess.run(
        [sys.executable, str(root / "build.py"), *args],
        cwd=root, env=env, capture_output=True, text=True,
    )


def site_files(root):
    """Every file the site could serve or publish: all of the repository except its sources and tooling."""
    for path in sorted(root.rglob("*")):
        rel = path.relative_to(root)
        if not path.is_file() or rel.parts[0] in IGNORED_DIRS or rel.parts[0] == "src":
            continue
        yield rel.as_posix(), path


class LinkCollector(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self.canonical = []
        self.ids = set()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "id" in attrs:
            self.ids.add(attrs["id"])
        if tag in ("a", "link") and "href" in attrs:
            self.links.append(attrs["href"])
        if tag == "script" and "src" in attrs:
            self.links.append(attrs["src"])
        if tag == "link" and attrs.get("rel") == "canonical":
            self.canonical.append(attrs["href"])


def target_file(root, target):
    path = posixpath.normpath(target.lstrip("/"))
    if target.endswith("/") or path in (".", ""):
        path = posixpath.normpath(posixpath.join(path, "index.html"))
    return path


def link_problems(root):
    """Internal links and canonicals of the built HTML that point at no file, or at an #anchor that the page lacks."""
    ids, parsers, problems = {}, {}, []
    for rel, path in site_files(root):
        if rel.endswith(".html"):
            parser = LinkCollector()
            parser.feed(path.read_text(encoding="utf-8"))
            parsers[rel] = parser
            ids[rel] = parser.ids
    for rel, parser in parsers.items():
        for canonical in parser.canonical:
            if not canonical.startswith(SITE + "/"):
                problems.append(f"{rel}: canonical {canonical}")
            elif not (root / target_file(root, canonical[len(SITE):])).is_file():
                problems.append(f"{rel}: canonical {canonical}")
        for href in parser.links:
            target, _, fragment = href.partition("#")
            target = target.split("?")[0]
            if target.startswith(("mailto:", "tel:")) or ("://" in target and not target.startswith(SITE)):
                continue
            if target.startswith(SITE):
                target = target[len(SITE):] or "/"
            elif target and not target.startswith("/"):
                target = posixpath.join(posixpath.dirname(rel), target)
            if target and not (root / target_file(root, target)).is_file():
                problems.append(f"{rel}: broken link {href}")
            if fragment:
                page = target_file(root, target) if target else rel
                if fragment not in ids.get(page, set()):
                    problems.append(f"{rel}: missing anchor {href}")
    return problems


class BuildTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="arstech-build-test-"))
        self.root = self.tmp / "site"
        shutil.copytree(REPO, self.root, ignore=shutil.ignore_patterns(*IGNORED_DIRS))
        blog = self.root / "src" / "pages" / "blog"
        # The real articles are not part of these fixtures: their dates would add to every --due list below.
        for article in blog.iterdir():
            if article.is_dir():
                shutil.rmtree(article)
        self.write_source(FUTURE, article_source(FUTURE, "date: 2027-03-02\n"))
        self.write_source(LINKER, article_source(LINKER, "date: 2026-09-19\n", related=FUTURE))
        self.write_source(SCHED_A, article_source(SCHED_A, ""))
        self.write_source(SCHED_B, article_source(SCHED_B, ""))
        (self.root / "src" / "schedule.txt").write_text(
            "start: 2027-03-02\n" f"{SCHED_A}\n{SCHED_B}\n", encoding="utf-8"
        )
        self.assertTrue(blog.is_dir())

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def write_source(self, slug, text):
        path = self.root / "src" / "pages" / "blog" / slug / "index.html"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def build(self, build_date):
        proc = run_build(self.root, build_date)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        return proc

    def read(self, rel):
        return (self.root / rel).read_text(encoding="utf-8")

    def sitemap(self):
        return self.read("sitemap.xml")

    def test_future_article_is_in_no_output(self):
        self.build("2027-03-01")
        for rel, path in site_files(self.root):
            data = path.read_bytes()
            for needle in (FUTURE.encode(), SCHED_A.encode(), SCHED_B.encode()):
                self.assertNotIn(needle, data, f"{rel} mentions an unpublished article")
        self.assertFalse((self.root / "blog" / FUTURE).exists())
        self.assertNotIn(FUTURE, self.read(f"blog/{LINKER}/index.html"))

    def test_article_appears_everywhere_on_its_date(self):
        self.build("2027-03-02")
        self.assertTrue((self.root / "blog" / FUTURE / "index.html").is_file())
        self.assertTrue((self.root / "blog" / SCHED_A / "index.html").is_file())
        self.assertFalse((self.root / "blog" / SCHED_B / "index.html").exists())
        self.assertIn(f'href="{FUTURE}/"', self.read("blog/index.html"))
        self.assertIn(f"{SITE}/blog/{FUTURE}/", self.sitemap())
        self.assertIn(f'<a href="../{FUTURE}/">Kartu {FUTURE}</a>', self.read(f"blog/{LINKER}/index.html"))
        item_list = self.blog_item_list("blog/index.html")
        self.assertIn(f"{SITE}/blog/{FUTURE}/", [i["url"] for i in item_list["itemListElement"]])

    def test_schedule_gives_tuesday_then_thursday(self):
        self.assertEqual(self.due("2027-03-01"), [url(LINKER)])
        self.assertEqual(self.due("2027-03-02"), [url(FUTURE), url(LINKER), url(SCHED_A)])
        self.assertEqual(self.due("2027-03-03"), [url(FUTURE), url(LINKER), url(SCHED_A)])
        self.assertEqual(self.due("2027-03-04"), [url(FUTURE), url(LINKER), url(SCHED_A), url(SCHED_B)])

    def test_missed_publish_day_is_listed_later(self):
        # Nothing ran on 2027-03-02 or 2027-03-04. The next run still lists every article due by its day.
        self.assertEqual(self.due("2027-03-05"), [url(FUTURE), url(LINKER), url(SCHED_A), url(SCHED_B)])

    def due(self, build_date):
        proc = run_build(self.root, build_date, ["--due"])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return [line for line in proc.stdout.splitlines() if line]

    def test_due_writes_nothing(self):
        self.build("2027-03-01")
        before = {rel: path.read_bytes() for rel, path in site_files(self.root)}
        self.assertIn(url(SCHED_B), self.due("2027-03-04"))
        after = {rel: path.read_bytes() for rel, path in site_files(self.root)}
        self.assertEqual(before, after)

    def refused(self, reason):
        proc = run_build(self.root, "2027-03-02", ["--due"])
        output = proc.stdout + proc.stderr
        self.assertNotEqual(proc.returncode, 0, output)
        self.assertIn(reason, output)
        self.assertNotIn("SECRET-MARKER", output)
        self.assertNotIn("Isi fixture", output)

    def outside_secret(self, name="outside.txt"):
        path = self.tmp / name
        path.write_text("SECRET-MARKER\n" + "Isi fixture\n" * 3, encoding="utf-8")
        return path

    def test_due_refuses_symlinked_schedule(self):
        self.build("2027-03-02")
        schedule = self.root / "src" / "schedule.txt"
        schedule.unlink()
        schedule.symlink_to(self.outside_secret())
        self.refused("symlinks are refused")

    def test_due_refuses_symlinked_article_file(self):
        self.build("2027-03-02")
        article = self.root / "src" / "pages" / "blog" / FUTURE / "index.html"
        article.unlink()
        article.symlink_to(self.outside_secret())
        self.refused("symlinks are refused")

    def test_due_refuses_symlinked_article_folder(self):
        self.build("2027-03-02")
        folder = self.root / "src" / "pages" / "blog" / SCHED_A
        moved = self.tmp / "moved-article"
        shutil.move(folder, moved)
        folder.symlink_to(moved)
        self.refused("symlinks are refused")

    def test_due_refuses_a_file_over_1_mb(self):
        self.build("2027-03-02")
        article = self.root / "src" / "pages" / "blog" / FUTURE / "index.html"
        article.write_text(article.read_text(encoding="utf-8") + "x" * (1024 * 1024), encoding="utf-8")
        self.refused("larger than 1 MB")

    def test_stale_output_removed_only_if_listed_in_manifest(self):
        self.build("2027-03-02")
        hand = self.root / "blog" / "hand-made" / "index.html"
        hand.parent.mkdir()
        hand.write_text("<p>made by hand</p>", encoding="utf-8")
        outside = self.tmp / "outside.html"
        outside.write_text("keep", encoding="utf-8")
        manifest_path = self.root / "build-manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        # Listed but never ours to delete: outside ROOT, not under blog/, not .html.
        manifest["files"] += ["../outside.html", "blog/../robots.txt", "blog/../../outside.html"]
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

        self.build("2027-02-01")

        self.assertFalse((self.root / "blog" / FUTURE).exists())
        self.assertFalse((self.root / "blog" / SCHED_A).exists())
        self.assertTrue(hand.is_file())
        self.assertTrue(outside.is_file())
        self.assertTrue((self.root / "robots.txt").is_file())
        self.assertTrue((self.root / "blog" / LINKER / "index.html").is_file())
        self.assertNotIn(f"blog/{FUTURE}/index.html", json.loads(manifest_path.read_text())["files"])

    def test_check_uses_manifest_date_after_a_day_passes(self):
        self.build("2027-03-02")
        # No BUILD_DATE: as_of comes from the manifest, so the check does not
        # depend on the day it runs.
        self.assertEqual(run_build(self.root, None, ["--check"]).returncode, 0)

    def test_check_fails_when_a_scheduled_article_is_due_but_not_built(self):
        self.build("2027-03-02")
        proc = run_build(self.root, "2027-03-04", ["--check"])
        self.assertEqual(proc.returncode, 1, proc.stdout)
        self.assertIn(f"blog/{SCHED_B}/index.html", proc.stdout)

    def test_sitemap_lastmod_is_stable_across_build_dates(self):
        self.build("2027-03-02")
        first = self.sitemap()
        self.build("2027-03-03")
        self.assertEqual(first, self.sitemap())
        self.assertNotIn("2027-03-03", first)
        self.assertIn(f"<loc>{SITE}/</loc>\n    <lastmod>2026-12-27</lastmod>", first)
        self.assertIn(f"<loc>{SITE}/blog/{LINKER}/</loc>\n    <lastmod>2026-09-19</lastmod>", first)

    def test_json_ld_parses(self):
        self.build("2027-03-02")
        found = 0
        for rel, path in site_files(self.root):
            if not rel.endswith(".html"):
                continue
            for block in self.json_ld_blocks(path.read_text(encoding="utf-8")):
                json.loads(block)
                found += 1
        self.assertGreaterEqual(found, 4)
        article = self.json_ld_blocks(self.read(f"blog/{FUTURE}/index.html"))
        graph = json.loads(article[0])["@graph"]
        posting = next(item for item in graph if item["@type"] == "BlogPosting")
        self.assertEqual(posting["datePublished"], "2027-03-02")
        self.assertEqual(posting["dateModified"], "2027-03-02")
        crumbs = next(item for item in graph if item["@type"] == "BreadcrumbList")
        self.assertEqual([c["name"] for c in crumbs["itemListElement"]], ["Beranda", "Artikel", f"Judul {FUTURE}"])

    def test_home_pages_have_hreflang_alternates_and_sitemap_entries(self):
        self.build("2027-03-02")
        for rel, lang, canonical in (("index.html", "en", f"{SITE}/"), ("id/index.html", "id", f"{SITE}/id/")):
            html = self.read(rel)
            self.assertIn(f'<html lang="{lang}"', html)
            self.assertIn(f'<link rel="canonical" href="{canonical}">', html)
            self.assertIn(f'<link rel="alternate" hreflang="en" href="{SITE}/">', html)
            self.assertIn(f'<link rel="alternate" hreflang="id" href="{SITE}/id/">', html)
            self.assertIn(f'<link rel="alternate" hreflang="x-default" href="{SITE}/">', html)
            self.assertIn(f'<meta property="og:url" content="{canonical}">', html)
        self.assertIn(f"<loc>{SITE}/id/</loc>\n    <lastmod>2026-12-27</lastmod>", self.sitemap())
        self.assertIn(f"<loc>{SITE}/</loc>\n    <lastmod>2026-12-27</lastmod>", self.sitemap())

    def test_articles_are_indonesian_and_point_home_to_id(self):
        self.build("2027-03-02")
        html = self.read(f"blog/{FUTURE}/index.html")
        self.assertIn('<html lang="id"', html)
        self.assertIn('<a class="footer__top" href="../../id/">Beranda</a>', html)
        self.assertIn('<a class="btn btn--primary btn--md header__cta" href="../../id/#contact">', html)
        graph = json.loads(self.json_ld_blocks(html)[0])["@graph"]
        crumbs = next(item for item in graph if item["@type"] == "BreadcrumbList")
        self.assertEqual(crumbs["itemListElement"][0]["item"], f"{SITE}/id/")

    def test_every_internal_link_and_canonical_resolves(self):
        self.build("2027-03-02")
        self.assertEqual(link_problems(self.root), [])

    def json_ld_blocks(self, html):
        start = '<script type="application/ld+json">'
        blocks, pos = [], 0
        while (i := html.find(start, pos)) != -1:
            j = html.index("</script>", i)
            blocks.append(html[i + len(start):j])
            pos = j
        return blocks

    def blog_item_list(self, rel):
        graph = json.loads(self.json_ld_blocks(self.read(rel))[0])["@graph"]
        return next(item for item in graph if item["@type"] == "ItemList")

    def test_rejects_bad_setups(self):
        self.build("2027-03-02")
        original_schedule = (self.root / "src" / "schedule.txt").read_text(encoding="utf-8")
        original_linker = self.read(f"src/pages/blog/{LINKER}/index.html")
        cases = {
            "date and slot": lambda: self.write_source(SCHED_B, article_source(SCHED_B, "date: 2027-03-04\n")),
            "neither date nor slot": lambda: self.write_source("fixture-loose", article_source("fixture-loose", "")),
            "slot without source": lambda: (self.root / "src" / "schedule.txt").write_text(
                "start: 2027-03-02\nfixture-missing\n", encoding="utf-8"),
            "unpublished link from a published page": lambda: self.write_source(
                LINKER, original_linker.replace("<div class=\"prose\">", '<div class="prose"><a href="../' + FUTURE + '/">x</a>')),
        }
        for name, break_it in cases.items():
            with self.subTest(name):
                break_it()
                proc = run_build(self.root, "2027-02-01")
                self.assertNotEqual(proc.returncode, 0, name)
                self.write_source(SCHED_B, article_source(SCHED_B, ""))
                self.write_source(LINKER, original_linker)
                (self.root / "src" / "schedule.txt").write_text(original_schedule, encoding="utf-8")
                shutil.rmtree(self.root / "src" / "pages" / "blog" / "fixture-loose", ignore_errors=True)
        for bad in ("2027-02-30", "tomorrow"):
            with self.subTest(BUILD_DATE=bad):
                self.assertNotEqual(run_build(self.root, bad).returncode, 0)

    def test_today_is_the_date_in_jakarta(self):
        spec = importlib.util.spec_from_file_location("build", REPO / "build.py")
        build = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(build)
        late_utc = datetime(2027, 3, 1, 18, 30, tzinfo=timezone.utc)
        early_utc = datetime(2027, 3, 1, 16, 59, tzinfo=timezone.utc)
        self.assertEqual(build.jakarta_today(late_utc).isoformat(), "2027-03-02")
        self.assertEqual(build.jakarta_today(early_utc).isoformat(), "2027-03-01")


class PromoEndTest(unittest.TestCase):
    """The offer line ends on 1 Feb 2027 in Asia/Jakarta. Built from the real sources, one build per test."""

    HOME_PAGES = ("index.html", "id/index.html")
    LINES = {
        "index.html": "Free until 31 January 2027: consultation, solution design, and a clickable prototype.",
        "id/index.html": "Gratis sampai 31 Januari 2027: konsultasi, rancangan solusi, dan prototipe yang dapat diklik.",
    }
    END_SCRIPT = "Date.parse('2027-02-01T00:00:00+07:00')"

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="arstech-promo-test-"))
        self.root = self.tmp / "site"
        shutil.copytree(REPO, self.root, ignore=shutil.ignore_patterns(*IGNORED_DIRS))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def build(self, build_date):
        proc = run_build(self.root, build_date)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def read(self, rel):
        return (self.root / rel).read_text(encoding="utf-8")

    def test_offer_lines_stay_on_the_last_day(self):
        self.build("2027-01-31")
        for rel, text in self.LINES.items():
            with self.subTest(rel):
                html = self.read(rel)
                self.assertEqual(html.count(f'<p class="promo">{text}</p>'), 2)

    def test_offer_lines_are_not_in_the_html_from_the_end_day(self):
        self.build("2027-02-01")
        for rel, text in self.LINES.items():
            with self.subTest(rel):
                html = self.read(rel)
                self.assertNotIn(text, html)
                self.assertNotIn('class="promo"', html)
                self.assertIn(self.END_SCRIPT, html)

    def test_browser_end_moment_is_the_same_text_on_every_page(self):
        self.build("2027-01-31")
        for rel in self.HOME_PAGES + ("404.html", "blog/index.html"):
            with self.subTest(rel):
                self.assertEqual(self.read(rel).count(self.END_SCRIPT), 1)

    def test_check_passes_on_a_later_day_for_output_built_before_the_end(self):
        self.build("2027-01-31")
        self.assertEqual(run_build(self.root, None, ["--check"]).returncode, 0)

    def test_check_passes_on_a_later_day_for_output_built_after_the_end(self):
        self.build("2027-02-01")
        self.assertEqual(run_build(self.root, None, ["--check"]).returncode, 0)

    def test_lastmod_does_not_change_with_the_end_date(self):
        self.build("2027-01-31")
        before = self.read("sitemap.xml")
        self.build("2027-02-01")
        self.assertEqual(before, self.read("sitemap.xml"))
        self.assertIn(f"<loc>{SITE}/</loc>\n    <lastmod>2026-12-27</lastmod>", before)


GIT_STUB = """#!/usr/bin/env bash
# Test stub for git. Only clone is allowed: it copies the fixture site into the target folder.
echo "git $*" >> "$STUB_LOG"
[ "$1" = clone ] || exit 2
attempts="$(grep -c '^git ' "$STUB_LOG")"
if [ "$attempts" -le "${STUB_GIT_FAILS:-0}" ]; then exit 128; fi
cp -r -- "$STUB_SITE" "${@: -1}"
"""

CURL_STUB = """#!/usr/bin/env bash
# Test stub for curl. A GET answers 200 when the site is live (STUB_LIVE=1, or after a POST), else 404.
case " $* " in
    *" -X POST "*)
        cat > /dev/null  # the token config arrives on stdin
        echo "curl POST $*" >> "$STUB_LOG"
        touch "$STUB_POSTED"
        exit 0 ;;
esac
echo "curl GET" >> "$STUB_LOG"
if [ "${STUB_LIVE:-0}" = 1 ] || [ -f "$STUB_POSTED" ]; then printf 200; else printf 404; fi
"""


class RedesignPagesTest(unittest.TestCase):
    """The four redesigned pages and the shared parts, built from the real sources on 2026-12-26."""

    HOME_PAGES = ("index.html", "id/index.html")
    WORK_PAGES = ("work/index.html", "id/karya/index.html")
    PAGES = HOME_PAGES + WORK_PAGES

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="arstech-redesign-test-"))
        cls.root = cls.tmp / "site"
        shutil.copytree(REPO, cls.root, ignore=shutil.ignore_patterns(*IGNORED_DIRS))
        proc = run_build(cls.root, "2026-12-26")
        assert proc.returncode == 0, proc.stdout + proc.stderr

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def read(self, rel):
        return (self.root / rel).read_text(encoding="utf-8")

    def test_pages_have_language_canonical_and_one_h1(self):
        expected = (
            ("index.html", "en", f"{SITE}/"),
            ("id/index.html", "id", f"{SITE}/id/"),
            ("work/index.html", "en", f"{SITE}/work/"),
            ("id/karya/index.html", "id", f"{SITE}/id/karya/"),
        )
        for rel, lang, canonical in expected:
            with self.subTest(rel):
                html = self.read(rel)
                self.assertIn(f'<html lang="{lang}"', html)
                self.assertIn(f'<link rel="canonical" href="{canonical}">', html)
                self.assertEqual(len(re.findall(r"<h1[\s>]", html)), 1)

    def test_home_titles_state_the_new_position(self):
        self.assertIn("<title>Business Apps and Websites in Indonesia | Arstech</title>", self.read("index.html"))
        self.assertIn("<title>Pembuatan Aplikasi dan Website untuk UMKM | Arstech</title>", self.read("id/index.html"))
        self.assertIn("<title>Our Work: Business Apps and Websites | Arstech</title>", self.read("work/index.html"))
        self.assertIn("<title>Karya: Aplikasi dan Website Buatan Kami | Arstech</title>", self.read("id/karya/index.html"))
        self.assertIn(f'<meta property="og:image" content="{SITE}/assets/og-card.png?v=redesign-20261226">',
                      self.read("index.html"))

    def test_real_site_has_no_broken_link_or_anchor(self):
        self.assertEqual(link_problems(self.root), [])

    def test_jsonld_parses_on_every_redesigned_page(self):
        for rel in self.PAGES:
            with self.subTest(rel):
                blocks = re.findall(r'<script type="application/ld\+json">(.*?)</script>', self.read(rel), re.S)
                self.assertEqual(len(blocks), 1)
                json.loads(blocks[0])

    def test_removed_content_and_placeholders_are_gone(self):
        banned = [
            "_blob", ".dc.html", "wa.me", "data-picture-slot", 'class="fill"', "{{ true }}", 'id="voices"',
            "Client quote", "Kutipan klien", "[Client", "[Nama", "[WhatsApp", "[nomor", "62812345678",
            "prism.arstech.my.id", 'class="contact__channel"><span>WhatsApp',
        ]
        for rel, path in site_files(self.root):
            if not rel.endswith(".html"):
                continue
            html = path.read_text(encoding="utf-8")
            for needle in banned:
                with self.subTest(rel=rel, needle=needle):
                    self.assertNotIn(needle, html)

    def test_no_bracketed_placeholder_text_on_redesigned_pages(self):
        for rel in self.PAGES:
            with self.subTest(rel):
                body = re.sub(r"<script\b.*?</script>", "", self.read(rel), flags=re.S)
                self.assertIsNone(re.search(r"\[[A-Za-z][^\]\n]{0,120}\]", body))

    def test_work_pages_link_to_home_sections_and_switch_language(self):
        en = self.read("work/index.html")
        self.assertIn('<a class="nav-link is-active" href="../work/" aria-current="page">Work</a>', en)
        self.assertIn('href="../#services"', en)
        self.assertIn('<a class="btn btn--primary btn--lg" href="/#contact"', en)
        self.assertIn('<a href="../id/karya/" lang="id" hreflang="id">ID</a>', en)
        idn = self.read("id/karya/index.html")
        self.assertIn('href="../../id/#services"', idn)
        self.assertIn('<a class="btn btn--primary btn--lg" href="/id/#contact"', idn)
        self.assertIn('<a href="../../work/" lang="en" hreflang="en">EN</a>', idn)
        home = self.read("index.html")
        self.assertIn('href="#services"', home)
        self.assertIn('<a class="nav-link" href="work/">Work</a>', home)

    def test_jurnalin_card_has_no_picture_and_keeps_its_place(self):
        html = self.read("work/index.html")
        self.assertIn("<h2>Jurnalin</h2>", html)
        self.assertIn('<div class="work__frame work__frame--text" aria-hidden="true"><span class="work__wordmark">Jurnalin</span></div>', html)
        self.assertNotIn("Jurnalin image", html)

    def test_heading_levels_never_skip(self):
        for rel in self.PAGES + ("404.html",):
            with self.subTest(rel):
                levels = [int(level) for level in re.findall(r"<h([1-6])[\s>]", self.read(rel))]
                self.assertEqual(levels[0], 1)
                for before, after in zip(levels, levels[1:]):
                    self.assertLessEqual(after, before + 1)

    def test_form_selects_not_sure_yet_by_default(self):
        for rel, value in (("index.html", "Not sure yet"), ("id/index.html", "Belum tahu")):
            with self.subTest(rel):
                self.assertIn(
                    f'id="cf-type" name="projectType"><option value="{value}">{value}</option><option value=',
                    self.read(rel),
                )

    def test_offer_line_sits_under_the_hero_and_above_the_form(self):
        lines = {
            "index.html": "Free until 31 January 2027: consultation, solution design, and a clickable prototype.",
            "id/index.html": "Gratis sampai 31 Januari 2027: konsultasi, rancangan solusi, dan prototipe yang dapat diklik.",
        }
        for rel, text in lines.items():
            with self.subTest(rel):
                html = self.read(rel)
                promo = f'<p class="promo">{text}</p>'
                self.assertEqual(html.count(promo), 2)
                self.assertLess(html.index(promo), html.index('<div class="hero__visual"'))
                self.assertGreater(html.rindex(promo), html.index('id="contact"'))
                self.assertLess(html.rindex(promo), html.index('<form class="contact-form"'))

    def test_organization_logo_is_a_png_of_at_least_112_pixels(self):
        logo = f"{SITE}/assets/img/arstech-logo-512.png"
        for rel in self.PAGES + ("blog/index.html",):
            with self.subTest(rel):
                blocks = re.findall(r'<script type="application/ld\+json">(.*?)</script>', self.read(rel), re.S)
                graph = json.loads(blocks[0])["@graph"]
                org = next(item for item in graph if item.get("@type") == "Organization")
                self.assertEqual(org["logo"], logo)
        data = (self.root / "assets/img/arstech-logo-512.png").read_bytes()
        self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
        width, height = struct.unpack(">II", data[16:24])
        self.assertGreaterEqual(min(width, height), 112)

    def test_404_page_is_noindex_styled_and_outside_the_sitemap(self):
        html = self.read("404.html")
        self.assertIn('<meta name="robots" content="noindex, follow">', html)
        self.assertIn('<link rel="stylesheet" href="/assets/css/new.css?', html)
        self.assertIn('<a class="nav-link" href="/id/#services">', html)
        self.assertNotIn("arstech.my.id/404", self.read("sitemap.xml"))
        for word in ("jadwal", "dijadwalkan", "schedul"):
            self.assertNotIn(word, html.lower())

    def test_nginx_and_dockerfile_serve_the_404_page(self):
        self.assertIn("error_page 404 /404.html;", self.read("nginx.conf"))
        self.assertIn("location = /404.html { internal; }", self.read("nginx.conf"))
        self.assertIn("COPY --from=build /site/404.html /usr/share/nginx/html/", self.read("Dockerfile"))

    def test_images_have_size_and_lazy_loading_below_the_fold(self):
        for rel in self.PAGES:
            images = re.findall(r"<img [^>]*>", self.read(rel))
            with self.subTest(rel):
                self.assertTrue(images)
                for tag in images:
                    src = re.search(r'src="([^"]+)"', tag).group(1)
                    self.assertRegex(src, r"^(?:/|(?:\.\./)*)assets/img/[a-z0-9-]+\.jpg$")
                    self.assertRegex(tag, r'width="\d+" height="\d+"')
                    target = self.root / src.lstrip("/") if src.startswith("/") else self.root / Path(rel).parent / src
                    self.assertTrue(target.resolve().is_file(), src)
                if rel in self.HOME_PAGES:
                    self.assertTrue(all('loading="lazy"' in tag for tag in images))
                else:
                    self.assertNotIn('loading="lazy"', images[0])
                    self.assertTrue(all('loading="lazy"' in tag for tag in images[1:]))

    def test_assets_are_versioned_and_loaded_per_page(self):
        for rel in self.PAGES + ("blog/index.html",):
            html = self.read(rel)
            with self.subTest(rel):
                for href in re.findall(r'<link rel="stylesheet" href="([^"]+)"', html) + re.findall(r'<script src="([^"]+)"', html):
                    if "assets/" in href:
                        self.assertIn("?v=", href)
                self.assertIn("assets/js/start.js?v=", html)
        for rel in self.HOME_PAGES:
            self.assertIn("assets/js/scenes.js?v=", self.read(rel))
            self.assertIn("assets/css/new.css?v=", self.read(rel))
        for rel in self.WORK_PAGES + ("blog/index.html",):
            self.assertNotIn("scenes.js", self.read(rel))

    def test_sitemap_lists_work_pages_with_hreflang(self):
        sitemap = self.read("sitemap.xml")
        self.assertIn(f"<loc>{SITE}/work/</loc>", sitemap)
        self.assertIn(f"<loc>{SITE}/id/karya/</loc>", sitemap)
        self.assertIn(f'<xhtml:link rel="alternate" hreflang="id" href="{SITE}/id/karya/"/>', sitemap)
        self.assertIn(f'<xhtml:link rel="alternate" hreflang="en" href="{SITE}/work/"/>', sitemap)

    def test_check_flags_an_edited_output(self):
        copy = self.tmp / "probe"
        shutil.copytree(self.root, copy)
        (copy / "work" / "index.html").write_text(
            (copy / "work" / "index.html").read_text(encoding="utf-8") + "<!-- probe -->\n", encoding="utf-8")
        proc = run_build(copy, "2026-12-26", args=("--check",))
        self.assertNotEqual(proc.returncode, 0, proc.stdout)
        self.assertIn("work/index.html", proc.stdout)
        shutil.rmtree(copy)


class PublishDueTest(unittest.TestCase):
    """deploy/publish-due.sh with stub git and curl on PATH: no network and no Coolify."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="arstech-publish-test-"))
        self.site = self.tmp / "fixture-site"
        shutil.copytree(REPO, self.site, ignore=shutil.ignore_patterns(*IGNORED_DIRS))
        self.bin = self.tmp / "bin"
        self.bin.mkdir()
        for name, text in (("git", GIT_STUB), ("curl", CURL_STUB)):
            stub = self.bin / name
            stub.write_text(text, encoding="utf-8")
            os.chmod(stub, 0o755)
        self.log = self.tmp / "calls.log"
        self.token = self.tmp / "token"
        self.token.write_text("test-token\n", encoding="utf-8")
        os.chmod(self.token, 0o600)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_script(self, coolify="http://127.0.0.1:9", live=False, git_fails=0):
        env = {
            "PATH": f"{self.bin}{os.pathsep}{os.environ['PATH']}",
            "HOME": str(self.tmp),
            "STUB_LOG": str(self.log),
            "STUB_SITE": str(self.site),
            "STUB_POSTED": str(self.tmp / "posted"),
            "STUB_LIVE": "1" if live else "0",
            "STUB_GIT_FAILS": str(git_fails),
            "ARSTECH_REPO_URL": "https://example.invalid/site.git",
            "ARSTECH_TOKEN_FILE": str(self.token),
            "ARSTECH_WAIT_SECONDS": "0",
            "ARSTECH_CLONE_DELAY": "0",
            "COOLIFY_URL": coolify,
        }
        return subprocess.run(
            ["bash", str(REPO / "deploy" / "publish-due.sh")],
            env=env, capture_output=True, text=True, timeout=120,
        )

    def calls(self):
        return self.log.read_text(encoding="utf-8").splitlines() if self.log.exists() else []

    def test_all_live_does_nothing(self):
        proc = self.run_script(live=True)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("all live", proc.stdout + proc.stderr)
        self.assertFalse([c for c in self.calls() if c.startswith("curl POST")])

    def test_missing_article_posts_forced_deploy_then_waits_for_live(self):
        proc = self.run_script(live=False)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        posts = [c for c in self.calls() if c.startswith("curl POST")]
        self.assertEqual(len(posts), 1, self.calls())
        self.assertIn("force=true", posts[0])
        self.assertNotIn("test-token", "\n".join(self.calls()), "the token must not reach argv or the log")
        self.assertIn("live:", proc.stdout + proc.stderr)

    def test_http_coolify_url_is_rejected_before_any_call(self):
        proc = self.run_script(coolify="http://example.com", live=True)
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("COOLIFY_URL must be https://", proc.stdout + proc.stderr)
        self.assertEqual(self.calls(), [])

    def test_loopback_http_coolify_url_is_accepted(self):
        proc = self.run_script(coolify="http://127.0.0.1:8080", live=True)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def test_userinfo_in_coolify_url_is_rejected_before_any_call(self):
        proc = self.run_script(coolify="http://127.0.0.1:80@example.com", live=True)
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("COOLIFY_URL must not contain @", proc.stdout + proc.stderr)
        self.assertEqual(self.calls(), [])

    def test_clone_is_retried_three_times(self):
        proc = self.run_script(live=True, git_fails=2)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertEqual(len([c for c in self.calls() if c.startswith("git clone")]), 3)

    def test_clone_gives_up_after_three_tries(self):
        proc = self.run_script(live=True, git_fails=3)
        self.assertEqual(proc.returncode, 1)
        self.assertEqual(len([c for c in self.calls() if c.startswith("git clone")]), 3)
        self.assertIn("after 3 attempts", proc.stdout + proc.stderr)


if __name__ == "__main__":
    unittest.main()
