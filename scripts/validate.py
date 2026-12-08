from __future__ import annotations

import re
import time
from urllib.parse import urljoin

import httpx

try:
    from .common import ValidationResult
except ImportError:
    from common import ValidationResult

UA = {"User-Agent": "Mozilla/5.0 (compatible; LiveSourceBot/1.0)"}
MAX_PLAYLIST_BYTES = 1_000_000


def _probe(url: str, timeout: float, max_bytes: int):
    status = None
    content_type = ""
    chunk = b""
    try:
        with httpx.Client(follow_redirects=True, headers=UA, timeout=timeout) as client:
            with client.stream(
                "GET",
                url,
                headers={**UA, "Range": f"bytes=0-{max_bytes - 1}"},
            ) as resp:
                status = resp.status_code
                content_type = resp.headers.get("content-type", "")
                chunk = next(resp.iter_bytes(), b"")
        return status, chunk, content_type, ""
    except Exception as exc:
        return status, chunk, content_type, str(exc)


def parse_playlist(text: str, base_url: str = ""):
    """返回 (variant_urls, segment_urls, unsupported_reason)。"""
    variants: list[str] = []
    segments: list[str] = []
    pending_variant = False

    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("#EXT-X-STREAM-INF"):
            pending_variant = True
            continue
        if line.startswith("#"):
            pending_variant = False
            continue
        uri = urljoin(base_url, line) if base_url else line
        if pending_variant:
            variants.append(uri)
            pending_variant = False
        else:
            segments.append(uri)

    reason = ""
    if re.search(r"#EXT-X-KEY:.*METHOD=SAMPLE-AES", text, re.I):
        reason = "检测到 SAMPLE-AES 加密，未尝试绕过"
    elif re.search(
        r'KEYFORMAT="[^"]*(?:drm|fairplay|widevine|playready|clearkey)', text, re.I
    ):
        reason = "检测到 DRM，未尝试绕过"
    return variants, segments, reason


def _validate_playlist(
    url: str,
    timeout: float,
    depth: int,
    base_latency_ms: int,
    sniffed_type: str,
    sniffed_status: int | None,
) -> ValidationResult:
    start = time.monotonic()
    status = sniffed_status
    content_type = sniffed_type
    buffer = bytearray()

    try:
        with httpx.Client(follow_redirects=True, headers=UA, timeout=timeout) as client:
            with client.stream("GET", url) as resp:
                status = resp.status_code
                content_type = resp.headers.get("content-type", "")
                for piece in resp.iter_bytes():
                    buffer.extend(piece)
                    if len(buffer) > MAX_PLAYLIST_BYTES:
                        break
    except Exception as exc:
        return ValidationResult(url, False, f"播放列表读取失败: {exc}")

    latency = base_latency_ms + int((time.monotonic() - start) * 1000)
    if status is None or status >= 400:
        return ValidationResult(url, False, f"播放列表 HTTP {status}", status, latency, content_type)

    text = buffer.decode("utf-8", "ignore")
    if "#EXTM3U" not in text[:256]:
        return ValidationResult(url, False, "不是有效的 m3u8/m3u 列表", status, latency, content_type, True)

    variants, segments, reason = parse_playlist(text, url)
    if reason:
        return ValidationResult(url, False, reason, status, latency, content_type, True)

    if variants:
        inner = validate_url(variants[0], timeout=timeout, depth=depth + 1)
        inner.url = url
        inner.is_playlist = True
        if inner.ok:
            inner.reason = (inner.reason + "；master playlist 已解析").strip("；")
        return inner

    if not segments:
        return ValidationResult(url, False, "播放列表没有媒体地址", status, latency, content_type, True)

    seg_status, seg_chunk, seg_ct, seg_err = _probe(segments[0], timeout, 1024)
    if seg_err or seg_status is None or seg_status >= 400 or not seg_chunk:
        detail = seg_err or f"HTTP {seg_status}"
        return ValidationResult(
            url,
            False,
            f"首个分片检测失败: {detail}",
            status,
            latency,
            content_type,
            True,
        )

    return ValidationResult(
        url,
        True,
        "播放列表与分片均正常",
        status,
        latency,
        content_type,
        True,
    )


def validate_url(url: str, timeout: float = 8.0, depth: int = 0) -> ValidationResult:
    url = (url or "").strip()
    if not url.startswith(("http://", "https://")):
        return ValidationResult(url, False, "URL 协议不支持，仅支持 http/https")

    if depth > 2:
        return ValidationResult(url, False, "播放列表嵌套过深")

    start = time.monotonic()
    status, chunk, content_type, err = _probe(url, timeout, 8192)
    latency = int((time.monotonic() - start) * 1000)

    if err:
        return ValidationResult(url, False, f"请求失败: {err}", status, latency, content_type)
    if status is None or status >= 400:
        return ValidationResult(url, False, f"HTTP {status}", status, latency, content_type)

    head = chunk.decode("utf-8", "ignore")
    path = url.lower().split("?", 1)[0]
    looks_playlist = (
        "#EXTM3U" in head
        or "mpegurl" in content_type.lower()
        or path.endswith((".m3u8", ".m3u"))
    )

    if looks_playlist:
        return _validate_playlist(url, timeout, depth, latency, content_type, status)

    if not chunk:
        return ValidationResult(url, False, "响应为空", status, latency, content_type)

    return ValidationResult(url, True, "直流响应正常", status, latency, content_type, False)


if __name__ == "__main__":
    import sys

    for target in sys.argv[1:]:
        print(validate_url(target))
