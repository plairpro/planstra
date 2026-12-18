#!/usr/bin/env python3
"""Check generated guide URLs, metadata and local links."""
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse
import json
import re
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
BASE = "https://planstra.ru"

class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links, self.canonicals, self.schemas = [], [], []
        self.in_schema = False
    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "a" and "href" in attrs:
            self.links.append(attrs["href"])
        if tag == "link" and attrs.get("rel") == "canonical":
            self.canonicals.append(attrs.get("href"))
        if tag == "script" and attrs.get("type") == "application/ld+json":
            self.in_schema = True
    def handle_endtag(self, tag):
        if tag == "script":
            self.in_schema = False
    def handle_data(self, data):
        if self.in_schema:
            self.schemas.append(json.loads(data))

def main():
    guides = sorted(p for p in (ROOT / "metodiki").glob("*.html") if p.name != "index.html")
    source = (ROOT / "src" / "planstra-src.html").read_text(encoding="utf-8")
    slugs = re.findall(r'guide:"([a-z0-9-]+)"', source)
    assert len(slugs) == len(set(slugs)) == len(guides), (len(slugs), len(guides))
    assert set(slugs) == {p.stem for p in guides}
    sitemap = ET.parse(ROOT / "sitemap.xml")
    urls = {e.text for e in sitemap.findall(".//{http://www.sitemaps.org/schemas/sitemap/0.9}loc")}
    expected = {BASE + "/", BASE + "/metodiki/"}
    for path in guides:
        canonical = BASE + "/" + path.relative_to(ROOT).as_posix()
        expected.add(canonical)
        page = Page()
        page.feed(path.read_text(encoding="utf-8"))
        assert page.canonicals == [canonical], path
        assert page.schemas, path
        assert path.with_suffix(".md").is_file(), path
        for href in page.links:
            if not href.startswith("/") or href.startswith("//"):
                continue
            target = urlparse(href).path
            if target == "/":
                continue
            local = ROOT / target.lstrip("/")
            if target.endswith("/"):
                local /= "index.html"
            assert local.is_file(), (path, href)
    assert urls == expected, urls.symmetric_difference(expected)
    home = (ROOT / "metodiki" / "index.html").read_text(encoding="utf-8")
    for path in guides:
        route = "/" + path.relative_to(ROOT).as_posix()
        assert f'href="{route}"' in home, route
    print(f"Verified {len(guides)} guides, {len(urls)} sitemap URLs and directory links")

if __name__ == "__main__":
    main()
