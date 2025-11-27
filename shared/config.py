"""Configuration management using pydantic-settings.

This module provides centralized configuration management for the entire system,
loading settings from environment variables with validation and type safety.
"""

from typing import Optional
from pathlib import Path
from pydantic import Field, field_validator, HttpUrl
from pydantic_settings import BaseSettings, SettingsConfigDict


class RedisConfig(BaseSettings):
    """Redis connection and queue configuration."""

    host: str = Field(default="localhost", description="Redis host")
    port: int = Field(default=6379, ge=1, le=65535, description="Redis port")
    db: int = Field(default=0, ge=0, le=15, description="Redis database number")
    password: Optional[str] = Field(default=None, description="Redis password")

    # Queue configuration
    queue_name: str = Field(default="retail:detections", description="Redis queue name for detections")
    max_queue_size: int = Field(default=10000, ge=1, description="Maximum queue size")
    message_ttl: int = Field(default=3600, ge=1, description="Message TTL in seconds")

    # Connection pool
    max_connections: int = Field(default=50, ge=1, description="Maximum Redis connections in pool")
    socket_timeout: int = Field(default=5, ge=1, description="Socket timeout in seconds")
    socket_connect_timeout: int = Field(default=5, ge=1, description="Socket connect timeout in seconds")

    model_config = SettingsConfigDict(
        env_prefix="REDIS_",
        case_sensitive=False,
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

    @property
    def url(self) -> str:
        """Construct Redis connection URL.

        Returns:
            Redis URL string (e.g., redis://:password@host:port/db)
        """
        if self.password:
            return f"redis://:{self.password}@{self.host}:{self.port}/{self.db}"
        return f"redis://{self.host}:{self.port}/{self.db}"


class QdrantConfig(BaseSettings):
    """Qdrant vector database configuration."""

    host: str = Field(default="localhost", description="Qdrant host")
    port: int = Field(default=6333, ge=1, le=65535, description="Qdrant REST API port")
    grpc_port: int = Field(default=6334, ge=1, le=65535, description="Qdrant gRPC port")
    api_key: Optional[str] = Field(default=None, description="Qdrant API key (for cloud)")

    # Collection configuration
    collection_name: str = Field(default="product_embeddings", description="Vector collection name")
    vector_size: int = Field(default=512, ge=1, description="CLIP embedding dimension")
    distance_metric: str = Field(default="Cosine", description="Distance metric (Cosine, Euclidean, Dot)")

    # Search configuration
    search_limit: int = Field(default=5, ge=1, le=100, description="Maximum search results")
    similarity_threshold: float = Field(default=0.7, ge=0.0, le=1.0, description="Minimum similarity score")

    model_config = SettingsConfigDict(
        env_prefix="QDRANT_",
        case_sensitive=False,
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

    @property
    def url(self) -> str:
        """Construct Qdrant connection URL.

        Returns:
            Qdrant URL string (e.g., http://localhost:6333)
        """
        return f"http://{self.host}:{self.port}"

    @field_validator("distance_metric")
    @classmethod
    def validate_distance_metric(cls, v: str) -> str:
        """Validate distance metric is supported."""
        allowed = ["Cosine", "Euclidean", "Dot"]
        if v not in allowed:
            raise ValueError(f"Distance metric must be one of {allowed}")
        return v


class ModelConfig(BaseSettings):
    """ML model paths and configuration."""

    # YOLO configuration
    yolo_model_path: Path = Field(
        default=Path("models/yolov8n.pt"),
        description="Path to YOLOv8 model weights"
    )
    yolo_conf_threshold: float = Field(default=0.5, ge=0.0, le=1.0, description="YOLO confidence threshold")
    yolo_iou_threshold: float = Field(default=0.45, ge=0.0, le=1.0, description="YOLO IoU threshold for NMS")
    yolo_device: str = Field(default="cpu", description="Device for YOLO inference (cpu, cuda, mps)")

    # CLIP configuration
    clip_model_name: str = Field(
        default="sentence-transformers/clip-ViT-B-32",
        description="CLIP model name from HuggingFace"
    )
    clip_device: str = Field(default="cpu", description="Device for CLIP inference (cpu, cuda, mps)")
    clip_batch_size: int = Field(default=8, ge=1, description="Batch size for CLIP encoding")

    # Model cache
    model_cache_dir: Path = Field(
        default=Path("models/cache"),
        description="Directory for caching downloaded models"
    )

    model_config = SettingsConfigDict(
        env_prefix="MODEL_",
        case_sensitive=False,
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        protected_namespaces=()
    )

    @field_validator("yolo_model_path", "model_cache_dir")
    @classmethod
    def ensure_path_exists(cls, v: Path) -> Path:
        """Create directory if it doesn't exist."""
        if not v.exists() and v.suffix == "":  # Only create directories, not files
            v.mkdir(parents=True, exist_ok=True)
        return v

    @field_validator("yolo_device", "clip_device")
    @classmethod
    def validate_device(cls, v: str) -> str:
        """Validate device string."""
        allowed = ["cpu", "cuda", "mps"]
        base_device = v.split(":")[0]  # Handle cuda:0, cuda:1, etc.
        if base_device not in allowed:
            raise ValueError(f"Device must be one of {allowed} (got: {v})")
        return v


class VideoConfig(BaseSettings):
    """Video capture and GStreamer configuration."""

    # Video source
    source_type: str = Field(default="camera", description="Video source type (camera, file, rtsp)")
    source_uri: str = Field(default="0", description="Video source URI (device index, file path, RTSP URL)")

    # Video properties
    frame_width: int = Field(default=1280, ge=320, le=3840, description="Frame width")
    frame_height: int = Field(default=720, ge=240, le=2160, description="Frame height")
    fps: int = Field(default=30, ge=1, le=120, description="Frames per second")

    # Processing
    skip_frames: int = Field(default=0, ge=0, description="Number of frames to skip between detections")
    max_objects_per_frame: int = Field(default=50, ge=1, description="Maximum objects to track per frame")

    # GStreamer pipeline
    gstreamer_pipeline: Optional[str] = Field(
        default=None,
        description="Custom GStreamer pipeline string (overrides source_uri)"
    )

    model_config = SettingsConfigDict(
        env_prefix="VIDEO_",
        case_sensitive=False,
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

    @field_validator("source_type")
    @classmethod
    def validate_source_type(cls, v: str) -> str:
        """Validate video source type."""
        allowed = ["camera", "file", "rtsp"]
        if v not in allowed:
            raise ValueError(f"Source type must be one of {allowed}")
        return v


class LLMConfig(BaseSettings):
    """LLM and LangGraph configuration."""

    # LLM provider
    provider: str = Field(default="openai", description="LLM provider (openai, anthropic, azure)")
    api_key: str = Field(default="", description="LLM API key")
    model_name: str = Field(default="gpt-4", description="LLM model name")
    temperature: float = Field(default=0.7, ge=0.0, le=2.0, description="LLM temperature")
    max_tokens: int = Field(default=500, ge=1, le=4096, description="Maximum tokens to generate")

    # LangChain configuration
    langchain_tracing: bool = Field(default=False, description="Enable LangSmith tracing")
    langchain_api_key: Optional[str] = Field(default=None, description="LangSmith API key")

    # Rate limiting
    requests_per_minute: int = Field(default=60, ge=1, description="Rate limit for LLM requests")

    model_config = SettingsConfigDict(
        env_prefix="LLM_",
        case_sensitive=False,
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        protected_namespaces=()
    )

    @field_validator("provider")
    @classmethod
    def validate_provider(cls, v: str) -> str:
        """Validate LLM provider."""
        allowed = ["openai", "anthropic", "azure", "ollama"]
        if v not in allowed:
            raise ValueError(f"Provider must be one of {allowed}")
        return v


class AppConfig(BaseSettings):
    """Main application configuration aggregating all sub-configurations."""

    # Application metadata
    app_name: str = Field(default="Retail Video Analytics", description="Application name")
    environment: str = Field(default="development", description="Environment (development, staging, production)")
    debug: bool = Field(default=False, description="Debug mode")
    log_level: str = Field(default="INFO", description="Logging level")

    # Service configurations
    redis: RedisConfig = Field(default_factory=RedisConfig)
    qdrant: QdrantConfig = Field(default_factory=QdrantConfig)
    model: ModelConfig = Field(default_factory=ModelConfig)
    video: VideoConfig = Field(default_factory=VideoConfig)
    llm: LLMConfig = Field(default_factory=LLMConfig)

    # Data paths
    data_dir: Path = Field(default=Path("data"), description="Base data directory")
    product_catalog_dir: Path = Field(
        default=Path("data/product_catalog"),
        description="Product catalog images directory"
    )
    output_dir: Path = Field(default=Path("data/outputs"), description="Output directory for generated content")

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_nested_delimiter="__",
        case_sensitive=False,
        extra="ignore",
    )

    @field_validator("log_level")
    @classmethod
    def validate_log_level(cls, v: str) -> str:
        """Validate log level."""
        allowed = ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
        v_upper = v.upper()
        if v_upper not in allowed:
            raise ValueError(f"Log level must be one of {allowed}")
        return v_upper

    @field_validator("environment")
    @classmethod
    def validate_environment(cls, v: str) -> str:
        """Validate environment."""
        allowed = ["development", "staging", "production"]
        if v not in allowed:
            raise ValueError(f"Environment must be one of {allowed}")
        return v

    def model_post_init(self, __context) -> None:
        """Create necessary directories after initialization."""
        for path in [self.data_dir, self.product_catalog_dir, self.output_dir, self.model.model_cache_dir]:
            path.mkdir(parents=True, exist_ok=True)


# Global configuration instance
_config: Optional[AppConfig] = None


def get_config() -> AppConfig:
    """Get the global configuration instance (singleton pattern).

    Returns:
        AppConfig instance
    """
    global _config
    if _config is None:
        _config = AppConfig()
    return _config


def reload_config() -> AppConfig:
    """Reload configuration from environment variables.

    Returns:
        New AppConfig instance
    """
    global _config
    _config = AppConfig()
    return _config
