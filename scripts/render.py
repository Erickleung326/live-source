from __future__ import annotations

import os

try:
    from .common import DATA, ROOT, now_iso, read_json, write_json
except ImportError:
    from common import DATA, ROOT, now_iso, read_json, write_json


def pages_base_url() -> str:
    return os.getenv(
        "PAGES_BASE_URL",
        "https://erickleung326.github.io/live-source",
    ).rstrip("/")


def active_channels() -> list[dict]:
    state = read_json(DATA / "channels.json", {"channels": []})
    channels = []
    for channel in state.get("channels", []):
        urls = [u for u in channel.get("urls", []) if u.get("status") != "dead"]
        if urls:
            channels.append({**channel, "urls": urls})
    return channels


def render_m3u(channels: list[dict], path=None) -> None:
    target = path or ROOT / "live.m3u"
    lines = [
        "#EXTM3U",
        f"# 生成时间: {now_iso()}",
        "# 仅包含公开授权且通过检测的链接",
    ]
    if not channels:
        lines.append("# 暂无已验证的授权频道")

    for channel in channels:
        name = channel.get("name", "未命名频道")
        group = channel.get("group", "默认")
        logo = channel.get("logo", "")
        attrs = f'-1 tvg-name="{name}" group-title="{group}"'
        if logo:
            attrs += f' tvg-logo="{logo}"'
        for url_item in channel.get("urls", []):
            lines.append(f"#EXTINF:{attrs},{name}")
            lines.append(url_item.get("url", ""))

    target.write_text("\n".join(lines) + "\n", encoding="utf-8")


def render_configs(channels: list[dict]) -> None:
    base = pages_base_url()
    reference = {
        "lives": [
            {
                "name": "直播订阅",
                "url": f"{base}/live.m3u",
                "type": "m3u",
            }
        ]
    }
    write_json(ROOT / "config.json", reference)

    embedded = []
    for channel in channels:
        embedded.append(
            {
                "group": channel.get("group", "默认"),
                "channels": [
                    {
                        "name": channel.get("name", "未命名频道"),
                        "urls": [
                            u.get("url", "") for u in channel.get("urls", [])
                        ],
                    }
                ],
            }
        )
    write_json(ROOT / "config-embedded.json", {"lives": embedded})


def render() -> None:
    channels = active_channels()
    render_m3u(channels)
    render_configs(channels)


if __name__ == "__main__":
    render()
