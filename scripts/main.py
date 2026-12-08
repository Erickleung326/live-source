from __future__ import annotations

import argparse
import sys
from dataclasses import asdict

try:
    from .collect import collect
    from .common import DATA, now_iso, read_json, write_json
    from .merge import load_state, merge
    from .render import render
    from .validate import validate_url
except ImportError:
    from collect import collect
    from common import DATA, now_iso, read_json, write_json
    from merge import load_state, merge
    from render import render
    from validate import validate_url


def _md_escape(value: str) -> str:
    return str(value or "").replace("|", "\\|")


def _write_proposed(proposed: list[dict], now: str) -> None:
    if not proposed:
        for name in ("proposed.json", "proposed.md"):
            path = DATA / name
            if path.exists():
                path.unlink()
        return

    write_json(DATA / "proposed.json", {"created_at": now, "items": proposed})
    lines = [
        "# 新增已验证直播链接",
        "",
        f"检测时间：{now}",
        "",
        "以下链接已通过自动检测，请确认后合并。",
        "",
        "| 频道 | 分组 | 来源 | 链接 | 检测结果 |",
        "|---|---|---|---|---|",
    ]
    for item in proposed:
        validation = item.get("validation", {})
        lines.append(
            "| {name} | {group} | {source} | `{url}` | {reason} |".format(
                name=_md_escape(item.get("name", "")),
                group=_md_escape(item.get("group", "")),
                source=_md_escape(item.get("source", "")),
                url=_md_escape(item.get("url", "")),
                reason=_md_escape(validation.get("reason", "")),
            )
        )
    lines.append("")
    lines.append("合并后会自动更新 `live.m3u` 和 `config.json`。")
    (DATA / "proposed.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def daily() -> None:
    now = now_iso()
    candidates = collect()
    channels, quarantine = load_state()

    existing_urls = [
        url_item.get("url", "")
        for channel in channels.get("channels", [])
        for url_item in channel.get("urls", [])
        if url_item.get("url")
    ]
    all_urls = sorted(set(existing_urls + [c.url for c in candidates]))

    results = {}
    for url in all_urls:
        try:
            results[url] = asdict(validate_url(url))
        except Exception as exc:
            results[url] = {
                "url": url,
                "ok": False,
                "reason": f"检测异常: {exc}",
                "status": None,
                "latency_ms": 0,
                "content_type": "",
                "is_playlist": False,
            }

    channels, quarantine, proposed, removed = merge(
        channels, quarantine, results, candidates, now
    )

    write_json(DATA / "channels.json", channels)
    write_json(DATA / "quarantine.json", quarantine)
    _write_proposed(proposed, now)
    render()

    passed = sum(1 for r in results.values() if r.get("ok"))
    active_urls = sum(
        len(channel.get("urls", [])) for channel in channels.get("channels", [])
    )
    lines = [
        "# 每日检测报告",
        "",
        f"- 检测时间：{now}",
        f"- 候选来源数：{len(candidates)}",
        f"- 检测链接数：{len(all_urls)}",
        f"- 检测通过数：{passed}",
        f"- 当前有效链接数：{active_urls}",
        f"- 待确认新链接数：{len(proposed)}",
        f"- 本次移除链接数：{len(removed)}",
        "",
    ]
    if removed:
        lines.extend(["## 本次移除", ""])
        for item in removed:
            lines.append(
                f"- {_md_escape(item['name'])} | `{_md_escape(item['url'])}` | {_md_escape(item['reason'])}"
            )
        lines.append("")

    if proposed:
        lines.extend(["## 待确认新链接", ""])
        for item in proposed:
            lines.append(f"- {_md_escape(item['name'])} | `{_md_escape(item['url'])}`")
        lines.append("")

    (DATA / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(
        f"[daily] checked={len(all_urls)} passed={passed} "
        f"proposed={len(proposed)} removed={len(removed)}"
    )


def validate_proposed() -> None:
    path = DATA / "proposed.json"
    data = read_json(path, {"items": []})
    items = data.get("items", [])
    lines = ["# 新链接复检报告", "", f"复检数量：{len(items)}", ""]
    failed = 0

    for item in items:
        result = asdict(validate_url(item.get("url", "")))
        ok = bool(result.get("ok"))
        if not ok:
            failed += 1
        mark = "通过" if ok else "失败"
        lines.append(
            f"- {mark} | {_md_escape(item.get('name', ''))} | "
            f"`{_md_escape(item.get('url', ''))}` | {_md_escape(result.get('reason', ''))}"
        )

    lines.append("")
    lines.append(f"失败数量：{failed}")
    (DATA / "proposed-validation.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )
    print(f"[validate-proposed] total={len(items)} failed={failed}")
    if failed:
        sys.exit(1)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["daily", "validate-proposed"], default="daily")
    args = parser.parse_args()
    if args.mode == "daily":
        daily()
    else:
        validate_proposed()


if __name__ == "__main__":
    main()
