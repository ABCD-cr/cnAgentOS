import tornado.web
import math
from app.controllers.base import BaseHandler
from app.models.user import UserRepository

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
        # 分页获取用户列表
        page = int(self.get_argument("page", 1))
        page_size = 20
        
        # 模拟获取用户列表和总数（后续需要完善 UserRepository 的分页查询）
        # 这里先实现一个简单的查询
        from app.models.db import get_connection
        with get_connection() as conn:
            total_count = conn.execute("SELECT count(*) as count FROM users").fetchone()["count"]
            offset = (page - 1) * page_size
            users = conn.execute("SELECT * FROM users LIMIT ? OFFSET ?", (page_size, offset)).fetchall()
        
        total_pages = math.ceil(total_count / page_size)
        
        self.render("admin/users.html", 
                    title="用户管理", 
                    users=users, 
                    page=page, 
                    total_pages=total_pages,
                    total_count=total_count)

class UserActionHandler(AdminBaseHandler):
    @tornado.web.authenticated
    def post(self):
        action = self.get_argument("action", "")
        if action == "delete":
            user_id = self.get_argument("id")
            from app.models.db import get_connection
            with get_connection() as conn:
                conn.execute("DELETE FROM users WHERE id = ?", (user_id,))
                conn.commit()
            self.write({"status": "success"})
        elif action == "batch_delete":
            ids = self.get_body_arguments("ids[]")
            if ids:
                from app.models.db import get_connection
                with get_connection() as conn:
                    query = f"DELETE FROM users WHERE id IN ({','.join(['?']*len(ids))})"
                    conn.execute(query, ids)
                    conn.commit()
                self.write({"status": "success"})
            else:
                self.write({"status": "error", "message": "未选择用户"})
        elif action == "add":
            username = self.get_argument("username")
            password = self.get_argument("password")
            if UserRepository.create_user(username, password):
                self.write({"status": "success"})
            else:
                self.write({"status": "error", "message": "创建失败，用户名可能已存在"})
        elif action == "edit":
            user_id = self.get_argument("id")
            username = self.get_argument("username")
            # 简单修改用户名示例
            from app.models.db import get_connection
            try:
                with get_connection() as conn:
                    conn.execute("UPDATE users SET username = ? WHERE id = ?", (username, user_id))
                    conn.commit()
                self.write({"status": "success"})
            except Exception as e:
                self.write({"status": "error", "message": str(e)})
