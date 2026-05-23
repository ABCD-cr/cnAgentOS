# AI 智能瞭望与智能问数系统 - 项目开发指南 (README)

## 1. 项目概况
本项目是一个基于 **Tornado** 框架构建的 B/S 架构系统，采用经典的 **MVC (Model-View-Controller)** 设计模式。目前已实现核心的基础架构及用户登录验证功能，为后续开发“AI 智能瞭望与智能问数系统”奠定了坚实基础。

## 2. 技术栈
- **后端框架**: Python 3.12 + Tornado 6.5.5
- **数据库**: SQLite3
- **前端技术**: 
  - 核心: HTML5 + CSS3 + JavaScript
  - UI 框架: Bootstrap 5.3.8 (本地化)
  - 图标库: FontAwesome 5.15.4 (本地化)
  - 待集成: Layui 2.13.6
- **安全机制**: 
  - 密码加密: PBKDF2-HMAC-SHA256 + 16位随机盐值 (Salt)
  - 会话管理: Tornado Secure Cookie
  - 防护机制: 开启 XSRF (CSRF) 保护

## 3. 项目目录结构
根据 [app.md](file:///c:/Users/27962/Desktop/202308360/day4/cnAgentOS/app.md) 定义，项目结构如下：

```text
├── app.md                # 项目目录结构及文件作用说明（本文件）
├── app.py                # 程序主入口，服务器启动与路由配置
├── test.py               # 单元测试与临时脚本
├── app/                  # 项目核心代码包
│   ├── controllers/      # 控制层 (C): 处理业务逻辑与请求分发
│   │   ├── base.py       # Handler基类，封装登录态验证逻辑
│   │   ├── auth.py       # 鉴权相关逻辑 (登录、退出、注册)
│   │   └── home.py       # 后台首页逻辑
│   ├── models/           # 模型层 (M): 数据库操作与业务模型
│   │   ├── db.py         # 数据库连接与初始化工具
│   │   └── user.py       # 用户数据模型与持久化操作
│   ├── static/           # 静态资源 (V - Static)
│   │   ├── css/          # 样式表 (base.css)
│   │   └── js/           # 脚本文件 (base.js)
│   └── templates/        # 视图层 (V - Templates): HTML 模板
│       ├── base.html     # 基础骨架模板
│       ├── index.html    # 后台首页
│       └── login.html    # 登录页
├── database/             # 数据库存储目录
│   └── app.db            # SQLite 数据库文件
└── venv/                 # Python 虚拟环境
```

## 4. 核心架构分析

### 4.1 模型层 (Model) - [app/models/](file:///c:/Users/27962/Desktop/202308360/day4/cnAgentOS/app/models)
- **数据库连接**: [db.py](file:///c:/Users/27962/Desktop/202308360/day4/cnAgentOS/app/models/db.py) 负责创建 SQLite 连接，并使用 `sqlite3.Row` 使查询结果支持字典访问。
- **数据持久化**: [user.py](file:///c:/Users/27962/Desktop/202308360/day4/cnAgentOS/app/models/user.py) 封装了 `UserRepository` 类，提供 `create_user`, `get_user_by_username`, `verify_user` 等静态方法。
- **安全性**: 密码不存储明文，通过 `hashlib.pbkdf2_hmac` 进行 100,000 次哈希计算，结合 16 进制盐值存储。

### 4.2 控制层 (Controller) - [app/controllers/](file:///c:/Users/27962/Desktop/202308360/day4/cnAgentOS/app/controllers)
- **基类逻辑**: [base.py](file:///c:/Users/27962/Desktop/202308360/day4/cnAgentOS/app/controllers/base.py) 中的 `BaseHandler` 重写了 `get_current_user` 方法，通过解析 `secure_cookie` 实现全局登录态识别。
- **身份验证**: [auth.py](file:///c:/Users/27962/Desktop/202308360/day4/cnAgentOS/app/controllers/auth.py) 包含 `LoginHandler`，处理 GET 请求（渲染页面）和 POST 请求（校验用户名/密码并设置 Cookie）。
- **认证装饰器**: 使用 `@tornado.web.authenticated` 保护敏感路由，未登录用户将自动跳转至 `login_url`。

### 4.3 视图层 (View) - [app/templates/](file:///c:/Users/27962/Desktop/202308360/day4/cnAgentOS/app/templates)
- **模板继承**: 使用 Tornado 自带的模板引擎。[base.html](file:///c:/Users/27962/Desktop/202308360/day4/cnAgentOS/app/templates/base.html) 定义了 HTML 头部和容器结构，子页面通过 `{% extends "base.html" %}` 继承并填充 `{% block body %}`。
- **CSRF 保护**: 模板中必须包含 `{% module xsrf_form_html() %}` 以通过后端的 XSRF 校验。

## 5. 已实现功能说明

### 5.1 数据库自动初始化
在 [app.py](file:///c:/Users/27962/Desktop/202308360/day4/cnAgentOS/app.py) 启动时，会自动调用 `init_db()`。如果 `database/app.db` 不存在，将自动创建 `users` 表。

### 5.2 登录验证流程
1. 用户访问 `/auth/login`，输入账号密码。
2. `LoginHandler.post` 接收参数，调用 `UserRepository.verify_user`。
3. 验证成功后，调用 `self.set_secure_cookie("username", username)`。
4. 跳转至首页 `/`。

### 5.3 权限控制
- 首页 [IndexHandler](file:///c:/Users/27962/Desktop/202308360/day4/cnAgentOS/app/controllers/home.py) 受 `@tornado.web.authenticated` 保护。
- 未登录访问 `/` 会重定向至 `/auth/login?next=%2F`。
- 管理后台相关路由受 `AdminBaseHandler` 保护，未登录将重定向至 `/admin/login`。

### 5.4 后台管理模块
- **后台登录**: [AdminLoginHandler](file:///c:/Users/27962/Desktop/202308360/day4/cnAgentOS/app/controllers/admin.py) (admin/admin888)。
- **用户管理**: [UserManagementHandler](file:///c:/Users/27962/Desktop/202308360/day4/cnAgentOS/app/controllers/admin.py) 实现 CRUD 与分页。
- **管理架构**: 采用侧边栏+工作区的经典管理布局。
- **功能管理**: [FunctionManagementHandler](file:///c:/Users/27962/Desktop/202308360/day4/cnAgentOS/app/controllers/admin.py) 侧边栏菜单动态 CRUD，支持父级功能、排序值、Icon 配置。
- **角色管理**: [RoleManagementHandler](file:///c:/Users/27962/Desktop/202308360/day4/cnAgentOS/app/controllers/admin.py) 二级联动布局（左侧列表 / 右侧详情），超级管理员内置不可删除。
- **权限管理**: [PermissionManagementHandler](file:///c:/Users/27962/Desktop/202308360/day4/cnAgentOS/app/controllers/admin.py) 角色-功能映射授权（二级联动），支持逐项勾选、全选、清空。
- **模型引擎**: `/admin/models` 橱窗式管理 OpenAI 兼容模型，支持对话测试、系统默认模型、Token 统计与流式配置。

### 5.5 RBAC 数据模型
- **roles**: 角色表 (id, name, description, is_system, create_at)
- **functions**: 功能/菜单表 (id, name, url, icon, parent_id, sort_order, create_at)
- **role_permissions**: 角色-功能映射表 (id, role_id, function_id)，唯一约束 UNIQUE(role_id, function_id)
- 模型层统一由 [rbac.py](file:///c:/Users/27962/Desktop/202308360/day4/cnAgentOS/app/models/rbac.py) 提供 `RoleRepository`、`FunctionRepository`、`PermissionRepository`。

## 6. 开发环境与启动

### 6.1 环境准备
1. 确保已安装 Python 3.12。
2. 创建并激活虚拟环境：
   ```bash
   python -m venv venv
   .\venv\Scripts\activate  # Windows
   ```
3. 安装依赖（请在项目 `venv` 内执行，勿使用系统 Python）：
   ```bash
   .\venv\Scripts\pip install -r requirements.txt
   ```

### 6.2 启动程序
运行项目根目录下的 [app.py](file:///c:/Users/27962/Desktop/202308360/day4/cnAgentOS/app.py)：
```bash
python app.py
```
- **服务地址**: `http://127.0.0.1:10086`
- **默认登录地址**: `http://127.0.0.1:10086/auth/login`

## 7. 后续开发建议 (AI 智能瞭望与智能问数)
1. **模块拓展**: 在 `app/controllers/` 下新增 `ai_vision.py` 和 `ai_query.py`。
2. **API 集成**: 在 `app/models/` 中封装 AI 接口调用逻辑。
3. **前端增强**: 在 `app/static/` 中引入更丰富的 UI 库或图表库（如 ECharts）。
4. **数据库升级**: 随着业务复杂，可考虑在 `db.py` 中引入 SQLAlchemy 等 ORM 工具。
