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

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag in ("a", "link") and "href" in attrs:
            self.links.append(attrs["href"])
        if tag == "script" and "src" in attrs:
            self.links.append(attrs["src"])
        if tag == "link" and attrs.get("rel") == "canonical":
            self.canonical.append(attrs["href"])


class BuildTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="arstech-build-test-"))
        self.root = self.tmp / "site"
        shutil.copytree(REPO, self.root, ignore=shutil.ignore_patterns(*IGNORED_DIRS))
        blog = self.root / "src" / "pages" / "blog"
        # The real scheduled articles would have no slot in the fixture schedule below, so drop them from the copy.
        real_schedule = (REPO / "src" / "schedule.txt").read_text(encoding="utf-8")
        for slug in re.findall(r"^[a-z0-9-]+$", real_schedule, re.M):
            shutil.rmtree(blog / slug, ignore_errors=True)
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
        self.assertEqual(self.due("2027-03-02"), [f"{SITE}/blog/{FUTURE}/", f"{SITE}/blog/{SCHED_A}/"])
        self.assertEqual(self.due("2027-03-04"), [f"{SITE}/blog/{SCHED_B}/"])
        self.assertEqual(self.due("2027-03-03"), [])

    def due(self, build_date):
        proc = run_build(self.root, build_date, ["--due"])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return [line for line in proc.stdout.splitlines() if line]

    def test_due_writes_nothing(self):
        self.build("2027-03-01")
        before = {rel: path.read_bytes() for rel, path in site_files(self.root)}
        self.assertEqual(self.due("2027-03-04"), [f"{SITE}/blog/{SCHED_B}/"])
        after = {rel: path.read_bytes() for rel, path in site_files(self.root)}
        self.assertEqual(before, after)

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
        self.assertIn(f"<loc>{SITE}/</loc>\n    <lastmod>2026-12-24</lastmod>", first)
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
        self.assertEqual([c["name"] for c in crumbs["itemListElement"]], ["Home", "Artikel", f"Judul {FUTURE}"])

    def test_every_internal_link_and_canonical_resolves(self):
        self.build("2027-03-02")
        for rel, path in site_files(self.root):
            if not rel.endswith(".html"):
                continue
            parser = LinkCollector()
            parser.feed(path.read_text(encoding="utf-8"))
            for canonical in parser.canonical:
                self.assertTrue(canonical.startswith(SITE + "/"), f"{rel}: canonical {canonical}")
                self.assertTrue(self.target_exists(canonical[len(SITE):]), f"{rel}: canonical {canonical}")
            for href in parser.links:
                target = href.split("#")[0].split("?")[0]
                if not target or target.startswith(("mailto:", "tel:")) or (
                    "://" in target and not target.startswith(SITE)
                ):
                    continue
                if target.startswith(SITE):
                    target = target[len(SITE):]
                elif not target.startswith("/"):
                    target = posixpath.join(posixpath.dirname(rel), target)
                self.assertTrue(self.target_exists(target), f"{rel}: broken link {href}")

    def target_exists(self, target):
        path = posixpath.normpath(target.lstrip("/"))
        if target.endswith("/") or path in (".", ""):
            path = posixpath.join(path, "index.html")
        return (self.root / path).is_file()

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


if __name__ == "__main__":
    unittest.main()
