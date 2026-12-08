from __future__ import annotations

from dataclasses import asdict

try:
    from .common import DATA, Candidate, read_json, write_json
except ImportError:
    from common import DATA, Candidate, read_json, write_json

CHANNELS_PATH = DATA / "channels.json"
QUARANTINE_PATH = DATA / "quarantine.json"
FAIL_LIMIT = 3


def load_state():
    channels = read_json(
        CHANNELS_PATH,
        {"updated_at": "", "channels": []},
    )
    quarantine = read_json(
        QUARANTINE_PATH,
        {"urls": []},
    )
    return channels, quarantine


def merge(
    channels: dict,
    quarantine: dict,
    results: dict,
    candidates: list[Candidate],
    now: str,
):
    proposed = []
    removed = []

    for channel in channels.get("channels", []):
        kept = []
        for url_item in channel.get("urls", []):
            result = results.get(url_item.get("url", ""))
            if result:
                url_item["last_checked"] = now
                if result.get("ok"):
                    url_item["fail_count"] = 0
                    url_item["status"] = "active"
                    url_item["last_ok"] = now
                    url_item["last_error"] = ""
                    url_item["latency_ms"] = result.get("latency_ms", 0)
                else:
                    url_item["fail_count"] = int(url_item.get("fail_count", 0)) + 1
                    url_item["status"] = (
                        "suspect" if url_item["fail_count"] < FAIL_LIMIT else "dead"
                    )
                    url_item["last_error"] = result.get("reason", "")

            if url_item.get("status") == "dead":
                removed.append(
                    {
                        "name": channel.get("name", ""),
                        "url": url_item.get("url", ""),
                        "reason": url_item.get("last_error", ""),
                    }
                )
                already = any(
                    q.get("url") == url_item.get("url")
                    for q in quarantine.get("urls", [])
                )
                if not already:
                    quarantine.setdefault("urls", []).append(
                        {
                            "url": url_item.get("url", ""),
                            "name": channel.get("name", ""),
                            "reason": url_item.get("last_error", ""),
                            "fail_count": url_item.get("fail_count", FAIL_LIMIT),
                            "failed_at": now,
                        }
                    )
            else:
                kept.append(url_item)

        channel["urls"] = kept

    channels["channels"] = [
        channel for channel in channels.get("channels", []) if channel.get("urls")
    ]

    existing_urls = {
        url_item.get("url", "")
        for channel in channels.get("channels", [])
        for url_item in channel.get("urls", [])
    }
    quarantined_urls = {q.get("url", "") for q in quarantine.get("urls", [])}
    seen = set()

    for candidate in candidates:
        result = results.get(candidate.url)
        if not result or not result.get("ok"):
            continue
        if candidate.url in existing_urls or candidate.url in quarantined_urls:
            continue
        if candidate.url in seen:
            continue
        seen.add(candidate.url)
        proposed.append(
            {
                **asdict(candidate),
                "validated_at": now,
                "validation": result,
            }
        )

    channels["updated_at"] = now
    return channels, quarantine, proposed, removed


__all__ = [
    "CHANNELS_PATH",
    "QUARANTINE_PATH",
    "FAIL_LIMIT",
    "load_state",
    "merge",
    "read_json",
    "write_json",
]
