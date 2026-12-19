# -*- coding: utf-8 -*-
"""轻量联网搜索（仅标准库）：Bing RSS 搜索 + 抓取前几条网页正文摘录。"""
import re
import ssl
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser

BING_RSS_URL = "https://cn.bing.com/search"
USER_AGENT = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")
HTTP_TIMEOUT = 15
PAGE_TIMEOUT = 7
MAX_PAGE_BYTES = 350 * 1024


class WebSearchError(Exception):
    """联网搜索失败，可直接展示给用户。"""


class _TextExtractor(HTMLParser):
    _SKIP = {"script", "style", "noscript", "svg", "template", "head"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self._skip_depth = 0

    def handle_starttag(self, tag, attrs):
        if tag.lower() in self._SKIP:
            self._skip_depth += 1
        elif tag.lower() in ("p", "div", "br", "li", "h1", "h2", "h3", "h4", "tr"):
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag.lower() in self._SKIP and self._skip_depth > 0:
            self._skip_depth -= 1
        elif tag.lower() in ("p", "div", "li", "h1", "h2", "h3", "h4", "tr"):
            self.parts.append("\n")

    def handle_data(self, data):
        if self._skip_depth == 0:
            self.parts.append(data)


def html_to_text(content, max_chars=2200):
    if isinstance(content, bytes):
        for enc in ("utf-8", "gb18030"):
            try:
                content = content.decode(enc)
                break
            except Exception:
                continue
        if isinstance(content, bytes):
            content = content.decode("utf-8", "replace")
    parser = _TextExtractor()
    try:
        parser.feed(content)
        parser.close()
    except Exception:
        pass
    text = "".join(parser.parts).replace("\xa0", " ")
    text = re.sub(r"[ \t\r\f\v]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n", text).strip()
    if len(text) > max_chars:
        text = text[:max_chars] + "…"
    return text


def _format_date(raw):
    raw = (raw or "").strip()
    if not raw:
        return ""
    try:
        dt = parsedate_to_datetime(raw)
        return dt.astimezone().strftime("%Y-%m-%d %H:%M")
    except Exception:
        return raw


def parse_rss(xml_bytes, limit=6):
    try:
        root = ET.fromstring(xml_bytes)
    except Exception as e:
        raise WebSearchError("搜索结果解析失败：%s" % e)
    results = []
    for item in root.findall(".//item"):
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        desc = re.sub(r"<[^>]+>", " ", item.findtext("description") or "")
        desc = re.sub(r"\s+", " ", desc).strip()
        if not title or not link:
            continue
        results.append({
            "title": title,
            "link": link,
            "date": _format_date(item.findtext("pubDate") or ""),
            "snippet": desc[:300],
        })
        if len(results) >= limit:
            break
    return results


def search(query, limit=6):
    query = (query or "").strip()
    if not query:
        raise WebSearchError("搜索关键词为空")
    params = urllib.parse.urlencode({
        "q": query[:300],
        "format": "rss",
        "count": str(limit),
        "setlang": "zh-Hans",
    })
    req = urllib.request.Request(BING_RSS_URL + "?" + params, headers={
        "User-Agent": USER_AGENT,
        "Accept": "application/rss+xml, application/xml, text/xml, */*",
    })
    try:
        with urllib.request.urlopen(req, timeout=HTTP_TIMEOUT,
                                    context=ssl.create_default_context()) as r:
            raw = r.read()
    except urllib.error.HTTPError as e:
        raise WebSearchError("搜索服务返回 HTTP %d" % e.code)
    except urllib.error.URLError as e:
        raise WebSearchError("无法连接搜索服务：%s" % (e.reason,))
    except Exception as e:
        raise WebSearchError("联网搜索失败：%s" % e)
    results = parse_rss(raw, limit=limit)
    if not results:
        raise WebSearchError("未搜索到相关结果，请尝试调整关键词")
    return results


def _fetch_page(url, max_chars=2200):
    if not url.lower().startswith(("http://", "https://")):
        return ""
    req = urllib.request.Request(url, headers={
        "User-Agent": USER_AGENT,
        "Accept": "text/html,application/xhtml+xml,text/plain;q=0.8,*/*;q=0.5",
    })
    try:
        with urllib.request.urlopen(req, timeout=PAGE_TIMEOUT,
                                    context=ssl.create_default_context()) as r:
            ctype = (r.headers.get("Content-Type") or "").lower()
            if ctype and not any(t in ctype for t in ("html", "text", "json", "xml")):
                return ""
            raw = r.read(MAX_PAGE_BYTES)
        return html_to_text(raw, max_chars=max_chars)
    except Exception:
        return ""


def search_and_collect(query, limit=6, fetch_top=3, page_chars=1800):
    """搜索并抓取前几条结果正文摘录；抓取失败自动保留搜索摘要。"""
    results = search(query, limit=limit)
    targets = results[:max(0, fetch_top)]

    def _work(item):
        return _fetch_page(item.get("link", ""), max_chars=page_chars)

    if targets:
        with ThreadPoolExecutor(max_workers=min(3, len(targets))) as pool:
            excerpts = list(pool.map(_work, targets))
        for item, text in zip(targets, excerpts):
            if text:
                item["excerpt"] = text
    return results


def build_context(results, max_total_chars=6500):
    lines = []
    used = 0
    for i, item in enumerate(results, 1):
        block = [
            "[%d] %s" % (i, item.get("title", "")),
            "链接：%s" % item.get("link", ""),
        ]
        if item.get("date"):
            block.append("时间：%s" % item["date"])
        if item.get("snippet"):
            block.append("摘要：%s" % item["snippet"])
        if item.get("excerpt"):
            block.append("网页内容摘录：%s" % item["excerpt"])
        text = "\n".join(block)
        if used + len(text) > max_total_chars:
            break
        lines.append(text)
        used += len(text)
    return "\n\n".join(lines)


def now_text():
    return datetime.now().strftime("%Y-%m-%d %H:%M")
