import os
from app import app, db, Product

with app.app_context():
    products = Product.query.all()
    images_root = os.path.join('static', 'images')
    
    # Quét toàn bộ file ảnh có trong thư mục static/images và các thư mục con (IPHONE, OPPO,...)
    all_images = []
    for root, dirs, files in os.walk(images_root):
        for file in files:
            if file.lower().endswith(('.jpg', '.jpeg', '.png', '.webp')):
                rel_path = os.path.relpath(os.path.join(root, file), 'static')
                web_path = '/' + rel_path.replace('\\', '/')
                all_images.append((file.lower(), web_path))

    print(f"--> Tìm thấy tổng cộng {len(all_images)} file ảnh trong các thư mục.")

    # Khớp tự động tên sản phẩm với tên file ảnh
    for p in products:
        p_name_lower = p.name.lower()
        keywords = [kw for kw in p_name_lower.split() if len(kw) > 1]
        
        best_match = None
        max_matches = 0
        
        for fname, fpath in all_images:
            matches = sum(1 for kw in keywords if kw in fname)
            if matches > max_matches:
                max_matches = matches
                best_match = fpath
        
        if best_match and max_matches > 0:
            p.image = best_match
            print(f"[Khớp thành công] {p.name} ---> {best_match}")
        else:
            if all_images:
                # Lấy ảnh mặc định đầu tiên nếu chưa khớp được tên tuyệt đối
                p.image = all_images[0][1]
                print(f"[Mặc định] {p.name} ---> {p.image}")

    db.session.commit()
    print("\n✅ Đã cập nhật thành công toàn bộ đường dẫn ảnh vào cơ sở dữ liệu!")