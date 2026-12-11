"""MySQL 读取（M1-T1.9）：摄取时从 Java 侧同库读取已发布的文章/FAQ 源内容。

SQLAlchemy Core + pymysql；仅读，不写。Java 是 MySQL 的独占写方（方案 §2.1-3 例外仅限
llm_call_log），此处遵循「读源内容」职责。
"""

from __future__ import annotations

from typing import Any
from urllib.parse import quote_plus

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine


def _dsn_to_url(dsn: str) -> str:
    # 配置形如 mysql+pymysql://root:root@localhost:3306/wmcs，密码可能含特殊字符时调用方应预编码
    if dsn.startswith("mysql+pymysql://"):
        return dsn
    if dsn.startswith("mysql://"):
        return "mysql+pymysql://" + dsn[len("mysql://") :]
    return dsn


class KnowledgeRepository:
    def __init__(self, dsn: str, engine: Engine | None = None) -> None:
        self._engine = engine or create_engine(_dsn_to_url(dsn), pool_pre_ping=True, pool_size=5)

    def get_article(self, article_id: int, version_id: int | None = None) -> dict[str, Any] | None:
        """读取文章当前发布版本（或指定版本）；未发布/不存在返回 None。

        返回字段：article_id / version_id / locale / title / content_md / tags / category / status
        """
        with self._engine.connect() as conn:
            if version_id is None:
                row = (
                    conn.execute(
                        text(
                            "SELECT a.id AS article_id, v.id AS version_id, v.locale, v.title,"
                            " v.content_md, a.tags, a.category, a.status"
                            " FROM kb_article a JOIN kb_article_version v"
                            "   ON v.id = a.current_version_id"
                            " WHERE a.id = :id"
                        ),
                        {"id": article_id},
                    )
                    .mappings()
                    .first()
                )
            else:
                row = (
                    conn.execute(
                        text(
                            "SELECT a.id AS article_id, v.id AS version_id, v.locale, v.title,"
                            " v.content_md, a.tags, a.category, a.status"
                            " FROM kb_article a JOIN kb_article_version v ON v.article_id = a.id"
                            " WHERE a.id = :id AND v.id = :vid"
                        ),
                        {"id": article_id, "vid": version_id},
                    )
                    .mappings()
                    .first()
                )
        if row is None:
            return None
        data = dict(row)
        data["content_md"] = data.get("content_md") or ""
        return data

    def list_published_article_versions(self) -> list[dict[str, Any]]:
        """读取全部文章的当前发布版本（供全量重建索引的兜底任务用）。"""
        with self._engine.connect() as conn:
            rows = (
                conn.execute(
                    text(
                        "SELECT a.id AS article_id, v.id AS version_id, v.locale, v.title,"
                        " v.content_md, a.tags, a.category, a.status"
                        " FROM kb_article a"
                        " JOIN kb_article_version v ON v.id = a.current_version_id"
                        " WHERE a.status = 'published'"
                    )
                )
                .mappings()
                .all()
            )
        return [{**dict(r), "content_md": r["content_md"] or ""} for r in rows]

    def get_faq(self, faq_id: int) -> dict[str, Any] | None:
        with self._engine.connect() as conn:
            entry = (
                conn.execute(
                    text("SELECT id, category, status FROM faq_entry WHERE id = :id"),
                    {"id": faq_id},
                )
                .mappings()
                .first()
            )
            if entry is None:
                return None
            variants = (
                conn.execute(
                    text("SELECT locale, question FROM faq_variant WHERE faq_id = :id ORDER BY id"),
                    {"id": faq_id},
                )
                .mappings()
                .all()
            )
            answers = (
                conn.execute(
                    text("SELECT locale, answer_md FROM faq_answer WHERE faq_id = :id ORDER BY id"),
                    {"id": faq_id},
                )
                .mappings()
                .all()
            )
        return {
            "id": entry["id"],
            "category": entry["category"],
            "status": entry["status"],
            "variants": [dict(v) for v in variants],
            "answers": [dict(a) for a in answers],
        }

    def close(self) -> None:
        self._engine.dispose()

    def list_published_faq_ids(self) -> list[int]:
        with self._engine.connect() as conn:
            rows = conn.execute(
                text("SELECT id FROM faq_entry WHERE status = 'published' ORDER BY id")
            ).all()
        return [int(r[0]) for r in rows]


def encode_password(password: str) -> str:
    """DSN 中密码的 URL 编码（组装 settings 时使用）。"""
    return quote_plus(password)
