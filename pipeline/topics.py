from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from pipeline.dedupe import find_duplicate_match
from pipeline.models import TopicItem, VideoFormat


class TopicStore:
    def __init__(self, path: Path) -> None:
        self.path = path

    def load_all(self, video_format: Optional[VideoFormat] = None) -> list[TopicItem]:
        if not self.path.exists():
            return []
        raw = json.loads(self.path.read_text(encoding="utf-8"))
        items = [TopicItem.model_validate(item) for item in raw]
        if video_format is not None:
            return [item for item in items if item.format == video_format]
        return items

    def save_all(self, items: list[TopicItem]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = [item.model_dump() for item in items]
        self.path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    def get_next_queued(self, video_format: Optional[VideoFormat] = None) -> Optional[TopicItem]:
        for item in self.load_all(video_format=video_format):
            if item.status == "queued":
                return item
        return None

    def get_by_id(self, topic_id: str) -> Optional[TopicItem]:
        for item in self.load_all():
            if item.id == topic_id:
                return item
        return None

    def get_related_long_youtube_url(self, topic: TopicItem) -> Optional[str]:
        if not topic.related_long_id:
            return None
        parent = self.get_by_id(topic.related_long_id)
        if parent and parent.youtube_id:
            return f"https://youtu.be/{parent.youtube_id}"
        return None

    def get_reserved_schedule_slots(self, video_format: Optional[VideoFormat] = None) -> set[str]:
        return {
            item.scheduled_at
            for item in self.load_all(video_format=video_format)
            if item.scheduled_at and item.status in {"rendered", "uploaded"}
        }

    def add_topics(
        self,
        new_items: list[TopicItem],
        history_data: Optional[dict] = None,
    ) -> tuple[int, list[str]]:
        """
        Add non-duplicate topics (checks exact IDs + fuzzy similarity against
        existing topics.json, synced YouTube videos, and synced Instagram posts).
        Returns (added_count, skipped_reasons).
        """
        items = self.load_all()
        existing_ids = {i.id for i in items}
        added = 0
        skipped: list[str] = []

        for item in new_items:
            if item.id in existing_ids:
                skipped.append(f"Skipped '{item.title}' (duplicate id {item.id})")
                continue

            dup = find_duplicate_match(
                candidate_title=item.title,
                candidate_format=item.format,
                existing_topics=items,
                history_data=history_data,
                allow_cross_format_spinoff=True,
            )
            if dup is not None:
                skipped.append(
                    f"Skipped '{item.title}' -> similar to '{dup.existing_title}' in {dup.source} ({dup.reason})"
                )
                continue

            items.append(item)
            existing_ids.add(item.id)
            added += 1

        self.save_all(items)
        return added, skipped

    def update_status(
        self,
        topic_id: str,
        status: Optional[str] = None,
        youtube_id: Optional[str] = None,
        instagram_id: Optional[str] = None,
        scheduled_at: Optional[str] = None,
    ) -> None:
        items = self.load_all()
        now_iso = datetime.now(timezone.utc).isoformat()
        for item in items:
            if item.id == topic_id:
                if status is not None:
                    item.status = status  # type: ignore[assignment]
                if youtube_id is not None:
                    item.youtube_id = youtube_id
                if instagram_id is not None:
                    item.instagram_id = instagram_id
                if scheduled_at is not None:
                    item.scheduled_at = scheduled_at
                if item.created_at is None:
                    item.created_at = now_iso
                break
        self.save_all(items)
