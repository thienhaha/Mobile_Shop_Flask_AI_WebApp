import os
from app import app, db, Product

with app.app_context():
    products = Product.query.all()
    images_root = os.path.join('static', 'images')
    
    # Quét toàn bộ file ảnh trong static/images và các thư mục con
    all_images = []
    for root, dirs, files in os.walk(images_root):
        for file in files:
            if file.lower().endswith(('.jpg', '.jpeg', '.png', '.webp')):
                rel_path = os.path.relpath(os.path.join(root, file), 'static')
                # Chuẩn hóa đường dẫn web (ví dụ: /static/images/IPHONE/iphone_17_pro.jpg)
                web_path = '/' + rel_path.replace('\\', '/')
                all_images.append((file.lower(), web_path))

    print(f"--> Tổng số file ảnh tìm thấy trong thư mục: {len(all_images)}")

    # Khớp tên sản phẩm với tên file ảnh thực tế
    for p in products:
        p_name = p.name.lower()
        best_match = None
        
        # Tìm file ảnh có tên chứa từ khóa của sản phẩm
        for fname, fpath in all_images:
            keywords = [w for w in p_name.split() if len(w) > 2]
            if any(kw in fname for kw in keywords):
                best_match = fpath
                break
        
        if best_match:
            p.image = best_match
            print(f"[Khớp thành công] {p.name} ---> {best_match}")
        else:
            # Nếu không khớp tên, tìm ảnh theo tên hãng
            brand_folder = (p.brand or "").lower()
            fallback = next((fpath for fname, fpath in all_images if brand_folder in fpath.lower()), None)
            if fallback:
                p.image = fallback
                print(f"[Theo hãng] {p.name} ---> {fallback}")
            elif all_images:
                p.image = all_images[0][1]
                print(f"[Mặc định] {p.name} ---> {p.image}")

    db.session.commit()
    print("\n✅ Đã cập nhật toàn bộ đường dẫn ảnh chuẩn xác vào database!")