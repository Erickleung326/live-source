from scripts.common import normalize_name, slugify
from scripts.validate import parse_playlist


def test_normalize_name():
    assert normalize_name("CCTV-1 综合") == "cctv1综合"
    assert normalize_name("湖南卫视（高清）") == "湖南卫视高清"


def test_slugify():
    assert slugify("CCTV 1") == "cctv-1"
    assert slugify("") != ""


def test_parse_master_playlist():
    text = """#EXTM3U
#EXT-X-STREAM-INF:BANDWIDTH=800000
low.m3u8
#EXT-X-STREAM-INF:BANDWIDTH=2000000
high.m3u8
"""
    variants, segments, reason = parse_playlist(text, "https://example.com/live/")
    assert variants == [
        "https://example.com/live/low.m3u8",
        "https://example.com/live/high.m3u8",
    ]
    assert segments == []
    assert reason == ""


def test_parse_media_playlist():
    text = """#EXTM3U
#EXTINF:10,
seg0.ts
#EXTINF:10,
seg1.ts
"""
    variants, segments, reason = parse_playlist(text, "https://example.com/live/")
    assert variants == []
    assert segments == [
        "https://example.com/live/seg0.ts",
        "https://example.com/live/seg1.ts",
    ]
    assert reason == ""


def test_parse_drm_reason():
    text = """#EXTM3U
#EXT-X-KEY:METHOD=SAMPLE-AES,URI="skd://example"
seg0.ts
"""
    _, _, reason = parse_playlist(text)
    assert "加密" in reason or "DRM" in reason
