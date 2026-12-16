"""环境变量配置（12-factor）：`.env` 由 pydantic-settings 自动加载（本地开发）。"""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "wm-cs AI Platform"
    env: str = "dev"
    log_level: str = "INFO"

    mysql_dsn: str = "mysql+pymysql://root:root@localhost:3306/wmcs"
    redis_url: str = "redis://localhost:6379/0"
    es_url: str = "http://localhost:9200"
    rocketmq_namesrv: str = "localhost:9876"

    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    openai_model_small: str = "gpt-4.1-mini"
    openai_model_medium: str = "gpt-4.1"
    openai_model_large: str = "gpt-4.1"
    openai_model_fallback: str = "gpt-4.1-mini"

    aliyun_access_key_id: str = ""
    aliyun_access_key_secret: str = ""
    aliyun_embedding_model: str = "text-embedding-v4"
    aliyun_rerank_model: str = "qwen3.7-text-rerank"

    # DashScope 原生 API：api key 鉴权（Bearer）；base_url 含地域端点
    dashscope_api_key: str = ""
    dashscope_base_url: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    embedding_dims: int = 1024
    # dashscope（生产默认）| dev（无 key 联调用的确定性伪向量，禁止用于生产）
    embedding_provider: str = "dashscope"

    internal_token: str = "dev-internal-token"
    java_base_url: str = "http://localhost:8080"

    def new_trace_id(self) -> str:
        import uuid

        return uuid.uuid4().hex


@lru_cache
def get_settings() -> Settings:
    return Settings()
