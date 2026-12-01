"""Build the static site that GitHub Pages serves at pptarena.com.

    python src/build_site.py [output_dir]        # default: _site

The leaderboard is rendered once from the same data and template the Flask app uses. The live
evaluation page needs a server, so the static site ships a case browser in its place; the decks
it previews are read straight from this repository on GitHub.
"""
import contextlib
import io
import json
import os
import shutil
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parent
SITE_URL = "https://pptarena.com"
DECK_BASE_URL = "https://raw.githubusercontent.com/michaelofengenden/PPTArena/main/"

# Where each Flask endpoint lives on the static site.
PAGES = {"evaluation_page": "/", "workspace_page": "/cases/"}
# Old paths from the Flask app, kept as redirects so existing links still land somewhere.
REDIRECTS = {"evaluation": "/", "app": "/", "workspace": "/cases/"}

REDIRECT_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>PPTArena</title>
<link rel="canonical" href="{site}{target}">
<meta name="robots" content="noindex">
<script>location.replace("{target}" + location.search + location.hash);</script>
<meta http-equiv="refresh" content="0; url={target}">
</head>
<body><a href="{target}">PPTArena has moved here.</a></body>
</html>
"""


def static_url_for(endpoint, **values):
    if endpoint == "static":
        return "/static/" + values["filename"]
    return PAGES[endpoint]


def case_categories(pairs):
    """Every category in the benchmark, most common first."""
    counts = {}
    for pair in pairs:
        for category in pair["category"]:
            counts[category] = counts.get(category, 0) + 1
    return sorted(counts, key=lambda c: (-counts[c], c))


def build(out_dir):
    out_dir = Path(out_dir).resolve()      # before the chdir, so a relative path means what the caller meant
    os.chdir(SRC)
    sys.path.insert(0, str(SRC))
    with contextlib.redirect_stdout(io.StringIO()):
        import app as flask_app
    from flask import render_template

    shutil.rmtree(out_dir, ignore_errors=True)
    out_dir.mkdir(parents=True)

    def write(relative_path, text):
        path = out_dir / relative_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    pairs = flask_app.get_evaluation_pairs()
    case_fields = ("name", "prompt", "style_target", "original", "ground_truth",
                   "category", "edit_type", "source_url", "license_note")
    cases = [{field: pair.get(field) for field in case_fields} for pair in pairs]

    app = flask_app.app
    app.jinja_env.globals["url_for"] = static_url_for
    with app.test_request_context("/"), contextlib.redirect_stdout(io.StringIO()):
        write("index.html", render_template(
            "leaderboard.html", static_site=True, canonical_url=SITE_URL + "/",
            **flask_app.leaderboard_context()))
        write("cases/index.html", render_template(
            "cases.html", canonical_url=SITE_URL + "/cases/", evaluation_pairs=pairs, cases=cases,
            categories=case_categories(pairs), deck_base_url=DECK_BASE_URL))

    for old_path, target in REDIRECTS.items():
        write(f"{old_path}/index.html", REDIRECT_PAGE.format(site=SITE_URL, target=target))
    write("404.html", REDIRECT_PAGE.format(site=SITE_URL, target="/"))

    shutil.copytree(SRC / "static", out_dir / "static")
    shutil.copy(SRC / "google944d95ae4c99977e.html", out_dir)
    write("CNAME", SITE_URL.split("//")[1] + "\n")
    write(".nojekyll", "")
    write("robots.txt", f"User-agent: *\nAllow: /\nSitemap: {SITE_URL}/sitemap.xml\n")
    write("sitemap.xml",
          '<?xml version="1.0" encoding="UTF-8"?>\n'
          '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
          + "".join(f"  <url><loc>{SITE_URL}{path}</loc></url>\n" for path in PAGES.values())
          + "</urlset>\n")

    print(f"Built {len(cases)} cases and the leaderboard into {out_dir}")


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else SRC.parent / "_site")
