from __future__ import annotations

import argparse
import sys
import traceback
from datetime import datetime
from pathlib import Path
from typing import Optional
from zoneinfo import ZoneInfo

from rich.console import Console
from rich.table import Table

from pipeline.config import ROOT_DIR, load_settings
from pipeline.dedupe import HistoryStore, find_duplicate_match
from pipeline.dotnet_verifier import verify_csharp_code
from pipeline.instagram_uploader import (
    build_instagram_caption,
    check_instagram_account,
    fetch_instagram_media,
    upload_instagram_reel,
)
from pipeline.llm import (
    _call_llm,
    build_demo_script,
    fix_csharp_code,
    generate_new_topics,
    generate_tutorial_script,
)
from pipeline.models import TutorialScript, VideoFormat
from pipeline.render_bridge import cleanup_render_artifacts, render_video_and_thumbnail
from pipeline.scheduler import format_rfc3339_utc, get_next_slots_for_format
from pipeline.topics import TopicStore
from pipeline.tts import check_elevenlabs_subscription, synthesize_script_audio, synthesize_text
from pipeline.youtube_uploader import (
    fetch_channel_videos,
    get_youtube_service,
    upload_tutorial_video,
)

console = Console(record=True)


def _save_run_log(command_name: str, extra_error: Optional[str] = None) -> Path:
    logs_dir = ROOT_DIR / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    log_path = logs_dir / f"{command_name}_{stamp}.log"
    latest_path = logs_dir / "latest.log"

    content = [
        f"=== Boldly Compiled CLI Log ({stamp}) ===",
        f"Command: {' '.join(sys.argv)}",
        "",
        console.export_text(),
    ]
    if extra_error:
        content.append("\n=== ERROR TRACEBACK ===\n" + extra_error)

    text = "\n".join(content)
    log_path.write_text(text, encoding="utf-8")
    latest_path.write_text(text, encoding="utf-8")
    return log_path


def cmd_generate_topics(video_format: VideoFormat, count: int) -> None:
    settings = load_settings()
    store = TopicStore(settings.topics_file)
    history = HistoryStore(settings.history_file)
    history_data = history.load()

    all_existing = store.load_all()
    same_format = [t for t in all_existing if t.format == video_format]
    next_index = len(same_format) + 1

    avoid_titles = [t.title for t in all_existing] + history.all_published_titles()
    console.print(
        f"Brainstorming {count} fresh [bold]{video_format}[/bold] .NET topics via {settings.llm_provider} "
        f"(checking against {len(avoid_titles)} existing YouTube/Instagram/queued titles)..."
    )
    new_items = generate_new_topics(
        settings=settings,
        existing_titles=avoid_titles,
        next_index=next_index,
        video_format=video_format,
        count=count,
    )
    added, skipped = store.add_topics(new_items, history_data=history_data)
    console.print(f"[bold green]Added {added} new {video_format} topics[/bold green] to {settings.topics_file}")
    for reason in skipped:
        console.print(f"  [yellow]Dedupe:[/yellow] {reason}")


def cmd_topics(video_format: Optional[VideoFormat]) -> None:
    settings = load_settings()
    store = TopicStore(settings.topics_file)
    topics = store.load_all(video_format=video_format)

    title_suffix = f" ({video_format})" if video_format else ""
    table = Table(title=f"{settings.channel_name} - Topic Queue{title_suffix}")
    table.add_column("ID", style="cyan")
    table.add_column("Format", style="blue")
    table.add_column("Status", style="bold")
    table.add_column("Linked Long", style="dim")
    table.add_column("Title")
    table.add_column("YouTube ID", style="yellow")
    table.add_column("IG ID", style="magenta")

    for t in topics:
        table.add_row(
            t.id,
            t.format,
            t.status,
            t.related_long_id or "-",
            t.title,
            t.youtube_id or "-",
            t.instagram_id or "-",
        )
    console.print(table)


def cmd_next_slot(format_filter: str, count: int) -> None:
    settings = load_settings()
    store = TopicStore(settings.topics_file)
    tz = ZoneInfo(settings.timezone)

    formats: list[VideoFormat] = ["long", "short"] if format_filter == "all" else [format_filter]  # type: ignore[list-item]
    for fmt in formats:
        reserved = store.get_reserved_schedule_slots(video_format=fmt)
        slots = get_next_slots_for_format(settings, fmt, count=count, reserved_iso_slots=reserved)
        cadence_label = (
            f"3/month (days {settings.long_publish_days_of_month})"
            if fmt == "long"
            else f"2/week (weekdays {settings.short_publish_days})"
        )
        console.print(
            f"\n[bold cyan]Upcoming {fmt.upper()} publish slots[/bold cyan] "
            f"[{cadence_label} at {settings.publish_time} {settings.timezone}]:"
        )
        for i, slot in enumerate(slots, start=1):
            local_str = slot.astimezone(tz).strftime("%a %Y-%m-%d %H:%M %Z")
            console.print(f"  {i}. {local_str}  (UTC: {format_rfc3339_utc(slot)})")


def cmd_sync_youtube() -> None:
    settings = load_settings()
    history = HistoryStore(settings.history_file)
    console.print("Syncing existing YouTube channel uploads for duplicate protection...")
    videos = fetch_channel_videos(settings)
    total = history.save_youtube_items(videos)
    console.print(f"[bold green]Synced {len(videos)} YouTube videos[/bold green] ({total} total tracked in {settings.history_file}).")
    for v in videos[:15]:
        kind = "SHORT" if v["is_short"] else "LONG"
        console.print(f"  - [{kind}] {v['title']} ({v['id']})")
    if len(videos) > 15:
        console.print(f"  ... and {len(videos) - 15} more.")
    cmd_check_duplicates()


def cmd_sync_instagram() -> None:
    settings = load_settings()
    history = HistoryStore(settings.history_file)
    console.print("Syncing existing Instagram posts, carousels & Reels for duplicate protection...")
    items = fetch_instagram_media(settings)
    total = history.save_instagram_items(items)
    console.print(f"[bold green]Synced {len(items)} Instagram posts[/bold green] ({total} total tracked in {settings.history_file}).")
    for item in items[:15]:
        first_line = (item.get("caption") or "(no caption)").splitlines()[0][:70]
        console.print(f"  - [{item.get('media_type')}] {first_line}")
    if len(items) > 15:
        console.print(f"  ... and {len(items) - 15} more.")
    cmd_check_duplicates()


def cmd_check_duplicates() -> None:
    settings = load_settings()
    store = TopicStore(settings.topics_file)
    history_data = HistoryStore(settings.history_file).load()
    all_topics = store.load_all()
    queued = [t for t in all_topics if t.status == "queued"]

    console.print(f"\n[cyan]Checking {len(queued)} queued topics against topics.json + channel history...[/cyan]")
    conflicts = 0
    for topic in queued:
        dup = find_duplicate_match(
            candidate_title=topic.title,
            candidate_format=topic.format,
            existing_topics=all_topics,
            history_data=history_data,
            candidate_id=topic.id,
            allow_cross_format_spinoff=True,
        )
        if dup:
            conflicts += 1
            console.print(
                f"  [yellow]OVERLAP[/yellow] {topic.id} ('{topic.title}') "
                f"~ '{dup.existing_title}' in {dup.source} ({dup.reason})"
            )
    if conflicts == 0:
        console.print("  [bold green]No duplicate conflicts found![/bold green]")


def cmd_upload_instagram(args: argparse.Namespace) -> None:
    settings = load_settings()
    store = TopicStore(settings.topics_file)
    history = HistoryStore(settings.history_file)

    # Mode 1: Upload an already-rendered pipeline topic by --topic-id
    if args.topic_id:
        topic = store.get_by_id(args.topic_id)
        if not topic:
            raise RuntimeError(f"Topic ID not found: {args.topic_id}")
        if topic.instagram_id and not args.force:
            console.print(
                f"[yellow]{topic.id} was already uploaded to Instagram (id={topic.instagram_id}). "
                "Pass --force to upload again.[/yellow]"
            )
            return

        run_dir = settings.output_dir / topic.id
        video_path = run_dir / f"{topic.id}.mp4"
        script_path = run_dir / "script.json"
        if not video_path.exists():
            raise FileNotFoundError(
                f"Rendered video not found at {video_path}. Run `python main.py run --topic-id {topic.id} --skip-upload` first."
            )

        if args.caption:
            caption = args.caption
        elif script_path.exists():
            script = TutorialScript.model_validate_json(script_path.read_text(encoding="utf-8"))
            yt_url = f"https://youtu.be/{topic.youtube_id}" if topic.youtube_id else store.get_related_long_youtube_url(topic)
            caption = build_instagram_caption(script, youtube_url=yt_url)
        else:
            caption = f"{topic.title}\n\n#dotnet #csharp #programming"

        console.print(f"Uploading {video_path.name} to Instagram Reels...")
        res = upload_instagram_reel(
            settings=settings,
            video_path=video_path,
            caption=caption,
            share_to_feed=settings.instagram_share_to_feed,
        )
        store.update_status(topic.id, instagram_id=res["media_id"])
        console.print(f"[bold green]Published Instagram Reel![/bold green] ID: {res['media_id']}")
        if res.get("permalink"):
            console.print(f"  Link: {res['permalink']}")
        return

    # Mode 2: Upload a specific local video file (e.g., converted carousel video)
    if args.file:
        video_path = Path(args.file).resolve()
        if not args.force and history.was_local_file_uploaded(video_path.name, platform="instagram"):
            console.print(
                f"[yellow]{video_path.name} was already uploaded to Instagram. Pass --force to upload again.[/yellow]"
            )
            return
        caption = _resolve_local_caption(video_path, args.caption, settings.channel_name)
        console.print(f"Uploading {video_path.name} to Instagram Reels...")
        res = upload_instagram_reel(
            settings=settings,
            video_path=video_path,
            caption=caption,
            share_to_feed=settings.instagram_share_to_feed,
        )
        history.record_local_upload(video_path.name, "instagram", res["media_id"], caption)
        console.print(f"[bold green]Published Instagram Reel![/bold green] ID: {res['media_id']}")
        if res.get("permalink"):
            console.print(f"  Link: {res['permalink']}")
        return

    # Mode 3: Upload next un-uploaded (or --all) video(s) from folder (default: uploads/instagram_queue/)
    folder = Path(args.folder).resolve() if args.folder else settings.instagram_queue_dir
    if not folder.exists():
        folder.mkdir(parents=True, exist_ok=True)
        console.print(f"[yellow]Created empty queue folder:[/yellow] {folder}")
        console.print("Drop your carousel MP4 videos there (with optional matching .txt caption files) and re-run.")
        return

    mp4s = sorted(folder.glob("*.mp4"))
    pending = [
        p for p in mp4s if args.force or not history.was_local_file_uploaded(p.name, platform="instagram")
    ]
    if not pending:
        console.print(f"[yellow]No un-uploaded .mp4 files found in {folder}.[/yellow]")
        return

    to_upload = pending if args.all else pending[:1]
    for vid in to_upload:
        caption = _resolve_local_caption(vid, args.caption, settings.channel_name)
        console.print(f"Uploading carousel video [bold]{vid.name}[/bold] to Instagram Reels...")
        res = upload_instagram_reel(
            settings=settings,
            video_path=vid,
            caption=caption,
            share_to_feed=settings.instagram_share_to_feed,
        )
        history.record_local_upload(vid.name, "instagram", res["media_id"], caption)
        console.print(f"  [bold green]Published![/bold green] ID: {res['media_id']} {res.get('permalink') or ''}")


def _resolve_local_caption(video_path: Path, cli_caption: Optional[str], channel_name: str) -> str:
    if cli_caption:
        return cli_caption
    sidecar = video_path.with_suffix(".txt")
    if sidecar.exists():
        return sidecar.read_text(encoding="utf-8").strip()
    clean_name = video_path.stem.replace("_", " ").replace("-", " ").strip()
    return (
        f"{clean_name}\n\n"
        f"Follow {channel_name} for more .NET & C# tips!\n"
        "#dotnet #csharp #aspnetcore #programming #codingtips"
    )


def cmd_check_elevenlabs() -> None:
    settings = load_settings()
    info = check_elevenlabs_subscription(settings)
    tier = info.get("tier", "unknown")
    used = info.get("character_count", 0)
    limit = info.get("character_limit", 0)
    remaining = max(0, limit - used)
    status = info.get("status", "unknown")
    console.print("[bold green]ElevenLabs Account Connected![/bold green]")
    console.print(f"  Tier:      {tier} (status: {status})")
    console.print(f"  Used:      {used:,} / {limit:,} characters")
    console.print(
        f"  Remaining: {remaining:,} characters "
        f"(~{remaining // 12000} long videos or ~{remaining // 800} shorts)"
    )


def cmd_cleanup() -> None:
    """Reclaim disk space by deleting rendered MP4s, PNGs, audio files, and temp build artifacts."""
    settings = load_settings()
    total_mb = 0.0
    if settings.output_dir.exists():
        for child in settings.output_dir.iterdir():
            if child.is_dir():
                mp4 = next(child.glob("*.mp4"), None)
                png = next(child.glob("*.png"), None)
                total_mb += cleanup_render_artifacts(
                    settings=settings,
                    run_output_dir=child,
                    video_path=mp4,
                    thumb_path=png,
                    keep_metadata=True,
                )
    else:
        total_mb += cleanup_render_artifacts(settings=settings, run_output_dir=settings.output_dir)
    console.print(f"[bold green]Cleanup complete![/bold green] Reclaimed {total_mb:.2f} MB (kept script.json & Program.cs).")


def cmd_test_tts() -> None:
    settings = load_settings()
    out_dir = settings.output_dir / "tts_test"
    sample = (
        f"Welcome to {settings.channel_name}. "
        "Your automated dot-NET tutorial voiceover pipeline is working cleanly."
    )
    console.print(f"Testing TTS provider: [bold cyan]{settings.tts_provider}[/bold cyan] ...")
    path, duration = synthesize_text(settings, sample, out_dir, "sample_voice")
    console.print(f"[bold green]Success![/bold green] Saved {path} ({duration:.2f}s)")


def cmd_doctor() -> None:
    """Run quick diagnostics against LLM, ElevenLabs, YouTube, Instagram, and .NET SDK."""
    settings = load_settings()
    console.rule("[bold cyan]Boldly Compiled :: Diagnostics[/bold cyan]")

    # 1. LLM ping
    console.print(f"\n[cyan][1/5] Checking LLM ({settings.llm_provider})...[/cyan]")
    try:
        reply = _call_llm(
            settings,
            system_prompt="Reply with only the word OK.",
            user_prompt="Ping",
            json_mode=False,
        )
        console.print(f"  [green]OK[/green] LLM responded: {reply.strip()[:80]}")
    except Exception as exc:
        console.print(f"  [bold red]FAIL[/bold red] LLM error: {exc}")

    # 2. ElevenLabs (if key configured)
    console.print("\n[cyan][2/5] Checking ElevenLabs key...[/cyan]")
    if settings.elevenlabs_api_key:
        try:
            cmd_check_elevenlabs()
        except Exception as exc:
            console.print(f"  [bold red]FAIL[/bold red] ElevenLabs error: {exc}")
    else:
        console.print("  [dim]Skipped (ELEVENLABS_API_KEY empty)[/dim]")

    # 3. YouTube OAuth token
    console.print("\n[cyan][3/5] Checking YouTube OAuth...[/cyan]")
    if settings.youtube_token_file.exists():
        try:
            youtube = get_youtube_service(settings)
            resp = youtube.channels().list(part="snippet", mine=True).execute()
            items = resp.get("items", [])
            name = items[0]["snippet"]["title"] if items else "No channel found"
            console.print(f"  [green]OK[/green] YouTube channel: {name}")
        except Exception as exc:
            console.print(f"  [bold red]FAIL[/bold red] YouTube error: {exc}")
    else:
        console.print(f"  [yellow]Not authenticated yet[/yellow] ({settings.youtube_token_file} missing)")

    # 4. Instagram Graph API
    console.print("\n[cyan][4/5] Checking Instagram Graph API...[/cyan]")
    if settings.instagram_account_id and settings.instagram_access_token:
        try:
            ig = check_instagram_account(settings)
            console.print(
                f"  [green]OK[/green] Instagram @{ig.get('username')} "
                f"(posts: {ig.get('media_count')}, followers: {ig.get('followers_count')})"
            )
        except Exception as exc:
            console.print(f"  [bold red]FAIL[/bold red] Instagram error: {exc}")
    else:
        console.print("  [dim]Skipped (INSTAGRAM_ACCOUNT_ID / INSTAGRAM_ACCESS_TOKEN not set yet)[/dim]")

    # 5. .NET SDK
    console.print("\n[cyan][5/5] Checking .NET verification...[/cyan]")
    res = verify_csharp_code(
        'Console.WriteLine("OK");',
        temp_root=settings.temp_dir,
        preferred_tfm=settings.dotnet_target_framework,
    )
    if res.success:
        console.print(f"  [green]OK[/green] dotnet build succeeded on {res.target_framework}")
    else:
        console.print(f"  [bold red]FAIL[/bold red] dotnet build failed:\n{res.compiler_output}")


def cmd_auth_youtube() -> None:
    settings = load_settings()
    console.print("Starting YouTube OAuth 2.0 authentication...")
    youtube = get_youtube_service(settings)
    resp = youtube.channels().list(part="snippet", mine=True).execute()
    items = resp.get("items", [])
    if items:
        title = items[0]["snippet"]["title"]
        console.print(f"[bold green]Authenticated with YouTube channel:[/bold green] {title}")
    else:
        console.print("[yellow]Authenticated, but no YouTube channel was returned.[/yellow]")


def cmd_run(args: argparse.Namespace) -> None:
    settings = load_settings()
    store = TopicStore(settings.topics_file)
    history_data = HistoryStore(settings.history_file).load()

    if args.topic_id:
        topic = store.get_by_id(args.topic_id)
        if topic and topic.status != "queued" and not args.force and not args.demo:
            console.print(
                f"[yellow]Topic '{topic.id}' already has status='{topic.status}' "
                f"(youtube_id={topic.youtube_id}). Pass --force to re-run it.[/yellow]"
            )
            sys.exit(1)
    else:
        topic = store.get_next_queued(video_format=args.format)

    if not topic:
        console.print(f"[yellow]No queued '{args.format}' topic found in data/topics.json.[/yellow]")
        sys.exit(0)

    # Duplicate guard against synced YouTube / Instagram history
    if not args.force and not args.demo:
        dup = find_duplicate_match(
            candidate_title=topic.title,
            candidate_format=topic.format,
            existing_topics=[],
            history_data=history_data,
            candidate_id=topic.id,
            allow_cross_format_spinoff=True,
        )
        if dup:
            console.print(
                f"[bold yellow]Duplicate guard blocked '{topic.id}':[/bold yellow] "
                f"'{topic.title}' overlaps with '{dup.existing_title}' in {dup.source} ({dup.reason}).\n"
                "Pass --force if you still want to create this video."
            )
            sys.exit(1)

    fmt_badge = "9:16 SHORT" if topic.format == "short" else "16:9 LONG"
    console.rule(f"[bold cyan]Boldly Compiled Pipeline :: {topic.id} [{fmt_badge}][/bold cyan]")
    console.print(f"[bold]Topic:[/bold] {topic.title}")
    console.print(
        f"[bold]Format:[/bold] {topic.format} | "
        f"[bold]LLM:[/bold] {'demo (offline)' if args.demo else settings.llm_provider} | "
        f"[bold]TTS:[/bold] {settings.tts_provider}"
    )

    # 1. Generate tutorial script
    if args.demo:
        console.print(f"\n[cyan][1/5][/cyan] Loading offline demo {topic.format} script...")
        script = build_demo_script(settings, topic)
    else:
        console.print(
            f"\n[cyan][1/5][/cyan] Generating {topic.format} script via {settings.llm_provider}..."
        )
        script = generate_tutorial_script(settings, topic)

    # Attach related long-form YouTube link if this Short spins off an uploaded long video
    related_url = store.get_related_long_youtube_url(topic)
    if related_url:
        script.related_long_youtube_url = related_url
        console.print(f"  [dim]Linked to long tutorial: {related_url}[/dim]")

    run_dir = settings.output_dir / topic.id
    run_dir.mkdir(parents=True, exist_ok=True)
    audio_dir = run_dir / "audio"

    # 2. Verify C# code compiles with dotnet build
    if settings.dotnet_verify_code and not args.skip_verify and script.verification_code.strip():
        console.print("\n[cyan][2/5][/cyan] Verifying C# code with `dotnet build`...")
        fix_fn = None if args.demo else (lambda c, e: fix_csharp_code(settings, c, e))
        res = verify_csharp_code(
            code=script.verification_code,
            temp_root=settings.temp_dir,
            preferred_tfm=settings.dotnet_target_framework,
            auto_fix_fn=fix_fn,
            max_retries=2,
        )
        script.verification_code = res.code
        (run_dir / "Program.cs").write_text(res.code, encoding="utf-8")
        if res.success:
            console.print(
                f"  [green]OK[/green] Compiled cleanly on [bold]{res.target_framework}[/bold] "
                f"(attempt {res.attempts})"
            )
        else:
            console.print(
                f"  [yellow]Warning:[/yellow] C# verification did not pass:\n{res.compiler_output}"
            )
    else:
        console.print("\n[cyan][2/5][/cyan] Skipping .NET compilation verification.")

    # 3. Synthesize TTS voiceover for each scene
    padding = 0.35 if topic.format == "short" else 0.65
    console.print(
        f"\n[cyan][3/5][/cyan] Synthesizing {len(script.scenes)} scenes via {settings.tts_provider}..."
    )
    script = synthesize_script_audio(settings, script, audio_dir, scene_padding_sec=padding)
    (run_dir / "script.json").write_text(script.model_dump_json(indent=2), encoding="utf-8")
    console.print(
        f"  [green]OK[/green] Total narration duration: [bold]{script.total_duration_sec:.1f}s[/bold]"
    )
    if topic.format == "short" and script.total_duration_sec > 59.0:
        console.print(
            "  [yellow]Heads-up:[/yellow] Short duration exceeds 59s. YouTube requires <=60s for Shorts."
        )

    # 4. Render MP4 (+ Thumbnail for long videos) via Remotion
    console.print(f"\n[cyan][4/5][/cyan] Rendering {fmt_badge} with Remotion...")
    video_path, thumb_path = render_video_and_thumbnail(settings, script, audio_dir, run_dir)
    console.print(f"  [green]OK[/green] Video:     {video_path}")
    if thumb_path:
        console.print(f"  [green]OK[/green] Thumbnail: {thumb_path}")

    # Compute next publish slot for this format (3/month for long, 2/week for short)
    slots = get_next_slots_for_format(
        settings=settings,
        video_format=topic.format,
        count=1,
        reserved_iso_slots=store.get_reserved_schedule_slots(video_format=topic.format),
    )
    next_slot = slots[0] if slots else None

    if args.skip_upload:
        console.print("\n[cyan][5/5][/cyan] Skipping uploads (--skip-upload set).")
        if not args.demo:
            store.update_status(
                topic.id,
                status="rendered",
                scheduled_at=format_rfc3339_utc(next_slot) if next_slot else None,
            )
        console.print("[bold green]Pipeline finished (local render only)![/bold green]")
        return

    # 5. Upload to YouTube (+ optional Instagram Reels cross-post)
    console.print(
        f"\n[cyan][5/5][/cyan] Uploading {topic.format} to YouTube (mode={settings.upload_privacy_mode})..."
    )
    result = upload_tutorial_video(
        settings=settings,
        script=script,
        video_path=video_path,
        thumbnail_path=thumb_path,
        publish_at_utc=next_slot,
    )
    store.update_status(
        topic.id,
        status="uploaded",
        youtube_id=result["video_id"],
        scheduled_at=result.get("publish_at")
        or (format_rfc3339_utc(next_slot) if next_slot else None),
    )
    console.print(f"  [bold green]YouTube Uploaded![/bold green] {result['url']}")
    console.print(f"  YouTube Studio: {result['studio_url']}")
    if topic.format == "short" and topic.related_long_id:
        console.print(
            f"  [dim]Tip: In YouTube Studio, you can also attach '{topic.related_long_id}' "
            "as the Short's clickable Related Video.[/dim]"
        )
    if result["thumbnail_error"]:
        console.print(
            f"  [yellow]Thumbnail note:[/yellow] {result['thumbnail_error']} "
            "(Verify phone number in YouTube Studio to unlock API custom thumbnails.)"
        )

    should_upload_ig = args.also_instagram or settings.instagram_auto_upload
    if should_upload_ig:
        if script.total_duration_sec > 900:
            console.print(
                "  [yellow]Instagram skipped:[/yellow] Video exceeds Instagram Reels 15-minute limit. "
                "Cross-post its linked Short instead!"
            )
        else:
            console.print("  Uploading to Instagram Reels...")
            ig_caption = build_instagram_caption(script, youtube_url=related_url or result["url"])
            ig_res = upload_instagram_reel(
                settings=settings,
                video_path=video_path,
                caption=ig_caption,
                share_to_feed=settings.instagram_share_to_feed,
            )
            store.update_status(topic.id, instagram_id=ig_res["media_id"])
            console.print(
                f"  [bold green]Instagram Reel Published![/bold green] "
                f"ID: {ig_res['media_id']} {ig_res.get('permalink') or ''}"
            )

    if settings.auto_cleanup_after_upload and not args.keep_files:
        freed_mb = cleanup_render_artifacts(
            settings=settings,
            run_output_dir=run_dir,
            video_path=video_path,
            thumb_path=thumb_path,
            keep_metadata=True,
        )
        console.print(
            f"  [dim]Auto-cleanup freed {freed_mb:.2f} MB (removed MP4/audio/temp; kept script.json & Program.cs).[/dim]"
        )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="boldly-compiled",
        description="Automated faceless .NET YouTube & Instagram pipeline (3 long/month + 2 shorts/week)",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    run_p = sub.add_parser("run", help="Generate, render, and upload the next video or short")
    run_p.add_argument("--format", choices=["long", "short"], default="long")
    run_p.add_argument("--topic-id", help="Run a specific topic ID from data/topics.json")
    run_p.add_argument("--skip-upload", action="store_true", help="Render locally without uploading")
    run_p.add_argument("--skip-verify", action="store_true", help="Skip dotnet build verification")
    run_p.add_argument("--also-instagram", action="store_true", help="Also publish video to Instagram Reels")
    run_p.add_argument("--keep-files", action="store_true", help="Keep local MP4/audio files after upload")
    run_p.add_argument("--force", action="store_true", help="Bypass already-rendered/duplicate guards")
    run_p.add_argument("--demo", action="store_true", help="Use offline sample script (no LLM key)")

    topics_p = sub.add_parser("topics", help="Show the topic queue")
    topics_p.add_argument("--format", choices=["long", "short"], default=None)

    gen_p = sub.add_parser("generate-topics", help="Auto-generate fresh non-duplicate .NET topics")
    gen_p.add_argument("--format", choices=["long", "short"], default="long")
    gen_p.add_argument("--count", type=int, default=8)

    slot_p = sub.add_parser("next-slot", help="Show upcoming long (3/month) and short (2/week) slots")
    slot_p.add_argument("--format", choices=["all", "long", "short"], default="all")
    slot_p.add_argument("--count", type=int, default=4)

    sub.add_parser("sync-youtube", help="Sync existing YouTube videos/Shorts to block duplicates")
    sub.add_parser("sync-instagram", help="Sync existing Instagram posts/carousels/Reels to block duplicates")
    sub.add_parser("check-duplicates", help="Scan queued topics for overlaps with existing uploads")

    ig_p = sub.add_parser(
        "upload-instagram",
        help="Upload a carousel MP4, folder queue, or rendered topic directly to Instagram Reels",
    )
    ig_p.add_argument("--file", help="Path to a specific local .mp4 file to upload as a Reel")
    ig_p.add_argument("--folder", help="Folder of .mp4 files (default: uploads/instagram_queue)")
    ig_p.add_argument("--topic-id", help="Upload an already-rendered topic ID from output/<id>/")
    ig_p.add_argument("--caption", help="Custom caption (otherwise reads matching .txt sidecar or auto-generates)")
    ig_p.add_argument("--all", action="store_true", help="Upload all pending .mp4 files in the folder")
    ig_p.add_argument("--force", action="store_true", help="Allow re-uploading a previously uploaded file/topic")

    sub.add_parser("auth-youtube", help="Authenticate with YouTube Data API v3 (one-time)")
    sub.add_parser("check-elevenlabs", help="Check if your ElevenLabs subscription is active & quota left")
    sub.add_parser("test-tts", help="Generate a short voiceover sample with active TTS_PROVIDER")
    sub.add_parser("cleanup", help="Delete local rendered MP4/audio/temp files to free disk space")
    sub.add_parser("doctor", help="Diagnose LLM, ElevenLabs, YouTube, Instagram, and .NET setup")
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    try:
        if args.command == "run":
            cmd_run(args)
        elif args.command == "topics":
            cmd_topics(args.format)
        elif args.command == "generate-topics":
            cmd_generate_topics(args.format, args.count)
        elif args.command == "next-slot":
            cmd_next_slot(args.format, args.count)
        elif args.command == "sync-youtube":
            cmd_sync_youtube()
        elif args.command == "sync-instagram":
            cmd_sync_instagram()
        elif args.command == "check-duplicates":
            cmd_check_duplicates()
        elif args.command == "upload-instagram":
            cmd_upload_instagram(args)
        elif args.command == "auth-youtube":
            cmd_auth_youtube()
        elif args.command == "check-elevenlabs":
            cmd_check_elevenlabs()
        elif args.command == "test-tts":
            cmd_test_tts()
        elif args.command == "cleanup":
            cmd_cleanup()
        elif args.command == "doctor":
            cmd_doctor()
    except Exception:
        tb = traceback.format_exc()
        console.print(f"\n[bold red]Command failed:[/bold red]\n{tb}")
        log_path = _save_run_log(args.command, extra_error=tb)
        console.print(f"[yellow]Full error log saved to:[/yellow] {log_path}")
        sys.exit(1)
    else:
        _save_run_log(args.command)


if __name__ == "__main__":
    main()
