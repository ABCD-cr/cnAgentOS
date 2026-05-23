import tornado.web
import math
import json
from app.controllers.base import BaseHandler
from app.models.user import UserRepository
from app.models.rbac import RoleRepository, FunctionRepository, PermissionRepository
from app.models.model_engine import ModelEngineRepository
from app.services.model_client import chat_completion, chat_completion_events

class AdminLoginHandler(BaseHandler):
    def get(self):
        # 渲染后台登录页
        self.render("admin/login.html", title="后台管理系统 - 登录", error=None)

    def post(self):
        username = (self.get_body_argument("username", "") or "").strip()
        password = self.get_body_argument("password", "")

        if username == "admin" and password == "admin888":
            self.set_secure_cookie("admin_user", username)
            self.redirect("/admin/users")
        else:
            self.render("admin/login.html", title="后台管理系统 - 登录", error="用户名或密码错误")

class AdminBaseHandler(BaseHandler):
    def get_login_url(self):
        return "/admin/login"

    def get_current_user(self):
        # 后台专用的登录校验
        admin_user = self.get_secure_cookie("admin_user")
        if not admin_user:
            return None
        return admin_user.decode('utf-8')

class AdminIndexHandler(AdminBaseHandler):
    @tornado.web.authenticated
    def get(self):
        # 后台主页，预留
        self.render("admin/index.html", title="后台管理主页")

class UserManagementHandler(AdminBaseHandler):
    @tornado.web.authenticated
    def get(self):
        page = int(self.get_argument("page", 1))
        page_size = 20
        users, total_count = UserRepository.get_all_with_roles(page, page_size)
        total_pages = math.ceil(total_count / page_size) if total_count else 0
        roles = RoleRepository.get_all()
        self.render("admin/users.html",
                    title="用户管理",
                    users=users,
                    roles=roles,
                    page=page,
                    total_pages=total_pages,
                    total_count=total_count)

class UserActionHandler(AdminBaseHandler):
    @tornado.web.authenticated
    def post(self):
        action = self.get_argument("action", "")
        if action == "delete":
            user_id = int(self.get_argument("id"))
            if UserRepository.is_system_user(user_id):
                self.write({"status": "error", "message": "系统用户不可删除"})
                return
            UserRepository.delete_user(user_id)
            self.write({"status": "success"})
        elif action == "batch_delete":
            ids = self.get_body_arguments("ids[]")
            if ids:
                skipped = []
                for uid in ids:
                    if not UserRepository.is_system_user(int(uid)):
                        UserRepository.delete_user(int(uid))
                    else:
                        skipped.append(uid)
                if skipped:
                    self.write({"status": "success", "message": f"已删除，跳过 {len(skipped)} 个系统用户"})
                else:
                    self.write({"status": "success"})
            else:
                self.write({"status": "error", "message": "未选择用户"})
        elif action == "add":
            username = self.get_argument("username")
            password = self.get_argument("password")
            role_id = self.get_argument("role_id", None)
            role_id = int(role_id) if role_id else None
            if UserRepository.create_user(username, password, role_id):
                self.write({"status": "success"})
            else:
                self.write({"status": "error", "message": "创建失败，用户名可能已存在"})
        elif action == "edit":
            user_id = int(self.get_argument("id"))
            if UserRepository.is_system_user(user_id):
                self.write({"status": "error", "message": "系统用户信息不可修改，只能修改密码"})
                return
            username = self.get_argument("username")
            role_id = self.get_argument("role_id", None)
            role_id = int(role_id) if role_id else None
            ok, msg = UserRepository.update_user(user_id, username, role_id)
            self.write({"status": "success" if ok else "error", "message": msg})
        elif action == "change_password":
            user_id = int(self.get_argument("id"))
            new_password = self.get_argument("password")
            if UserRepository.change_password(user_id, new_password):
                self.write({"status": "success", "message": "密码修改成功"})
            else:
                self.write({"status": "error", "message": "密码不能为空"})


class FunctionManagementHandler(AdminBaseHandler):
    @tornado.web.authenticated
    def get(self):
        functions = FunctionRepository.get_all()
        self.render("admin/functions.html",
                    title="功能管理",
                    functions=functions)


class FunctionActionHandler(AdminBaseHandler):
    @tornado.web.authenticated
    def post(self):
        action = self.get_argument("action", "")
        if action == "add":
            name = self.get_argument("name", "").strip()
            url = self.get_argument("url", "").strip()
            icon = self.get_argument("icon", "").strip()
            parent_id = int(self.get_argument("parent_id", 0))
            sort_order = int(self.get_argument("sort_order", 0))
            ok, msg = FunctionRepository.create(name, url, icon, parent_id, sort_order)
            self.write({"status": "success" if ok else "error", "message": msg})
        elif action == "edit":
            func_id = int(self.get_argument("id"))
            name = self.get_argument("name", "").strip()
            url = self.get_argument("url", "").strip()
            icon = self.get_argument("icon", "").strip()
            parent_id = int(self.get_argument("parent_id", 0))
            sort_order = int(self.get_argument("sort_order", 0))
            ok, msg = FunctionRepository.update(func_id, name, url, icon, parent_id, sort_order)
            self.write({"status": "success" if ok else "error", "message": msg})
        elif action == "delete":
            func_id = int(self.get_argument("id"))
            ok, msg = FunctionRepository.delete(func_id)
            self.write({"status": "success" if ok else "error", "message": msg})


class RoleManagementHandler(AdminBaseHandler):
    @tornado.web.authenticated
    def get(self):
        roles = RoleRepository.get_all()
        self.render("admin/roles.html",
                    title="角色管理",
                    roles=roles)


class RoleActionHandler(AdminBaseHandler):
    @tornado.web.authenticated
    def post(self):
        action = self.get_argument("action", "")
        if action == "add":
            name = self.get_argument("name", "").strip()
            desc = self.get_argument("description", "").strip()
            ok, msg = RoleRepository.create(name, desc)
            self.write({"status": "success" if ok else "error", "message": msg})
        elif action == "edit":
            role_id = int(self.get_argument("id"))
            name = self.get_argument("name", "").strip()
            desc = self.get_argument("description", "").strip()
            ok, msg = RoleRepository.update(role_id, name, desc)
            self.write({"status": "success" if ok else "error", "message": msg})
        elif action == "delete":
            role_id = int(self.get_argument("id"))
            ok, msg = RoleRepository.delete(role_id)
            self.write({"status": "success" if ok else "error", "message": msg})


class PermissionManagementHandler(AdminBaseHandler):
    @tornado.web.authenticated
    def get(self):
        roles = RoleRepository.get_all()
        functions = FunctionRepository.get_all_with_children()
        self.render("admin/permissions.html",
                    title="权限管理",
                    roles=roles,
                    functions_json=json.dumps(functions))


class PermissionActionHandler(AdminBaseHandler):
    @tornado.web.authenticated
    def post(self):
        action = self.get_argument("action", "")
        role_id = int(self.get_argument("role_id", 0))
        if action == "get":
            func_ids = PermissionRepository.get_role_function_ids(role_id)
            self.write({"status": "success", "func_ids": list(func_ids)})
        elif action == "assign":
            func_id = int(self.get_argument("func_id", 0))
            ok = PermissionRepository.assign(role_id, func_id)
            self.write({"status": "success" if ok else "error"})
        elif action == "revoke":
            func_id = int(self.get_argument("func_id", 0))
            ok = PermissionRepository.revoke(role_id, func_id)
            self.write({"status": "success" if ok else "error"})
        elif action == "assign_all":
            ok = PermissionRepository.assign_all(role_id)
            self.write({"status": "success" if ok else "error"})
        elif action == "revoke_all":
            ok = PermissionRepository.revoke_all(role_id)
            self.write({"status": "success" if ok else "error"})


class SidebarMenuHandler(AdminBaseHandler):
    @tornado.web.authenticated
    def get(self):
        functions = FunctionRepository.get_all_with_children()
        self.write({"status": "success", "menus": functions})


class ModelEngineManagementHandler(AdminBaseHandler):
    @tornado.web.authenticated
    def get(self):
        page = int(self.get_argument("page", 1))
        page_size = 6
        models, total_count = ModelEngineRepository.get_paginated(page, page_size)
        total_pages = math.ceil(total_count / page_size) if total_count else 0
        global_stats = ModelEngineRepository.get_global_stats()
        usage_ranking = ModelEngineRepository.get_usage_by_model(8)
        max_usage_tokens = 1
        for u in usage_ranking:
            t = u["total_prompt_tokens"] + u["total_completion_tokens"]
            if t > max_usage_tokens:
                max_usage_tokens = t
        recent_logs = ModelEngineRepository.get_recent_usage_logs(12)
        default_model = ModelEngineRepository.get_default()
        default_name = default_model["name"] if default_model else "未设置"
        self.render(
            "admin/models.html",
            title="模型引擎",
            models=models,
            page=page,
            total_pages=total_pages,
            total_count=total_count,
            global_stats=global_stats,
            usage_ranking=usage_ranking,
            max_usage_tokens=max_usage_tokens,
            recent_logs=recent_logs,
            default_model_name=default_name,
        )


class ModelEngineActionHandler(AdminBaseHandler):
    @tornado.web.authenticated
    def post(self):
        action = self.get_argument("action", "")

        if action == "add":
            data = self._parse_model_form()
            data["is_default"] = self.get_argument("is_default", "0") == "1"
            ok, msg, _ = ModelEngineRepository.create(data)
            self.write({"status": "success" if ok else "error", "message": msg})
            return

        if action == "edit":
            model_id = int(self.get_argument("id"))
            data = self._parse_model_form()
            ok, msg = ModelEngineRepository.update(model_id, data)
            self.write({"status": "success" if ok else "error", "message": msg})
            return

        if action == "delete":
            model_id = int(self.get_argument("id"))
            ok, msg = ModelEngineRepository.delete(model_id)
            self.write({"status": "success" if ok else "error", "message": msg})
            return

        if action == "set_default":
            model_id = int(self.get_argument("id"))
            ok, msg = ModelEngineRepository.set_default(model_id)
            self.write({"status": "success" if ok else "error", "message": msg})
            return

        if action == "get":
            model_id = int(self.get_argument("id"))
            row = ModelEngineRepository.get_by_id(model_id)
            if not row:
                self.write({"status": "error", "message": "模型不存在"})
                return
            self.write({"status": "success", "model": row})
            return

        if action == "test":
            model_id = int(self.get_argument("id"))
            message = self.get_argument("message", "")
            engine = ModelEngineRepository.get_by_id_with_key(model_id)
            if not engine:
                self.write({"status": "error", "message": "模型不存在"})
                return
            if not engine.get("is_active"):
                self.write({"status": "error", "message": "该模型已禁用"})
                return
            ok, content, usage = chat_completion(engine, message)
            if ok:
                pt = usage.get("prompt_tokens", 0)
                ct = usage.get("completion_tokens", 0)
                ModelEngineRepository.record_usage(model_id, pt, ct, "chat_test")
                self.write({
                    "status": "success",
                    "content": content,
                    "usage": usage,
                })
            else:
                self.write({"status": "error", "message": content})
            return

        self.write({"status": "error", "message": "未知操作"})

    def _parse_model_form(self) -> dict:
        return {
            "name": self.get_argument("name", ""),
            "provider": self.get_argument("provider", ""),
            "model_code": self.get_argument("model_code", ""),
            "base_url": self.get_argument("base_url", ""),
            "api_key": self.get_argument("api_key", ""),
            "is_active": self.get_argument("is_active", "1") == "1",
            "stream_enabled": self.get_argument("stream_enabled", "0") == "1",
            "reasoning_effort": self.get_argument("reasoning_effort", ""),
            "extra_body": self.get_argument("extra_body", "{}"),
            "system_prompt": self.get_argument("system_prompt", ""),
        }


class ModelEngineStreamTestHandler(AdminBaseHandler):
    """SSE 流式对话测试，供启用 Stream 的模型实时输出。"""

    @tornado.web.authenticated
    def post(self):
        model_id = int(self.get_argument("id", 0))
        message = self.get_argument("message", "")
        engine = ModelEngineRepository.get_by_id_with_key(model_id)
        if not engine:
            self.set_status(404)
            self.write({"status": "error", "message": "模型不存在"})
            return
        if not engine.get("is_active"):
            self.set_status(400)
            self.write({"status": "error", "message": "该模型已禁用"})
            return

        self.set_header("Content-Type", "text/event-stream; charset=utf-8")
        self.set_header("Cache-Control", "no-cache, no-transform")
        self.set_header("Connection", "keep-alive")
        self.set_header("X-Accel-Buffering", "no")

        for event in chat_completion_events(engine, message):
            self.write("data: " + json.dumps(event, ensure_ascii=False) + "\n\n")
            self.flush()
            if event.get("type") == "usage":
                ModelEngineRepository.record_usage(
                    model_id,
                    event.get("prompt_tokens", 0),
                    event.get("completion_tokens", 0),
                    "chat_test",
                )
            if event.get("type") == "error":
                break
        self.finish()
