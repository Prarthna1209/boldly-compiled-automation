from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(ROOT_DIR / ".env")


def _env_bool(name: str, default: bool) -> bool:
    val = os.getenv(name)
    if val is None:
        return default
    return val.strip().lower() in {"1", "true", "yes", "on"}


def _env_int_list(name: str, default: list[int]) -> list[int]:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    return [int(x.strip()) for x in raw.split(",") if x.strip()]


@dataclass(frozen=True)
class Settings:
    root_dir: Path
    channel_name: str
    long_publish_days_of_month: list[int]
    short_publish_days: list[int]
    publish_time: str
    timezone: str
    upload_privacy_mode: str

    llm_provider: str
    gemini_api_key: str
    gemini_model: str
    groq_api_key: str
    groq_model: str
    ollama_base_url: str
    ollama_model: str
    openai_api_key: str
    openai_model: str

    tts_provider: str
    edge_tts_voice: str
    edge_tts_rate: str
    kokoro_model_path: Path
    kokoro_voices_path: Path
    kokoro_voice: str
    kokoro_speed: float
    elevenlabs_api_key: str
    elevenlabs_voice_id: str
    elevenlabs_model_id: str

    target_duration_minutes: int
    short_target_duration_seconds: int
    dotnet_verify_code: bool
    dotnet_target_framework: str
    video_fps: int
    video_concurrency: int
    auto_cleanup_after_upload: bool

    youtube_client_secrets_file: Path
    youtube_token_file: Path
    youtube_category_id: str
    youtube_default_language: str

    instagram_account_id: str
    instagram_access_token: str
    instagram_auto_upload: bool
    instagram_share_to_feed: bool

    @property
    def data_dir(self) -> Path:
        return self.root_dir / "data"

    @property
    def topics_file(self) -> Path:
        return self.data_dir / "topics.json"

    @property
    def history_file(self) -> Path:
        return self.data_dir / "channel_history.json"

    @property
    def instagram_queue_dir(self) -> Path:
        return self.root_dir / "uploads" / "instagram_queue"

    @property
    def output_dir(self) -> Path:
        return self.root_dir / "output"

    @property
    def renderer_dir(self) -> Path:
        return self.root_dir / "renderer"

    @property
    def temp_dir(self) -> Path:
        return self.root_dir / "temp"


def load_settings() -> Settings:
    short_days = _env_int_list(
        "SHORT_PUBLISH_DAYS",
        _env_int_list("PUBLISH_DAYS", [1, 4]),  # Tuesday=1, Friday=4
    )
    return Settings(
        root_dir=ROOT_DIR,
        channel_name=os.getenv("CHANNEL_NAME", "Boldly Compiled"),
        long_publish_days_of_month=_env_int_list("LONG_PUBLISH_DAYS_OF_MONTH", [1, 11, 21]),
        short_publish_days=short_days,
        publish_time=os.getenv("PUBLISH_TIME", "18:00"),
        timezone=os.getenv("TIMEZONE", "Asia/Kolkata"),
        upload_privacy_mode=os.getenv("UPLOAD_PRIVACY_MODE", "private").strip().lower(),
        llm_provider=os.getenv("LLM_PROVIDER", "gemini").strip().lower(),
        gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip(),
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip(),
        groq_api_key=os.getenv("GROQ_API_KEY", "").strip(),
        groq_model=os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile").strip(),
        ollama_base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/"),
        ollama_model=os.getenv("OLLAMA_MODEL", "qwen2.5-coder:14b").strip(),
        openai_api_key=os.getenv("OPENAI_API_KEY", "").strip(),
        openai_model=os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip(),
        tts_provider=os.getenv("TTS_PROVIDER", "edge").strip().lower(),
        edge_tts_voice=os.getenv("EDGE_TTS_VOICE", "en-US-AndrewNeural").strip(),
        edge_tts_rate=os.getenv("EDGE_TTS_RATE", "+0%").strip(),
        kokoro_model_path=ROOT_DIR / os.getenv("KOKORO_MODEL_PATH", "models/kokoro-v1.0.onnx"),
        kokoro_voices_path=ROOT_DIR / os.getenv("KOKORO_VOICES_PATH", "models/voices-v1.0.bin"),
        kokoro_voice=os.getenv("KOKORO_VOICE", "am_michael").strip(),
        kokoro_speed=float(os.getenv("KOKORO_SPEED", "1.0")),
        elevenlabs_api_key=os.getenv("ELEVENLABS_API_KEY", "").strip(),
        elevenlabs_voice_id=os.getenv("ELEVENLABS_VOICE_ID", "nPczCjzI2devNBz1zQrb").strip(),
        elevenlabs_model_id=os.getenv("ELEVENLABS_MODEL_ID", "eleven_multilingual_v2").strip(),
        target_duration_minutes=int(os.getenv("TARGET_DURATION_MINUTES", "9")),
        short_target_duration_seconds=int(os.getenv("SHORT_TARGET_DURATION_SECONDS", "45")),
        dotnet_verify_code=_env_bool("DOTNET_VERIFY_CODE", True),
        dotnet_target_framework=os.getenv("DOTNET_TARGET_FRAMEWORK", "net9.0").strip(),
        video_fps=int(os.getenv("VIDEO_FPS", "30")),
        video_concurrency=int(os.getenv("VIDEO_CONCURRENCY", "4")),
        auto_cleanup_after_upload=_env_bool("AUTO_CLEANUP_AFTER_UPLOAD", True),
        youtube_client_secrets_file=ROOT_DIR
        / os.getenv("YOUTUBE_CLIENT_SECRETS_FILE", "credentials/client_secret.json"),
        youtube_token_file=ROOT_DIR
        / os.getenv("YOUTUBE_TOKEN_FILE", "credentials/youtube_token.json"),
        youtube_category_id=os.getenv("YOUTUBE_CATEGORY_ID", "27").strip(),
        youtube_default_language=os.getenv("YOUTUBE_DEFAULT_LANGUAGE", "en").strip(),
        instagram_account_id=os.getenv("INSTAGRAM_ACCOUNT_ID", "").strip(),
        instagram_access_token=os.getenv("INSTAGRAM_ACCESS_TOKEN", "").strip(),
        instagram_auto_upload=_env_bool("INSTAGRAM_AUTO_UPLOAD", False),
        instagram_share_to_feed=_env_bool("INSTAGRAM_SHARE_TO_FEED", True),
    )
