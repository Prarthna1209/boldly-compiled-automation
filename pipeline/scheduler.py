from __future__ import annotations

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from pipeline.config import Settings
from pipeline.models import VideoFormat


def _parse_reserved(reserved_iso_slots: set[str] | None) -> set[datetime]:
    reserved_utc: set[datetime] = set()
    for iso_str in reserved_iso_slots or set():
        try:
            dt = datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
            reserved_utc.add(dt.astimezone(timezone.utc).replace(second=0, microsecond=0))
        except ValueError:
            continue
    return reserved_utc


def get_next_weekly_slots(
    publish_days: list[int],
    publish_time: str,
    tz_name: str,
    count: int = 4,
    reserved_iso_slots: set[str] | None = None,
    min_lead_minutes: int = 30,
) -> list[datetime]:
    """
    Calculate the next `count` UTC publish timestamps matching `publish_days`
    (0=Mon .. 6=Sun; default [1, 4] = Tuesday & Friday) for 2 Shorts/week.
    """
    tz = ZoneInfo(tz_name)
    hour, minute = (int(p) for p in publish_time.split(":"))
    now_local = datetime.now(tz)
    earliest_local = now_local + timedelta(minutes=min_lead_minutes)
    reserved_utc = _parse_reserved(reserved_iso_slots)

    slots: list[datetime] = []
    day_cursor = now_local.date()

    for _ in range(180):
        if day_cursor.weekday() in publish_days:
            candidate_local = datetime(
                day_cursor.year,
                day_cursor.month,
                day_cursor.day,
                hour,
                minute,
                0,
                tzinfo=tz,
            )
            if candidate_local >= earliest_local:
                candidate_utc = candidate_local.astimezone(timezone.utc).replace(second=0, microsecond=0)
                if candidate_utc not in reserved_utc:
                    slots.append(candidate_utc)
                    if len(slots) >= count:
                        break
        day_cursor += timedelta(days=1)

    return slots


def get_next_monthly_slots(
    days_of_month: list[int],
    publish_time: str,
    tz_name: str,
    count: int = 4,
    reserved_iso_slots: set[str] | None = None,
    min_lead_minutes: int = 30,
) -> list[datetime]:
    """
    Calculate the next `count` UTC publish timestamps matching `days_of_month`
    (e.g. [1, 11, 21] = 3 long-form videos per month).
    """
    tz = ZoneInfo(tz_name)
    hour, minute = (int(p) for p in publish_time.split(":"))
    now_local = datetime.now(tz)
    earliest_local = now_local + timedelta(minutes=min_lead_minutes)
    reserved_utc = _parse_reserved(reserved_iso_slots)
    target_days = {max(1, min(28, d)) for d in days_of_month}

    slots: list[datetime] = []
    day_cursor = now_local.date()

    for _ in range(400):
        if day_cursor.day in target_days:
            candidate_local = datetime(
                day_cursor.year,
                day_cursor.month,
                day_cursor.day,
                hour,
                minute,
                0,
                tzinfo=tz,
            )
            if candidate_local >= earliest_local:
                candidate_utc = candidate_local.astimezone(timezone.utc).replace(second=0, microsecond=0)
                if candidate_utc not in reserved_utc:
                    slots.append(candidate_utc)
                    if len(slots) >= count:
                        break
        day_cursor += timedelta(days=1)

    return slots


def get_next_slots_for_format(
    settings: Settings,
    video_format: VideoFormat,
    count: int = 4,
    reserved_iso_slots: set[str] | None = None,
) -> list[datetime]:
    if video_format == "short":
        return get_next_weekly_slots(
            publish_days=settings.short_publish_days,
            publish_time=settings.publish_time,
            tz_name=settings.timezone,
            count=count,
            reserved_iso_slots=reserved_iso_slots,
        )
    return get_next_monthly_slots(
        days_of_month=settings.long_publish_days_of_month,
        publish_time=settings.publish_time,
        tz_name=settings.timezone,
        count=count,
        reserved_iso_slots=reserved_iso_slots,
    )


def format_rfc3339_utc(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
