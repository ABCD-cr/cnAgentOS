import json
import math

import tornado.web

from app.controllers.admin import AdminBaseHandler
from app.models.watch import WatchSourceRepository, WatchDataRepository
from app.services.watch_scraper import run_collection, DEFAULT_BAIDU_HEADERS


class WatchSourceManagementHandler(AdminBaseHandler):
    @tornado.web.authenticated
    def get(self):
        sources = WatchSourceRepository.get_all()
        self.render(
            "admin/watch_sources.html",
            title="瞭望数据源",
            sources=sources,
            default_headers_json=json.dumps(DEFAULT_BAIDU_HEADERS, ensure_ascii=False, indent=2),
        )


class WatchSourceActionHandler(AdminBaseHandler):
    @tornado.web.authenticated
    def post(self):
        action = self.get_argument("action", "")
        if action == "add":
            data = self._parse_source()
            ok, msg = WatchSourceRepository.create(data)
            self.write({"status": "success" if ok else "error", "message": msg})
            return
        if action == "edit":
            sid = int(self.get_argument("id"))
            data = self._parse_source()
            ok, msg = WatchSourceRepository.update(sid, data)
            self.write({"status": "success" if ok else "error", "message": msg})
            return
        if action == "delete":
            sid = int(self.get_argument("id"))
            ok, msg = WatchSourceRepository.delete(sid)
            self.write({"status": "success" if ok else "error", "message": msg})
            return
        if action == "get":
            sid = int(self.get_argument("id"))
            row = WatchSourceRepository.get_by_id(sid)
            if not row:
                self.write({"status": "error", "message": "不存在"})
                return
            row["headers_json"] = json.dumps(row.get("headers") or {}, ensure_ascii=False, indent=2)
            self.write({"status": "success", "source": row})
            return
        self.write({"status": "error", "message": "未知操作"})

    def _parse_source(self) -> dict:
        headers_raw = self.get_argument("headers_json", "{}")
        try:
            headers = json.loads(headers_raw) if headers_raw.strip() else {}
        except json.JSONDecodeError:
            headers = {}
        return {
            "name": self.get_argument("name", ""),
            "description": self.get_argument("description", ""),
            "url_template": self.get_argument("url_template", ""),
            "headers": headers,
            "parser_type": self.get_argument("parser_type", "baidu_news"),
            "page_step": int(self.get_argument("page_step", 10) or 10),
            "allowed_host": self.get_argument("allowed_host", ""),
            "is_active": self.get_argument("is_active", "1") == "1",
            "sort_order": int(self.get_argument("sort_order", 0) or 0),
        }


class WatchCollectHandler(AdminBaseHandler):
    @tornado.web.authenticated
    def get(self):
        sources = WatchSourceRepository.get_all(active_only=True)
        self.render(
            "admin/watch_collect.html",
            title="瞭望采集",
            sources=sources,
        )


class WatchCollectActionHandler(AdminBaseHandler):
    @tornado.web.authenticated
    def post(self):
        keyword = self.get_argument("keyword", "")
        source_ids = [int(x) for x in self.get_body_arguments("source_ids[]") if x]
        page_count = int(self.get_argument("page_count", 1) or 1)
        items_per_page = int(self.get_argument("items_per_page", 10) or 10)
        page_count = max(1, min(page_count, 20))
        items_per_page = max(1, min(items_per_page, 50))
        result = run_collection(keyword, source_ids, page_count, items_per_page)
        self.write(result)


class WarehouseHandler(AdminBaseHandler):
    @tornado.web.authenticated
    def get(self):
        page = int(self.get_argument("page", 1))
        q = self.get_argument("q", "").strip()
        page_size = 20
        rows, total = WatchDataRepository.get_paginated(page, page_size, q)
        total_pages = math.ceil(total / page_size) if total else 0
        self.render(
            "admin/warehouse.html",
            title="数据仓库",
            rows=rows,
            page=page,
            total_pages=total_pages,
            total_count=total,
            q=q,
        )


class WarehouseActionHandler(AdminBaseHandler):
    @tornado.web.authenticated
    def post(self):
        action = self.get_argument("action", "")
        if action == "delete":
            WatchDataRepository.delete_by_id(int(self.get_argument("id")))
            self.write({"status": "success"})
            return
        if action == "batch_delete":
            ids = [int(x) for x in self.get_body_arguments("ids[]") if x]
            n = WatchDataRepository.delete_by_ids(ids)
            self.write({"status": "success", "message": f"已删除 {n} 条"})
            return
        self.write({"status": "error", "message": "未知操作"})
