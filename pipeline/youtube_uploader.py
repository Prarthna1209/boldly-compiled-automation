from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Optional

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

from pipeline.config import Settings
from pipeline.models import TutorialScript
from pipeline.scheduler import format_rfc3339_utc

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
]


def _format_timestamp(seconds: float) -> str:
    total = max(0, int(seconds))
    mins, secs = divmod(total, 60)
    hours, mins = divmod(mins, 60)
    if hours > 0:
        return f"{hours:02d}:{mins:02d}:{secs:02d}"
    return f"{mins:02d}:{secs:02d}"


def build_youtube_description(script: TutorialScript) -> str:
    parts = [script.seo_description.strip()]

    if script.format == "short":
        if script.related_long_youtube_url:
            parts.append(f"Watch the full .NET deep dive: {script.related_long_youtube_url}")
        if "#shorts" not in script.seo_description.lower():
            parts.append("#Shorts #dotnet #csharp #aspnetcore #programming")
        return "\n\n".join(parts)

    chapters: list[str] = []
    seen: set[str] = set()
    for scene in script.scenes:
        label = scene.chapter.strip()
        if not label or label in seen:
            continue
        seen.add(label)
        ts = "00:00" if not chapters else _format_timestamp(scene.start_sec)
        chapters.append(f"{ts} {label}")

    if len(chapters) >= 3:
        parts.append("Chapters:\n" + "\n".join(chapters))
    parts.append(
        f"Subscribe to {script.channel_name} for .NET deep dives and weekly C# quick tips.\n"
        "#dotnet #csharp #aspnetcore #programming"
    )
    return "\n\n".join(parts)


def get_youtube_service(settings: Settings):
    creds: Optional[Credentials] = None
    token_path = settings.youtube_token_file
    secrets_path = settings.youtube_client_secrets_file

    if token_path.exists():
        creds = Credentials.from_authorized_user_file(str(token_path), SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not secrets_path.exists():
                raise FileNotFoundError(
                    f"Missing Google OAuth client secrets file: {secrets_path}\n"
                    "Download OAuth Desktop Client JSON from Google Cloud Console and save it there (see SETUP.md)."
                )
            flow = InstalledAppFlow.from_client_secrets_file(str(secrets_path), SCOPES)
            creds = flow.run_local_server(port=0)

        token_path.parent.mkdir(parents=True, exist_ok=True)
        token_path.write_text(creds.to_json(), encoding="utf-8")

    return build("youtube", "v3", credentials=creds)


def _parse_iso_duration_seconds(iso_duration: str) -> int:
    """Parse YouTube ISO 8601 duration like PT48S or PT10M15S into seconds."""
    import re

    m = re.match(r"^PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?$", iso_duration or "")
    if not m:
        return 0
    hours = int(m.group(1) or 0)
    minutes = int(m.group(2) or 0)
    seconds = int(m.group(3) or 0)
    return hours * 3600 + minutes * 60 + seconds


def fetch_channel_videos(settings: Settings, max_results: int = 200) -> list[dict]:
    """Fetch all uploaded videos & Shorts from the authenticated YouTube channel."""
    youtube = get_youtube_service(settings)
    ch_resp = youtube.channels().list(part="contentDetails,snippet", mine=True).execute()
    channels = ch_resp.get("items", [])
    if not channels:
        return []

    uploads_playlist_id = channels[0]["contentDetails"]["relatedPlaylists"]["uploads"]
    video_ids: list[str] = []
    next_page: Optional[str] = None

    while len(video_ids) < max_results:
        pl_resp = (
            youtube.playlistItems()
            .list(
                part="contentDetails",
                playlistId=uploads_playlist_id,
                maxResults=min(50, max_results - len(video_ids)),
                pageToken=next_page,
            )
            .execute()
        )
        for item in pl_resp.get("items", []):
            vid = item.get("contentDetails", {}).get("videoId")
            if vid:
                video_ids.append(vid)
        next_page = pl_resp.get("nextPageToken")
        if not next_page:
            break

    videos: list[dict] = []
    for i in range(0, len(video_ids), 50):
        batch = video_ids[i : i + 50]
        v_resp = (
            youtube.videos()
            .list(part="snippet,contentDetails,status", id=",".join(batch))
            .execute()
        )
        for v in v_resp.get("items", []):
            snippet = v.get("snippet", {})
            dur_sec = _parse_iso_duration_seconds(v.get("contentDetails", {}).get("duration", ""))
            title = snippet.get("title", "")
            videos.append(
                {
                    "id": v.get("id"),
                    "title": title,
                    "published_at": snippet.get("publishedAt"),
                    "duration_sec": dur_sec,
                    "is_short": dur_sec <= 65 or "#shorts" in title.lower(),
                    "privacy_status": v.get("status", {}).get("privacyStatus"),
                }
            )
    return videos


def upload_tutorial_video(
    settings: Settings,
    script: TutorialScript,
    video_path: Path,
    thumbnail_path: Optional[Path] = None,
    publish_at_utc: Optional[datetime] = None,
) -> dict:
    """Upload MP4 video + optional thumbnail via YouTube Data API v3."""
    youtube = get_youtube_service(settings)
    description = build_youtube_description(script)

    title = script.video_title.strip()
    if script.format == "short" and "#shorts" not in title.lower():
        title = f"{title} #Shorts"

    mode = settings.upload_privacy_mode
    status_body: dict = {
        "selfDeclaredMadeForKids": False,
    }

    if mode == "scheduled" and publish_at_utc is not None:
        status_body["privacyStatus"] = "private"
        status_body["publishAt"] = format_rfc3339_utc(publish_at_utc)
    elif mode in {"public", "unlisted", "private"}:
        status_body["privacyStatus"] = mode
    else:
        status_body["privacyStatus"] = "private"

    tags = list(script.tags[:15])
    if script.format == "short" and "shorts" not in {t.lower() for t in tags}:
        tags.insert(0, "shorts")

    body = {
        "snippet": {
            "title": title[:100],
            "description": description[:5000],
            "tags": tags[:15],
            "categoryId": settings.youtube_category_id,
            "defaultLanguage": settings.youtube_default_language,
        },
        "status": status_body,
    }

    media = MediaFileUpload(str(video_path), chunksize=8 * 1024 * 1024, resumable=True)
    request = youtube.videos().insert(
        part="snippet,status",
        body=body,
        media_body=media,
    )

    response = None
    while response is None:
        _, response = request.next_chunk()

    video_id = response["id"]

    thumbnail_uploaded = False
    thumbnail_error = None
    if script.format == "long" and thumbnail_path and thumbnail_path.exists():
        try:
            youtube.thumbnails().set(
                videoId=video_id,
                media_body=MediaFileUpload(str(thumbnail_path), mimetype="image/png"),
            ).execute()
            thumbnail_uploaded = True
        except Exception as exc:
            thumbnail_error = str(exc)

    return {
        "video_id": video_id,
        "url": f"https://youtu.be/{video_id}",
        "studio_url": f"https://studio.youtube.com/video/{video_id}/edit",
        "privacy_status": status_body["privacyStatus"],
        "publish_at": status_body.get("publishAt"),
        "thumbnail_uploaded": thumbnail_uploaded,
        "thumbnail_error": thumbnail_error,
    }
