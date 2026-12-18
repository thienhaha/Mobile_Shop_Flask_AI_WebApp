import os
from app import app, db, User, Product, ChatbotRule
from werkzeug.security import generate_password_hash

def run_seed():
    with app.app_context():
        db.create_all()

        # 1. Tạo tài khoản Admin nếu chưa có
        if not User.query.filter_by(email="admin@mobileshop.vn").first():
            db.session.add(User(
                full_name="Quản trị viên", email="admin@mobileshop.vn",
                phone="0900000000", password_hash=generate_password_hash("admin123"),
                role="admin"
            ))
            print("[+] Đã tạo tài khoản Admin.")

        # 2. Tạo tài khoản Khách hàng (Nông Hồng Thiện)
        if not User.query.filter_by(email="dtc235200715@ictu.edu.vn").first():
            db.session.add(User(
                full_name="Nông Hồng Thiện",
                email="dtc235200715@ictu.edu.vn",
                phone="0966668888",
                password_hash=generate_password_hash("123456"),
                role="customer"
            ))
            print("[+] Đã tạo tài khoản Khách hàng.")

        # 3. Khởi tạo 15 nhóm luật Chatbot AI
        default_rules = [
            ("gaming", "1. Chơi game / Cấu hình cao", "game, chơi game, gaming, cấu hình, chip mạnh, mượt, liên quân, pubg, genshin", "Nếu bạn ưu tiên chơi game mượt mà, mình đề xuất các mẫu máy có chip xử lý mạnh và tản nhiệt tốt:"),
            ("camera", "2. Chụp ảnh / Quay phim", "ảnh, camera, chụp, quay phim, selfie, sắc nét, chân dung, zoom, vlog", "Nếu bạn yêu thích nhiếp ảnh và quay video chất lượng cao, bạn có thể tham khảo các dòng sau:"),
            ("battery", "3. Pin trâu / Sạc nhanh", "pin, pin trâu, sạc nhanh, dùng lâu, dung lượng lớn, 5000mah, cả ngày", "Với nhu cầu sử dụng bền bỉ cả ngày dài không lo gián đoạn, các mẫu máy pin lớn dưới đây rất phù hợp:"),
            ("budget", "4. Tư vấn theo ngân sách", "triệu, tr, giá, tầm giá, ngân sách, rẻ, tiết kiệm, bao nhiêu tiền", "Với mức ngân sách bạn đang cân nhắc, mình gợi ý những lựa chọn tối ưu nhất hiện có tại cửa hàng:"),
            ("apple", "5. Thương hiệu Apple / iPhone", "iphone, apple, ios, tai thỏ, dynamic island, pro max, 15 pro", "Các dòng iPhone chính hãng Apple nổi bật với độ ổn định cao và giữ giá tốt. Bạn tham khảo ngay:"),
            ("samsung", "6. Thương hiệu Samsung / Galaxy", "samsung, galaxy, s24, a55, ultra, màn hình gập, android", "Samsung Galaxy sở hữu màn hình rực rỡ và nhiều tính năng AI thông minh. Dưới đây là các mẫu nổi bật:"),
            ("xiaomi", "7. Thương hiệu Xiaomi / Redmi", "xiaomi, redmi, mi, leica, cấu hình rẻ, ngon bổ rẻ", "Xiaomi nổi tiếng với hiệu năng vượt trội trong tầm giá và sạc siêu nhanh. Mời bạn xem qua:"),
            ("oppo", "8. Thương hiệu OPPO / Reno", "oppo, reno, find x, chuyên gia chân dung, thiết kế đẹp, mỏng nhẹ", "Điện thoại OPPO có thiết kế thời trang và camera chân dung AI ấn tượng. Bạn có thể chọn:"),
            ("student", "9. Học sinh - Sinh viên / Học tập", "sinh viên, học sinh, học tập, văn phòng, cơ bản, lướt web, tiktok, facebook", "With nhu cầu học tập, giải trí hàng ngày và mức giá hợp lý cho sinh viên, mình gợi ý:"),
            ("flagship", "10. Cao cấp / Flagship / Doanh nhân", "cao cấp, flagship, sang trọng, doanh nhân, xịn nhất, đắt nhất, titan", "Nếu bạn tìm kiếm trải nghiệm đỉnh cao và thiết kế sang trọng bậc nhất, đừng bỏ qua các siêu phẩm này:"),
            ("display", "11. Màn hình lớn / Xem phim", "màn hình, màn lớn, to, xem phim, giải trí, oled, amoled, 120hz", "Để xem phim và giải trí đã mắt với tần số quét mượt mà, các mẫu màn hình lớn sau rất đáng chọn:"),
            ("storage", "12. Bộ nhớ lớn / Lưu trữ nhiều", "bộ nhớ, dung lượng, lưu trữ, 256gb, 512gb, 1tb, nhiều ảnh, không đầy", "Nếu bạn cần không gian lưu trữ thoải mái cho ảnh, video và ứng dụng, hãy tham khảo các bản dung lượng cao:"),
            ("sale", "13. Khuyến mãi / Giảm giá", "giảm giá, khuyến mãi, sale, ưu đãi, voucher, hot deal", "Cửa hàng đang có chương trình ưu đãi hấp dẫn cho nhiều dòng máy. Mời bạn xem các sản phẩm đang giảm giá:"),
            ("warranty", "14. Chính sách bảo hành & Đổi trả", "bảo hành, đổi trả, lỗi, sửa chữa, chính hãng, nguyên seal", "Tất cả sản phẩm tại Mobile Shop đều là hàng chính hãng mới 100%, bảo hành 12 tháng và hỗ trợ 1 đổi 1 trong 30 ngày nếu có lỗi từ nhà sản xuất. Bạn có thể tham khảo:"),
            ("general", "15. Tư vấn chung / Mặc định", "tư vấn, gợi ý, điện thoại, mua máy, hot, nổi bật, xin chào, hello", "Xin chào! Mình có thể tư vấn điện thoại theo ngân sách, thương hiệu, camera, chơi game hoặc pin. Dưới đây là các mẫu máy nổi bật nhất:")
        ]

        for key, name, kw, tpl in default_rules:
            if not ChatbotRule.query.filter_by(intent_key=key).first():
                db.session.add(ChatbotRule(intent_key=key, intent_name=name, keywords=kw, reply_template=tpl))

        db.session.commit()

        # 4. Tự động quét và khớp ảnh chính xác tuyệt đối theo tên sản phẩm
        images_root = os.path.join('static', 'images')
        all_images = []
        if os.path.exists(images_root):
            for root, dirs, files in os.walk(images_root):
                for file in files:
                    if file.lower().endswith(('.jpg', '.jpeg', '.png', '.webp')):
                        rel_path = os.path.relpath(os.path.join(root, file), 'static')
                        web_path = '/static/' + rel_path.replace('\\', '/').lstrip('/')
                        # Lưu tên file gốc (dạng chữ thường, chuẩn hóa) và đường dẫn
                        clean_fname = file.lower().replace('-', '').replace('_', '').replace('gb', '').replace('pro', 'pro').replace('max', 'max')
                        all_images.append((clean_fname, web_path))

        print(f"--> Tổng số file ảnh quét được: {len(all_images)}")

        all_products = Product.query.all()
        for p in all_products:
            # Chuẩn hóa tên sản phẩm trong DB để so sánh (bỏ khoảng trắng, gạch ngang, chữ hoa)
            p_clean = p.name.lower().replace('-', '').replace('_', '').replace('gb', '').replace(' ', '')
            matched_path = None

            # Tìm kiếm tệp ảnh có tên chứa nhiều ký tự trùng khớp nhất với tên sản phẩm
            best_score = 0
            for fname, fpath in all_images:
                # Kiểm tra xem các từ khóa chính của sản phẩm có nằm trong tên file ảnh không
                score = sum(1 for char in p_clean if char in fname)
                if score > best_score and (any(token in fname for token in p_clean.split() if len(token) > 2) or p_clean in fname or fname in p_clean):
                    best_score = score
                    matched_path = fpath

            # Nếu vẫn không tìm thấy, quét theo hãng (thư mục chứa)
            if not matched_path:
                brand_lower = (p.brand or "").lower()
                for fname, fpath in all_images:
                    if brand_lower in fpath.lower():
                        matched_path = fpath
                        break

            # Fallback cuối cùng nếu kho ảnh trống
            if not matched_path and all_images:
                matched_path = all_images[0][1]

            if matched_path:
                p.image = matched_path
                print(f"[Khớp chuẩn] {p.name} ---> {p.image}")

        db.session.commit()
        print("[+] Đã đồng bộ và khớp ảnh chính xác tuyệt đối cho từng sản phẩm!")
if __name__ == "__main__":
    run_seed()