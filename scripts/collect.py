from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from urllib.parse import urljoin

import httpx

try:
    from .common import Candidate, ROOT, load_yaml, normalize_name
except ImportError:
    from common import Candidate, ROOT, load_yaml, normalize_name

UA = {"User-Agent": "Mozilla/5.0 (compatible; LiveSourceBot/1.0)"}
M3U8_RE = re.compile(r"https?://[^\s\"'<>]+?\.m3u8(?:\?[^\s\"'<>]*)?", re.I)


def _http_get(url: str, timeout: float = 10.0) -> httpx.Response:
    with httpx.Client(follow_redirects=True, headers=UA, timeout=timeout) as client:
        return client.get(url)


def _dig(obj, path: str):
    if not path:
        return obj
    cur = obj
    for part in path.split("."):
        if isinstance(cur, dict):
            cur = cur.get(part)
        elif isinstance(cur, list) and part.isdigit():
            idx = int(part)
            cur = cur[idx] if idx < len(cur) else None
        else:
            return None
        if cur is None:
            return None
    return cur


def _static(source: dict) -> list[Candidate]:
    out = []
    for item in source.get("channels", []) or []:
        url = str(item.get("url", "")).strip()
        name = str(item.get("name", "")).strip() or url
        if not url:
            continue
        out.append(
            Candidate(
                name=name,
                url=url,
                group=str(item.get("group", "默认")),
                logo=str(item.get("logo", "")),
                source=source.get("id", "static"),
            )
        )
    return out


def _official_api(source: dict) -> list[Candidate]:
    resp = _http_get(source["url"])
    resp.raise_for_status()
    data = resp.json()
    items = _dig(data, source.get("json_path", "")) or []
    if isinstance(items, dict):
        items = [items]

    name_field = source.get("name_field", "name")
    url_field = source.get("url_field", "url")
    group_field = source.get("group_field", "group")

    out = []
    for item in items:
        if isinstance(item, str):
            url, name, group = item, item, "默认"
        elif isinstance(item, dict):
            url = str(item.get(url_field, "")).strip()
            name = str(item.get(name_field, "")).strip() or url
            group = str(item.get(group_field, "默认") or "默认")
        else:
            continue
        if not url:
            continue
        out.append(
            Candidate(
                name=name,
                url=url,
                group=group,
                source=source.get("id", "official_api"),
            )
        )
    return out


def _rss(source: dict) -> list[Candidate]:
    resp = _http_get(source["url"])
    resp.raise_for_status()
    root = ET.fromstring(resp.text)
    out = []
    for item in root.findall(".//item"):
        title = (item.findtext("title") or "").strip() or "未命名频道"
        links = []
        link = item.findtext("link")
        if link:
            links.append(link.strip())
        for enclosure in item.findall("enclosure"):
            url = enclosure.get("url")
            if url:
                links.append(url.strip())
        for raw in links:
            for url in M3U8_RE.findall(raw):
                out.append(
                    Candidate(
                        name=title,
                        url=url,
                        group=source.get("group", "RSS"),
                        source=source.get("id", "rss"),
                    )
                )
    return out


def _html(source: dict) -> list[Candidate]:
    from bs4 import BeautifulSoup

    resp = _http_get(source["url"])
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")
    out = []
    seen = set()
    for a in soup.find_all("a", href=True):
        href = urljoin(resp.url, a["href"])
        for url in M3U8_RE.findall(href):
            if url in seen:
                continue
            seen.add(url)
            name = a.get_text(" ", strip=True) or url.rsplit("/", 1)[-1]
            out.append(
                Candidate(
                    name=name,
                    url=url,
                    group=source.get("group", "网页"),
                    source=source.get("id", "html"),
                )
            )
    return out


def _dedupe(candidates: list[Candidate]) -> list[Candidate]:
    seen = set()
    out = []
    for c in candidates:
        key = (normalize_name(c.name), c.url)
        if key in seen:
            continue
        seen.add(key)
        out.append(c)
    return out


def collect(sources_path=None) -> list[Candidate]:
    cfg = load_yaml(sources_path or ROOT / "sources.yaml")
    sources = cfg.get("sources") or []
    result: list[Candidate] = []
    for source in sources:
        if not isinstance(source, dict) or not source.get("enabled", True):
            continue
        adapter = source.get("adapter", "static")
        try:
            if adapter == "static":
                result.extend(_static(source))
            elif adapter == "official_api":
                result.extend(_official_api(source))
            elif adapter == "rss":
                result.extend(_rss(source))
            elif adapter == "html":
                result.extend(_html(source))
            else:
                print(f"[collect] 未知 adapter: {adapter} ({source.get('id', '')})")
        except Exception as exc:
            print(f"[collect] 来源 {source.get('id', '')} 采集失败: {exc}")
    return _dedupe(result)


if __name__ == "__main__":
    for item in collect():
        print(item)
