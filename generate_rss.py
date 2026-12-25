#!/usr/bin/env python3
"""Generate an RSS 2.0 feed from Jiangxi MPA's 公示公告 listing page."""
import json
import re
import html
import os
import sys
import socket
from datetime import datetime, timezone, timedelta
from email.utils import format_datetime
from urllib.request import Request, urlopen
from xml.etree.ElementTree import Element, SubElement, ElementTree

SOURCE_URL = "https://mpa.jiangxi.gov.cn/col/col35115/index.html"
FEED_URL = os.environ.get("FEED_URL", "https://YOUR-GITHUB-USERNAME.github.io/YOUR-REPO/rss.xml")
OUTPUT = os.environ.get("OUTPUT", "docs/rss.xml")
MAX_ITEMS = 50

def extract_array(source, marker):
    """Extract a JS array after marker, respecting quoted strings and nested brackets."""
    pos = source.find(marker)
    if pos < 0:
        raise ValueError(f"Could not find {marker!r} in source HTML")
    start = source.find("[", pos + len(marker))
    if start < 0:
        raise ValueError("Could not find articleList array")
    depth = 0
    quote = None
    escaped = False
    for i in range(start, len(source)):
        c = source[i]
        if quote:
            if escaped:
                escaped = False
            elif c == "\\":
                escaped = True
            elif c == quote:
                quote = None
            continue
        if c in ("'", '"', "`"):
            quote = c
        elif c == "[":
            depth += 1
        elif c == "]":
            depth -= 1
            if depth == 0:
                return json.loads(source[start:i+1])
    raise ValueError("Unclosed articleList array")

def main():
    req = Request(SOURCE_URL, headers={
        "User-Agent": "Mozilla/5.0 (compatible; JiangxiMPA-RSS/1.0)",
        "Accept": "text/html,application/xhtml+xml"
    })
# 强制使用 IPv4，避免 IPv6 网络不可达
_original_getaddrinfo = socket.getaddrinfo

def ipv4_getaddrinfo(host, port, family=0, type=0,
                     proto=0, flags=0):
    return _original_getaddrinfo(
        host, port, socket.AF_INET, type, proto, flags
    )

socket.getaddrinfo = ipv4_getaddrinfo

req = Request(
    SOURCE_URL,
    headers={
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36"
    }
)

with urlopen(req, timeout=30) as response:
    page = response.read().decode("utf-8")
    page = raw.decode(charset, errors="replace")

    articles = extract_array(page, "articleList:")
    if not articles:
        raise ValueError("The page returned an empty articleList; refusing to overwrite the existing feed.")

    rss = Element("rss", version="2.0")
    channel = SubElement(rss, "channel")
    SubElement(channel, "title").text = "江西省药品监督管理局－公示公告"
    SubElement(channel, "link").text = SOURCE_URL
    SubElement(channel, "description").text = "江西省药品监督管理局公示公告栏目更新"
    SubElement(channel, "language").text = "zh-cn"
    SubElement(channel, "generator").text = "Jiangxi MPA RSS generator"

    valid = []
    for a in articles:
        title = html.unescape(str(a.get("title") or "")).strip()
        pub = str(a.get("pubDate") or "").strip()
        urls = a.get("urls") or ""
        try:
            path = json.loads(urls).get("pc", "")
        except Exception:
            path = ""
        if not title or not path:
            continue
        link = path if path.startswith("http") else "https://mpa.jiangxi.gov.cn" + path
        try:
            dt = datetime.strptime(pub, "%Y-%m-%d %H:%M").replace(tzinfo=timezone(timedelta(hours=8)))
        except ValueError:
            dt = None
        valid.append((dt, title, link, pub, str(a.get("id") or link)))

    if not valid:
        raise ValueError("No usable articles found; refusing to overwrite the existing feed.")

    valid.sort(key=lambda x: x[0] or datetime.min, reverse=True)
    for dt, title, link, pub, guid in valid[:MAX_ITEMS]:
        item = SubElement(channel, "item")
        SubElement(item, "title").text = title
        SubElement(item, "link").text = link
        SubElement(item, "guid", isPermaLink="false").text = guid
        SubElement(item, "description").text = f"发布时间：{pub}"
        if dt:
            SubElement(item, "pubDate").text = format_datetime(dt)

    os.makedirs(os.path.dirname(OUTPUT) or ".", exist_ok=True)
    ElementTree(rss).write(OUTPUT, encoding="utf-8", xml_declaration=True)
    print(f"Wrote {OUTPUT} with {min(len(valid), MAX_ITEMS)} items.")

if __name__ == "__main__":
    main()
