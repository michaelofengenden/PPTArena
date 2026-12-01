"""The static site GitHub Pages serves: built once into a temp folder, then read back."""
import contextlib
import io
import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


class BuildSiteTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cwd = os.getcwd()
        cls.tmp = tempfile.TemporaryDirectory()
        cls.site = Path(cls.tmp.name) / "site"
        import build_site
        with contextlib.redirect_stdout(io.StringIO()):
            build_site.build(cls.site)
        cls.build_site = build_site

    @classmethod
    def tearDownClass(cls):
        os.chdir(cls.cwd)
        cls.tmp.cleanup()

    def read(self, path):
        return (self.site / path).read_text(encoding="utf-8")

    def test_leaderboard_is_the_home_page_and_links_only_to_static_paths(self):
        page = self.read("index.html")
        self.assertIn('data-split-panel="full"', page)
        self.assertIn('<a href="/cases/">Cases</a>', page)
        self.assertNotIn("Live evaluation", page)
        for link in re.findall(r'(?:href|src)="(/[^"/][^"]*)"', page):
            target = self.site / link.lstrip("/")
            self.assertTrue((target / "index.html").exists() if link.endswith("/") else target.exists(), link)

    def test_case_browser_carries_every_case_with_decks_that_exist(self):
        page = self.read("cases/index.html")
        cases = json.loads(re.search(r'<script id="casesData"[^>]*>(.*?)</script>', page, re.S).group(1))
        self.assertEqual(len(cases), 100)
        for case in cases:
            self.assertTrue((ROOT / case["original"]).exists(), case["original"])
            self.assertTrue((ROOT / case["ground_truth"]).exists(), case["ground_truth"])
        self.assertIn(self.build_site.DECK_BASE_URL, page)

    def test_old_flask_paths_redirect_and_the_domain_is_declared(self):
        self.assertIn('location.replace("/cases/"', self.read("workspace/index.html"))
        self.assertIn('location.replace("/"', self.read("evaluation/index.html"))
        self.assertEqual(self.read("CNAME").strip(), "pptarena.com")


if __name__ == "__main__":
    unittest.main()
