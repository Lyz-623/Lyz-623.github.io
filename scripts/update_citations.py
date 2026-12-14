"""Refresh the Google Scholar citation counts shown on the homepage.

Reads Yunze Li's Google Scholar profile through SerpApi (Google Scholar has no
official API) and rewrites the count inside every badge in index.html that
carries data-scholar-paper. The paper is matched by the title in the badge's
Scholar search link, so a new publication only needs a badge in index.html.

Environment: SERPAPI_KEY (a GitHub Actions secret). Exits non-zero if the
request fails or a paper cannot be found, leaving index.html unchanged.
"""

import json
import os
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

AUTHOR_ID = "NIT1ZyoAAAAJ"
INDEX = Path(__file__).resolve().parent.parent / "index.html"

BADGE = re.compile(
    r'(<a class="metric-badge" href="(?P<href>[^"]+)"[^>]*?data-scholar-paper="(?P<key>[^"]+)" '
    r'aria-label="Google Scholar citations)(?P<label>[^"]*)(">.*?<span class="metric-count" data-scholar-count>)'
    r'(?P<count>[^<]*)(</span>)',
    re.S,
)


def normalise(title):
    return re.sub(r"[^a-z0-9]+", " ", title.lower()).strip()


def fetch_articles(api_key):
    query = urllib.parse.urlencode({
        "engine": "google_scholar_author",
        "author_id": AUTHOR_ID,
        "num": 100,
        "sort": "pubdate",
        "api_key": api_key,
    })
    with urllib.request.urlopen(f"https://serpapi.com/search.json?{query}", timeout=60) as response:
        data = json.load(response)
    if "error" in data:
        raise RuntimeError(data["error"])
    return {
        normalise(article.get("title", "")): (article.get("cited_by") or {}).get("value") or 0
        for article in data.get("articles", [])
    }


def main():
    api_key = os.environ.get("SERPAPI_KEY")
    if not api_key:
        sys.exit("SERPAPI_KEY is not set")

    counts = fetch_articles(api_key)
    html = INDEX.read_text(encoding="utf-8")
    missing = []

    def replace(match):
        query = urllib.parse.parse_qs(urllib.parse.urlparse(match["href"].replace("&amp;", "&")).query)
        title = query.get("q", [""])[0].strip('"')
        count = counts.get(normalise(title))
        if count is None:
            missing.append(title)
            return match[0]
        print(f"{match['key']}: {count}")
        return f"{match[1]}: {count}{match[5]}{count}{match[7]}"

    updated = BADGE.sub(replace, html)
    if missing:
        sys.exit("Not found on the Scholar profile: " + "; ".join(missing))
    if updated != html:
        INDEX.write_text(updated, encoding="utf-8", newline="\n")
        print("index.html updated")
    else:
        print("No change")


if __name__ == "__main__":
    main()
