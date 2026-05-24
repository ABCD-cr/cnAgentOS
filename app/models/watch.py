import json
import sqlite3
import uuid
from urllib.parse import urlparse

from app.models.db import get_connection

class WatchSourceRepository:
    @staticmethod
    def get_all(active_only: bool = False) -> list:
        with get_connection() as conn:
            sql = "SELECT * FROM watch_sources"
            if active_only:
                sql += " WHERE is_active = 1"
            sql += " ORDER BY sort_order ASC, id ASC"
            rows = conn.execute(sql).fetchall()
            return [WatchSourceRepository._row_to_dict(r) for r in rows]

    @staticmethod
    def get_by_id(source_id: int) -> dict | None:
        with get_connection() as conn:
            row = conn.execute(
                "SELECT * FROM watch_sources WHERE id = ?", (source_id,)
            ).fetchone()
            return WatchSourceRepository._row_to_dict(row) if row else None

    @staticmethod
    def _row_to_dict(row) -> dict:
        d = dict(row)
        try:
            d["headers"] = json.loads(d.get("headers_json") or "{}")
        except json.JSONDecodeError:
            d["headers"] = {}
        return d

    @staticmethod
    def create(data: dict) -> tuple[bool, str]:
        ok, msg = WatchSourceRepository._validate(data)
        if not ok:
            return False, msg
        try:
            with get_connection() as conn:
                conn.execute(
                    """INSERT INTO watch_sources(
                        name, description, url_template, headers_json, parser_type,
                        page_step, allowed_host, is_active, sort_order
                    ) VALUES(?,?,?,?,?,?,?,?,?)""",
                    (
                        data["name"].strip(),
                        (data.get("description") or "").strip(),
                        data["url_template"].strip(),
                        json.dumps(data.get("headers") or {}, ensure_ascii=False),
                        data.get("parser_type") or "baidu_news",
                        int(data.get("page_step") or 10),
                        data.get("allowed_host", "").strip(),
                        1 if data.get("is_active", True) else 0,
                        int(data.get("sort_order") or 0),
                    ),
                )
                conn.commit()
            return True, "创建成功"
        except Exception as e:
            return False, str(e)

    @staticmethod
    def update(source_id: int, data: dict) -> tuple[bool, str]:
        if not WatchSourceRepository.get_by_id(source_id):
            return False, "数据源不存在"
        ok, msg = WatchSourceRepository._validate(data)
        if not ok:
            return False, msg
        try:
            with get_connection() as conn:
                conn.execute(
                    """UPDATE watch_sources SET
                        name=?, description=?, url_template=?, headers_json=?,
                        parser_type=?, page_step=?, allowed_host=?, is_active=?,
                        sort_order=?, update_at=datetime('now')
                       WHERE id=?""",
                    (
                        data["name"].strip(),
                        (data.get("description") or "").strip(),
                        data["url_template"].strip(),
                        json.dumps(data.get("headers") or {}, ensure_ascii=False),
                        data.get("parser_type") or "baidu_news",
                        int(data.get("page_step") or 10),
                        data.get("allowed_host", "").strip(),
                        1 if data.get("is_active", True) else 0,
                        int(data.get("sort_order") or 0),
                        source_id,
                    ),
                )
                conn.commit()
            return True, "更新成功"
        except Exception as e:
            return False, str(e)

    @staticmethod
    def delete(source_id: int) -> tuple[bool, str]:
        with get_connection() as conn:
            conn.execute("DELETE FROM watch_collected_data WHERE source_id = ?", (source_id,))
            conn.execute("DELETE FROM watch_sources WHERE id = ?", (source_id,))
            conn.commit()
        return True, "删除成功"

    @staticmethod
    def _validate(data: dict) -> tuple[bool, str]:
        name = (data.get("name") or "").strip()
        tpl = (data.get("url_template") or "").strip()
        if not name:
            return False, "名称不能为空"
        if not tpl:
            return False, "URL 模板不能为空"
        if "{keyword}" not in tpl and "{关键字}" not in tpl:
            return False, "URL 模板需包含 {keyword} 或 {关键字}"
        if "{page}" not in tpl and "{页码}" not in tpl:
            return False, "URL 模板需包含 {page} 或 {页码}"
        host = (data.get("allowed_host") or "").strip()
        if not host:
            try:
                sample = tpl.replace("{keyword}", "test").replace("{关键字}", "test")
                sample = sample.replace("{page}", "0").replace("{页码}", "0")
                host = urlparse(sample).hostname or ""
            except Exception:
                host = ""
            data["allowed_host"] = host
        if not data.get("allowed_host"):
            return False, "无法解析允许访问的主机名"
        return True, ""


class WatchDataRepository:
    @staticmethod
    def insert_batch(items: list[dict]) -> int:
        if not items:
            return 0
        with get_connection() as conn:
            conn.executemany(
                """INSERT INTO watch_collected_data(
                    source_id, source_name, keyword, title, url, summary,
                    page_offset, batch_id
                ) VALUES(?,?,?,?,?,?,?,?)""",
                [
                    (
                        it["source_id"],
                        it["source_name"],
                        it["keyword"],
                        it["title"],
                        it["url"],
                        it.get("summary") or "",
                        it.get("page_offset", 0),
                        it.get("batch_id") or "",
                    )
                    for it in items
                ],
            )
            conn.commit()
        return len(items)

    @staticmethod
    def get_paginated(page: int = 1, page_size: int = 20, keyword: str = "") -> tuple[list, int]:
        with get_connection() as conn:
            where = ""
            params: list = []
            if keyword:
                where = " WHERE keyword LIKE ? OR title LIKE ? OR summary LIKE ?"
                kw = f"%{keyword}%"
                params = [kw, kw, kw]
            total = conn.execute(
                f"SELECT count(*) as cnt FROM watch_collected_data{where}", params
            ).fetchone()["cnt"]
            offset = (page - 1) * page_size
            rows = conn.execute(
                f"""SELECT * FROM watch_collected_data{where}
                    ORDER BY id DESC LIMIT ? OFFSET ?""",
                params + [page_size, offset],
            ).fetchall()
            return [dict(r) for r in rows], total

    @staticmethod
    def delete_by_id(data_id: int) -> bool:
        with get_connection() as conn:
            conn.execute("DELETE FROM watch_collected_data WHERE id = ?", (data_id,))
            conn.commit()
        return True

    @staticmethod
    def delete_by_ids(ids: list[int]) -> int:
        if not ids:
            return 0
        with get_connection() as conn:
            placeholders = ",".join("?" * len(ids))
            cur = conn.execute(
                f"DELETE FROM watch_collected_data WHERE id IN ({placeholders})", ids
            )
            conn.commit()
            return cur.rowcount

    @staticmethod
    def new_batch_id() -> str:
        return uuid.uuid4().hex[:16]
