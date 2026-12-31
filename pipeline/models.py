from __future__ import annotations

from typing import Literal, Optional
from pydantic import BaseModel, Field


VideoFormat = Literal["long", "short"]

VisualType = Literal[
    "title_card",
    "concept",
    "code",
    "code_diff",
    "terminal",
    "diagram",
    "outro",
]


class TopicItem(BaseModel):
    id: str
    format: VideoFormat = "long"
    title: str
    series: str = ".NET Tutorials"
    level: str = "Intermediate"
    angle: str = ""
    related_long_id: Optional[str] = None
    status: Literal["queued", "rendered", "uploaded", "failed"] = "queued"
    youtube_id: Optional[str] = None
    instagram_id: Optional[str] = None
    scheduled_at: Optional[str] = None
    created_at: Optional[str] = None


class ThumbnailSpec(BaseModel):
    badge: str = Field(default=".NET 9 / C#", description="Short top-left badge text")
    headline: str = Field(description="Punchy 3-5 word thumbnail headline")
    subtext: str = Field(default="", description="Short supporting phrase")
    accent_color: str = Field(default="#7C5CFF", description="Hex accent color")
    code_peek: str = Field(default="", description="2-4 short lines of iconic C# code")


class Scene(BaseModel):
    id: str
    chapter: str = Field(description="YouTube chapter title for this section")
    visual_type: VisualType
    heading: str
    subheading: Optional[str] = None
    narration: str = Field(description="Natural spoken narration for this scene")
    bullets: list[str] = Field(default_factory=list)
    filename: Optional[str] = None
    code: Optional[str] = None
    highlight_lines: list[int] = Field(default_factory=list)
    before_label: Optional[str] = None
    before_code: Optional[str] = None
    after_label: Optional[str] = None
    after_code: Optional[str] = None
    terminal_command: Optional[str] = None
    terminal_output: Optional[str] = None
    diagram_nodes: list[str] = Field(default_factory=list)
    callout: Optional[str] = None

    # Populated during audio synthesis & manifest build
    audio_file: Optional[str] = None
    duration_sec: float = 0.0
    start_sec: float = 0.0


class TutorialScript(BaseModel):
    topic_id: str
    format: VideoFormat = "long"
    channel_name: str = "Boldly Compiled"
    series: str = ".NET Tutorials"
    related_long_youtube_url: Optional[str] = None
    video_title: str
    seo_description: str
    tags: list[str] = Field(default_factory=list)
    thumbnail: ThumbnailSpec
    verification_code: str = Field(
        default="",
        description="Complete runnable C# Program.cs demonstrating the tutorial's core code for dotnet build verification",
    )
    scenes: list[Scene]
    fps: int = 30
    total_duration_sec: float = 0.0
