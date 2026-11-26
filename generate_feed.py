#!/usr/bin/env python3
import html, hashlib, re
from pathlib import Path
from urllib.parse import urljoin
from datetime import datetime, timezone
import requests
from bs4 import BeautifulSoup

SOURCE_URL = "https://www.ihk.de/aachen/system/rsscategories/rssactions/rss-feed-standort-aachen-neuigkeiten-aktion/3440096"
OUT = Path("public/rss.xml")

def clean(s): return re.sub(r"\s+", " ", s or "").strip()
def cdata(s): return "<![CDATA[" + s.replace("]]>", "]]]]><![CDATA[>") + "]] >".replace(" ", "")

def scrape():
    r=requests.get(SOURCE_URL,timeout=30,headers={"User-Agent":"Mozilla/5.0 IHK-Aachen-RSS/1.0"})
    r.raise_for_status(); soup=BeautifulSoup(r.text,"html.parser")
    main=soup.find("main") or soup
    out=[]; seen=set()
    # The IHK page is an RSS-category action rendered as HTML. Treat its article-like
    # content sections as feed items and deliberately exclude navigation/share anchors.
    for h in main.find_all(["h1","h2"]):
        title=clean(h.get_text(" ",strip=True))
        if not title or title in {"Neuigkeiten rund um den Standort Aachen","Definition","Geschäftslage und -erwartung in den Teilregionen"}:
            continue
        parent=h.find_parent(["article","section","div"])
        if not parent: continue
        text=clean(parent.get_text(" ",strip=True))
        if len(text)<80: continue
        # Prefer a canonical/details link near the headline. If none exists, use the
        # source page plus a stable fragment so every RSS item still has a unique URL.
        a=h.find("a",href=True) or parent.find("a",href=True)
        href=urljoin(SOURCE_URL,a["href"]) if a else SOURCE_URL+"#"+hashlib.sha1(title.encode()).hexdigest()[:12]
        if href.endswith('#') or 'printsrc=' in href: href=SOURCE_URL+"#"+hashlib.sha1(title.encode()).hexdigest()[:12]
        key=title.casefold()
        if key in seen: continue
        seen.add(key)
        desc=text
        if desc.startswith(title): desc=desc[len(title):].strip()
        out.append((title,href,desc[:1200]))
    if not out: raise RuntimeError("Keine IHK-Einträge gefunden; vermutlich hat sich das HTML geändert.")
    return out[:50]

def build(items):
    now=datetime.now(timezone.utc).strftime('%a, %d %b %Y %H:%M:%S +0000')
    x=['<?xml version="1.0" encoding="UTF-8"?>','<rss version="2.0">','<channel>',
       '<title>IHK Aachen – Standort Aachen: Neuigkeiten</title>',f'<link>{html.escape(SOURCE_URL)}</link>',
       '<description>Inoffizieller RSS-Feed der IHK-Aachen-Übersicht „Standort Aachen: Neuigkeiten“</description>',
       '<language>de-de</language>',f'<lastBuildDate>{now}</lastBuildDate>']
    for title,url,desc in items:
        guid=hashlib.sha256((title+url).encode()).hexdigest()
        x += ['<item>',f'<title>{html.escape(title)}</title>',f'<link>{html.escape(url)}</link>',
              f'<guid isPermaLink="false">{guid}</guid>',f'<description>{cdata(desc)}</description>','</item>']
    x += ['</channel>','</rss>','']
    return '\n'.join(x)

if __name__=='__main__':
    OUT.parent.mkdir(parents=True,exist_ok=True)
    items=scrape(); OUT.write_text(build(items),encoding='utf-8'); (OUT.parent/'.nojekyll').touch()
    print(f"{len(items)} Einträge -> {OUT}")
