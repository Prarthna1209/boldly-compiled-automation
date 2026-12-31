from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Optional, Tuple

from pipeline.config import Settings
from pipeline.models import TutorialScript


def stage_renderer_assets(
    settings: Settings,
    script: TutorialScript,
    audio_dir: Path,
) -> Path:
    """Copy audio files and manifest.json into renderer/public/ for Remotion."""
    public_dir = settings.renderer_dir / "public"
    public_audio_dir = public_dir / "audio"

    if public_audio_dir.exists():
        shutil.rmtree(public_audio_dir)
    public_audio_dir.mkdir(parents=True, exist_ok=True)

    for audio_file in audio_dir.iterdir():
        if audio_file.is_file():
            shutil.copy2(audio_file, public_audio_dir / audio_file.name)

    manifest_path = public_dir / "manifest.json"
    manifest_path.write_text(script.model_dump_json(indent=2), encoding="utf-8")
    return manifest_path


def render_video_and_thumbnail(
    settings: Settings,
    script: TutorialScript,
    audio_dir: Path,
    run_output_dir: Path,
) -> Tuple[Path, Optional[Path]]:
    """
    Invoke Remotion CLI to render:
    - format == "long": 1920x1080 TutorialVideo MP4 + 1280x720 TutorialThumbnail PNG
    - format == "short": 1080x1920 ShortVideo MP4 (no separate thumbnail needed)
    """
    stage_renderer_assets(settings, script, audio_dir)
    run_output_dir.mkdir(parents=True, exist_ok=True)

    video_out = run_output_dir / f"{script.topic_id}.mp4"
    thumb_out: Optional[Path] = None
    npx_cmd = "npx.cmd" if shutil.which("npx.cmd") else "npx"

    if script.format == "short":
        composition_id = "ShortVideo"
    else:
        composition_id = "TutorialVideo"
        thumb_out = run_output_dir / f"{script.topic_id}_thumbnail.png"
        thumb_proc = subprocess.run(
            [
                npx_cmd,
                "remotion",
                "still",
                "TutorialThumbnail",
                str(thumb_out),
                "--image-format=png",
            ],
            cwd=settings.renderer_dir,
            check=False,
        )
        if thumb_proc.returncode != 0:
            raise RuntimeError(
                f"Remotion thumbnail render failed with exit code {thumb_proc.returncode}"
            )

    video_proc = subprocess.run(
        [
            npx_cmd,
            "remotion",
            "render",
            composition_id,
            str(video_out),
            "--codec=h264",
            f"--concurrency={settings.video_concurrency}",
        ],
        cwd=settings.renderer_dir,
        check=False,
    )
    if video_proc.returncode != 0:
        raise RuntimeError(f"Remotion video render failed with exit code {video_proc.returncode}")

    return video_out, thumb_out


def cleanup_render_artifacts(
    settings: Settings,
    run_output_dir: Path,
    video_path: Optional[Path] = None,
    thumb_path: Optional[Path] = None,
    keep_metadata: bool = True,
) -> float:
    """
    Delete heavy media artifacts (MP4, PNG, audio clips, Remotion staged audio, temp build dir)
    after a successful upload to keep local disk usage near zero.
    Returns total megabytes reclaimed.
    """
    reclaimed_bytes = 0

    def _delete_path(p: Optional[Path]) -> None:
        nonlocal reclaimed_bytes
        if not p or not p.exists():
            return
        if p.is_file():
            reclaimed_bytes += p.stat().st_size
            p.unlink(missing_ok=True)
        elif p.is_dir():
            for child in p.rglob("*"):
                if child.is_file():
                    reclaimed_bytes += child.stat().st_size
            shutil.rmtree(p, ignore_errors=True)

    if keep_metadata:
        _delete_path(video_path)
        _delete_path(thumb_path)
        _delete_path(run_output_dir / "audio")
    else:
        _delete_path(run_output_dir)

    _delete_path(settings.renderer_dir / "public" / "audio")
    _delete_path(settings.temp_dir)
    return round(reclaimed_bytes / (1024 * 1024), 2)
