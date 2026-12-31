from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from difflib import SequenceMatcher
from pathlib import Path
from typing import Optional

from pipeline.models import TopicItem, VideoFormat

STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "c", "csharp", "do", "dont",
    "dotnet", "for", "from", "how", "in", "into", "is", "it", "make", "net",
    "never", "not", "of", "on", "one", "or", "shorts", "should", "stop", "that",
    "the", "this", "tips", "to", "use", "using", "vs", "why", "with", "write",
    "writing", "you", "your", "code", "app", "apps", "faster", "clean", "modern",
}


@dataclass
class DuplicateMatch:
    source: str  # "topics.json" | "youtube" | "instagram"
    existing_title: str
    similarity: float
    reason: str


def _normalize(text: str) -> str:
    cleaned = text.lower()
    cleaned = re.sub(r"#\w+", " ", cleaned)  # strip hashtags like #Shorts
    cleaned = re.sub(r"[^a-z0-9\s]+", " ", cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def _key_tokens(text: str) -> set[str]:
    return {
        tok
        for tok in _normalize(text).split()
        if len(tok) > 2 and tok not in STOPWORDS
    }


def compute_similarity(title_a: str, title_b: str) -> tuple[float, float, float]:
    """Return (sequence_ratio, keyword_jaccard, keyword_overlap) between two titles."""
    na, nb = _normalize(title_a), _normalize(title_b)
    if not na or not nb:
        return 0.0, 0.0, 0.0
    seq = SequenceMatcher(None, na, nb).ratio()
    ta, tb = _key_tokens(title_a), _key_tokens(title_b)
    if not ta or not tb:
        return seq, 0.0, 0.0
    shared = len(ta & tb)
    jaccard = shared / len(ta | tb)
    overlap = (shared / min(len(ta), len(tb))) if shared >= 2 else 0.0
    return seq, jaccard, overlap


class HistoryStore:
    """Stores synced YouTube videos, Instagram posts/carousels, and uploaded local video hashes."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def load(self) -> dict:
        if not self.path.exists():
            return {
                "youtube": [],
                "instagram": [],
                "uploaded_local_files": [],
                "last_youtube_sync": None,
                "last_instagram_sync": None,
            }
        data = json.loads(self.path.read_text(encoding="utf-8"))
        data.setdefault("youtube", [])
        data.setdefault("instagram", [])
        data.setdefault("uploaded_local_files", [])
        return data

    def save(self, data: dict) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(data, indent=2), encoding="utf-8")

    def save_youtube_items(self, items: list[dict]) -> int:
        data = self.load()
        by_id = {item["id"]: item for item in data["youtube"] if item.get("id")}
        for item in items:
            if item.get("id"):
                by_id[item["id"]] = item
        data["youtube"] = list(by_id.values())
        data["last_youtube_sync"] = datetime.now(timezone.utc).isoformat()
        self.save(data)
        return len(data["youtube"])

    def save_instagram_items(self, items: list[dict]) -> int:
        data = self.load()
        by_id = {item["id"]: item for item in data["instagram"] if item.get("id")}
        for item in items:
            if item.get("id"):
                by_id[item["id"]] = item
        data["instagram"] = list(by_id.values())
        data["last_instagram_sync"] = datetime.now(timezone.utc).isoformat()
        self.save(data)
        return len(data["instagram"])

    def record_local_upload(self, file_name: str, platform: str, remote_id: str, caption: str) -> None:
        data = self.load()
        data["uploaded_local_files"].append(
            {
                "file_name": file_name,
                "platform": platform,
                "remote_id": remote_id,
                "caption": caption[:200],
                "uploaded_at": datetime.now(timezone.utc).isoformat(),
            }
        )
        self.save(data)

    def was_local_file_uploaded(self, file_name: str, platform: str = "instagram") -> bool:
        data = self.load()
        lower = file_name.strip().lower()
        return any(
            entry.get("file_name", "").strip().lower() == lower
            and entry.get("platform") == platform
            for entry in data.get("uploaded_local_files", [])
        )

    def all_published_titles(self) -> list[str]:
        data = self.load()
        titles: list[str] = []
        for item in data.get("youtube", []):
            if item.get("title"):
                titles.append(item["title"])
        for item in data.get("instagram", []):
            cap = (item.get("caption") or "").splitlines()[0].strip()
            if cap:
                titles.append(cap[:120])
        return titles


def find_duplicate_match(
    candidate_title: str,
    candidate_format: VideoFormat,
    existing_topics: list[TopicItem],
    history_data: Optional[dict] = None,
    candidate_id: Optional[str] = None,
    allow_cross_format_spinoff: bool = True,
    seq_threshold: float = 0.72,
    jaccard_threshold: float = 0.50,
    overlap_threshold: float = 0.65,
) -> Optional[DuplicateMatch]:
    """
    Check if `candidate_title` is a duplicate or near-duplicate of:
    1) Existing topics in data/topics.json (within same format if allow_cross_format_spinoff=True)
    2) Synced YouTube videos/Shorts in data/channel_history.json
    3) Synced Instagram posts/carousels/Reels in data/channel_history.json
    """
    def _is_match(a: str, b: str) -> tuple[bool, float, str]:
        seq, jac, ovl = compute_similarity(a, b)
        hit = seq >= seq_threshold or jac >= jaccard_threshold or ovl >= overlap_threshold
        return hit, max(seq, jac, ovl), f"seq={seq:.2f}, jac={jac:.2f}, overlap={ovl:.2f}"

    for topic in existing_topics:
        if candidate_id and topic.id == candidate_id:
            continue
        if allow_cross_format_spinoff and topic.format != candidate_format:
            continue
        hit, score, reason = _is_match(candidate_title, topic.title)
        if hit:
            return DuplicateMatch(
                source=f"topics.json ({topic.id}, {topic.status})",
                existing_title=topic.title,
                similarity=score,
                reason=reason,
            )

    if not history_data:
        return None

    for yt in history_data.get("youtube", []):
        yt_title = yt.get("title", "")
        if not yt_title:
            continue
        yt_is_short = "#shorts" in yt_title.lower() or yt.get("is_short", False)
        if allow_cross_format_spinoff and (
            (candidate_format == "short" and not yt_is_short)
            or (candidate_format == "long" and yt_is_short)
        ):
            continue
        hit, score, reason = _is_match(candidate_title, yt_title)
        if hit:
            return DuplicateMatch(
                source=f"YouTube ({yt.get('id', 'unknown')})",
                existing_title=yt_title,
                similarity=score,
                reason=reason,
            )

    for ig in history_data.get("instagram", []):
        cap = (ig.get("caption") or "").splitlines()[0].strip()
        if not cap:
            continue
        hit, score, reason = _is_match(candidate_title, cap)
        if hit:
            return DuplicateMatch(
                source=f"Instagram ({ig.get('media_type', 'POST')})",
                existing_title=cap[:100],
                similarity=score,
                reason=reason,
            )

    return None
