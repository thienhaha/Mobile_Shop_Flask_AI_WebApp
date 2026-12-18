import shutil
import sqlite3
from datetime import datetime
from pathlib import Path

DB_PATH = Path("instance/mobile_shop.db")
BACKUP_DIR = Path("backups")

PRICE_RULES = [
    # --- IPHONE ---
    ("iphone 18 pro max", 39990000),
    ("iphone-18-pro-max", 39990000),
    ("iphone duo", 44990000),
    ("iphone-duo", 44990000),
    ("iphone 17 pro max", 36990000),
    ("iphone-17-pro-max", 36990000),
    ("iphone_17_pro_max", 36990000),
    ("iphone 17 pro", 31990000),
    ("iphone-17 pro", 31990000),
    ("iphone 16 pro max", 33490000),
    ("iphone-16-pro-max", 33490000),
    ("phone-16-pro-max", 33490000),
    ("iphone 16", 21990000),
    ("iphone-16", 21990000),
    ("iphone 15 pro max", 28990000),
    ("iphone-15 pro max", 28990000),
    ("iphone 15 pro", 23990000),
    ("iphone-15 pro", 23990000),
    ("iphone 15 plus", 19290000),
    ("iphone-15-plus", 19290000),
    ("iphone 14 pro max", 19500000),
    ("iphone-14-pro-max", 19500000),

    # --- OPPO ---
    ("find n3 flip", 19990000),
    ("find-n3-flip", 19990000),
    ("reno16 pro", 18990000),
    ("reno16-pro", 18990000),
    ("reno15", 15990000),
    ("reno13", 13490000),
    ("reno12 pro", 14990000),
    ("reno12-pro", 14990000),
    ("a6 pro", 6990000),
    ("a6-pro", 6990000),
    ("a6x", 2990000),
    ("oppo a5", 3990000),
    ("oppo-a5", 3990000),

    # --- REALME ---
    ("gt 8 pro", 19990000),
    ("gt-8-pro", 19990000),
    ("14 pro plus", 11990000),
    ("14-pro-plus", 11990000),
    ("realme 14", 8490000),
    ("realme-14", 8490000),
    ("realme 12", 6490000),
    ("realme-12", 6490000),
    ("c75", 5490000),
    ("c65", 4290000),
    ("c61", 3490000),

    # --- SAMSUNG ---
    ("zfold8ultra", 52990000),
    ("z fold8 ultra", 52990000),
    ("z-fold8-1tb", 49990000),
    ("z fold8 1tb", 49990000),
    ("z-fold8", 42990000),
    ("z fold8", 42990000),
    ("z-fold7", 39990000),
    ("z fold7", 39990000),
    ("z-flip", 21990000),
    ("z flip", 21990000),
    ("s26-ultra", 35990000),
    ("s26 ultra", 35990000),
    ("s26-fe", 16990000),
    ("s26 fe", 16990000),
    ("s26-256", 22990000),
    ("s26 256", 22990000),
    ("s25 utra", 30990000),
    ("s25 ultra", 30990000),
    ("s25-fe", 15990000),
    ("s25 fe", 15990000),
    ("s24-utral", 24990000),
    ("s24 ultra", 24990000),
    ("a07", 3990000),

    # --- VIVO ---
    ("x300 ultra", 28990000),
    ("x300-ultra", 28990000),
    ("v60 lite", 9990000),
    ("v60-lite", 9990000),
    ("v50 lite", 8990000),
    ("v50-lite", 8990000),
    ("y31", 4790000),

    # --- XIAOMI ---
    ("leitzphone", 32990000),
    ("17-pro-max-16gb-512gb", 29990000),
    ("17 pro max 16", 29990000),
    ("17_pro_max", 26990000),
    ("17 pro max", 26990000),
    ("15t", 15490000),
    ("14t pro", 14990000),
    ("14t_pro", 14990000),
    ("xiaomi-14-5g", 16990000),
    ("xiaomi 14", 16990000),
    ("note 13 pro", 6990000),
    ("note-13-pro", 6990000),
]


def main() -> None:
    if not DB_PATH.exists():
        raise FileNotFoundError(f"Không tìm thấy DB: {DB_PATH}")

    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_file = BACKUP_DIR / f"mobile_shop_before_price_{stamp}.db"
    shutil.copy2(DB_PATH, backup_file)
    print(f"Đã sao lưu: {backup_file}")

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    rows = cur.execute("SELECT id, name, brand, image, price FROM product ORDER BY id").fetchall()
    updated = 0
    unmatched = []

    for pid, name, brand, image, old_price in rows:
        hay = f"{name or ''} {image or ''}".lower()
        new_price = None
        for kw, price in PRICE_RULES:
            if kw in hay:
                new_price = price
                break

        if new_price is not None:
            if old_price != new_price:
                cur.execute("UPDATE product SET price = ? WHERE id = ?", (new_price, pid))
                print(f"[UPDATE] #{pid} {name}: {old_price:,.0f}d -> {new_price:,.0f}d")
                updated += 1
        else:
            unmatched.append((pid, name, brand, old_price))

    conn.commit()
    under_5m = cur.execute("SELECT COUNT(*) FROM product WHERE price <= 5000000").fetchone()[0]
    conn.close()

    print(f"\nĐã cập nhật: {updated} sản phẩm | Số máy <= 5 triệu: {under_5m}")
    if unmatched:
        print("\nChưa khớp rule:")
        for item in unmatched:
            print(" ", item)


if __name__ == "__main__":
    main()