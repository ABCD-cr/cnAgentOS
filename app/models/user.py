import hashlib
import secrets
import sqlite3

from app.models.db import get_connection

def _hash_password(password: str, salt: bytes) -> str:
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 100_000)
    return dk.hex()

class UserRepository:
    @staticmethod
    def create_user(username: str, password: str, role_id: int | None = None) -> bool:
        if not username or not password:
            return False
        salt = secrets.token_bytes(16)
        password_hash = _hash_password(password, salt)
        try:
            with get_connection() as conn:
                conn.execute(
                    "INSERT INTO users(username, password_hash, salt, role_id) VALUES(?, ?, ?, ?)",
                    (username, password_hash, salt.hex(), role_id)
                )
                conn.commit()
            return True
        except sqlite3.IntegrityError:
            return False
        except Exception as e:
            print(f"创建用户失败: {e}")
            return False

    # 通过用户名检索用户信息的方法
    @staticmethod
    def get_user_by_id(user_id: int) -> dict | None:
        with get_connection() as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute(
                "SELECT u.*, r.name as role_name FROM users u LEFT JOIN roles r ON u.role_id = r.id WHERE u.id = ?",
                (user_id,)
            ).fetchone()
            return dict(row) if row else None

    @staticmethod
    def get_user_by_username(username: str) -> dict | None:
        if not username:
            return None
        with get_connection() as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute(
                "SELECT id, username, password_hash, salt, role_id FROM users WHERE username = ?",
                (username,)
            ).fetchone()
            if row:
                return {
                    "id": row["id"],
                    "username": row["username"],
                    "password_hash": row["password_hash"],
                    "salt": row["salt"],
                    "role_id": row["role_id"],
                }
        return None

    @staticmethod
    def get_all_with_roles(page: int = 1, page_size: int = 20) -> tuple[list, int]:
        with get_connection() as conn:
            conn.row_factory = sqlite3.Row
            total = conn.execute("SELECT count(*) as cnt FROM users").fetchone()["cnt"]
            offset = (page - 1) * page_size
            rows = conn.execute(
                "SELECT u.*, r.name as role_name FROM users u LEFT JOIN roles r ON u.role_id = r.id ORDER BY u.id ASC LIMIT ? OFFSET ?",
                (page_size, offset)
            ).fetchall()
            return [dict(r) for r in rows], total

    @staticmethod
    def verify_user(username: str, password: str) -> bool:
        user = UserRepository.get_user_by_username(username)
        if not user:
            return False
        try:
            salt = bytes.fromhex(user["salt"])
            return _hash_password(password, salt) == user["password_hash"]
        except Exception as e:
            print(f"验证用户密码失败: {e}")
            return False

    @staticmethod
    def change_password(user_id: int, new_password: str) -> bool:
        if not new_password:
            return False
        salt = secrets.token_bytes(16)
        password_hash = _hash_password(new_password, salt)
        with get_connection() as conn:
            conn.execute(
                "UPDATE users SET password_hash = ?, salt = ? WHERE id = ?",
                (password_hash, salt.hex(), user_id)
            )
            conn.commit()
        return True

    @staticmethod
    def update_user(user_id: int, username: str, role_id: int | None = None) -> tuple[bool, str]:
        if not username or not username.strip():
            return False, "用户名不能为空"
        try:
            with get_connection() as conn:
                conn.execute(
                    "UPDATE users SET username = ?, role_id = ? WHERE id = ?",
                    (username.strip(), role_id, user_id)
                )
                conn.commit()
            return True, "更新成功"
        except sqlite3.IntegrityError:
            return False, "用户名已存在"

    @staticmethod
    def delete_user(user_id: int) -> bool:
        with get_connection() as conn:
            conn.execute("DELETE FROM users WHERE id = ?", (user_id,))
            conn.commit()
        return True

    @staticmethod
    def is_system_user(user_id: int) -> bool:
        with get_connection() as conn:
            row = conn.execute(
                "SELECT u.role_id, r.is_system FROM users u LEFT JOIN roles r ON u.role_id = r.id WHERE u.id = ?",
                (user_id,)
            ).fetchone()
            if row and row["is_system"] == 1:
                return True
        return False