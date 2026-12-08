from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
CN_TZ = timezone(timedelta(hours=8))


@dataclass
class Candidate:
    name: str
    url: str
    group: str = "默认"
    logo: str = ""
    source: str = ""


@dataclass
class ValidationResult:
    url: str
    ok: bool
    reason: str = ""
    status: int | None = None
    latency_ms: int = 0
    content_type: str = ""
    is_playlist: bool = False


def now_iso() -> str:
    return datetime.now(CN_TZ).isoformat(timespec="seconds")


def read_json(path: str | Path, default: Any) -> Any:
    p = Path(path)
    if not p.exists():
        return default
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return default


def write_json(path: str | Path, data: Any) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def load_yaml(path: str | Path) -> dict:
    import yaml

    p = Path(path)
    if not p.exists():
        return {}
    return yaml.safe_load(p.read_text(encoding="utf-8")) or {}


def normalize_name(name: str) -> str:
    return re.sub(r"[\s\-_（）()【】\[\]·.、,，]+", "", name or "").lower()


def slugify(name: str) -> str:
    base = re.sub(r"[^\w\u4e00-\u9fff]+", "-", (name or "").strip()).strip("-").lower()
    if base:
        return base
    return hashlib.md5((name or "").encode("utf-8")).hexdigest()[:8]
