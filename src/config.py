from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import AliasChoices, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # App
    app_name: str = "AI20K Agent"
    app_env: Literal["development", "production", "test"] = "development"
    app_port: int = Field(default=8000, ge=1, le=65535)
    app_host: str = "0.0.0.0"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    # Số ký tự tối đa của request/response body ghi vào log mỗi request; 0 = không log body
    request_log_body_limit: int = Field(default=2000, ge=0, le=100_000)
    # Chỉ tin X-Forwarded-For khi request đến từ proxy trong các dải này (Next/Caddy trong mạng nội bộ)
    trusted_proxy_cidrs: str = "127.0.0.1/32,::1/128,10.0.0.0/8,172.16.0.0/12,192.168.0.0/16"
    # Tài khoản test (showcase): tổng token LLM tối đa mỗi IP trong 24 giờ gần nhất; 0 = không giới hạn
    showcase_ip_daily_tokens: int = Field(default=200_000, ge=0)
    cors_origins: str = "http://localhost:3000"

    # Stripe keys stay in the backend; Checkout uses server-side plan prices.
    stripe_secret_key: str = Field(default="", validation_alias=AliasChoices("STRIPE_SECRET_KEY", "STRIPE_API_KEY"))
    stripe_webhook_secret: str = ""
    stripe_return_url: str = "http://localhost:3000/cong-ty/goi-dich-vu"

    # LLM
    openai_api_key: str = ""
    model_name: str = "gpt-4.1-mini"
    llm_temperature: float = Field(default=0.7, ge=0.0, le=2.0)

    # Langfuse: observability & tracing cho các luồng AI
    langfuse_tracing: bool = Field(default=True, validation_alias=AliasChoices("LANGFUSE_TRACING", "LANGFUSE_ENABLE"))
    langfuse_public_key: str = Field(default="", validation_alias=AliasChoices("LANGFUSE_PUBLIC_KEY"))
    langfuse_secret_key: str = Field(default="", validation_alias=AliasChoices("LANGFUSE_SECRET_KEY"))
    langfuse_host: str = Field(default="https://cloud.langfuse.com", validation_alias=AliasChoices("LANGFUSE_HOST", "LANGFUSE_BASE_URL", "LANGFUSE_BASEURL"))

    # Database
    database_url: str = "sqlite:///./data/app.db"

    # Auth: người tự đăng ký vào tenant này với vai trò trainee (không nhận tenant/role từ request).
    auth_default_tenant: str = "DEMO"
    auth_session_hours: int = Field(default=8, ge=1, le=720)
    auth_login_max_failures: int = Field(default=5, ge=3, le=20)
    auth_login_lock_minutes: int = Field(default=15, ge=1, le=60)

    # RAG and tenant-bound fact-check
    embedding_model: str = "text-embedding-3-small"
    gemini_model: str = "gemini-3.5-flash-lite"
    fact_check_api_keys: dict[str, str] = Field(default_factory=dict)

    @field_validator("fact_check_api_keys")
    @classmethod
    def validate_fact_check_api_keys(cls, keys: dict[str, str]) -> dict[str, str]:
        if any(not tenant.strip() or len(key) < 32 for tenant, key in keys.items()):
            raise ValueError("FACT_CHECK_API_KEYS requires tenant IDs and keys of at least 32 characters")
        if len(set(keys.values())) != len(keys):
            raise ValueError("FACT_CHECK_API_KEYS must use a different key for each tenant")
        return keys

    # Vector Store
    chroma_persist_dir: str = "./data/chroma"

    # Object storage MinIO cho mọi file tải lên (tài liệu, file gốc, ghi âm). Mặc định khớp service
    # `minio` trong docker-compose.yml cho môi trường dev; production phải đặt khoá riêng.
    minio_endpoint: str = "127.0.0.1:9000"  # host:port, không kèm http://
    minio_access_key: str = "dealmind"
    minio_secret_key: str = "dealmind_dev_secret"
    minio_bucket: str = "dealmind"
    minio_secure: bool = False  # true khi MinIO/S3 chạy HTTPS
    minio_region: str = ""

    # Turn pipeline — Audio (để trống ffmpeg_binary: dùng ffmpeg trên PATH, không có thì dùng bản của imageio-ffmpeg)
    ffmpeg_binary: str = ""
    ffmpeg_timeout_s: float = Field(default=30.0, gt=0)
    max_audio_mb: float = Field(default=20.0, gt=0)
    audio_min_level_dbfs: float = -45.0
    audio_max_clipping_ratio: float = Field(default=0.01, ge=0.0, le=1.0)
    audio_min_snr_db: float = 10.0

    # Turn pipeline — Silero VAD
    vad_threshold: float = Field(default=0.5, ge=0.0, le=1.0)
    vad_min_speech_ms: int = Field(default=250, ge=0)
    vad_min_silence_ms: int = Field(default=100, ge=0)
    vad_speech_pad_ms: int = Field(default=30, ge=0)
    vad_torch_threads: int = Field(default=1, ge=1)
    min_pause_ms: int = Field(default=1000, ge=0)

    # Turn pipeline — ASR (tên provider đăng ký trong src/services/asr.py)
    asr_primary: str = "mock"
    asr_secondary: str = ""

    # Speech-to-Text ElevenLabs Scribe (src/services/elevenlabs_stt.py): cloud, tính tiền theo giờ audio
    elevenlabs_api_key: str = ""  # khoá cần quyền «Speech to Text»
    elevenlabs_stt_model: str = "scribe_v2"
    elevenlabs_timeout_s: float = Field(default=60.0, gt=0)

    # Camera phòng gọi: Face Landmarker (MediaPipe) chạy trên CPU server SAU cuộc gọi — src/services/vision_processor.py
    vision_model_path: str = str(Path(__file__).resolve().parents[1] / "models" / "face_landmarker.task")

    # Đọc câu khách thành tiếng (src/services/tts.py). auto = ElevenLabs khi có ELEVENLABS_API_KEY — giọng đổi
    # sắc thái theo cảm xúc của khách ở từng lượt; không có thì OpenAI, rồi Gemini.
    tts_provider: Literal["auto", "elevenlabs", "openai", "gemini"] = "auto"
    # Khoá ElevenLabs cần thêm quyền «Text to Speech». Flash v2.5 đọc tiếng Việt, độ trễ thấp; eleven_v3 biểu cảm
    # hơn nhưng chậm. Multilingual v2 (mặc định của API ElevenLabs) không đọc tiếng Việt.
    elevenlabs_tts_model: str = "eleven_flash_v2_5"
    # Giọng khi chân dung không nhận ra tính cách (có tính cách thì theo tts.PERSONA_VOICES). Mặc định Sarah / Brian;
    # George (mặc định cũ) đọc tiếng Việt chậm gấp đôi. Giọng Voice Library cần gói ElevenLabs trả phí.
    elevenlabs_voice_female: str = "EXAVITQu4vr4xnSDxMaL"
    elevenlabs_voice_male: str = "nPczCjzI2devNBz1zQrb"
    # Ghi đè giọng theo tính cách (tts.PERSONA_VOICES), ví dụ giọng tiếng Việt trong Voice Library:
    # ELEVENLABS_PERSONA_VOICES={"nong_tinh": ["<voice nữ>", "<voice nam>"], "lon_tuoi": [...]}
    elevenlabs_persona_voices: dict[Literal["nong_tinh", "de_dat", "phan_tich", "ca_tin", "lon_tuoi"],
                                    tuple[str, str]] = Field(default_factory=dict)
    tts_model: str = "gemini-2.5-flash-preview-tts"
    tts_voice_female: str = "Kore"
    tts_voice_male: str = "Charon"
    openai_tts_model: str = "tts-1"
    openai_tts_voice_female: str = "nova"
    openai_tts_voice_male: str = "alloy"

    # Agent kịch bản — nhà cung cấp LLM: openai, hoặc gemini (có hạn mức miễn phí).
    # Gemini gọi qua endpoint tương thích OpenAI nên code gọi model không đổi.
    llm_provider: Literal["gemini", "openai"] = "openai"
    # Dòng GPT-5.x suy nghĩ trước khi trả lời, token suy nghĩ tính tiền như output.
    # Để trống: trích claim / dựng cây dùng "low", các vai chạy trong phiên luyện dùng "none" (nhanh, rẻ).
    openai_reasoning_effort: str = ""
    # Ghi đè model từng vai; để trống thì dùng mặc định của nhà cung cấp (src/scenario/llm_client.py)
    scenario_extract_model: str = ""
    scenario_build_model: str = ""
    scenario_grader_model: str = ""
    scenario_customer_model: str = ""
    scenario_router_model: str = ""
    gemini_api_key: str = Field(default="", validation_alias=AliasChoices("GEMINI_API_KEY", "GOOGLE_API_KEY", "GEMENI_API_KEY"))
    gemini_base_url: str = "https://generativelanguage.googleapis.com/v1beta/openai/"
    gemini_reasoning_effort: str = "minimal"  # để trống thì không gửi, model tự quyết mức suy nghĩ
    gemini_fallback_model: str = "gemini-3.1-flash-lite"  # model chính quá tải (503) thì gọi model này

    scenario_max_repairs: int = Field(default=2, ge=0, le=5)  # số vòng tự sửa cây sau lần sinh đầu
    scenario_max_turns: int = Field(default=14, ge=2, le=60)  # số lượt tối đa của một phiên luyện
    scenario_chunk_chars: int = Field(default=3500, ge=500)  # độ dài mỗi phần tài liệu khi trích claim


@lru_cache
def get_settings() -> Settings:
    return Settings()
