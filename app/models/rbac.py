import sqlite3
from app.models.db import get_connection

class RoleRepository:
    @staticmethod
    def get_all() -> list:
        with get_connection() as conn:
            rows = conn.execute(
                "SELECT * FROM roles ORDER BY is_system DESC, create_at ASC"
            ).fetchall()
            return [dict(r) for r in rows]

    @staticmethod
    def get_by_id(role_id: int) -> dict | None:
        with get_connection() as conn:
            row = conn.execute(
                "SELECT * FROM roles WHERE id = ?", (role_id,)
            ).fetchone()
            return dict(row) if row else None

    @staticmethod
    def create(name: str, description: str) -> tuple[bool, str]:
        if not name or not name.strip():
            return False, "角色名称不能为空"
        try:
            with get_connection() as conn:
                conn.execute(
                    "INSERT INTO roles(name, description) VALUES(?, ?)",
                    (name.strip(), description.strip() if description else "")
                )
                conn.commit()
            return True, "创建成功"
        except sqlite3.IntegrityError:
            return False, "角色名称已存在"
        except Exception as e:
            return False, str(e)

    @staticmethod
    def update(role_id: int, name: str, description: str) -> tuple[bool, str]:
        row = RoleRepository.get_by_id(role_id)
        if not row:
            return False, "角色不存在"
        if row.get("is_system") == 1:
            return False, "系统内置角色不可修改"
        if not name or not name.strip():
            return False, "角色名称不能为空"
        try:
            with get_connection() as conn:
                conn.execute(
                    "UPDATE roles SET name = ?, description = ? WHERE id = ?",
                    (name.strip(), description.strip() if description else "", role_id)
                )
                conn.commit()
            return True, "更新成功"
        except sqlite3.IntegrityError:
            return False, "角色名称已存在"
        except Exception as e:
            return False, str(e)

    @staticmethod
    def delete(role_id: int) -> tuple[bool, str]:
        row = RoleRepository.get_by_id(role_id)
        if not row:
            return False, "角色不存在"
        if row.get("is_system") == 1:
            return False, "系统内置角色不可删除"
        with get_connection() as conn:
            conn.execute("DELETE FROM role_permissions WHERE role_id = ?", (role_id,))
            conn.execute("DELETE FROM roles WHERE id = ?", (role_id,))
            conn.commit()
        return True, "删除成功"


class FunctionRepository:
    @staticmethod
    def get_all() -> list:
        with get_connection() as conn:
            rows = conn.execute(
                "SELECT * FROM functions ORDER BY sort_order ASC, id ASC"
            ).fetchall()
            return [dict(r) for r in rows]

    @staticmethod
    def get_by_id(func_id: int) -> dict | None:
        with get_connection() as conn:
            row = conn.execute(
                "SELECT * FROM functions WHERE id = ?", (func_id,)
            ).fetchone()
            return dict(row) if row else None

    @staticmethod
    def create(name: str, url: str, icon: str, parent_id: int, sort_order: int) -> tuple[bool, str]:
        if not name or not name.strip():
            return False, "功能名称不能为空"
        try:
            with get_connection() as conn:
                conn.execute(
                    "INSERT INTO functions(name, url, icon, parent_id, sort_order) VALUES(?,?,?,?,?)",
                    (name.strip(), url.strip(), icon.strip(), parent_id, sort_order)
                )
                conn.commit()
            return True, "创建成功"
        except Exception as e:
            return False, str(e)

    @staticmethod
    def update(func_id: int, name: str, url: str, icon: str, parent_id: int, sort_order: int) -> tuple[bool, str]:
        if not name or not name.strip():
            return False, "功能名称不能为空"
        try:
            with get_connection() as conn:
                conn.execute(
                    "UPDATE functions SET name=?, url=?, icon=?, parent_id=?, sort_order=? WHERE id=?",
                    (name.strip(), url.strip(), icon.strip(), parent_id, sort_order, func_id)
                )
                conn.commit()
            return True, "更新成功"
        except Exception as e:
            return False, str(e)

    @staticmethod
    def delete(func_id: int) -> tuple[bool, str]:
        with get_connection() as conn:
            child = conn.execute("SELECT id FROM functions WHERE parent_id = ? LIMIT 1", (func_id,)).fetchone()
            if child:
                return False, "请先删除子功能"
            conn.execute("DELETE FROM role_permissions WHERE function_id = ?", (func_id,))
            conn.execute("DELETE FROM functions WHERE id = ?", (func_id,))
            conn.commit()
        return True, "删除成功"

    @staticmethod
    def get_all_with_children() -> list:
        all_funcs = FunctionRepository.get_all()
        parents = [f for f in all_funcs if f["parent_id"] == 0]
        for p in parents:
            p["children"] = [c for c in all_funcs if c["parent_id"] == p["id"]]
        return parents


class PermissionRepository:
    @staticmethod
    def get_role_function_ids(role_id: int) -> set:
        with get_connection() as conn:
            rows = conn.execute(
                "SELECT function_id FROM role_permissions WHERE role_id = ?", (role_id,)
            ).fetchall()
            return {r["function_id"] for r in rows}

    @staticmethod
    def assign(role_id: int, function_id: int) -> bool:
        try:
            with get_connection() as conn:
                conn.execute(
                    "INSERT OR IGNORE INTO role_permissions(role_id, function_id) VALUES(?,?)",
                    (role_id, function_id)
                )
                conn.commit()
            return True
        except Exception:
            return False

    @staticmethod
    def revoke(role_id: int, function_id: int) -> bool:
        with get_connection() as conn:
            conn.execute(
                "DELETE FROM role_permissions WHERE role_id = ? AND function_id = ?",
                (role_id, function_id)
            )
            conn.commit()
        return True

    @staticmethod
    def assign_all(role_id: int) -> bool:
        with get_connection() as conn:
            all_funcs = conn.execute("SELECT id FROM functions").fetchall()
            for f in all_funcs:
                conn.execute(
                    "INSERT OR IGNORE INTO role_permissions(role_id, function_id) VALUES(?,?)",
                    (role_id, f["id"])
                )
            conn.commit()
        return True

    @staticmethod
    def revoke_all(role_id: int) -> bool:
        with get_connection() as conn:
            conn.execute("DELETE FROM role_permissions WHERE role_id = ?", (role_id,))
            conn.commit()
        return True
