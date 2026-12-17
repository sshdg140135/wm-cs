"""环境变量配置（12-factor）：`.env` 由 pydantic-settings 自动加载（本地开发）。"""

from functools import lru_cache
from urllib.parse import quote_plus

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "wm-cs AI Platform"
    env: str = "dev"
    log_level: str = "INFO"

    # 显式 MYSQL_DSN 优先；留空则用下面五个分片字段拼装（K8s 里密码单独走 Secret，
    # ConfigMap 不支持 $(VAR) 展开，不能把密码写进 DSN 字符串）
    mysql_dsn: str = ""
    mysql_host: str = "localhost"
    mysql_port: int = 3306
    mysql_user: str = "root"
    mysql_password: str = "root"
    mysql_database: str = "wmcs"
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

    @model_validator(mode="after")
    def _assemble_dsn(self) -> "Settings":
        if not self.mysql_dsn:
            self.mysql_dsn = (
                f"mysql+pymysql://{self.mysql_user}:{quote_plus(self.mysql_password)}"
                f"@{self.mysql_host}:{self.mysql_port}/{self.mysql_database}"
            )
        return self

    def new_trace_id(self) -> str:
        import uuid

        return uuid.uuid4().hex


@lru_cache
def get_settings() -> Settings:
    return Settings()
