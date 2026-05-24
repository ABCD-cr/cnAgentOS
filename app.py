# 程序的主入口
# 承担服务器容器+程序作用
# 服务器容器：提供http容器服务，程序放置于该容器中运行
# 程序：本体-智能瞭望与智能问数系统 B/s架构
import os
import tornado.ioloop
import tornado.web
from tornado.httpserver import HTTPServer

# 取消BaseHandler导入注释（PrivateHandler需要继承它）
from app.controllers.base import BaseHandler
#引入auth - controller层
from app.controllers.auth import LoginHandler
from app.controllers.auth import LogoutHandler
from app.controllers.home import IndexHandler
from app.controllers.admin import AdminLoginHandler, AdminIndexHandler, UserManagementHandler, UserActionHandler
from app.controllers.admin import FunctionManagementHandler, RoleManagementHandler, PermissionManagementHandler
from app.controllers.admin import FunctionActionHandler, RoleActionHandler, PermissionActionHandler
from app.controllers.admin import SidebarMenuHandler
from app.controllers.admin import ModelEngineManagementHandler, ModelEngineActionHandler
from app.controllers.admin import ModelEngineStreamTestHandler
from app.controllers.watch import (
    WatchSourceManagementHandler,
    WatchSourceActionHandler,
    WatchCollectHandler,
    WatchCollectActionHandler,
    WarehouseHandler,
    WarehouseActionHandler,
)
#引入db - model层
from app.models.rbac import RoleRepository
from app.models.db import init_db, init_seed_data
from app.models.user import UserRepository


# 取消HealthHandler注释（解决/abc、/等路径404）
class HealthHandler(tornado.web.RequestHandler):
    def get(self):
        self.write({"status":"ok"})

# class LoginHandler(tornado.web.RequestHandler):
#     def get(self):
#         self.write(f"""<h3>模拟登录验证测试BaseHandler</h3>

#             <form method="post">

#             <button type="submit">登录admin</button>
#             """
#             + self.xsrf_form_html() +
#             """
#             </form>
#             """)
#         def post(self):
#             next_url = self.get_argument("next", "/private")
#             self.set_secure_cookie("username", "admin")
#             # 写完安全的cookie以后，跳转到目标地址
#             self.redirect(next_url)


# 取消PrivateHandler注释（解决登录成功后跳转到/private的404）
class PrivateHandler(BaseHandler):
    @tornado.web.authenticated
    def get(self):
        self.write(self.current_user)


def make_app():
    # return tornado.web.Application([
    #     ("/abc",HealthHandler),
    #     ("/login.jsp",HealthHandler),
    #     ("/",HealthHandler),
    #     ("/login.php",HealthHandler)
    # ],debug=True)
    # return tornado.web.Application([
    #     (r"/", LoginHandler),
    #     (r"/login",LoginHandler),
    #     (r"/abc", HealthHandler),
    #     (r"/private", PrivateHandler)
    # ],
    # cookie_secret="demo-cookie-secret-change-me",
    # login_url = "/login",
    # xsrf_cookies=True,
    # debug=True
    # )
    base_url = os.path.dirname(os.path.abspath(__file__))
    settings = dict(
        # 预留view层内容配置
        template_path = os.path.join(base_url, "app", "templates"),
        static_path = os.path.join(base_url, "app", "static"),  
        cookie_secret="demo-cookie-secret-change-me",
        login_url="/auth/login",
        xsrf_cookies=True,
        debug=True,
        autoreload=True
    )
    # 添加所有缺失的路由
    return tornado.web.Application([
            (r"/", IndexHandler),
            (r"/auth/login", LoginHandler),
            (r"/auth/logout", LogoutHandler),
            (r"/admin/login", AdminLoginHandler),
            (r"/admin/index", AdminIndexHandler),
            (r"/admin/users", UserManagementHandler),
            (r"/admin/users/action", UserActionHandler),
            (r"/admin/functions", FunctionManagementHandler),
            (r"/admin/functions/action", FunctionActionHandler),
            (r"/admin/roles", RoleManagementHandler),
            (r"/admin/roles/action", RoleActionHandler),
            (r"/admin/permissions", PermissionManagementHandler),
            (r"/admin/permissions/action", PermissionActionHandler),
            (r"/admin/api/sidebar", SidebarMenuHandler),
            (r"/admin/models", ModelEngineManagementHandler),
            (r"/admin/models/action", ModelEngineActionHandler),
            (r"/admin/models/stream", ModelEngineStreamTestHandler),
            (r"/admin/watch/sources", WatchSourceManagementHandler),
            (r"/admin/watch/sources/action", WatchSourceActionHandler),
            (r"/admin/watch/collect", WatchCollectHandler),
            (r"/admin/watch/collect/action", WatchCollectActionHandler),
            (r"/admin/warehouse", WarehouseHandler),
            (r"/admin/warehouse/action", WarehouseActionHandler),
        ], **settings)

if __name__ == "__main__":
    init_db()
    init_seed_data()
    # 初始化管理员账号并绑定超级管理员角色
    if not UserRepository.get_user_by_username("admin"):
        super_role = next((r for r in RoleRepository.get_all() if r["is_system"] == 1), None)
        super_role_id = super_role["id"] if super_role else None
        UserRepository.create_user("admin", "admin888", super_role_id)
        print("已创建默认管理员账号: admin / admin888")
    # 兜底：若admin存在但未绑定角色，补绑定
    admin_user = UserRepository.get_user_by_username("admin")
    if admin_user and admin_user.get("role_id") is None:
        super_role = next((r for r in RoleRepository.get_all() if r["is_system"] == 1), None)
        if super_role:
            from app.models.db import get_connection
            with get_connection() as conn:
                conn.execute("UPDATE users SET role_id = ? WHERE id = ?", (super_role["id"], admin_user["id"]))
                conn.commit()
            print("已补绑定 admin 到超级管理员角色")
    
    app = make_app()
    app.listen(10086)

    print("====== Server 启动成功 ======= 端口：10086 =====",flush=True)
    print("登录地址：http://127.0.0.1:10086/auth/login", flush=True)
    tornado.ioloop.IOLoop.current().start()