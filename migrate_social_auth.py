import os
import sqlite3

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "mobile_shop.db")

conn = sqlite3.connect(DB_PATH)
cur = conn.cursor()

# Kiểm tra cấu trúc bảng users hiện tại
cur.execute("PRAGMA table_info(users)")
user_cols = [row[1] for row in cur.fetchall()]
print("Cột hiện có của bảng users:", user_cols)

# Bảng liên kết tài khoản Google / Facebook với tài khoản người dùng hệ thống
cur.execute("""
CREATE TABLE IF NOT EXISTS social_accounts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    provider TEXT NOT NULL,
    provider_user_id TEXT NOT NULL,
    email TEXT,
    avatar_url TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(provider, provider_user_id)
)
""")

conn.commit()
conn.close()
print("Đã tạo bảng social_accounts thành công!")