import sqlite3
import hashlib
import os
import sys

def get_base_dir():
    """Trả về thư mục gốc ứng dụng (hỗ trợ cả chạy script lẫn PyInstaller)."""
    if getattr(sys, 'frozen', False):
        return os.path.dirname(sys.executable)
    return os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))

BASE_DIR = get_base_dir()
DB_PATH = os.path.join(BASE_DIR, 'data', 'docshare.db')

def get_db_connection():
    """Kết nối CSDL SQLite với WAL mode và timeout chống lock đa luồng."""
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=15.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA busy_timeout=15000;")
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn

def hash_password(password):
    """Băm mật khẩu SHA-256"""
    return hashlib.sha256(password.encode('utf-8')).hexdigest()

def _ensure_document_columns(cursor):
    """Bổ sung cột còn thiếu cho DB cũ (migration an toàn)."""
    cursor.execute("PRAGMA table_info(documents)")
    existing_cols = {row["name"] for row in cursor.fetchall()}

    if "course_name" not in existing_cols:
        cursor.execute("ALTER TABLE documents ADD COLUMN course_name TEXT DEFAULT ''")
    if "description" not in existing_cols:
        cursor.execute("ALTER TABLE documents ADD COLUMN description TEXT DEFAULT ''")

def init_db():
    """Khởi tạo cấu trúc các bảng CSDL"""
    conn = get_db_connection()
    try:
        cursor = conn.cursor()

        cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            full_name TEXT,
            university TEXT,
            role TEXT DEFAULT 'STUDENT',
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        );
        ''')

        cursor.execute('''
        CREATE TABLE IF NOT EXISTS courses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            course_code TEXT NOT NULL,
            course_name TEXT NOT NULL
        );
        ''')

        cursor.execute('''
        CREATE TABLE IF NOT EXISTS documents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            file_name TEXT NOT NULL,
            file_size INTEGER DEFAULT 0,
            storage_path TEXT NOT NULL,
            owner_id INTEGER NOT NULL,
            course_id INTEGER,
            course_name TEXT DEFAULT '',
            description TEXT DEFAULT '',
            parent_id INTEGER DEFAULT 0,
            is_directory BOOLEAN DEFAULT 0,
            permission INTEGER DEFAULT 755,
            download_count INTEGER DEFAULT 0,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (owner_id) REFERENCES users(id)
        );
        ''')

        _ensure_document_columns(cursor)

        cursor.execute('''
        CREATE TABLE IF NOT EXISTS logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            action TEXT NOT NULL,
            detail TEXT,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        );
        ''')

        # Tự tạo account Admin mặc định
        pwd_admin = hash_password("admin123")
        cursor.execute('''
            INSERT OR IGNORE INTO users (id, username, password_hash, full_name, university, role)
            VALUES (1, 'admin', ?, 'Quản Trị Viên', 'Hệ Thống', 'ADMIN')
        ''', (pwd_admin,))

        conn.commit()
        print(f"[DB] Khởi tạo thành công: {DB_PATH}")
    finally:
        conn.close()