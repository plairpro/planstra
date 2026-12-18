#!/usr/bin/env python3
"""Build public methodology pages from the sections in src/planstra-src.html.

Run with Python 3 and Node.js. On macOS, JavaScript for Automation is a fallback.
No strategy data or browser storage is read.
"""
from collections import OrderedDict
from html import escape, unescape
from html.parser import HTMLParser
from pathlib import Path
import json
import argparse
import re
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
BASE = "https://planstra.ru"
OUT = ROOT
GUIDES = OUT / "metodiki"

# Expand short labels where the surrounding group supplies the meaning.
TITLES = {
    "swot": "SWOT-анализ", "kfs": "Ключевые факторы успеха",
    "core": "Ядро целевой аудитории", "audience": "Типажи целевой аудитории",
    "req": "Требования к целевой аудитории", "persona": "Персонификация аудитории",
    "audience_power": "Сила целевой аудитории", "bridge": "Продуктовый мост",
    "utp_src": "Как найти преимущество продукта", "utp_false": "Как создать преимущество продукта",
    "utp_score": "Оценка уникального торгового предложения",
    "utp_vs": "УТП против конкурентов", "drivers": "Драйверы рынка",
    "positioning": "Гипотезы позиционирования", "pos_score": "Оценка вариантов позиционирования",
    "pos_formula": "Формулировка позиционирования", "pos_comm": "Проверка коммуникации позиционирования",
    "mission": "Разработка миссии компании", "brand": "Карта бренда",
    "canvas": "Стратегическая канва голубого океана", "errc": "Решётка ERRC",
}

def load_sections():
    source = (ROOT / "src" / "planstra-src.html").read_text(encoding="utf-8")
    start = source.index("const CATS =")
    section_start = source.index("const SECTIONS = [", start)
    end = source.index("\n];", section_start) + 3
    program = source[start:end] + "\nJSON.stringify(SECTIONS);\n"
    if shutil.which("node"):
        command = ["node"]
    elif shutil.which("osascript"):
        command = ["osascript", "-l", "JavaScript"]
    else:
        raise RuntimeError("Node.js or macOS osascript is required")
    result = subprocess.run(command, input=program, text=True, capture_output=True, check=True)
    return [s for s in json.loads(result.stdout) if s.get("guide")]

class ContentParser(HTMLParser):
    """Keep the small set of formatting tags used in the authored section text."""
    allowed = {"b", "strong", "ul", "li", "p", "br"}
    def __init__(self, mode):
        super().__init__(convert_charrefs=True)
        self.mode, self.parts = mode, []
    def handle_starttag(self, tag, attrs):
        if tag not in self.allowed:
            return
        if self.mode == "html":
            self.parts.append("<" + tag + ">")
        elif tag in ("b", "strong") and self.mode == "md":
            self.parts.append("**")
        elif tag == "li":
            self.parts.append("\n- " if self.mode == "md" else " ")
        elif tag in ("p", "br", "ul"):
            self.parts.append("\n")
    def handle_endtag(self, tag):
        if tag not in self.allowed or tag == "br":
            return
        if self.mode == "html":
            self.parts.append("</" + tag + ">")
        elif tag in ("b", "strong") and self.mode == "md":
            self.parts.append("**")
        elif tag in ("li", "p", "ul"):
            self.parts.append("\n")
    def handle_data(self, data):
        self.parts.append(escape(data) if self.mode == "html" else data)

def content(value, mode="html"):
    parser = ContentParser(mode)
    parser.feed(value or "")
    return "".join(parser.parts).strip()

def plain(value):
    return re.sub(r"\s+", " ", content(value, "text")).strip()

def title(section):
    return TITLES.get(section["id"], section["title"])

def url(section):
    return f"{BASE}/metodiki/{section['guide']}.html"

def desc(section):
    text = plain(section.get("lede") or section.get("what"))
    if len(text) > 160:
        text = text[:157].rsplit(" ", 1)[0].rstrip(".,") + "…"
    return text

def link(section, absolute=False):
    href = url(section) if absolute else f"/metodiki/{section['guide']}.html"
    return f'<a href="{escape(href)}">{escape(title(section))}</a>'

def json_ld(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")

def page(page_title, description, canonical, body, schema, alternate=None):
    alternate_link = (
        f'<link rel="alternate" type="text/markdown" href="{escape(alternate)}">'
        if alternate else ""
    )
    return f'''<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="dark">
<meta name="theme-color" content="#08090A">
<title>{escape(page_title)} | Планстра</title>
<meta name="description" content="{escape(description)}">
<link rel="canonical" href="{escape(canonical)}">
{alternate_link}
<link rel="icon" type="image/svg+xml" href="/favicon.svg">
<link rel="stylesheet" href="/metodiki/guide.css">
<meta property="og:type" content="website">
<meta property="og:locale" content="ru_RU">
<meta property="og:title" content="{escape(page_title)} | Планстра">
<meta property="og:description" content="{escape(description)}">
<meta property="og:url" content="{escape(canonical)}">
<script type="application/ld+json">{json_ld(schema)}</script>
</head>
<body>
<a class="skip" href="#main">К содержанию</a>
<header class="site-header"><div class="shell">
  <a class="brand" href="/">Планстра</a>
  <nav aria-label="Навигация по сайту"><a href="/">Конструктор</a><a href="/metodiki/">Справочник</a></nav>
</div></header>
<main id="main" class="shell">{body}</main>
<footer class="site-footer"><div class="shell"><a href="/">Планстра</a>
  <a href="mailto:fazullin@me.com">Обратная связь</a></div></footer>
</body>
</html>
'''

def breadcrumb(items):
    return {"@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": label, "item": href}
        for i, (label, href) in enumerate(items)
    ]}

def build():
    sections = load_sections()
    assert len({s["guide"] for s in sections}) == len(sections)
    assert all(re.fullmatch(r"[a-z0-9-]+", s["guide"]) for s in sections)
    groups = OrderedDict()
    for section in sections:
        groups.setdefault(section["group"], []).append(section)
    GUIDES.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ROOT / "src" / "assets" / "guide.css", GUIDES / "guide.css")
    group_html = []
    for group, members in groups.items():
        links = "".join(
            f'<li>{link(s)}<p>{escape(desc(s))}</p></li>' for s in members
        )
        group_html.append(f'<section class="guide-group"><h2>{escape(group)}</h2><ul>{links}</ul></section>')
    hub_body = (
        '<div class="intro"><h1>Справочник бренд-стратегии</h1>'
        '<p>Методики, пояснения и примеры из конструктора Планстра. '
        'Выберите тему, чтобы узнать, как заполнить соответствующий раздел.</p></div>'
        + "".join(group_html)
    )
    hub_schema = {"@context": "https://schema.org", "@type": "CollectionPage",
                  "name": "Справочник бренд-стратегии", "url": BASE + "/metodiki/",
                  "mainEntity": {"@type": "ItemList", "itemListElement": [
                      {"@type": "ListItem", "position": i + 1, "url": url(s), "name": title(s)}
                      for i, s in enumerate(sections)
                  ]}}
    (GUIDES / "index.html").write_text(page("Справочник бренд-стратегии",
        "Методики и примеры для разработки бренд-стратегии в Планстре.",
        BASE + "/metodiki/", hub_body, hub_schema), encoding="utf-8")

    for i, s in enumerate(sections):
        name, canonical = title(s), url(s)
        crumbs = [("Планстра", BASE + "/"), ("Справочник", BASE + "/metodiki/"), (name, canonical)]
        related = [x for x in groups[s["group"]] if x is not s]
        for j in (i - 1, i + 1):
            if 0 <= j < len(sections) and sections[j] is not s and sections[j] not in related:
                related.append(sections[j])
        related = related[:4]
        breadcrumb_html = (
            '<nav class="crumbs" aria-label="Путь к материалу">'
            '<a href="/metodiki/">Справочник</a><span aria-hidden="true"> / </span>'
            f'<span aria-current="page">{escape(name)}</span></nav>'
        )
        what = content(s.get("what"))
        hint = content(s.get("hint"))
        example = content(s.get("ex"))
        blocks = f'<section><h2>Что это</h2><p>{what}</p></section>'
        if hint:
            blocks += f'<section><h2>Как заполнить</h2><div>{hint}</div></section>'
        if example:
            blocks += f'<section><h2>Пример из конструктора</h2><p>{example}</p></section>'
        related_html = "".join(f"<li>{link(x)}</li>" for x in related)
        body = (
            breadcrumb_html + '<article><div class="intro">'
            f'<h1>{escape(name)}</h1><p>{escape(plain(s.get("lede")))}</p></div>'
            + blocks +
            f'<p class="action"><a href="/?section={escape(s["id"])}">Открыть в конструкторе</a></p>'
            + '</article><aside class="related"><h2>Связанные материалы</h2><ul>'
            + related_html + '</ul></aside>'
        )
        schema = {"@context": "https://schema.org", "@graph": [
            {"@type": "WebPage", "@id": canonical + "#page", "url": canonical,
             "name": name, "description": desc(s), "inLanguage": "ru",
             "isPartOf": {"@type": "WebSite", "name": "Планстра", "url": BASE + "/"},
             "about": {"@type": "Thing", "name": name}},
            breadcrumb(crumbs)
        ]}
        (GUIDES / (s["guide"] + ".html")).write_text(page(name, desc(s), canonical, body, schema,
            canonical.removesuffix(".html") + ".md"), encoding="utf-8")
        md = [f"# {name}", f"Источник — {canonical}", plain(s.get("lede")),
              "## Что это", content(s.get("what"), "md"),
              "## Как заполнить", content(s.get("hint"), "md")]
        if example:
            md += ["## Пример из конструктора", content(s.get("ex"), "md")]
        md += ["## Открыть в конструкторе", f"{BASE}/?section={s['id']}",
               "## Связанные материалы",
               "\n".join(f"- [{title(x)}]({url(x)})" for x in related)]
        (GUIDES / (s["guide"] + ".md")).write_text("\n\n".join(md) + "\n", encoding="utf-8")

    paths = [BASE + "/", BASE + "/metodiki/"] + [url(s) for s in sections]
    sitemap = ('<?xml version="1.0" encoding="UTF-8"?>\n'
               '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
               'xmlns:xhtml="http://www.w3.org/1999/xhtml">\n'
               f'  <url><loc>{BASE}/</loc>'
               '<xhtml:link rel="alternate" hreflang="ru" href="https://planstra.ru/"/>'
               '<xhtml:link rel="alternate" hreflang="en" href="https://planstra.pro/"/>'
               '</url>\n'
               + "".join(f"  <url><loc>{escape(p)}</loc></url>\n" for p in paths[1:])
               + "</urlset>\n")
    (OUT / "sitemap.xml").write_text(sitemap, encoding="utf-8")
    llms = ["# Планстра", "",
            "> Конструктор бренд-стратегии и справочник методик на русском языке.", "",
            "## Справочник", f"- [Все методики]({BASE}/metodiki/)"]
    for group, members in groups.items():
        llms += ["", f"### {group}"]
        llms += [f"- [{title(s)}]({url(s)[:-5]}.md): {desc(s)}" for s in members]
    (OUT / "llms.txt").write_text("\n".join(llms) + "\n", encoding="utf-8")
    print(f"Built {len(sections)} guides and {len(paths)} sitemap URLs")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=ROOT)
    OUT = parser.parse_args().output.resolve()
    GUIDES = OUT / "metodiki"
    build()
