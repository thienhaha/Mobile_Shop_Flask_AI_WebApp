import sqlite3

conn = sqlite3.connect("mobile_shop.db")
cur = conn.cursor()

# Kiểm tra các cột hiện có của bảng orders
cur.execute("PRAGMA table_info(orders)")
existing_cols = [row[1] for row in cur.fetchall()]

if "payment_status" not in existing_cols:
    cur.execute("ALTER TABLE orders ADD COLUMN payment_status TEXT DEFAULT 'pending'")

if "payment_expires_at" not in existing_cols:
    cur.execute("ALTER TABLE orders ADD COLUMN payment_expires_at TEXT")

if "paid_at" not in existing_cols:
    cur.execute("ALTER TABLE orders ADD COLUMN paid_at TEXT")

# Bảng lưu log giao dịch đối soát Webhook / IPN (chống trùng lặp mã giao dịch)
cur.execute("""
CREATE TABLE IF NOT EXISTS payment_transactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id INTEGER NOT NULL,
    gateway TEXT DEFAULT 'vietqr',
    transaction_code TEXT UNIQUE,
    amount INTEGER NOT NULL,
    content TEXT,
    raw_payload TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
)
""")

conn.commit()
conn.close()
print("Đã cập nhật cấu trúc thanh toán cho mobile_shop.db thành công!")