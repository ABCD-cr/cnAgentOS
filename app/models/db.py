# 数据库链接与建表
import os
import sqlite3

# 获得项目根路径的方法
def _project_root():
    return os.path.abspath(os.path.join(os.path.dirname(__file__), os.pardir, os.pardir))
#获得数据文件的路径
DB_PATH = os.path.join(_project_root(),"database","app.db")

def get_connection():
    os.makedirs(os.path.dirname(DB_PATH),exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def _migrate_users_role_id(conn):
    cols = [r["name"] for r in conn.execute("PRAGMA table_info(users)").fetchall()]
    if "role_id" not in cols:
        conn.execute("ALTER TABLE users ADD COLUMN role_id INTEGER DEFAULT NULL")
        conn.commit()

def init_db():
    with get_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users(
                id integer PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                salt TEXT NOT NULL,
                create_at TEXT NOT NULL DEFAULT(datetime('now'))
            )
            """
        )
        _migrate_users_role_id(conn)
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS roles(
                id integer PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                description TEXT DEFAULT '',
                is_system INTEGER DEFAULT 0,
                create_at TEXT NOT NULL DEFAULT(datetime('now'))
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS functions(
                id integer PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                url TEXT DEFAULT '',
                icon TEXT DEFAULT '',
                parent_id INTEGER DEFAULT 0,
                sort_order INTEGER DEFAULT 0,
                create_at TEXT NOT NULL DEFAULT(datetime('now'))
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS role_permissions(
                id integer PRIMARY KEY AUTOINCREMENT,
                role_id INTEGER NOT NULL,
                function_id INTEGER NOT NULL,
                create_at TEXT NOT NULL DEFAULT(datetime('now')),
                UNIQUE(role_id, function_id)
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS model_engines(
                id integer PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                provider TEXT DEFAULT '',
                model_code TEXT NOT NULL,
                base_url TEXT NOT NULL,
                api_key TEXT NOT NULL,
                is_default INTEGER DEFAULT 0,
                is_active INTEGER DEFAULT 1,
                stream_enabled INTEGER DEFAULT 0,
                reasoning_effort TEXT DEFAULT '',
                extra_body TEXT DEFAULT '{}',
                system_prompt TEXT DEFAULT 'You are a helpful assistant',
                total_prompt_tokens INTEGER DEFAULT 0,
                total_completion_tokens INTEGER DEFAULT 0,
                total_requests INTEGER DEFAULT 0,
                create_at TEXT NOT NULL DEFAULT(datetime('now')),
                update_at TEXT NOT NULL DEFAULT(datetime('now'))
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS model_usage_logs(
                id integer PRIMARY KEY AUTOINCREMENT,
                model_engine_id INTEGER NOT NULL,
                prompt_tokens INTEGER DEFAULT 0,
                completion_tokens INTEGER DEFAULT 0,
                total_tokens INTEGER DEFAULT 0,
                source TEXT DEFAULT 'chat_test',
                create_at TEXT NOT NULL DEFAULT(datetime('now'))
            )
            """
        )
        conn.commit()

def init_seed_data():
    with get_connection() as conn:
        row = conn.execute("SELECT id FROM roles WHERE is_system = 1 LIMIT 1").fetchone()
        if not row:
            conn.execute(
                "INSERT INTO roles(name, description, is_system) VALUES(?, ?, ?)",
                ("超级管理员", "系统内置超级管理员角色，拥有全部权限", 1)
            )
            row = conn.execute("SELECT id FROM roles WHERE is_system = 1 LIMIT 1").fetchone()
        super_role_id = row["id"]
        existing = conn.execute("SELECT id FROM functions LIMIT 1").fetchone()
        if not existing:
            seed_functions = [
                ("控制台", "/admin/index", "fas fa-tachometer-alt", 0, 1),
                ("用户管理", "/admin/users", "fas fa-users", 0, 2),
                ("功能管理", "/admin/functions", "fas fa-th-list", 0, 3),
                ("角色管理", "/admin/roles", "fas fa-user-tag", 0, 4),
                ("权限管理", "/admin/permissions", "fas fa-shield-alt", 0, 5),
                ("模型引擎", "/admin/models", "fas fa-brain", 0, 6),
            ]
            for f in seed_functions:
                conn.execute(
                    "INSERT INTO functions(name, url, icon, parent_id, sort_order) VALUES(?,?,?,?,?)",
                    f
                )
        model_menu = conn.execute(
            "SELECT id FROM functions WHERE url = '/admin/models' LIMIT 1"
        ).fetchone()
        if not model_menu:
            conn.execute(
                "INSERT INTO functions(name, url, icon, parent_id, sort_order) VALUES(?,?,?,?,?)",
                ("模型引擎", "/admin/models", "fas fa-brain", 0, 6),
            )
            model_menu = conn.execute(
                "SELECT id FROM functions WHERE url = '/admin/models' LIMIT 1"
            ).fetchone()
        if model_menu:
            conn.execute(
                "INSERT OR IGNORE INTO role_permissions(role_id, function_id) VALUES(?, ?)",
                (super_role_id, model_menu["id"]),
            )
        admin_user = conn.execute("SELECT id, role_id FROM users WHERE username = 'admin'").fetchone()
        if admin_user and admin_user["role_id"] is None:
            conn.execute("UPDATE users SET role_id = ? WHERE id = ?", (super_role_id, admin_user["id"]))
        conn.commit()