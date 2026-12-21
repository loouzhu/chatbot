import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

# 该文件用于读取和校验环境变量
# load_dotenv(Path(__file__).resolve().parents[2] / ".env")
load_dotenv(Path(__file__).resolve().parents[2] / "local.env", override=True)


@dataclass(frozen=True)
class Settings:
    DEEPSEEK_API_KEY: str
    DEEPSEEK_API_URL: str
    DEEPSEEK_MODEL: str
    DATABASE_URL: str
    ALIBABA_CLOUD_ACCESS_KEY_ID: str
    ALIBABA_CLOUD_ACCESS_KEY_SECRET: str
    ALIYUN_DM_ACCOUNT: str
    ALIYUN_DM_ENDPOINT: str
    ALIYUN_OSS_EN_ENDPOINT: str
    ALIYUN_OSS_IN_ENDPOINT: str
    ALIYUN_OSS_BUCKET_NAME: str
    ALIYUN_CLOUD_EMBEDDING_API_KEY: str
    ALIYUN_CLOUD_EMBEDDING_BASE_URL: str
    QDRANT_CLUSTER_ENDPOINT: str
    QDRANT_API_KEY: str
    REDIS_HOST: str
    REDIS_PORT: int
    FRONTEND_ORIGIN: str
    DEEPSEEK_CONTEXT_WINDOW: int
    DEEPSEEK_MAX_OUTPUT_LEN: int


def get_settings() -> Settings:
    return Settings(
        DEEPSEEK_API_KEY=os.getenv("DEEPSEEK_API_KEY", "").strip(),
        DEEPSEEK_API_URL=(
            os.getenv("DEEPSEEK_API_URL") or os.getenv("DEEPSEEK_BASE_URL", "")
        ).strip(),
        DEEPSEEK_MODEL=os.getenv("DEEPSEEK_MODEL", "deepseek-chat").strip(),
        DEEPSEEK_CONTEXT_WINDOW=int(os.getenv("DEEPSEEK_CONTEXT_WINDOW", "1000000")),
        DEEPSEEK_MAX_OUTPUT_LEN=int(os.getenv("DEEPSEEK_MAX_OUTPUT_LEN", "384000")),
        DATABASE_URL=os.getenv("DATABASE_URL", "").strip(),
        ALIBABA_CLOUD_ACCESS_KEY_ID=os.getenv(
            "ALIBABA_CLOUD_ACCESS_KEY_ID", ""
        ).strip(),
        ALIBABA_CLOUD_ACCESS_KEY_SECRET=os.getenv(
            "ALIBABA_CLOUD_ACCESS_KEY_SECRET", ""
        ).strip(),
        ALIYUN_DM_ACCOUNT=os.getenv("ALIYUN_DM_ACCOUNT", "").strip(),
        ALIYUN_DM_ENDPOINT=os.getenv("ALIYUN_DM_ENDPOINT", "").strip(),
        ALIYUN_OSS_EN_ENDPOINT=os.getenv("ALIYUN_OSS_EN_ENDPOINT", "").strip(),
        ALIYUN_OSS_IN_ENDPOINT=os.getenv("ALIYUN_OSS_IN_ENDPOINT", "").strip(),
        ALIYUN_OSS_BUCKET_NAME=os.getenv("ALIYUN_OSS_BUCKET_NAME", "").strip(),
        ALIYUN_CLOUD_EMBEDDING_API_KEY=os.getenv(
            "ALIYUN_CLOUD_EMBEDDING_API_KEY", ""
        ).strip(),
        ALIYUN_CLOUD_EMBEDDING_BASE_URL=os.getenv(
            "ALIYUN_CLOUD_EMBEDDING_BASE_URL", ""
        ).strip(),
        QDRANT_CLUSTER_ENDPOINT=os.getenv("QDRANT_CLUSTER_ENDPOINT", "").strip(),
        QDRANT_API_KEY=os.getenv("QDRANT_API_KEY", "").strip(),
        REDIS_HOST=os.getenv("REDIS_HOST", "localhost").strip(),
        REDIS_PORT=int(os.getenv("REDIS_PORT", "6379")),
        # REDIS_PASSWORD=os.getenv("REDIS_PASSWORD", "").strip(),
        FRONTEND_ORIGIN=os.getenv("FRONTEND_ORIGIN", "http://localhost:5173").strip(),
    )


settings = get_settings()
