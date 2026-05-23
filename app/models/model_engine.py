import json
import sqlite3
from app.models.db import get_connection

_MASKED_KEY = "********"


class ModelEngineRepository:
    @staticmethod
    def _mask_key(row: dict) -> dict:
        d = dict(row)
        if d.get("api_key"):
            d["api_key_masked"] = _MASKED_KEY
            d["has_api_key"] = True
        else:
            d["api_key_masked"] = ""
            d["has_api_key"] = False
        d.pop("api_key", None)
        return d

    @staticmethod
    def get_by_id(model_id: int, include_key: bool = False) -> dict | None:
        with get_connection() as conn:
            row = conn.execute(
                "SELECT * FROM model_engines WHERE id = ?", (model_id,)
            ).fetchone()
            if not row:
                return None
            d = dict(row)
            return d if include_key else ModelEngineRepository._mask_key(d)

    @staticmethod
    def get_by_id_with_key(model_id: int) -> dict | None:
        return ModelEngineRepository.get_by_id(model_id, include_key=True)

    @staticmethod
    def get_paginated(page: int = 1, page_size: int = 6) -> tuple[list, int]:
        with get_connection() as conn:
            total = conn.execute("SELECT count(*) as cnt FROM model_engines").fetchone()["cnt"]
            offset = (page - 1) * page_size
            rows = conn.execute(
                """SELECT * FROM model_engines
                   ORDER BY is_default DESC, id DESC
                   LIMIT ? OFFSET ?""",
                (page_size, offset),
            ).fetchall()
            return [ModelEngineRepository._mask_key(dict(r)) for r in rows], total

    @staticmethod
    def get_default() -> dict | None:
        with get_connection() as conn:
            row = conn.execute(
                "SELECT * FROM model_engines WHERE is_default = 1 AND is_active = 1 LIMIT 1"
            ).fetchone()
            return dict(row) if row else None

    @staticmethod
    def get_global_stats() -> dict:
        with get_connection() as conn:
            row = conn.execute(
                """SELECT
                    COALESCE(SUM(total_prompt_tokens), 0) as prompt_tokens,
                    COALESCE(SUM(total_completion_tokens), 0) as completion_tokens,
                    COALESCE(SUM(total_requests), 0) as total_requests,
                    COUNT(*) as model_count
                   FROM model_engines"""
            ).fetchone()
            return dict(row)

    @staticmethod
    def get_usage_by_model(limit: int = 10) -> list:
        with get_connection() as conn:
            rows = conn.execute(
                """SELECT m.id, m.name, m.total_prompt_tokens, m.total_completion_tokens,
                          m.total_requests, m.is_default
                   FROM model_engines m
                   ORDER BY (m.total_prompt_tokens + m.total_completion_tokens) DESC
                   LIMIT ?""",
                (limit,),
            ).fetchall()
            return [dict(r) for r in rows]

    @staticmethod
    def create(data: dict) -> tuple[bool, str, int | None]:
        if not data.get("name") or not data.get("model_code"):
            return False, "名称与模型标识不能为空", None
        if not data.get("base_url"):
            return False, "Base URL 不能为空", None
        if not data.get("api_key"):
            return False, "API Key 不能为空", None
        try:
            with get_connection() as conn:
                cur = conn.execute(
                    """INSERT INTO model_engines(
                        name, provider, model_code, base_url, api_key,
                        is_default, is_active, stream_enabled,
                        reasoning_effort, extra_body, system_prompt
                    ) VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                    (
                        data["name"].strip(),
                        (data.get("provider") or "").strip(),
                        data["model_code"].strip(),
                        data["base_url"].strip().rstrip("/"),
                        data["api_key"].strip(),
                        1 if data.get("is_default") else 0,
                        1 if data.get("is_active", True) else 0,
                        1 if data.get("stream_enabled") else 0,
                        (data.get("reasoning_effort") or "").strip(),
                        data.get("extra_body") or "{}",
                        (data.get("system_prompt") or "You are a helpful assistant").strip(),
                    ),
                )
                model_id = cur.lastrowid
                if data.get("is_default"):
                    ModelEngineRepository._clear_default(conn, except_id=model_id)
                conn.commit()
            return True, "创建成功", model_id
        except Exception as e:
            return False, str(e), None

    @staticmethod
    def update(model_id: int, data: dict) -> tuple[bool, str]:
        row = ModelEngineRepository.get_by_id_with_key(model_id)
        if not row:
            return False, "模型不存在"
        api_key = data.get("api_key", "").strip()
        if not api_key or api_key == _MASKED_KEY:
            api_key = row["api_key"]
        try:
            with get_connection() as conn:
                conn.execute(
                    """UPDATE model_engines SET
                        name=?, provider=?, model_code=?, base_url=?, api_key=?,
                        is_active=?, stream_enabled=?, reasoning_effort=?,
                        extra_body=?, system_prompt=?, update_at=datetime('now')
                       WHERE id=?""",
                    (
                        data["name"].strip(),
                        (data.get("provider") or "").strip(),
                        data["model_code"].strip(),
                        data["base_url"].strip().rstrip("/"),
                        api_key,
                        1 if data.get("is_active", True) else 0,
                        1 if data.get("stream_enabled") else 0,
                        (data.get("reasoning_effort") or "").strip(),
                        data.get("extra_body") or "{}",
                        (data.get("system_prompt") or "You are a helpful assistant").strip(),
                        model_id,
                    ),
                )
                conn.commit()
            return True, "更新成功"
        except Exception as e:
            return False, str(e)

    @staticmethod
    def delete(model_id: int) -> tuple[bool, str]:
        with get_connection() as conn:
            row = conn.execute(
                "SELECT is_default FROM model_engines WHERE id = ?", (model_id,)
            ).fetchone()
            if not row:
                return False, "模型不存在"
            conn.execute("DELETE FROM model_usage_logs WHERE model_engine_id = ?", (model_id,))
            conn.execute("DELETE FROM model_engines WHERE id = ?", (model_id,))
            conn.commit()
        return True, "删除成功"

    @staticmethod
    def set_default(model_id: int) -> tuple[bool, str]:
        row = ModelEngineRepository.get_by_id_with_key(model_id)
        if not row:
            return False, "模型不存在"
        if not row.get("is_active"):
            return False, "请先启用该模型再设为系统默认"
        with get_connection() as conn:
            ModelEngineRepository._clear_default(conn)
            conn.execute(
                "UPDATE model_engines SET is_default = 1, update_at=datetime('now') WHERE id = ?",
                (model_id,),
            )
            conn.commit()
        return True, "已设为系统默认模型"

    @staticmethod
    def _clear_default(conn, except_id: int | None = None):
        if except_id:
            conn.execute(
                "UPDATE model_engines SET is_default = 0 WHERE id != ?", (except_id,)
            )
        else:
            conn.execute("UPDATE model_engines SET is_default = 0")

    @staticmethod
    def record_usage(model_id: int, prompt_tokens: int, completion_tokens: int, source: str = "chat_test"):
        total = prompt_tokens + completion_tokens
        with get_connection() as conn:
            conn.execute(
                """INSERT INTO model_usage_logs(
                    model_engine_id, prompt_tokens, completion_tokens, total_tokens, source
                ) VALUES(?,?,?,?,?)""",
                (model_id, prompt_tokens, completion_tokens, total, source),
            )
            conn.execute(
                """UPDATE model_engines SET
                    total_prompt_tokens = total_prompt_tokens + ?,
                    total_completion_tokens = total_completion_tokens + ?,
                    total_requests = total_requests + 1,
                    update_at = datetime('now')
                   WHERE id = ?""",
                (prompt_tokens, completion_tokens, model_id),
            )
            conn.commit()

    @staticmethod
    def get_recent_usage_logs(limit: int = 20) -> list:
        with get_connection() as conn:
            rows = conn.execute(
                """SELECT l.*, m.name as model_name
                   FROM model_usage_logs l
                   JOIN model_engines m ON m.id = l.model_engine_id
                   ORDER BY l.id DESC LIMIT ?""",
                (limit,),
            ).fetchall()
            return [dict(r) for r in rows]
