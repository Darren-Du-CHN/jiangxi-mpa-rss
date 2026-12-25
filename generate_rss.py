
import json
import re
import time
import html
import os
import ssl
from pathlib import Path
from datetime import datetime, timezone, timedelta
from email.utils import format_datetime
from urllib.request import Request, urlopen
from urllib.parse import urlencode
from xml.etree import ElementTree as ET


# ==================== 基本配置 ====================

BASE_URL = "https://mpa.jiangxi.gov.cn"

SOURCE_URL = (
    "https://mpa.jiangxi.gov.cn/col/col35115/index.html"
)

API_URL = "https://mpa.jiangxi.gov.cn/queryList"

FEED_URL = (
    "https://Darren-Du-CHN.github.io/"
    "jiangxi-mpa-rss/rss.xml"
)

FEED_TITLE = "江西省药品监督管理局－公示公告"

PAGE_SIZE = 15
MAX_PAGES = 4
MAX_ITEMS = 50

TIMEZONE = timezone(timedelta(hours=8))

SCRIPT_DIR = Path(__file__).resolve().parent
DOCS_DIR = SCRIPT_DIR / "docs"
RSS_FILE = DOCS_DIR / "rss.xml"
TEMP_FILE = DOCS_DIR / "rss.tmp.xml"

# 兼容旧版 HTTPS 服务器，同时保留 SSL 证书验证
SSL_CONTEXT = ssl.create_default_context()

SSL_CONTEXT.options |= getattr(
    ssl,
    "OP_LEGACY_SERVER_CONNECT",
    0x4
)


# ==================== 请求接口 ====================

def fetch_page(page):
    """请求指定页码的公告数据。"""

    payload = [
        ("current", str(page)),
        ("unitid", "368068"),
        ("webSiteCode[]", "jxsypjdglj"),
        ("channelCode[]", "col35115"),
        ("dataBefore", ""),
        ("dataAfter", ""),
        ("perPage", str(PAGE_SIZE)),
        ("showMode", "full"),
        ("groupSize", "1"),
        ("barPosition", "bottom"),
        ("titleMax", "34"),
        ("templateContainerId", "div368068"),
        ("themeName", "white"),
        ("pageSize", str(PAGE_SIZE)),
    ]

    body = urlencode(payload).encode("utf-8")

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/131.0.0.0 Safari/537.36"
        ),
        "Accept": "application/json, text/plain, */*",
        "Content-Type": (
            "application/x-www-form-urlencoded; charset=UTF-8"
        ),
        "Referer": SOURCE_URL,
        "Origin": BASE_URL,
    }

    request = Request(
        API_URL,
        data=body,
        headers=headers,
        method="POST"
    )

    last_error = None

    for attempt in range(3):
        try:
            with urlopen(
    request,
    timeout=30,
    context=SSL_CONTEXT
) as response:
                raw = response.read()

            data = json.loads(raw.decode("utf-8-sig"))

            if not isinstance(data, dict):
                raise ValueError("接口返回内容不是 JSON 对象")

            if "data" not in data:
                raise ValueError(
                    "接口响应中没有 data 字段：" +
                    str(list(data.keys()))
                )

            return data

        except Exception as e:
            last_error = e
            print(
                f"第 {page} 页请求失败，"
                f"第 {attempt + 1} 次尝试：{e}"
            )
            time.sleep(2)

    raise RuntimeError(
        f"第 {page} 页请求连续失败：{last_error}"
    )


# ==================== 数据处理 ====================

def clean_html(content):
    """将 HTML 正文转换为纯文本摘要。"""

    if not content:
        return ""

    content = re.sub(
        r"<(script|style)[^>]*>.*?</\1>",
        "",
        content,
        flags=re.I | re.S
    )

    content = re.sub(r"<[^>]+>", " ", content)
    content = html.unescape(content)
    content = re.sub(r"\s+", " ", content)

    return content.strip()[:500]


def parse_pubdate(value):
    """将网站时间转换为 RFC 2822 格式。"""

    if not value:
        return None

    try:
        dt = datetime.strptime(
            value.strip(),
            "%Y-%m-%d %H:%M"
        )

        dt = dt.replace(tzinfo=TIMEZONE)

        return dt

    except (ValueError, TypeError):
        print(f"无法解析发布时间：{value}")
        return None


def get_article_link(source):
    """解析 source.urls 中的 pc 详情页地址。"""

    urls = source.get("urls", "")

    try:
        if isinstance(urls, str):
            urls = json.loads(urls)

        path = urls.get("pc", "")

        if not path:
            return ""

        if path.startswith("http://") or path.startswith("https://"):
            return path

        if not path.startswith("/"):
            path = "/" + path

        return BASE_URL + path

    except (json.JSONDecodeError, AttributeError, TypeError):
        return ""


def extract_items(api_data):
    """提取公告记录。"""

    results = api_data.get("data", {}).get("results", [])

    if not isinstance(results, list):
        raise ValueError("接口 results 字段不是列表")

    items = []

    for result in results:
        source = result.get("source", {})

        if not isinstance(source, dict):
            continue

        title = html.unescape(
            str(source.get("title", "")).strip()
        )

        pubdate_text = source.get("pubDate", "")
        pubdate = parse_pubdate(pubdate_text)

        link = get_article_link(source)

        article_id = (
            result.get("id")
            or source.get("id")
            or link
        )

        content_data = source.get("content", {})

        if isinstance(content_data, dict):
            content = content_data.get("content", "")
        else:
            content = ""

        description = clean_html(content)

        if not title or not link:
            continue

        items.append({
            "id": str(article_id),
            "title": title,
            "link": link,
            "pubdate": pubdate,
            "description": description,
        })

    return items


# ==================== 生成 RSS ====================

def generate_rss(items):
    """生成 RSS 2.0 文件。"""

    rss = ET.Element("rss", version="2.0")

    ET.register_namespace(
        "atom",
        "http://www.w3.org/2005/Atom"
    )

    channel = ET.SubElement(rss, "channel")

    ET.SubElement(
        channel, "title"
    ).text = FEED_TITLE

    ET.SubElement(
        channel, "link"
    ).text = SOURCE_URL

    ET.SubElement(
        channel, "description"
    ).text = "江西省药品监督管理局公示公告栏目"

    ET.SubElement(
        channel, "language"
    ).text = "zh-cn"

    ET.SubElement(
        channel, "lastBuildDate"
    ).text = format_datetime(
        datetime.now(TIMEZONE)
    )

    atom_link = ET.SubElement(
        channel,
        "{http://www.w3.org/2005/Atom}link"
    )

    atom_link.set("href", FEED_URL)
    atom_link.set("rel", "self")
    atom_link.set("type", "application/rss+xml")

    for item in items:
        node = ET.SubElement(channel, "item")

        ET.SubElement(
            node, "title"
        ).text = item["title"]

        ET.SubElement(
            node, "link"
        ).text = item["link"]

        ET.SubElement(
            node, "guid",
            isPermaLink="false"
        ).text = item["id"]

        if item["pubdate"]:
            ET.SubElement(
                node, "pubDate"
            ).text = format_datetime(
                item["pubdate"]
            )

        ET.SubElement(
            node, "description"
        ).text = item["description"]

    tree = ET.ElementTree(rss)

    ET.indent(tree, space="  ")

    DOCS_DIR.mkdir(parents=True, exist_ok=True)

    # 先写临时文件，成功后再替换正式文件
    tree.write(
        TEMP_FILE,
        encoding="utf-8",
        xml_declaration=True
    )

    ET.parse(TEMP_FILE)

    os.replace(TEMP_FILE, RSS_FILE)


# ==================== 主程序 ====================

def main():

    print("=" * 50)
    print("开始更新江西省药监局公示公告 RSS")
    print("=" * 50)

    all_items = []

    for page in range(1, MAX_PAGES + 1):

        print(f"正在获取第 {page} 页……")

        api_data = fetch_page(page)

        page_items = extract_items(api_data)

        print(f"本页获取有效公告：{len(page_items)} 条")

        all_items.extend(page_items)

        total = api_data.get("data", {}).get("total", 0)

        if page * PAGE_SIZE >= total:
            break

        if len(page_items) == 0:
            break

        time.sleep(1)

    if not all_items:
        raise RuntimeError(
            "没有获取到有效公告，保留原有 RSS 文件。"
        )

    # 按公告 ID 去重
    unique_items = {}

    for item in all_items:
        unique_items[item["id"]] = item

    all_items = list(unique_items.values())

    # 按发布时间倒序排列
    all_items.sort(
        key=lambda x: (
            x["pubdate"] is not None,
            x["pubdate"] or datetime.min.replace(
                tzinfo=TIMEZONE
            )
        ),
        reverse=True
    )

    all_items = all_items[:MAX_ITEMS]

    generate_rss(all_items)

    print("-" * 50)
    print(f"RSS 更新成功：{RSS_FILE}")
    print(f"本次写入公告：{len(all_items)} 条")
    print("=" * 50)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"RSS 更新失败：{e}")
        raise
