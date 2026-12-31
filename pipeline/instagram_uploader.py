from __future__ import annotations

import time
from pathlib import Path
from typing import Optional

import requests

from pipeline.config import Settings
from pipeline.models import TutorialScript

GRAPH_API_VERSION = "v21.0"
GRAPH_BASE = f"https://graph.facebook.com/{GRAPH_API_VERSION}"
RUPLOAD_BASE = f"https://rupload.facebook.com/ig-api-upload/{GRAPH_API_VERSION}"


def _require_instagram_config(settings: Settings) -> tuple[str, str]:
    if not settings.instagram_account_id or not settings.instagram_access_token:
        raise RuntimeError(
            "Instagram credentials missing in .env.\n"
            "Set INSTAGRAM_ACCOUNT_ID and INSTAGRAM_ACCESS_TOKEN (see SETUP.md for 5-minute Meta setup)."
        )
    return settings.instagram_account_id, settings.instagram_access_token


def check_instagram_account(settings: Settings) -> dict:
    """Verify Instagram Graph API credentials and return account info."""
    ig_id, token = _require_instagram_config(settings)
    resp = requests.get(
        f"{GRAPH_BASE}/{ig_id}",
        params={
            "fields": "id,username,name,media_count,followers_count",
            "access_token": token,
        },
        timeout=30,
    )
    resp.raise_for_status()
    return resp.json()


def fetch_instagram_media(settings: Settings, limit: int = 100) -> list[dict]:
    """Fetch existing Instagram posts, carousels, and Reels for duplicate tracking."""
    ig_id, token = _require_instagram_config(settings)
    items: list[dict] = []
    url: Optional[str] = f"{GRAPH_BASE}/{ig_id}/media"
    params: Optional[dict] = {
        "fields": "id,caption,media_type,media_product_type,permalink,timestamp",
        "limit": min(limit, 50),
        "access_token": token,
    }

    while url and len(items) < limit:
        resp = requests.get(url, params=params, timeout=30)
        resp.raise_for_status()
        payload = resp.json()
        for entry in payload.get("data", []):
            items.append(
                {
                    "id": entry.get("id"),
                    "caption": entry.get("caption", ""),
                    "media_type": entry.get("media_type", "UNKNOWN"),
                    "media_product_type": entry.get("media_product_type", ""),
                    "permalink": entry.get("permalink", ""),
                    "timestamp": entry.get("timestamp", ""),
                }
            )
            if len(items) >= limit:
                break
        url = payload.get("paging", {}).get("next")
        params = None  # next URL already includes query params

    return items


def build_instagram_caption(script: TutorialScript, youtube_url: Optional[str] = None) -> str:
    title = script.video_title.replace("#Shorts", "").replace("#shorts", "").strip()
    lines = [
        title,
        "",
        script.seo_description.replace("#Shorts", "").strip(),
    ]
    if youtube_url:
        lines.extend(["", f"Full tutorial on YouTube ({script.channel_name}): {youtube_url}"])
    lines.extend(
        [
            "",
            "#dotnet #csharp #aspnetcore #softwareengineering #codingtips #programming #backenddeveloper",
        ]
    )
    return "\n".join(lines)[:2200]


def upload_instagram_reel(
    settings: Settings,
    video_path: Path,
    caption: str,
    share_to_feed: bool = True,
    poll_timeout_sec: int = 300,
) -> dict:
    """
    Upload a local MP4 directly to Instagram Reels using Meta's Resumable Upload API
    (no external cloud hosting or S3 URL required).
    """
    ig_id, token = _require_instagram_config(settings)
    if not video_path.exists():
        raise FileNotFoundError(f"Video file not found: {video_path}")

    file_size = video_path.stat().st_size

    # Step 1: Create resumable Reels media container
    init_resp = requests.post(
        f"{GRAPH_BASE}/{ig_id}/media",
        data={
            "media_type": "REELS",
            "upload_type": "resumable",
            "caption": caption[:2200],
            "share_to_feed": "true" if share_to_feed else "false",
            "access_token": token,
        },
        timeout=30,
    )
    if not init_resp.ok:
        raise RuntimeError(f"Instagram container init failed ({init_resp.status_code}): {init_resp.text}")
    init_data = init_resp.json()
    container_id = init_data["id"]
    upload_uri = init_data.get("uri") or f"{RUPLOAD_BASE}/{container_id}"

    # Step 2: Upload local MP4 binary bytes directly to rupload.facebook.com
    video_bytes = video_path.read_bytes()
    upload_resp = requests.post(
        upload_uri,
        headers={
            "Authorization": f"OAuth {token}",
            "offset": "0",
            "file_size": str(file_size),
        },
        data=video_bytes,
        timeout=300,
    )
    if not upload_resp.ok:
        raise RuntimeError(f"Instagram binary upload failed ({upload_resp.status_code}): {upload_resp.text}")

    # Step 3: Poll container status until Meta finishes transcoding
    deadline = time.time() + poll_timeout_sec
    status_code = "IN_PROGRESS"
    while time.time() < deadline:
        status_resp = requests.get(
            f"{GRAPH_BASE}/{container_id}",
            params={"fields": "status_code,status", "access_token": token},
            timeout=30,
        )
        status_resp.raise_for_status()
        status_data = status_resp.json()
        status_code = status_data.get("status_code", "UNKNOWN")
        if status_code == "FINISHED":
            break
        if status_code in {"ERROR", "EXPIRED"}:
            raise RuntimeError(f"Instagram Reel processing failed: {status_data}")
        time.sleep(5)

    if status_code != "FINISHED":
        raise TimeoutError(f"Timed out waiting for Instagram Reel processing (last status: {status_code})")

    # Step 4: Publish the Reel
    pub_resp = requests.post(
        f"{GRAPH_BASE}/{ig_id}/media_publish",
        data={
            "creation_id": container_id,
            "access_token": token,
        },
        timeout=30,
    )
    if not pub_resp.ok:
        raise RuntimeError(f"Instagram publish failed ({pub_resp.status_code}): {pub_resp.text}")

    media_id = pub_resp.json()["id"]

    # Fetch permalink if available
    permalink = None
    try:
        meta_resp = requests.get(
            f"{GRAPH_BASE}/{media_id}",
            params={"fields": "permalink", "access_token": token},
            timeout=15,
        )
        if meta_resp.ok:
            permalink = meta_resp.json().get("permalink")
    except Exception:
        pass

    return {
        "media_id": media_id,
        "container_id": container_id,
        "permalink": permalink,
    }
