# 数据库链接与建表
import json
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
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS watch_sources(
                id integer PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                description TEXT DEFAULT '',
                url_template TEXT NOT NULL,
                headers_json TEXT DEFAULT '{}',
                parser_type TEXT DEFAULT 'baidu_news',
                page_step INTEGER DEFAULT 10,
                allowed_host TEXT DEFAULT '',
                is_active INTEGER DEFAULT 1,
                sort_order INTEGER DEFAULT 0,
                create_at TEXT NOT NULL DEFAULT(datetime('now')),
                update_at TEXT NOT NULL DEFAULT(datetime('now'))
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS watch_collected_data(
                id integer PRIMARY KEY AUTOINCREMENT,
                source_id INTEGER NOT NULL,
                source_name TEXT DEFAULT '',
                keyword TEXT DEFAULT '',
                title TEXT NOT NULL,
                url TEXT DEFAULT '',
                summary TEXT DEFAULT '',
                page_offset INTEGER DEFAULT 0,
                batch_id TEXT DEFAULT '',
                create_at TEXT NOT NULL DEFAULT(datetime('now'))
            )
            """
        )
        conn.commit()


def _seed_function_menu(conn, super_role_id: int, menu: tuple):
    name, url, icon, sort_order = menu
    row = conn.execute("SELECT id FROM functions WHERE url = ? LIMIT 1", (url,)).fetchone()
    if not row:
        conn.execute(
            "INSERT INTO functions(name, url, icon, parent_id, sort_order) VALUES(?,?,?,?,?)",
            (name, url, icon, 0, sort_order),
        )
        row = conn.execute("SELECT id FROM functions WHERE url = ? LIMIT 1", (url,)).fetchone()
    if row:
        conn.execute(
            "INSERT OR IGNORE INTO role_permissions(role_id, function_id) VALUES(?, ?)",
            (super_role_id, row["id"]),
        )


def _seed_baidu_watch_source(conn):
    from app.services.watch_scraper import DEFAULT_BAIDU_HEADERS

    row = conn.execute("SELECT id FROM watch_sources WHERE name = ?", ("百度新闻",)).fetchone()
    if row:
        return
    headers = dict(DEFAULT_BAIDU_HEADERS)
    conn.execute(
        """INSERT INTO watch_sources(
            name, description, url_template, headers_json, parser_type,
            page_step, allowed_host, is_active, sort_order
        ) VALUES(?,?,?,?,?,?,?,?,?)""",
        (
            "百度新闻",
            "百度搜索新闻采集；页码参数 pn 每页递增 10（0=第1页）。请在 Headers 中配置有效 Cookie。",
            "https://www.baidu.com/s?wd={keyword}&pn={page}",
            json.dumps(headers, ensure_ascii=False),
            "baidu_news",
            10,
            "www.baidu.com",
            1,
            1,
        ),
    )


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
        _seed_function_menu(
            conn, super_role_id,
            ("瞭望数据源", "/admin/watch/sources", "fas fa-rss", 7),
        )
        _seed_function_menu(
            conn, super_role_id,
            ("瞭望采集", "/admin/watch/collect", "fas fa-satellite-dish", 8),
        )
        _seed_function_menu(
            conn, super_role_id,
            ("数据仓库", "/admin/warehouse", "fas fa-database", 9),
        )
        _seed_baidu_watch_source(conn)
        admin_user = conn.execute("SELECT id, role_id FROM users WHERE username = 'admin'").fetchone()
        if admin_user and admin_user["role_id"] is None:
            conn.execute("UPDATE users SET role_id = ? WHERE id = ?", (super_role_id, admin_user["id"]))
        conn.commit()