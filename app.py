from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from flask import session, redirect, url_for, flash, request, render_template
from functools import wraps
from datetime import datetime
from sqlalchemy import or_, func
import csv
import io
from datetime import datetime, timedelta
from flask import Response
import json
import re
import uuid
from urllib.parse import quote
import secrets
from authlib.integrations.flask_client import OAuth
import os
import unicodedata
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
import time
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.config["SECRET_KEY"] = "mobile-shop-dev-secret-change-me"
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///mobile_shop.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
db = SQLAlchemy(app)

app.config["GOOGLE_CLIENT_ID"] = os.getenv("GOOGLE_CLIENT_ID", "")
app.config["GOOGLE_CLIENT_SECRET"] = os.getenv("GOOGLE_CLIENT_SECRET", "")
oauth = OAuth(app)

google_oauth = oauth.register(
    name="google",
    client_id=app.config["GOOGLE_CLIENT_ID"],
    client_secret=app.config["GOOGLE_CLIENT_SECRET"],
    server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
    client_kwargs={"scope": "openid email profile"},
)

app.config["FACEBOOK_CLIENT_ID"] = os.getenv(
    "FACEBOOK_CLIENT_ID", "YOUR_FACEBOOK_APP_ID"
)
app.config["FACEBOOK_CLIENT_SECRET"] = os.getenv(
    "FACEBOOK_CLIENT_SECRET", "YOUR_FACEBOOK_APP_SECRET"
)

facebook_oauth = oauth.register(
    name="facebook",
    client_id=app.config["FACEBOOK_CLIENT_ID"],
    client_secret=app.config["FACEBOOK_CLIENT_SECRET"],
    access_token_url="https://graph.facebook.com/v19.0/oauth/access_token",
    authorize_url="https://www.facebook.com/v19.0/dialog/oauth",
    api_base_url="https://graph.facebook.com/v19.0/",
    client_kwargs={"scope": "email public_profile"},
)

# Đảm bảo Flask tự động tạo bảng đúng chuẩn cấu hình model mới nhất mà không làm mất dữ liệu cũ
with app.app_context():
    db.create_all()

# Tự động đồng bộ cấu trúc bảng order chính xác trong thư mục instance hoặc thư mục gốc
with app.app_context():
    db.create_all()
    import sqlite3, os
    
    # Xác định đúng đường dẫn thực tế của Flask (ưu tiên thư mục instance)
    db_path = os.path.join(app.instance_path, "mobile_shop.db")
    if not os.path.exists(db_path):
        db_path = os.path.join(app.root_path, "mobile_shop.db")
        
    if os.path.exists(db_path):
        try:
            conn = sqlite3.connect(db_path)
            cursor = conn.cursor()
            
            # Thêm cột payment_code
            try:
                cursor.execute('ALTER TABLE "order" ADD COLUMN payment_code VARCHAR(100);')
                conn.commit()
            except Exception:
                pass
                
            # Thêm cột expires_at
            try:
                cursor.execute('ALTER TABLE "order" ADD COLUMN expires_at DATETIME;')
                conn.commit()
            except Exception:
                pass
                
            # Thêm cột payment_status
            try:
                cursor.execute('ALTER TABLE "order" ADD COLUMN payment_status VARCHAR(50) DEFAULT "Chưa thanh toán";')
                conn.commit()
            except Exception:
                pass
                
            conn.close()
            print(f"Đã tự động đồng bộ thành công cấu trúc bảng Order cho file: {db_path}")
        except Exception as e:
            print(f"Lỗi đồng bộ DB: {e}")

UPLOAD_DIR = os.path.join(app.root_path, "static", "images", "products")
ALLOWED_EXTS = {"png", "jpg", "jpeg", "webp", "gif"}
os.makedirs(UPLOAD_DIR, exist_ok=True)

def save_product_image(file_storage, fallback_url: str = "") -> str:
    if file_storage and file_storage.filename:
        ext = file_storage.filename.rsplit(".", 1)[-1].lower() if "." in file_storage.filename else ""
        if ext in ALLOWED_EXTS:
            safe_name = secure_filename(file_storage.filename)
            filename = f"{int(time.time())}_{safe_name}"
            file_storage.save(os.path.join(UPLOAD_DIR, filename))
            return f"/static/images/products/{filename}"
    return (fallback_url or "").strip()
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(160), unique=True, nullable=False)
    phone = db.Column(db.String(30))
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), default="customer")
    is_locked = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    orders = db.relationship("Order", backref="user", lazy=True)

class Product(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(160), nullable=False)
    brand = db.Column(db.String(80), nullable=False)
    price = db.Column(db.Integer, nullable=False)
    old_price = db.Column(db.Integer)
    image = db.Column(db.String(500), default="")
    description = db.Column(db.Text, default="")
    specs = db.Column(db.Text, default="")
    rating = db.Column(db.Float, default=5.0)
    reviews = db.Column(db.Integer, default=0)
    stock = db.Column(db.Integer, default=0)
    is_featured = db.Column(db.Boolean, default=False)
    is_new = db.Column(db.Boolean, default=False)
    is_sale = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    order_items = db.relationship("OrderItem", backref="product", lazy=True)


class Order(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    receiver_name = db.Column(db.String(100), nullable=False)
    phone = db.Column(db.String(20), nullable=False)
    address = db.Column(db.String(255), nullable=False)
    payment_method = db.Column(db.String(50), nullable=False)
    total = db.Column(db.Float, nullable=False)
    status = db.Column(db.String(30), default='pending')
    payment_status = db.Column(db.String(50), default='Chưa thanh toán') # Chưa thanh toán, Đã thanh toán, Đã hoàn tiền
    payment_code = db.Column(db.String(100), nullable=True) # Mã giao dịch chuyển khoản / QR
    expires_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    items = db.relationship('OrderItem', backref='order', lazy=True, cascade="all, delete-orphan")

class Category(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    slug = db.Column(db.String(100), unique=True, nullable=False)
    description = db.Column(db.Text, default="") 

class OrderItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey("order.id"), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey("product.id"), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    price = db.Column(db.Integer, nullable=False)

class ChatHistory(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=True)
    user_message = db.Column(db.Text, nullable=False)
    bot_reply = db.Column(db.Text, nullable=False)
    matched_intent = db.Column(db.String(50), default="general")
    recommended_products = db.Column(db.Text, default="")  # Lưu danh sách tên SP đã gợi ý
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class ChatbotRule(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    intent_key = db.Column(db.String(50), unique=True, nullable=False)  # gaming, camera, battery, budget, general
    intent_name = db.Column(db.String(100), nullable=False)
    keywords = db.Column(db.Text, nullable=False)       # Các từ khóa cách nhau bởi dấu phẩy
    reply_template = db.Column(db.Text, nullable=False) # Câu trả lời mẫu hiển thị trước danh sách SP
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class Wishlist(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey("product.id"), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    product = db.relationship("Product", lazy=True)


class Review(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey("product.id"), nullable=False)
    rating = db.Column(db.Integer, default=5)
    comment = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    user = db.relationship("User", lazy=True)
    product = db.relationship("Product", lazy=True)

def current_user():
    uid = session.get("user_id")
    return db.session.get(User, uid) if uid else None

@app.context_processor
def inject_globals():
    cart = session.get("cart", {})
    cart_count = sum(cart.values())

    pending_orders = Order.query.filter_by(status="pending").order_by(Order.created_at.desc()).limit(5).all()
    low_stock_items = Product.query.filter(Product.stock <= 5).order_by(Product.stock.asc()).limit(5).all()

    notif_count = Order.query.filter_by(status="pending").count() + Product.query.filter(Product.stock <= 5).count()

    return {
        "current_user": current_user(),
        "cart_count": cart_count,
        "notif_count": notif_count,
        "pending_orders": pending_orders,
        "low_stock_items": low_stock_items,
    }

def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not current_user():
            flash("Vui lòng đăng nhập để tiếp tục.", "warning")
            return redirect(url_for("login", next=request.path))
        return fn(*args, **kwargs)
    return wrapper

def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        user = current_user()
        if not user:
            flash("Vui lòng đăng nhập tài khoản Quản trị viên.", "warning")
            return redirect(url_for("login", next=request.path))
        if getattr(user, "role", "") != "admin":
            flash("Bạn không có quyền truy cập khu vực quản trị.", "danger")
            return redirect(url_for("home"))
        return fn(*args, **kwargs)
    return wrapper

@app.route("/")
def home():
    q = request.args.get("q", "").strip()
    brand = request.args.get("brand", "").strip()
    sort = request.args.get("sort", "").strip()
    is_filtering = bool(q or brand or sort)

    query = Product.query
    if q:
        query = query.filter(or_(Product.name.ilike(f"%{q}%"), Product.brand.ilike(f"%{q}%")))
    if brand:
        query = query.filter(func.lower(Product.brand) == brand.lower())
    if sort == "bestseller":
        query = query.order_by(Product.reviews.desc(), Product.rating.desc())
    elif sort == "discount":
        query = query.filter(Product.is_sale == True).order_by((Product.old_price - Product.price).desc())
    else:
        query = query.order_by(Product.id.desc())

    filtered_products = query.all() if is_filtering else []

    featured = Product.query.filter_by(is_featured=True).order_by(Product.id.desc()).limit(10).all()
    if not featured:
        featured = Product.query.order_by(Product.id.desc()).limit(10).all()
    newest = Product.query.filter_by(is_new=True).order_by(Product.id.desc()).limit(10).all()
    sale = Product.query.filter_by(is_sale=True).order_by(Product.id.desc()).limit(10).all()

    return render_template(
        "client/home.html",
        featured=featured,
        newest=newest,
        sale=sale,
        filtered_products=filtered_products,
        is_filtering=is_filtering,
        active_brand=brand,
        active_sort=sort
    )

def _normalize_text(text: str) -> str:
    norm = unicodedata.normalize("NFD", (text or "").lower())
    return "".join(ch for ch in norm if unicodedata.category(ch) != "Mn")


def _to_vnd(num_str: str, unit: str | None) -> int:
    val = float(num_str.replace(",", "."))
    if unit in ("tr", "trieu", "m") or val < 1000:
        return int(val * 1_000_000)
    return int(val)


def _rank_products_tfidf(products, query_norm: str, intent_keywords: list[str], limit: int = 4):
    if not products:
        return []
    if len(products) == 1:
        return products[:limit]

    corpus = [
        _normalize_text(
            f"{p.name} {p.brand} {getattr(p, 'description', '') or ''} {getattr(p, 'specs', '') or ''}"
        )
        for p in products
    ]
    vec = TfidfVectorizer(ngram_range=(1, 2))
    matrix = vec.fit_transform(corpus)
    q_vec = vec.transform([query_norm])
    sims = cosine_similarity(q_vec, matrix).ravel()

    scored = []
    for p, doc, sim in zip(products, corpus, sims):
        bonus = 0.15 * sum(1 for kw in intent_keywords if kw in doc)
        rating = float(getattr(p, "rating", 4.5) or 4.5) / 5.0
        stock_bonus = 0.05 if getattr(p, "stock", 1) > 0 else -0.5
        scored.append((float(sim) * 0.65 + bonus + rating * 0.2 + stock_bonus, p))

    scored.sort(key=lambda item: item[0], reverse=True)
    return [p for _, p in scored[:limit]]


@app.route("/api/chatbot", methods=["POST"])
def chatbot_api():
    data = request.get_json(silent=True) or {}
    raw_message = (data.get("message") or "").strip()
    norm_msg = _normalize_text(raw_message)

    # 0. Câu hỏi chính sách / thanh toán / bảo hành
    if any(k in norm_msg for k in ("cod", "qr", "chuyen khoan", "tra gop", "thanh toan")):
        reply = (
            "Cửa hàng hỗ trợ thanh toán COD khi nhận hàng và chuyển khoản QR ngân hàng. "
            "Bạn có thể theo dõi trạng thái xác nhận trong tài khoản hoặc trang quản trị đơn hàng."
        )
        return jsonify({"reply": reply, "products": []})

    if any(k in norm_msg for k in ("bao hanh", "doi tra", "giao hang", "ship")):
        reply = (
            "Sản phẩm được hỗ trợ kiểm tra khi nhận hàng và bảo hành theo chính sách cửa hàng. "
            "Bạn có thể cho mình biết hãng hoặc ngân sách để gợi ý mẫu phù hợp."
        )
        return jsonify({"reply": reply, "products": []})

    min_price = None
    max_price = None
    matched_intent = "filter_price_brand"

    # 1. Phân tích ràng buộc giá (khoảng -> trên -> dưới -> tầm)
    m_range = re.search(
        r"(?:tu|khoang)\s*(\d+(?:[.,]\d+)?)\s*(?:-|den|toi)\s*(\d+(?:[.,]\d+)?)\s*(tr|trieu|m)?",
        norm_msg,
    )
    m_over = re.search(
        r"(?:tren|hon|tu\s+\d+(?:[.,]\d+)?\s*(?:tr|trieu|m)?\s*tro\s*len|>=|>)\s*(\d+(?:[.,]\d+)?)\s*(tr|trieu|m)?",
        norm_msg,
    )
    # Bắt cả dạng "từ 20 triệu trở lên"
    m_from_up = re.search(
        r"tu\s*(\d+(?:[.,]\d+)?)\s*(tr|trieu|m)?\s*tro\s*len",
        norm_msg,
    )
    m_under = re.search(
        r"(?:duoi|it\s*hon|toi\s*da|<=|<)\s*(\d+(?:[.,]\d+)?)\s*(tr|trieu|m)?",
        norm_msg,
    )
    m_around = re.search(
        r"(?:tam|khoang)\s*(\d+(?:[.,]\d+)?)\s*(tr|trieu|m)",
        norm_msg,
    )

    if m_range:
        low = _to_vnd(m_range.group(1), m_range.group(3))
        high = _to_vnd(m_range.group(2), m_range.group(3))
        min_price, max_price = min(low, high), max(low, high)
        matched_intent = "budget_range"
    elif m_from_up:
        min_price = _to_vnd(m_from_up.group(1), m_from_up.group(2))
        matched_intent = "budget_over"
    elif m_over:
        min_price = _to_vnd(m_over.group(1), m_over.group(2))
        matched_intent = "budget_over"
    elif m_under:
        max_price = _to_vnd(m_under.group(1), m_under.group(2))
        matched_intent = "budget_under"
    elif m_around:
        center = _to_vnd(m_around.group(1), m_around.group(2))
        min_price = max(0, center - 3_000_000)
        max_price = center + 3_000_000
        matched_intent = "budget_around"

    # 2. Nhận diện thương hiệu (hỗ trợ nhiều hãng nếu người dùng so sánh)
    brand_map = {
        "apple": "Apple",
        "iphone": "Apple",
        "samsung": "Samsung",
        "galaxy": "Samsung",
        "xiaomi": "Xiaomi",
        "redmi": "Xiaomi",
        "oppo": "OPPO",
        "vivo": "Vivo",
        "realme": "Realme",
    }
    matched_brands = []
    for kw, brand_name in brand_map.items():
        if re.search(rf"\b{re.escape(kw)}\b", norm_msg) and brand_name not in matched_brands:
            matched_brands.append(brand_name)

    # 3. Nhận diện nhu cầu sử dụng
    intent_groups = {
        "gaming": ["gaming", "choi game", "chien game", "fps", "tan nhiet"],
        "camera": ["camera", "chup anh", "quay phim", "zoom", "selfie"],
        "battery": ["pin trau", "sac nhanh", "pin lau"],
        "storage": ["512gb", "1tb", "bo nho lon", "nhieu ram"],
    }
    active_keywords = []
    for intent_name, kws in intent_groups.items():
        if any(kw in norm_msg for kw in kws):
            active_keywords.extend(kws)
            if matched_intent == "filter_price_brand":
                matched_intent = f"intent_{intent_name}"

    is_compare = any(k in norm_msg for k in ("so sanh", "nen chon", "vs"))

    # 4. Lọc cứng theo điều kiện trước
    q = Product.query
    if hasattr(Product, "stock"):
        q = q.filter(Product.stock > 0)
    if matched_brands:
        brand_conds = [Product.brand.ilike(f"%{b}%") for b in matched_brands]
        q = q.filter(db.or_(*brand_conds))
    if min_price is not None:
        q = q.filter(Product.price >= min_price)
    if max_price is not None:
        q = q.filter(Product.price <= max_price)

    candidates = q.all()
    is_fallback = False

    # Fallback đúng chiều (không bao giờ trả máy dưới 5tr khi user hỏi trên 20tr)
    if not candidates:
        is_fallback = True
        fb_q = Product.query
        if hasattr(Product, "stock"):
            fb_q = fb_q.filter(Product.stock > 0)
        if matched_brands:
            fb_q = fb_q.filter(db.or_(*[Product.brand.ilike(f"%{b}%") for b in matched_brands]))

        if min_price is not None and max_price is None:
            candidates = fb_q.order_by(Product.price.desc()).limit(4).all()
            response_html = (
                f"Hiện chưa có mẫu còn hàng từ {min_price:,.0f}đ trở lên. "
                f"Dưới đây là các mẫu có mức giá cao nhất hiện có:"
            )
        elif max_price is not None and min_price is None:
            candidates = fb_q.order_by(Product.price.asc()).limit(4).all()
            response_html = (
                f"Hiện chưa có mẫu còn hàng dưới {max_price:,.0f}đ. "
                f"Dưới đây là các mẫu có mức giá thấp nhất hiện có:"
            )
        else:
            candidates = fb_q.order_by(Product.price.asc()).limit(4).all()
            response_html = "Hiện chưa có mẫu khớp chính xác toàn bộ yêu cầu; dưới đây là các lựa chọn gần nhất:"
    else:
        limit_k = 2 if is_compare else 4
        candidates = _rank_products_tfidf(candidates, norm_msg, active_keywords, limit=limit_k)

        parts = []
        if matched_brands:
            parts.append("hãng " + ", ".join(matched_brands))
        if min_price is not None and max_price is not None:
            parts.append(f"giá {min_price:,.0f}đ – {max_price:,.0f}đ")
        elif min_price is not None:
            parts.append(f"giá từ {min_price:,.0f}đ trở lên")
        elif max_price is not None:
            parts.append(f"giá dưới {max_price:,.0f}đ")
        if active_keywords:
            parts.append("ưu tiên cấu hình theo nhu cầu")

        summary = " · ".join(parts) if parts else "yêu cầu của bạn"
        if is_compare and len(candidates) >= 2:
            p1, p2 = candidates[0], candidates[1]
            response_html = (
                f"So sánh nhanh 2 mẫu phù hợp ({summary}): "
                f"<b>{p1.name}</b> ({p1.price:,.0f}đ) và <b>{p2.name}</b> ({p2.price:,.0f}đ)."
            )
        else:
            response_html = f"Dựa vào {summary}, tôi gợi ý các mẫu điện thoại phù hợp nhất:"

    products_data = [
        {
            "name": p.name,
            "price": "{:,.0f}đ".format(p.price),
            "image": p.image or "https://via.placeholder.com/150",
            "url": f"/product/{p.id}",
        }
        for p in candidates
    ]

    # 5. Lưu lịch sử chat
    if "ChatHistory" in globals() and raw_message:
        try:
            uid = current_user.id if getattr(current_user, "is_authenticated", False) else None
            rec_ids = json.dumps([p.id for p in candidates], ensure_ascii=False)
            log = ChatHistory(
                user_id=uid,
                user_message=raw_message,
                bot_reply=response_html,
                matched_intent=f"{matched_intent}{'_fallback' if is_fallback else ''}",
                recommended_products=rec_ids,
            )
            db.session.add(log)
            db.session.commit()
        except Exception:
            db.session.rollback()

    return jsonify({"reply": response_html, "products": products_data})

# 2. Trang danh sách sản phẩm
@app.route("/products")
def products():
    q = request.args.get("q", "").strip()
    brand = request.args.get("brand", "").strip()
    min_price = request.args.get("min_price", type=int)
    max_price = request.args.get("max_price", type=int)
    sort = request.args.get("sort", "newest")
    query = Product.query
    if q:
        query = query.filter(or_(Product.name.ilike(f"%{q}%"), Product.brand.ilike(f"%{q}%")))
    if brand:
        query = query.filter_by(brand=brand)
    if min_price is not None:
        query = query.filter(Product.price >= min_price)
    if max_price is not None:
        query = query.filter(Product.price <= max_price)

    if sort == "price_asc":
        query = query.order_by(Product.price.asc())
    elif sort == "price_desc":
        query = query.order_by(Product.price.desc())
    elif sort == "rating":
        query = query.order_by(Product.rating.desc())
    elif sort == "name":
        query = query.order_by(Product.name.asc())
    elif sort == "bestseller":
        query = query.order_by(Product.reviews.desc(), Product.rating.desc())
    elif sort == "discount":
        query = query.filter(Product.is_sale == True).order_by((Product.old_price - Product.price).desc())
    else:
        query = query.order_by(Product.created_at.desc())

    items = query.all()
    brands = [x[0] for x in db.session.query(Product.brand).distinct().order_by(Product.brand).all()]
    return render_template("client/products.html", products=items, brands=brands)

# Thêm route riêng cho Bán chạy trên menu nếu người dùng bấm vào tab 'Bán chạy' trên thanh điều hướng
@app.route("/bestseller")
def bestseller():
    return redirect(url_for("products", sort="bestseller"))

# 3. Chi tiết sản phẩm
@app.route("/product/<int:product_id>")
def product_detail(product_id):
    product = db.get_or_404(Product, product_id)
    related = Product.query.filter(Product.brand == product.brand, Product.id != product.id).limit(4).all()
    if len(related) < 4:
        extra = Product.query.filter(Product.id != product.id).limit(4).all()
        seen = {p.id for p in related}
        related += [p for p in extra if p.id not in seen][:4-len(related)]
    return render_template("client/product_detail.html", product=product, related=related)

# 4. Đăng ký & Đăng nhập
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        phone = request.form.get("phone", "").strip()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")
        agree_terms = request.form.get("agree_terms")

        # Lưu lại giá trị cũ (trừ mật khẩu) để người dùng không phải nhập lại khi có lỗi
        form_data = {
            "full_name": full_name,
            "email": email,
            "phone": phone
        }

        # 6. Kiểm tra các trường bắt buộc & định dạng dữ liệu
        if not full_name or len(full_name) < 2:
            flash("Vui lòng nhập họ và tên đầy đủ (ít nhất 2 ký tự).", "danger")
            return render_template("client/register.html", form_data=form_data)

        if not email or not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
            flash("Vui lòng nhập địa chỉ email hợp lệ.", "danger")
            return render_template("client/register.html", form_data=form_data)

        clean_phone = re.sub(r"[\s.-]", "", phone)
        if not clean_phone or not re.match(r"^(0|\+84)[0-9]{9}$", clean_phone):
            flash("Vui lòng nhập số điện thoại hợp lệ (10 chữ số, bắt đầu bằng 0 hoặc +84).", "danger")
            return render_template("client/register.html", form_data=form_data)

        if not password or len(password) < 6:
            flash("Mật khẩu phải có ít nhất 6 ký tự.", "danger")
            return render_template("client/register.html", form_data=form_data)

        # 5. Xác nhận mật khẩu
        if password != confirm_password:
            flash("Mật khẩu xác nhận không khớp với mật khẩu đã nhập.", "danger")
            return render_template("client/register.html", form_data=form_data)

        # 10. Đồng ý điều khoản
        if not agree_terms:
            flash("Bạn cần đồng ý với điều khoản sử dụng để đăng ký tài khoản.", "warning")
            return render_template("client/register.html", form_data=form_data)

        # 7. Kiểm tra email trùng
        if User.query.filter(func.lower(User.email) == email).first():
            flash("Email này đã được sử dụng cho tài khoản khác.", "danger")
            return render_template("client/register.html", form_data=form_data)

        # 8. Kiểm tra số điện thoại trùng
        if User.query.filter(User.phone == clean_phone).first():
            flash("Số điện thoại này đã được đăng ký tài khoản khác.", "danger")
            return render_template("client/register.html", form_data=form_data)

        # 11. Tạo tài khoản và lưu vào cơ sở dữ liệu
        new_user = User(
            full_name=full_name,
            email=email,
            phone=clean_phone,
            password_hash=generate_password_hash(password),
            role="customer",
            is_locked=False
        )
        db.session.add(new_user)
        db.session.commit()

        # 12 & 13. Thông báo thành công và chuyển hướng đến trang Đăng nhập
        flash("Đăng ký tài khoản thành công! Vui lòng đăng nhập để mua sắm.", "success")
        return redirect(url_for("login"))

    return render_template("client/register.html", form_data={})

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email_input = (request.form.get("email") or request.form.get("username") or "").strip()
        password = request.form.get("password", "").strip()
        next_url = request.args.get("next")

        user = User.query.filter_by(email=email_input).first()
        is_valid_pass = False
        if user and hasattr(user, "password_hash") and user.password_hash:
            try:
                is_valid_pass = check_password_hash(user.password_hash, password)
            except Exception:
                pass

        if user and is_valid_pass:
            session["user_id"] = user.id
            session["username"] = getattr(user, "full_name", user.email)
            session["role"] = getattr(user, "role", "customer")
            session["is_admin"] = (session["role"] == "admin")

            # 1. NẾU LÀ ADMIN -> VÀO THẲNG DASHBOARD QUẢN TRỊ
            if session["is_admin"]:
                flash("Đăng nhập thành công với quyền Quản trị viên!", "success")
                return redirect(url_for("admin_dashboard"))

            # 2. NẾU LÀ KHÁCH HÀNG -> VÀO TRANG CHỦ HOẶC TRANG TRƯỚC ĐÓ
            flash(f"Đăng nhập thành công! Xin chào, {session['username']}.", "success")
            return redirect(next_url or url_for("home"))

        flash("Email hoặc mật khẩu không chính xác.", "danger")
    return render_template("client/login.html")


@app.route("/logout")
def logout():
    # Kiểm tra xem trước khi thoát có phải là Admin hay không
    was_admin = session.get("is_admin", False)
    
    # Xóa sạch toàn bộ phiên đăng nhập
    session.clear()
    
    # Nếu là Admin đăng xuất -> quay trở lại đúng giao diện màn hình Đăng nhập
    if was_admin:
        flash("Quản trị viên đã đăng xuất. Vui lòng đăng nhập lại.", "info")
        return redirect(url_for("login"))

    # Nếu là khách hàng đăng xuất -> quay về trang chủ
    flash("Đã đăng xuất thành công.", "info")
    return redirect(url_for("home"))

def _login_or_create_social_user(provider: str, provider_uid: str, email: str, full_name: str, avatar_url: str = ""):
    """Liên kết tài khoản MXH với User trong DB và thiết lập phiên đăng nhập."""
    # 1. Kiểm tra đã từng liên kết tài khoản MXH này chưa
    row = db.session.execute(
        db.text("""
            SELECT user_id FROM social_accounts
            WHERE provider = :provider AND provider_user_id = :uid
        """),
        {"provider": provider, "uid": provider_uid},
    ).fetchone()

    user = User.query.get(row[0]) if row else None

    # 2. Nếu chưa liên kết, tìm theo email (tránh tạo trùng tài khoản nếu khách đã đăng ký bằng email đó)
    if not user and email:
        user = User.query.filter_by(email=email).first()

    # 3. Nếu hoàn toàn là khách mới -> tạo tài khoản User mới
    if not user:
        fallback_email = email or f"{provider}_{provider_uid}@mobileshop.local"
        base_username = (email.split("@")[0] if email else f"{provider}_{provider_uid[:8]}")
        username = base_username
        suffix = 1
        if hasattr(User, "username"):
            while User.query.filter_by(username=username).first():
                username = f"{base_username}{suffix}"
                suffix += 1

        user_kwargs = {"email": fallback_email}
        if hasattr(User, "username"):
            user_kwargs["username"] = username
        if hasattr(User, "full_name"):
            user_kwargs["full_name"] = full_name or username
        elif hasattr(User, "name"):
            user_kwargs["name"] = full_name or username
        if hasattr(User, "password_hash"):
            user_kwargs["password_hash"] = generate_password_hash(secrets.token_urlsafe(24))
        elif hasattr(User, "password"):
            user_kwargs["password"] = generate_password_hash(secrets.token_urlsafe(24))
        if hasattr(User, "role"):
            user_kwargs["role"] = "customer"

        user = User(**user_kwargs)
        db.session.add(user)
        db.session.flush()

    # 4. Lưu/cập nhật bản ghi liên kết trong social_accounts
    if not row:
        db.session.execute(
            db.text("""
                INSERT INTO social_accounts (user_id, provider, provider_user_id, email, avatar_url)
                VALUES (:user_id, :provider, :uid, :email, :avatar)
            """),
            {
                "user_id": user.id,
                "provider": provider,
                "uid": provider_uid,
                "email": email,
                "avatar": avatar_url,
            },
        )

    db.session.commit()

    # 5. Lưu session đăng nhập (tương thích cách lưu session của dự án)
    session["user_id"] = user.id
    session["user_name"] = getattr(user, "full_name", None) or getattr(user, "name", None) or getattr(user, "username", email)
    session["role"] = getattr(user, "role", "customer")


# --- GOOGLE ROUTES ---
@app.route("/auth/google")
def login_google():
    redirect_uri = url_for("auth_google_callback", _external=True)
    print("DEBUG GOOGLE REDIRECT URI:", redirect_uri)
    return google_oauth.authorize_redirect(redirect_uri)


@app.route("/auth/google/callback")
def auth_google_callback():
    try:
        token = google_oauth.authorize_access_token()
        user_info = token.get("userinfo") or google_oauth.get("https://openidconnect.googleapis.com/v1/userinfo").json()

        provider_uid = str(user_info.get("sub", ""))
        email = user_info.get("email", "")
        full_name = user_info.get("name", "")
        avatar = user_info.get("picture", "")

        if not provider_uid:
            flash("Không lấy được thông tin tài khoản Google.", "danger")
            return redirect(url_for("login"))

        _login_or_create_social_user("google", provider_uid, email, full_name, avatar)
        flash(f"Đăng nhập Google thành công! Xin chào {full_name or email}.", "success")
        return redirect(url_for("home"))
    except Exception as e:
        flash(f"Đăng nhập Google thất bại: {e}", "danger")
        return redirect(url_for("login"))


# --- FACEBOOK ROUTES ---
@app.route("/auth/facebook")
def login_facebook():
    redirect_uri = url_for("auth_facebook_callback", _external=True)
    return facebook_oauth.authorize_redirect(redirect_uri)


@app.route("/auth/facebook/callback")
def auth_facebook_callback():
    try:
        facebook_oauth.authorize_access_token()
        resp = facebook_oauth.get("me?fields=id,name,email,picture.type(large)")
        user_info = resp.json()

        provider_uid = str(user_info.get("id", ""))
        email = user_info.get("email", "")
        full_name = user_info.get("name", "")
        avatar = (user_info.get("picture") or {}).get("data", {}).get("url", "")

        if not provider_uid:
            flash("Không lấy được thông tin tài khoản Facebook.", "danger")
            return redirect(url_for("login"))

        _login_or_create_social_user("facebook", provider_uid, email, full_name, avatar)
        flash(f"Đăng nhập Facebook thành công! Xin chào {full_name or 'bạn'}.", "success")
        return redirect(url_for("home"))
    except Exception as e:
        flash(f"Đăng nhập Facebook thất bại: {e}", "danger")
        return redirect(url_for("login"))

# --- CART & CHECKOUT ---
@app.route("/cart")
def cart():
    items, total = get_cart_items()
    discount = session.get("cart_discount", 0)
    coupon_code = session.get("coupon_code", "")
    final_total = max(0, total - discount)
    return render_template(
        "client/cart.html",
        items=items,
        total=total,
        discount=discount,
        coupon_code=coupon_code,
        final_total=final_total
    )

@app.post("/cart/add/<int:product_id>")
def add_to_cart(product_id):
    product = db.get_or_404(Product, product_id)
    cart = session.get("cart", {})
    key = str(product_id)
    qty = max(1, request.form.get("quantity", 1, type=int))
    action = request.form.get("action", "add")

    if product.stock <= 0:
        flash("Sản phẩm tạm hết hàng.", "warning")
        return redirect(request.referrer or url_for("home"))

    current_in_cart = cart.get(key, 0)
    if action == "buy_now" and current_in_cart >= 1:
        return redirect(url_for("checkout"))

    new_qty = current_in_cart + qty
    if new_qty > product.stock:
        flash(f"Trong giỏ đã có {current_in_cart} máy (tối đa {product.stock} máy trong kho).", "warning")
    else:
        cart[key] = new_qty
        session["cart"] = cart
        flash(f"Đã thêm {product.name} vào giỏ hàng.", "success")
        if action == "buy_now":
            return redirect(url_for("checkout"))

    return redirect(request.referrer or url_for("home"))

@app.post("/cart/step/<int:product_id>/<string:delta>")
def step_cart(product_id, delta):
    cart = session.get("cart", {})
    key = str(product_id)
    product = db.session.get(Product, product_id)
    if not product or key not in cart:
        return redirect(url_for("cart"))

    if delta == "inc":
        if cart[key] < product.stock:
            cart[key] += 1
        else:
            flash("Đã đạt số lượng tồn kho tối đa.", "warning")
    elif delta == "dec":
        if cart[key] > 1:
            cart[key] -= 1
        else:
            cart.pop(key, None)

    session["cart"] = cart
    return redirect(url_for("cart"))

@app.post("/cart/update")
def update_cart():
    cart = session.get("cart", {})
    for key in list(cart.keys()):
        qty = request.form.get(f"qty_{key}", type=int)
        product = db.session.get(Product, int(key))
        if not product or not qty or qty < 1:
            cart.pop(key, None)
        else:
            cart[key] = min(qty, product.stock)
    session["cart"] = cart
    return redirect(url_for("cart"))

@app.get("/cart/remove/<int:product_id>")
def remove_cart(product_id):
    cart = session.get("cart", {})
    cart.pop(str(product_id), None)
    session["cart"] = cart
    if not cart:
        session.pop("cart_discount", None)
        session.pop("coupon_code", None)
    return redirect(url_for("cart"))

@app.post("/cart/remove-selected")
def remove_selected_cart():
    selected_ids = request.form.getlist("selected_ids")
    cart = session.get("cart", {})
    for pid in selected_ids:
        cart.pop(str(pid), None)
    session["cart"] = cart
    if not cart:
        session.pop("cart_discount", None)
        session.pop("coupon_code", None)
    flash("Đã xóa các sản phẩm đã chọn khỏi giỏ hàng.", "info")
    return redirect(url_for("cart"))

@app.post("/cart/clear")
def clear_cart():
    session["cart"] = {}
    session.pop("cart_discount", None)
    session.pop("coupon_code", None)
    flash("Đã xóa toàn bộ sản phẩm trong giỏ hàng.", "info")
    return redirect(url_for("cart"))

@app.post("/cart/coupon")
def apply_coupon():
    code = request.form.get("coupon_code", "").strip().upper()
    items, total = get_cart_items()
    if not items:
        return redirect(url_for("cart"))

    coupons = {
        "MOBILESHOP300": 300_000,
        "GIAM500K": 500_000,
        "SINHVIEN": 200_000
    }
    if code in coupons:
        session["coupon_code"] = code
        session["cart_discount"] = min(coupons[code], total)
        flash(f"Áp dụng mã {code} thành công (-{session['cart_discount']:,.0f}₫)!", "success")
    else:
        session.pop("coupon_code", None)
        session.pop("cart_discount", None)
        flash("Mã giảm giá không hợp lệ. Thử mã: MOBILESHOP300 hoặc GIAM500K.", "warning")
    return redirect(url_for("cart"))

@app.route("/checkout", methods=["GET", "POST"])
@login_required
def checkout():
    items, total = get_cart_items()
    if not items:
        flash("Giỏ hàng đang trống.", "warning")
        return redirect(url_for("products"))

    discount = session.get("cart_discount", 0)
    final_total = max(0, total - discount)

    if request.method == "POST":
        user = current_user()
        payment_method = request.form.get("payment_method", "COD")
        
        # Sinh mã nội dung chuyển khoản độc nhất cho VietQR (VD: MS10245)
        payment_code = f"MS{uuid.uuid4().hex[:6].upper()}" if payment_method == "VIETQR" else None
        # Thời hạn thanh toán 15 phút
        expires_at = datetime.utcnow() + timedelta(minutes=15) if payment_method == "VIETQR" else None

        order = Order(
            user_id=user.id,
            receiver_name=request.form["receiver_name"].strip(),
            phone=request.form["phone"].strip(),
            address=request.form["address"].strip(),
            payment_method=payment_method,
            total=final_total,
            payment_code=payment_code,
            expires_at=expires_at
        )
        db.session.add(order)
        
        for product, qty, subtotal in items:
            if qty > product.stock:
                flash(f"Sản phẩm {product.name} không đủ tồn kho.", "danger")
                db.session.rollback()
                return redirect(url_for("cart"))
            product.stock -= qty
            db.session.add(OrderItem(order=order, product_id=product.id, quantity=qty, price=product.price))
            
        db.session.commit()
        session["cart"] = {}
        session.pop("cart_discount", None)
        session.pop("coupon_code", None)

        # Nếu chọn VietQR, điều hướng sang trang quét mã kèm bộ đếm ngược 15 phút
        if order.payment_method == "VIETQR":
            flash(f"Đặt hàng thành công! Vui lòng quét mã QR thanh toán trong vòng 15 phút.", "success")
            return redirect(url_for("payment_qr", order_id=order.id))

        flash(f"Đặt hàng thành công! Mã đơn #{order.id}.", "success")
        return redirect(url_for("orders"))

    return render_template(
        "client/checkout.html",
        items=items,
        total=total,
        discount=discount,
        final_total=final_total
    )

# ==========================================
# CẤU HÌNH VIETQR & WEBHOOK ĐỐI SOÁT
# ==========================================
BANK_ID = "MB"
ACCOUNT_NO = "0772353056"
ACCOUNT_NAME = "NONG HONG THIEN"
QR_TEMPLATE = "compact2"
PAYMENT_TIMEOUT_MINUTES = 5
WEBHOOK_SECRET = "MOBILE_SHOP_SECRET_2026"


def build_vietqr_url(order_id: int, amount: float) -> str:
    transfer_content = f"TT don hang {order_id}"
    encoded_info = quote(transfer_content)
    encoded_name = quote(ACCOUNT_NAME)
    amount_int = int(round(amount))
    return (
        f"https://img.vietqr.io/image/{BANK_ID}-{ACCOUNT_NO}-{QR_TEMPLATE}.png"
        f"?amount={amount_int}&addInfo={encoded_info}&accountName={encoded_name}"
    )


def _parse_dt(value):
    if not value:
        return None
    if isinstance(value, datetime):
        return value
    return datetime.fromisoformat(str(value))


def _sync_order_payment_expiration(order):
    now = datetime.now()
    expires_dt = _parse_dt(getattr(order, "payment_expires_at", None))
    current_pay_status = getattr(order, "payment_status", None) or "pending"

    if current_pay_status == "pending" and expires_dt and now >= expires_dt:
        order.payment_status = "expired"
        db.session.commit()
        current_pay_status = "expired"

    remaining_seconds = 0
    if current_pay_status == "pending" and expires_dt:
        remaining_seconds = max(0, int((expires_dt - now).total_seconds()))

    return current_pay_status, expires_dt, remaining_seconds


@app.route("/payment-qr/<int:order_id>")
@login_required
def payment_qr(order_id):
    order = Order.query.get_or_404(order_id)

    if not getattr(order, "payment_status", None):
        order.payment_status = "pending"

    if order.payment_status == "pending" and not getattr(order, "payment_expires_at", None):
        order.payment_expires_at = (
            datetime.now() + timedelta(minutes=PAYMENT_TIMEOUT_MINUTES)
        ).isoformat()
        db.session.commit()

    payment_status, expires_dt, remaining_seconds = _sync_order_payment_expiration(order)
    qr_url = build_vietqr_url(order.id, order.total)

    return render_template(
        "client/payment_qr.html",
        order=order,
        qr_url=qr_url,
        payment_status=payment_status,
        expires_at_iso=expires_dt.isoformat() if expires_dt else "",
        remaining_seconds=remaining_seconds,
        bank_name="MB Bank",
        account_no=ACCOUNT_NO,
        account_name=ACCOUNT_NAME,
        transfer_content=f"TT don hang {order.id}",
    )


# ==========================================
# API POLLING TRẠNG THÁI THANH TOÁN
# ==========================================
@app.route("/api/payment/status/<int:order_id>", methods=["GET"])
@login_required
def api_payment_status(order_id):
    order = Order.query.get_or_404(order_id)
    payment_status, _, remaining_seconds = _sync_order_payment_expiration(order)

    return jsonify({
        "order_id": order.id,
        "order_status": order.status,
        "payment_status": payment_status,
        "remaining_seconds": remaining_seconds,
        "paid_at": getattr(order, "paid_at", None),
    })


# ==========================================
# WEBHOOK XÁC NHẬN GIAO DỊCH TỪ HỆ THỐNG / NGÂN HÀNG
# ==========================================
@app.route("/api/payment/webhook", methods=["POST"])
def api_payment_webhook():
    secret = request.headers.get("X-Webhook-Secret") or request.args.get("token")
    if secret != WEBHOOK_SECRET:
        return jsonify({"success": False, "message": "Unauthorized webhook"}), 401

    payload = request.get_json(silent=True) or {}
    content = str(payload.get("content", ""))
    amount_in = int(payload.get("transferAmount", 0) or 0)
    tx_code = str(payload.get("referenceCode", "") or "").strip()

    match = re.search(r"TT\s*don\s*hang\s*#?(\d+)", content, re.IGNORECASE)
    if not match:
        return jsonify({"success": False, "message": "Không tìm thấy mã đơn hàng trong nội dung"}), 400

    order_id = int(match.group(1))
    order = Order.query.get(order_id)
    if not order:
        return jsonify({"success": False, "message": "Đơn hàng không tồn tại"}), 404

    expected_amount = int(round(float(order.total or 0)))
    if amount_in < expected_amount:
        return jsonify({
            "success": False,
            "message": f"Số tiền chuyển khoản ({amount_in}) nhỏ hơn tổng đơn ({expected_amount})",
        }), 400

    # Chống xử lý trùng lặp theo mã giao dịch nếu có
    if tx_code:
        existing_tx = db.session.execute(
            db.text("SELECT id FROM payment_transactions WHERE transaction_code = :code"),
            {"code": tx_code},
        ).fetchone()
        if existing_tx:
            return jsonify({
                "success": True,
                "order_id": order.id,
                "payment_status": order.payment_status,
                "duplicate": True,
            })

    db.session.execute(
        db.text("""
            INSERT INTO payment_transactions
                (order_id, gateway, transaction_code, amount, content, raw_payload)
            VALUES
                (:order_id, 'vietqr', :tx_code, :amount, :content, :raw_payload)
        """),
        {
            "order_id": order.id,
            "tx_code": tx_code or None,
            "amount": amount_in,
            "content": content,
            "raw_payload": json.dumps(payload, ensure_ascii=False),
        },
    )

    order.payment_status = "paid"
    order.paid_at = datetime.now().isoformat()
    if order.status == "pending":
        order.status = "confirmed"

    db.session.commit()
    return jsonify({
        "success": True,
        "order_id": order.id,
        "order_status": order.status,
        "payment_status": order.payment_status,
        "paid_at": order.paid_at,
    })
@app.route("/account")
@login_required
def account():
    # Lấy danh sách đơn hàng của người dùng đang đăng nhập để hiển thị trong trang tài khoản
    user_orders = Order.query.filter_by(user_id=current_user().id).order_by(Order.created_at.desc()).all()
    return render_template("client/account.html", orders=user_orders)
@app.route("/orders")
@login_required
def orders():
    if hasattr(Order, "user_id") and hasattr(current_user, "id"):
        user_orders = (
            Order.query.filter_by(user_id=current_user.id)
            .order_by(Order.id.desc())
            .all()
        )
    else:
        user_orders = Order.query.order_by(Order.id.desc()).all()

    changed = False
    for order in user_orders:
        pay_status, _, _ = _sync_order_payment_expiration(order)
        if getattr(order, "payment_status", None) != pay_status:
            order.payment_status = pay_status
            changed = True

    if changed:
        db.session.commit()

    return render_template("client/orders.html", orders=user_orders)

# --- SO SÁNH SẢN PHẨM ---
@app.route("/compare")
def compare_products():
    compare_ids = session.get("compare", [])
    items = Product.query.filter(Product.id.in_(compare_ids)).all() if compare_ids else []
    return render_template("client/compare.html", products=items)

@app.post("/compare/toggle/<int:product_id>")
def toggle_compare(product_id):
    compare_ids = session.get("compare", [])
    if product_id in compare_ids:
        compare_ids.remove(product_id)
        flash("Đã xóa sản phẩm khỏi danh sách so sánh.", "info")
    else:
        if len(compare_ids) >= 3:
            compare_ids.pop(0)
        compare_ids.append(product_id)
        flash("Đã thêm sản phẩm vào bảng so sánh.", "success")
    session["compare"] = compare_ids
    return redirect(request.referrer or url_for("compare_products"))

def get_cart_items():
    cart = session.get("cart", {})
    items = []
    total = 0
    for pid_str, qty in cart.items():
        product = db.session.get(Product, int(pid_str))
        if product:
            subtotal = product.price * qty
            total += subtotal
            items.append((product, qty, subtotal))
    return items, total

# --- SẢN PHẨM YÊU THÍCH ---
@app.route("/wishlist")
@login_required
def wishlist():
    items = Wishlist.query.filter_by(user_id=current_user().id).order_by(Wishlist.created_at.desc()).all()
    return render_template("client/wishlist.html", wishlist_items=items)

@app.post("/wishlist/toggle/<int:product_id>")
@login_required
def toggle_wishlist(product_id):
    uid = current_user().id
    exist = Wishlist.query.filter_by(user_id=uid, product_id=product_id).first()
    if exist:
        db.session.delete(exist)
        flash("Đã bỏ khỏi danh sách yêu thích.", "info")
    else:
        db.session.add(Wishlist(user_id=uid, product_id=product_id))
        flash("Đã lưu vào sản phẩm yêu thích!", "success")
    db.session.commit()
    return redirect(request.referrer or url_for("wishlist"))

# --- ĐÁNH GIÁ SẢN PHẨM ---
@app.post("/product/<int:product_id>/review")
@login_required
def add_review(product_id):
    db.get_or_404(Product, product_id)
    rating = max(1, min(5, request.form.get("rating", 5, type=int)))
    comment = request.form.get("comment", "").strip()
    if not comment:
        flash("Vui lòng nhập nội dung đánh giá.", "warning")
        return redirect(url_for("product_detail", product_id=product_id))
    db.session.add(Review(user_id=current_user().id, product_id=product_id, rating=rating, comment=comment))
    db.session.commit()
    flash("Cảm ơn bạn đã gửi đánh giá sản phẩm!", "success")
    return redirect(url_for("product_detail", product_id=product_id))

@app.route("/my-reviews")
@login_required
def my_reviews():
    reviews = Review.query.filter_by(user_id=current_user().id).order_by(Review.created_at.desc()).all()
    return render_template("client/my_reviews.html", reviews=reviews)

# --- CẬP NHẬT HỒ SƠ & HỦY ĐƠN PHÍA KHÁCH HÀNG ---
@app.post("/account/update")
@login_required
def update_account():
    user = current_user()
    user.full_name = request.form.get("full_name", user.full_name).strip()
    user.phone = request.form.get("phone", "").strip()
    new_pass = request.form.get("new_password", "").strip()
    if new_pass:
        user.password_hash = generate_password_hash(new_pass)
    db.session.commit()
    session["username"] = user.full_name
    flash("Đã cập nhật thông tin tài khoản.", "success")
    return redirect(url_for("account"))

@app.post("/orders/<int:order_id>/cancel")
@login_required
def client_cancel_order(order_id):
    order = db.get_or_404(Order, order_id)
    if order.user_id != current_user().id or order.status != "pending":
        flash("Chỉ có thể hủy đơn hàng đang ở trạng thái Chờ xác nhận.", "warning")
        return redirect(url_for("orders"))
    for item in order.items:
        if item.product:
            item.product.stock += item.quantity
    order.status = "cancelled"
    db.session.commit()
    flash(f"Đã hủy đơn hàng #{order.id}.", "info")
    return redirect(url_for("orders"))

# ---------- Admin ----------
@app.route("/admin")
@app.route("/admin/dashboard")
@admin_required
def admin_dashboard():
    revenue = db.session.query(func.coalesce(func.sum(Order.total), 0)).filter(Order.status != "cancelled").scalar()
    order_count = Order.query.count()
    customer_count = User.query.filter_by(role="customer").count()
    product_count = Product.query.count()
    brand_stats = db.session.query(
        Product.brand,
        func.coalesce(func.sum(OrderItem.quantity), 0).label("qty"),
        func.coalesce(func.sum(OrderItem.quantity * OrderItem.price), 0).label("revenue")
    ).join(OrderItem, Product.id == OrderItem.product_id).join(Order, Order.id == OrderItem.order_id).filter(Order.status != "cancelled").group_by(Product.brand).order_by(func.sum(OrderItem.quantity * OrderItem.price).desc()).all()
    recent_orders = Order.query.order_by(Order.created_at.desc()).limit(8).all()
    return render_template("admin/dashboard.html", revenue=revenue, order_count=order_count,
                           customer_count=customer_count, product_count=product_count,
                           brand_stats=brand_stats, recent_orders=recent_orders)


def get_report_data(start_date_str, end_date_str):
    """Hàm dùng chung để truy vấn dữ liệu thống kê theo khoảng thời gian"""
    today = datetime.now().date()
    try:
        start_date = datetime.strptime(start_date_str, "%Y-%m-%d").date() if start_date_str else (today - timedelta(days=30))
    except ValueError:
        start_date = today - timedelta(days=30)

    try:
        end_date = datetime.strptime(end_date_str, "%Y-%m-%d").date() if end_date_str else today
    except ValueError:
        end_date = today

    start_dt = datetime.combine(start_date, datetime.min.time())
    end_dt = datetime.combine(end_date, datetime.max.time())

    # 1. Thống kê doanh thu trong khoảng thời gian (loại trừ đơn đã hủy)
    valid_orders_query = Order.query.filter(
        Order.created_at >= start_dt,
        Order.created_at <= end_dt,
        Order.status != "cancelled"
    )
    total_revenue = db.session.query(func.coalesce(func.sum(Order.total), 0)).filter(
        Order.created_at >= start_dt,
        Order.created_at <= end_dt,
        Order.status != "cancelled"
    ).scalar()

    # Doanh thu theo từng ngày để vẽ biểu đồ đường
    daily_rev_rows = db.session.query(
        func.date(Order.created_at).label("day"),
        func.coalesce(func.sum(Order.total), 0).label("rev")
    ).filter(
        Order.created_at >= start_dt,
        Order.created_at <= end_dt,
        Order.status != "cancelled"
    ).group_by(func.date(Order.created_at)).order_by(func.date(Order.created_at)).all()

    daily_labels = [str(r.day) for r in daily_rev_rows]
    daily_values = [int(r.rev) for r in daily_rev_rows]

    # 2. Thống kê số lượng đơn hàng theo trạng thái trong kỳ
    all_period_orders = Order.query.filter(Order.created_at >= start_dt, Order.created_at <= end_dt).all()
    status_counts = {
        "pending": 0,
        "confirmed": 0,
        "shipping": 0,
        "completed": 0,
        "cancelled": 0
    }
    for o in all_period_orders:
        if o.status in status_counts:
            status_counts[o.status] += 1
        else:
            status_counts[o.status] = 1

    # 3. Thống kê sản phẩm bán chạy (Top 10)
    top_products = db.session.query(
        Product.id,
        Product.name,
        Product.brand,
        func.coalesce(func.sum(OrderItem.quantity), 0).label("sold_qty"),
        func.coalesce(func.sum(OrderItem.quantity * OrderItem.price), 0).label("revenue")
    ).join(OrderItem, Product.id == OrderItem.product_id)\
     .join(Order, Order.id == OrderItem.order_id)\
     .filter(
         Order.created_at >= start_dt,
         Order.created_at <= end_dt,
         Order.status != "cancelled"
     ).group_by(Product.id, Product.name, Product.brand)\
      .order_by(func.sum(OrderItem.quantity).desc()).limit(10).all()

    # 4. Thống kê doanh thu theo hãng
    brand_stats = db.session.query(
        Product.brand,
        func.coalesce(func.sum(OrderItem.quantity), 0).label("sold_qty"),
        func.coalesce(func.sum(OrderItem.quantity * OrderItem.price), 0).label("revenue")
    ).join(OrderItem, Product.id == OrderItem.product_id)\
     .join(Order, Order.id == OrderItem.order_id)\
     .filter(
         Order.created_at >= start_dt,
         Order.created_at <= end_dt,
         Order.status != "cancelled"
     ).group_by(Product.brand)\
      .order_by(func.sum(OrderItem.quantity * OrderItem.price).desc()).all()

    # 5. Thống kê khách hàng (Tổng số & Khách mới đăng ký trong kỳ)
    total_customers = User.query.filter_by(role="customer").count()
    new_customers = User.query.filter(
        User.role == "customer",
        User.created_at >= start_dt,
        User.created_at <= end_dt
    ).count()

    # 6. Thống kê tồn kho hiện tại (Còn hàng > 5, Sắp hết 1..5, Hết hàng == 0)
    in_stock_count = Product.query.filter(Product.stock > 5).count()
    low_stock_products = Product.query.filter(Product.stock > 0, Product.stock <= 5).order_by(Product.stock.asc()).all()
    out_of_stock_products = Product.query.filter(Product.stock <= 0).all()

    return {
        "start_date": start_date.strftime("%Y-%m-%d"),
        "end_date": end_date.strftime("%Y-%m-%d"),
        "total_revenue": total_revenue,
        "total_orders": len(all_period_orders),
        "daily_labels": daily_labels,
        "daily_values": daily_values,
        "status_counts": status_counts,
        "top_products": top_products,
        "brand_stats": brand_stats,
        "total_customers": total_customers,
        "new_customers": new_customers,
        "in_stock_count": in_stock_count,
        "low_stock_products": low_stock_products,
        "out_of_stock_products": out_of_stock_products
    }

@app.route("/admin/reports")
@admin_required
def admin_reports():
    start_date = request.args.get("start_date", "").strip()
    end_date = request.args.get("end_date", "").strip()
    data = get_report_data(start_date, end_date)
    return render_template("admin/reports.html", data=data, order_statuses=ORDER_STATUSES)

# Xuất báo cáo ra file Excel (CSV chuẩn UTF-8 BOM mở trực tiếp bằng Excel không lỗi font)
@app.route("/admin/reports/export-excel")
@admin_required
def admin_reports_export_excel():
    start_date = request.args.get("start_date", "").strip()
    end_date = request.args.get("end_date", "").strip()
    data = get_report_data(start_date, end_date)

    output = io.StringIO()
    writer = csv.writer(output)

    writer.writerow(["BAO CAO THONG KE KINH DOANH - MOBILE SHOP"])
    writer.writerow([f"Tu ngay: {data['start_date']}", f"Den ngay: {data['end_date']}"])
    writer.writerow([])

    writer.writerow(["1. TONG QUAN"])
    writer.writerow(["Tong doanh thu (VND)", data["total_revenue"]])
    writer.writerow(["Tong so don hang", data["total_orders"]])
    writer.writerow(["Tong khach hang", data["total_customers"]])
    writer.writerow(["Khach hang moi trong ky", data["new_customers"]])
    writer.writerow([])

    writer.writerow(["2. THONG KE DON HANG THEO TRANG THAI"])
    writer.writerow(["Trang thai", "So luong"])
    for st_key, count in data["status_counts"].items():
        label = ORDER_STATUSES.get(st_key, {}).get("label", st_key)
        writer.writerow([label, count])
    writer.writerow([])

    writer.writerow(["3. DOANH THU THEO HANG"])
    writer.writerow(["Thuong hieu", "So luong ban", "Doanh thu (VND)"])
    for b in data["brand_stats"]:
        writer.writerow([b.brand, b.sold_qty, b.revenue])
    writer.writerow([])

    writer.writerow(["4. TOP SAN PHAM BAN CHAY"])
    writer.writerow(["Ma SP", "Ten san pham", "Hang", "Da ban", "Doanh thu (VND)"])
    for p in data["top_products"]:
        writer.writerow([p.id, p.name, p.brand, p.sold_qty, p.revenue])
    writer.writerow([])

    writer.writerow(["5. TON KHO CANH BAO (SAP HET & HET HANG)"])
    writer.writerow(["Ma SP", "Ten san pham", "Hang", "Ton kho hien tai"])
    for p in data["out_of_stock_products"] + data["low_stock_products"]:
        writer.writerow([p.id, p.name, p.brand, p.stock])

    # Thêm UTF-8 BOM (\ufeff) để Microsoft Excel hiển thị tiếng Việt chuẩn xác
    csv_bytes = ("\ufeff" + output.getvalue()).encode("utf-8")
    filename = f"Bao_Cao_MobileShop_{data['start_date']}_den_{data['end_date']}.csv"

    return Response(
        csv_bytes,
        mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )

@app.route("/admin/products", methods=["GET", "POST"])
@admin_required
def admin_products():
    if request.method == "POST":
        image_path = save_product_image(
            request.files.get("image_file"),
            request.form.get("image", ""),
        )
        p = Product(
            name=request.form["name"].strip(),
            brand=request.form["brand"].strip(),
            price=request.form.get("price", type=int) or 0,
            old_price=request.form.get("old_price", type=int),
            image=image_path,
            description=request.form.get("description", ""),
            specs=request.form.get("specs", ""),
            rating=request.form.get("rating", type=float) or 5.0,
            stock=request.form.get("stock", type=int) or 0,
            is_featured="is_featured" in request.form,
            is_new="is_new" in request.form,
            is_sale="is_sale" in request.form
        )
        db.session.add(p)
        db.session.commit()
        flash("Đã thêm sản phẩm mới thành công.", "success")
        return redirect(url_for("admin_products"))

    q = request.args.get("q", "").strip()
    brand_filter = request.args.get("brand", "").strip()
    stock_filter = request.args.get("stock_status", "").strip()

    query = Product.query
    if q:
        query = query.filter(or_(Product.name.ilike(f"%{q}%"), Product.brand.ilike(f"%{q}%")))
    if brand_filter:
        query = query.filter(Product.brand == brand_filter)
    if stock_filter == "in_stock":
        query = query.filter(Product.stock > 5)
    elif stock_filter == "low_stock":
        query = query.filter(Product.stock > 0, Product.stock <= 5)
    elif stock_filter == "out_of_stock":
        query = query.filter(Product.stock <= 0)

    brands = [b[0] for b in db.session.query(Product.brand).distinct().order_by(Product.brand).all()]
    products_list = query.order_by(Product.id.desc()).all()

    return render_template(
        "admin/products.html",
        products=products_list,
        brands=brands,
        q=q,
        brand_filter=brand_filter,
        stock_filter=stock_filter
    )

@app.post("/admin/products/edit/<int:product_id>")
@admin_required
def admin_edit_product(product_id):
    p = db.get_or_404(Product, product_id)
    p.name = request.form["name"].strip()
    p.brand = request.form["brand"].strip()
    p.price = request.form.get("price", type=int) or 0
    p.old_price = request.form.get("old_price", type=int)

    new_image = save_product_image(
        request.files.get("image_file"),
        request.form.get("image", ""),
    )
    if new_image:
        p.image = new_image

    p.description = request.form.get("description", "")
    p.specs = request.form.get("specs", "")
    p.stock = request.form.get("stock", type=int) or 0
    p.is_featured = "is_featured" in request.form
    p.is_new = "is_new" in request.form
    p.is_sale = "is_sale" in request.form

    db.session.commit()
    flash(f"Đã cập nhật thông tin sản phẩm '{p.name}'.", "success")
    return redirect(url_for("admin_products"))

@app.route("/admin/products/delete/<int:product_id>", methods=["POST"])
@admin_required
def admin_delete_product(product_id):
    p = db.get_or_404(Product, product_id)
    if p.order_items:
        flash("Không thể xóa sản phẩm đã có trong đơn hàng. Hãy để tồn kho về 0 hoặc chỉnh sửa sản phẩm.", "warning")
    else:
        db.session.delete(p)
        db.session.commit()
        flash("Đã xóa sản phẩm.", "success")
    return redirect(url_for("admin_products"))

ORDER_STATUSES = {
    "pending": {"label": "Chờ xác nhận", "badge": "bg-warning text-dark"},
    "confirmed": {"label": "Đã xác nhận", "badge": "bg-primary"},
    "shipping": {"label": "Đang giao", "badge": "bg-info text-dark"},
    "completed": {"label": "Hoàn thành", "badge": "bg-success"},
    "cancelled": {"label": "Đã hủy", "badge": "bg-danger"}
}
@app.route("/admin/orders")
@admin_required
def admin_orders():
    q = request.args.get("q", "").strip()
    status_filter = request.args.get("status", "").strip()
    date_filter = request.args.get("date", "").strip()

    query = Order.query.join(User)

    # Tìm kiếm theo mã đơn, họ tên hoặc số điện thoại
    if q:
        clean_q = q.replace("#", "")
        if clean_q.isdigit():
            query = query.filter(
                or_(
                    Order.id == int(clean_q),
                    User.full_name.ilike(f"%{q}%"),
                    User.phone.ilike(f"%{q}%")
                )
            )
        else:
            query = query.filter(
                or_(
                    User.full_name.ilike(f"%{q}%"),
                    User.phone.ilike(f"%{q}%")
                )
            )

    # Lọc theo trạng thái
    if status_filter and status_filter in ORDER_STATUSES:
        query = query.filter(Order.status == status_filter)

    # Lọc theo ngày đặt (YYYY-MM-DD)
    if date_filter:
        try:
            target_date = datetime.strptime(date_filter, "%Y-%m-%d").date()
            query = query.filter(func.date(Order.created_at) == target_date)
        except ValueError:
            pass

    orders = query.order_by(Order.created_at.desc()).all()

    return render_template(
        "admin/orders.html",
        orders=orders,
        order_statuses=ORDER_STATUSES,
        q=q,
        status_filter=status_filter,
        date_filter=date_filter
    )

@app.route("/admin/orders/<int:order_id>")
@admin_required
def admin_order_detail(order_id):
    order = db.get_or_404(Order, order_id)
    return render_template(
        "admin/order_detail.html",
        order=order,
        order_statuses=ORDER_STATUSES
    )

@app.post("/admin/orders/<int:order_id>/status")
@admin_required
def admin_order_status(order_id):
    order = db.get_or_404(Order, order_id)
    new_status = request.form.get("status", "").strip()

    if new_status not in ORDER_STATUSES:
        flash("Trạng thái đơn hàng không hợp lệ.", "danger")
        return redirect(request.referrer or url_for("admin_orders"))

    if order.status == "cancelled":
        flash("Không thể cập nhật trạng thái cho đơn hàng đã bị hủy.", "warning")
        return redirect(request.referrer or url_for("admin_orders"))

    if order.status == "completed" and new_status != "completed":
        flash("Đơn hàng đã hoàn thành, không thể thay đổi trạng thái khác.", "warning")
        return redirect(request.referrer or url_for("admin_orders"))

    order.status = new_status
    db.session.commit()
    flash(f"Đã cập nhật đơn hàng #{order.id} sang trạng thái '{ORDER_STATUSES[new_status]['label']}'.", "success")
    return redirect(request.referrer or url_for("admin_orders"))

@app.post("/admin/orders/<int:order_id>/cancel")
@admin_required
def admin_order_cancel(order_id):
    order = db.get_or_404(Order, order_id)

    if order.status == "cancelled":
        flash("Đơn hàng này đã bị hủy từ trước.", "info")
        return redirect(request.referrer or url_for("admin_orders"))

    if order.status == "completed":
        flash("Đơn hàng đã hoàn thành, không thể hủy.", "danger")
        return redirect(request.referrer or url_for("admin_orders"))

    # Hoàn lại số lượng vào tồn kho sản phẩm
    for item in order.items:
        if item.product:
            if hasattr(item.product, "stock"):
                item.product.stock += item.quantity

    order.status = "cancelled"
    db.session.commit()
    flash(f"Đã hủy đơn hàng #{order.id} và hoàn lại số lượng tồn kho thành công.", "success")
    return redirect(request.referrer or url_for("admin_orders"))

# 5. IN HÓA ĐƠN
# ==============================================================================
@app.route("/admin/orders/<int:order_id>/invoice")
@admin_required
def admin_order_invoice(order_id):
    order = db.get_or_404(Order, order_id)
    return render_template(
        "admin/order_invoice.html",
        order=order,
        order_statuses=ORDER_STATUSES
    )

def classify_customer(order_count, total_spent):
    """
    Phân loại khách hàng:
    - VIP: Tổng chi tiêu >= 30.000.000 đ hoặc >= 5 đơn thành công
    - Thân thiết: Tổng chi tiêu >= 10.000.000 đ hoặc >= 2 đơn thành công
    - Tiềm năng: Đã có ít nhất 1 đơn thành công
    - Mới: Chưa có đơn hàng nào
    """
    if total_spent >= 30_000_000 or order_count >= 5:
        return {"tag": "VIP", "badge_class": "bg-warning text-dark"}
    elif total_spent >= 10_000_000 or order_count >= 2:
        return {"tag": "Thân thiết", "badge_class": "bg-primary"}
    elif order_count >= 1:
        return {"tag": "Tiềm năng", "badge_class": "bg-info text-dark"}
    return {"tag": "Khách mới", "badge_class": "bg-secondary"}

PAYMENT_STATUS_LABELS = {
    "pending": ("Chờ thanh toán", "warning text-dark"),
    "confirmed": ("Đã thanh toán", "success"),
    "paid": ("Đã thanh toán", "success"),
    "failed": ("Thanh toán thất bại", "danger"),
    "expired": ("Đã hết hạn", "secondary"),
    "refunded": ("Đã hoàn tiền", "info text-dark"),
}


def _normalize_payment_status(raw_status: str) -> str:
  s = (raw_status or "pending").strip().lower()
  if s in ("confirmed", "paid", "completed", "success"):
    return "paid"
  if s in ("failed", "error"):
    return "failed"
  if s in ("expired",):
    return "expired"
  if s in ("refunded", "refund"):
    return "refunded"
  return "pending"


def _get_payment_method(order) -> str:
  method = (
      getattr(order, "payment_method", None)
      or getattr(order, "method", None)
      or ""
  )
  m = str(method).strip().lower()
  if "cod" in m or "cash" in m or "tiền mặt" in m:
    return "COD"
  return "VietQR"


@app.route("/admin/payments")
@admin_required
def admin_payments():
  q = request.args.get("q", "").strip()
  method_filter = request.args.get("method", "all").strip().lower()
  status_filter = request.args.get("status", "all").strip().lower()

  all_orders = Order.query.order_by(Order.created_at.desc()).all()

  # 8. Thống kê tổng hợp trên toàn bộ giao dịch
  total_transactions = len(all_orders)
  total_paid_amount = 0
  total_vietqr_paid = 0
  total_cod_amount = 0
  pending_count = 0

  enriched_rows = []
  for o in all_orders:
    amount = int(getattr(o, "total", 0) or 0)
    raw_st = getattr(o, "payment_status", None) or getattr(o, "status", "pending")
    norm_status = _normalize_payment_status(raw_st)
    pmethod = _get_payment_method(o)
    tx_code = (
        getattr(o, "transaction_code", None)
        or getattr(o, "payment_ref", None)
        or getattr(o, "note", None)
        or f"MS{o.id:06d}"
    )

    # Lấy thông tin người thanh toán / khách hàng
    user_obj = getattr(o, "user", None)
    customer_name = (
        getattr(o, "customer_name", None)
        or getattr(user_obj, "fullname", None)
        or getattr(user_obj, "name", None)
        or getattr(user_obj, "username", None)
        or "Khách hàng"
    )
    customer_phone = (
        getattr(o, "customer_phone", None)
        or getattr(user_obj, "phone", None)
        or ""
    )
    order_code_display = getattr(o, "order_code", None) or f"#{o.id}"

    # Thống kê
    if norm_status == "paid":
      total_paid_amount += amount
      if pmethod == "VietQR":
        total_vietqr_paid += amount
    if pmethod == "COD" and norm_status != "refunded":
      total_cod_amount += amount
    if norm_status in ("pending", "failed", "expired"):
      pending_count += 1

    label_text, badge_cls = PAYMENT_STATUS_LABELS.get(
        norm_status, ("Chờ thanh toán", "warning text-dark")
    )

    row = {
        "order": o,
        "id": o.id,
        "order_code": order_code_display,
        "customer_name": customer_name,
        "customer_phone": customer_phone,
        "method": pmethod,
        "tx_code": tx_code,
        "amount": amount,
        "status": norm_status,
        "status_label": label_text,
        "badge_class": badge_cls,
        "created_at": getattr(o, "created_at", None),
    }

    # Lọc phương thức
    if method_filter == "vietqr" and pmethod != "VietQR":
      continue
    if method_filter == "cod" and pmethod != "COD":
      continue

    # Lọc trạng thái thanh toán
    if status_filter != "all" and norm_status != status_filter:
      continue

    # Tìm kiếm theo mã đơn hàng, mã giao dịch hoặc tên khách hàng
    if q:
      ql = q.lower()
      haystack = f"{order_code_display} {o.id} {tx_code} {customer_name} {customer_phone}".lower()
      if ql not in haystack:
        continue

    enriched_rows.append(row)

  stats = {
      "total_transactions": total_transactions,
      "total_paid_amount": total_paid_amount,
      "pending_count": pending_count,
      "total_vietqr_paid": total_vietqr_paid,
      "total_cod_amount": total_cod_amount,
  }

  return render_template(
      "admin/payments.html",
      payments=enriched_rows,
      stats=stats,
      q=q,
      method_filter=method_filter,
      status_filter=status_filter,
  )


@app.post("/admin/payments/<int:order_id>/status")
@admin_required
def admin_update_payment_status(order_id):
  order = db.get_or_404(Order, order_id)
  new_status = request.form.get("payment_status", "").strip().lower()
  allowed = {"pending", "paid", "failed", "expired", "refunded"}
  if new_status not in allowed:
    flash("Trạng thái thanh toán không hợp lệ.", "danger")
    return redirect(url_for("admin_payments"))

  if hasattr(order, "payment_status"):
    order.payment_status = new_status
  if new_status == "paid" and hasattr(order, "paid_at"):
    order.paid_at = datetime.utcnow()
  if new_status == "refunded" and hasattr(order, "status"):
    order.status = "refunded"

  db.session.commit()
  label_text, _ = PAYMENT_STATUS_LABELS.get(new_status, (new_status, ""))
  flash(
      f"Đã cập nhật thanh toán đơn #{order.id} sang: {label_text}.", "success"
  )
  return redirect(request.referrer or url_for("admin_payments"))


@app.route("/admin/payments/<int:order_id>/detail")
@admin_required
def admin_payment_detail_json(order_id):
  order = db.get_or_404(Order, order_id)
  user_obj = getattr(order, "user", None)
  customer_name = (
      getattr(order, "customer_name", None)
      or getattr(user_obj, "fullname", None)
      or getattr(user_obj, "name", None)
      or "Khách hàng"
  )
  raw_st = getattr(order, "payment_status", None) or getattr(
      order, "status", "pending"
  )
  norm_st = _normalize_payment_status(raw_st)
  label_text, _ = PAYMENT_STATUS_LABELS.get(norm_st, ("Chờ thanh toán", ""))
  tx_code = (
      getattr(order, "transaction_code", None)
      or getattr(order, "payment_ref", None)
      or f"MS{order.id:06d}"
  )
  created = getattr(order, "created_at", None)

  items_data = []
  for item in getattr(order, "items", []) or []:
    prod = getattr(item, "product", None)
    items_data.append({
        "name": getattr(prod, "name", None)
        or getattr(item, "product_name", "Sản phẩm"),
        "qty": int(getattr(item, "quantity", 1) or 1),
        "price": int(getattr(item, "price", 0) or 0),
    })

  return jsonify({
      "id": order.id,
      "order_code": getattr(order, "order_code", None) or f"#{order.id}",
      "customer_name": customer_name,
      "customer_email": getattr(user_obj, "email", "") or "",
      "customer_phone": getattr(order, "customer_phone", None)
      or getattr(user_obj, "phone", "")
      or "",
      "amount": int(getattr(order, "total", 0) or 0),
      "method": _get_payment_method(order),
      "tx_code": tx_code,
      "status": norm_st,
      "status_label": label_text,
      "created_at": created.strftime("%d/%m/%Y %H:%M") if created else "",
      "items": items_data,
  })

@app.route("/admin/warehouse", methods=["GET", "POST"])
@admin_required
def admin_warehouse():
    if request.method == "POST":
        product_id = request.form.get("product_id", type=int)
        action_type = request.form.get("action_type", "").strip() # 'import' (nhập) hoặc 'export' (xuất)
        quantity = request.form.get("quantity", type=int) or 0
        
        product = db.session.get(Product, product_id)
        if product and quantity > 0:
            if action_type == "import":
                product.stock += quantity
                db.session.commit()
                flash(f"Đã nhập kho thêm {quantity} máy cho sản phẩm '{product.name}'. Tổng tồn kho: {product.stock}", "success")
            elif action_type == "export":
                if product.stock >= quantity:
                    product.stock -= quantity
                    db.session.commit()
                    flash(f"Đã xuất kho {quantity} máy cho sản phẩm '{product.name}'. Tồn kho còn lại: {product.stock}", "info")
                else:
                    flash(f"Số lượng xuất vượt quá tồn kho hiện tại ({product.stock} máy)!", "danger")
        else:
            flash("Dữ liệu số lượng không hợp lệ.", "warning")
            
        return redirect(url_for("admin_warehouse"))

    # Tìm kiếm và lọc kho hàng
    q = request.args.get("q", "").strip()
    query = Product.query
    if q:
        query = query.filter(or_(Product.name.ilike(f"%{q}%"), Product.brand.ilike(f"%{q}%")))
    
    products = query.order_by(Product.stock.asc()).all()
    
    # Thống kê cảnh báo
    out_of_stock = Product.query.filter(Product.stock <= 0).count()
    low_stock = Product.query.filter(Product.stock > 0, Product.stock <= 5).count()

    return render_template("admin/warehouse.html", products=products, out_of_stock=out_of_stock, low_stock=low_stock)


@app.route("/admin/categories", methods=["GET", "POST"])
@admin_required
def admin_categories():
  if request.method == "POST":
    name = request.form.get("name", "").strip()
    description = request.form.get("description", "").strip()

    if name:
      slug = name.lower().replace(" ", "-").replace("/", "-")
      if not Category.query.filter_by(name=name).first():
        new_cat = Category(name=name, slug=slug, description=description)
        db.session.add(new_cat)
        db.session.commit()
        flash(f"Đã thêm danh mục '{name}' thành công!", "success")
      else:
        flash("Tên danh mục này đã tồn tại trong hệ thống.", "danger")
    else:
      flash("Vui lòng nhập tên danh mục hợp lệ.", "warning")

    return redirect(url_for("admin_categories"))

  categories = Category.query.order_by(Category.id.desc()).all()

  brand_counts = (
      db.session.query(Product.brand, db.func.count(Product.id))
      .group_by(Product.brand)
      .all()
  )
  brand_map = {
      (brand or "").strip().lower(): count
      for brand, count in brand_counts
      if brand
  }

  cat_stats = {}
  for cat in categories:
    key_name = (cat.name or "").strip().lower()
    key_slug = (cat.slug or "").strip().lower()
    cat_stats[cat.id] = brand_map.get(key_name, brand_map.get(key_slug, 0))

  return render_template(
      "admin/categories.html", categories=categories, cat_stats=cat_stats
  )


# 2. Sửa thông tin danh mục
@app.route("/admin/categories/edit/<int:cat_id>", methods=["GET", "POST"])
@admin_required
def admin_edit_category(cat_id):
  category = db.get_or_404(Category, cat_id)
  if request.method == "POST":
    category.name = request.form.get("name", "").strip()
    category.description = request.form.get("description", "").strip()
    if category.name:
      category.slug = category.name.lower().replace(" ", "-").replace("/", "-")
      db.session.commit()
      flash("Đã cập nhật danh mục thành công!", "success")
      return redirect(url_for("admin_categories"))
    else:
      flash("Tên danh mục không được để trống.", "danger")

  return render_template("admin/edit_category.html", category=category)


# 3. Xóa danh mục
@app.post("/admin/categories/delete/<int:cat_id>")
@admin_required
def admin_delete_category(cat_id):
  category = db.get_or_404(Category, cat_id)
  db.session.delete(category)
  db.session.commit()
  flash("Đã xóa danh mục thành công.", "info")
  return redirect(url_for("admin_categories"))
@app.post("/admin/categories/toggle/<int:cat_id>")
@admin_required
def admin_category_toggle(cat_id):
  category = db.get_or_404(Category, cat_id)

  if hasattr(category, "is_active"):
    category.is_active = not bool(category.is_active)
    db.session.commit()
    flash(f"Đã cập nhật trạng thái danh mục '{category.name}'.", "success")
  elif hasattr(category, "active"):
    category.active = not bool(category.active)
    db.session.commit()
    flash(f"Đã cập nhật trạng thái danh mục '{category.name}'.", "success")
  else:
    flash(
        f"Danh mục '{category.name}' hiện không có trường bật/tắt trạng thái.",
        "info",
    )

  return redirect(url_for("admin_categories"))

@app.route("/admin/customers")
@admin_required
def admin_customers():
    q = request.args.get("q", "").strip()
    tier_filter = request.args.get("tier", "").strip()
    status_filter = request.args.get("status", "").strip()

    # Lấy toàn bộ tài khoản người dùng có role = 'customer'
    query = User.query.filter_by(role="customer")

    # Tìm kiếm theo họ tên, email hoặc số điện thoại
    if q:
        query = query.filter(
            or_(
                User.full_name.ilike(f"%{q}%"),
                User.email.ilike(f"%{q}%"),
                User.phone.ilike(f"%{q}%")
            )
        )

    # Lọc theo trạng thái Hoạt động / Đang khóa
    if status_filter == "locked":
        query = query.filter(User.is_locked == True)
    elif status_filter == "active":
        query = query.filter(User.is_locked == False)

    customers = query.order_by(User.id.desc()).all()

    # Thống kê chi tiêu & phân loại cho từng khách hàng
    customer_list = []
    for user in customers:
        # Chỉ tính các đơn hàng hợp lệ (không bị hủy)
        valid_orders = [o for o in user.orders if o.status != "cancelled"]
        order_count = len(valid_orders)
        total_spent = sum(o.total for o in valid_orders)

        tier = classify_customer(order_count, total_spent)

        # Lọc theo phân loại nếu có chọn bộ lọc
        if tier_filter and tier["tag"] != tier_filter:
            continue

        customer_list.append({
            "id": user.id,
            "full_name": user.full_name,
            "email": user.email,
            "phone": user.phone or "Chưa cập nhật",
            "is_locked": user.is_locked,
            "created_at": user.created_at,
            "order_count": order_count,
            "total_spent": total_spent,
            "tier": tier
        })

    return render_template(
        "admin/customers.html",
        customers=customer_list,
        q=q,
        tier_filter=tier_filter,
        status_filter=status_filter
    )

@app.route("/admin/customers/<int:user_id>")
@admin_required
def admin_customer_detail(user_id):
    user = db.get_or_404(User, user_id)
    if user.role != "customer":
        flash("Tài khoản không phải khách hàng.", "warning")
        return redirect(url_for("admin_customers"))

    # Lấy lịch sử mua hàng, sắp xếp mới nhất lên đầu
    orders = Order.query.filter_by(user_id=user.id).order_by(Order.created_at.desc()).all()
    valid_orders = [o for o in orders if o.status != "cancelled"]
    
    total_spent = sum(o.total for o in valid_orders)
    order_count = len(valid_orders)
    tier = classify_customer(order_count, total_spent)

    return render_template(
        "admin/customer_detail.html",
        customer=user,
        orders=orders,
        order_count=order_count,
        total_spent=total_spent,
        tier=tier
    )

@app.post("/admin/customers/<int:user_id>/toggle")
@admin_required
def admin_customer_toggle(user_id):
    user = db.get_or_404(User, user_id)
    user.is_locked = not user.is_locked
    db.session.commit()
    
    if user.is_locked:
        flash(f"Đã khóa tài khoản {user.email}. Khách hàng sẽ không thể đăng nhập.", "warning")
    else:
        flash(f"Đã mở khóa tài khoản {user.email}.", "success")
        
    return redirect(request.referrer or url_for("admin_customers"))

def generate_bot_response(message_raw):
    """Hàm xử lý logic tư vấn động cho cả 15 nhóm chủ đề"""
    message = message_raw.lower().strip()
    products = Product.query.filter(Product.stock > 0).all()
    rules = {r.intent_key: r for r in ChatbotRule.query.all()}

    def get_keywords(key):
        r = rules.get(key)
        return [k.strip().lower() for k in r.keywords.split(",") if k.strip()] if (r and r.keywords) else []

    def get_template(key, fallback):
        r = rules.get(key)
        return r.reply_template if (r and r.reply_template) else fallback

    # 1. Nhận diện ngân sách (VD: 15 triệu, 10.5tr)
    budget = None
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*(triệu|tr)", message)
    if m:
        budget = int(float(m.group(1).replace(",", ".")) * 1_000_000)

    matched_intent = "general"
    candidates = []
    intro = ""

    # 2. Ưu tiên kiểm tra theo Thương hiệu cụ thể (Apple, Samsung, Xiaomi, OPPO)
    brand_map = {
        "apple": "Apple",
        "samsung": "Samsung",
        "xiaomi": "Xiaomi",
        "oppo": "OPPO"
    }
    found_brand = None
    for b_key, b_name in brand_map.items():
        if any(k in message for k in get_keywords(b_key)):
            found_brand = (b_key, b_name)
            break

    if found_brand:
        b_key, b_name = found_brand
        matched_intent = b_key
        pool = [p for p in products if p.brand.lower() == b_name.lower()]
        if budget:
            pool = [p for p in pool if p.price <= budget]
        candidates = sorted(pool, key=lambda p: p.rating, reverse=True)[:3]
        intro = get_template(b_key, f"Các dòng điện thoại {b_name} nổi bật hiện có:")

    # 3. Kiểm tra theo Nhu cầu sử dụng, Phân khúc & Chính sách
    elif any(k in message for k in get_keywords("gaming")):
        matched_intent = "gaming"
        pool = [p for p in products if not budget or p.price <= budget]
        candidates = sorted(pool, key=lambda p: (p.price, p.rating), reverse=True)[:3]
        intro = get_template("gaming", "Các mẫu máy cấu hình mạnh chơi game mượt:")

    elif any(k in message for k in get_keywords("camera")):
        matched_intent = "camera"
        pool = [p for p in products if not budget or p.price <= budget]
        candidates = sorted(pool, key=lambda p: p.rating, reverse=True)[:3]
        intro = get_template("camera", "Các mẫu máy chụp ảnh đẹp:")

    elif any(k in message for k in get_keywords("battery")):
        matched_intent = "battery"
        pool = [p for p in products if "mah" in (p.specs or "").lower() or "pin" in (p.description or "").lower()]
        if budget:
            pool = [p for p in pool if p.price <= budget]
        pool = pool or [p for p in products if not budget or p.price <= budget]
        candidates = sorted(pool, key=lambda p: p.rating, reverse=True)[:3]
        intro = get_template("battery", "Các mẫu máy pin lớn:")

    elif any(k in message for k in get_keywords("student")):
        matched_intent = "student"
        max_student_budget = budget if budget else 12_000_000
        pool = [p for p in products if p.price <= max_student_budget] or products
        candidates = sorted(pool, key=lambda p: p.price)[:3]
        intro = get_template("student", "Các mẫu máy phù hợp cho học sinh - sinh viên:")

    elif any(k in message for k in get_keywords("flagship")):
        matched_intent = "flagship"
        pool = [p for p in products if not budget or p.price <= budget]
        candidates = sorted(pool, key=lambda p: p.price, reverse=True)[:3]
        intro = get_template("flagship", "Các dòng Flagship cao cấp nhất:")

    elif any(k in message for k in get_keywords("display")):
        matched_intent = "display"
        pool = [p for p in products if "oled" in (p.specs or "").lower() or "120hz" in (p.specs or "").lower()]
        if budget:
            pool = [p for p in pool if p.price <= budget]
        pool = pool or [p for p in products if not budget or p.price <= budget]
        candidates = sorted(pool, key=lambda p: p.rating, reverse=True)[:3]
        intro = get_template("display", "Các mẫu màn hình đẹp, tần số quét cao:")

    elif any(k in message for k in get_keywords("storage")):
        matched_intent = "storage"
        pool = [p for p in products if any(s in (p.specs or "").lower() for s in ["256gb", "512gb", "1tb"])]
        if budget:
            pool = [p for p in pool if p.price <= budget]
        pool = pool or [p for p in products if not budget or p.price <= budget]
        candidates = sorted(pool, key=lambda p: p.rating, reverse=True)[:3]
        intro = get_template("storage", "Các mẫu có bộ nhớ lưu trữ lớn:")

    elif any(k in message for k in get_keywords("sale")):
        matched_intent = "sale"
        pool = [p for p in products if p.is_sale]
        if budget:
            pool = [p for p in pool if p.price <= budget]
        pool = pool or [p for p in products if not budget or p.price <= budget]
        candidates = sorted(pool, key=lambda p: p.rating, reverse=True)[:3]
        intro = get_template("sale", "Các sản phẩm đang khuyến mãi:")

    elif any(k in message for k in get_keywords("warranty")):
        matched_intent = "warranty"
        candidates = sorted(products, key=lambda p: (p.is_featured, p.rating), reverse=True)[:3]
        intro = get_template("warranty", "Thông tin bảo hành chính hãng:")

    # 4. Kiểm tra theo Ngân sách thuần túy (khi không khớp các nhóm trên)
    elif budget:
        matched_intent = "budget"
        pool = [p for p in products if p.price <= budget]
        candidates = sorted(pool, key=lambda p: p.rating, reverse=True)[:3]
        tpl = get_template("budget", "Với ngân sách phù hợp, mình gợi ý:")
        intro = f"{tpl} (Tối đa {budget:,.0f} VNĐ)"

    # 5. Nhóm mặc định (Tư vấn chung)
    else:
        matched_intent = "general"
        candidates = sorted(products, key=lambda p: (p.is_featured, p.rating), reverse=True)[:3]
        intro = get_template("general", "Các mẫu điện thoại nổi bật tại cửa hàng:")

    if not candidates:
        return {
            "reply": "Hiện cửa hàng chưa có sản phẩm còn hàng phù hợp với tiêu chí này. Bạn thử điều chỉnh mức giá hoặc nhu cầu nhé.",
            "products": [],
            "intent": matched_intent
        }

    cards = [{
        "id": p.id,
        "name": p.name,
        "brand": p.brand,
        "price": p.price,
        "stock": p.stock,
        "rating": p.rating,
        "image": p.image
    } for p in candidates]

    return {
        "reply": intro,
        "products": cards,
        "intent": matched_intent
    }

@app.post("/api/chat")
def chat_api():
    data = request.get_json(silent=True) or {}
    message_raw = data.get("message", "").strip()
    if not message_raw:
        return jsonify({"reply": "Bạn hãy nhập câu hỏi cần tư vấn nhé!"})

    result = generate_bot_response(message_raw)

    # Lưu lịch sử tư vấn vào Database
    rec_names = ", ".join([p["name"] for p in result["products"]]) if result["products"] else "Không có"
    history = ChatHistory(
        user_id=session.get("user_id"),
        user_message=message_raw,
        bot_reply=result["reply"],
        matched_intent=result["intent"],
        recommended_products=rec_names
    )
    db.session.add(history)
    db.session.commit()

    return jsonify({
        "reply": result["reply"],
        "products": result["products"]
    })


# ==============================================================================
# QUẢN LÝ AI CHATBOT (KHU VỰC ADMIN)
# ==============================================================================
@app.route("/admin/chatbot", methods=["GET", "POST"])
@admin_required
def admin_chatbot():
    test_query = ""
    test_result = None

    # Xử lý kiểm tra thử nghiệm kết quả gợi ý của Chatbot ngay trên trang Admin
    if request.method == "POST" and request.form.get("action") == "test_bot":
        test_query = request.form.get("test_query", "").strip()
        if test_query:
            test_result = generate_bot_response(test_query)

    rules = ChatbotRule.query.order_by(ChatbotRule.id.asc()).all()
    histories = ChatHistory.query.order_by(ChatHistory.created_at.desc()).limit(50).all()

    # Thống kê dữ liệu sản phẩm đang phục vụ Chatbot
    active_products_count = Product.query.filter(Product.stock > 0).count()
    out_of_stock_count = Product.query.filter(Product.stock <= 0).count()
    latest_product = Product.query.order_by(Product.created_at.desc()).first()

    return render_template(
        "admin/chatbot.html",
        rules=rules,
        histories=histories,
        test_query=test_query,
        test_result=test_result,
        active_products_count=active_products_count,
        out_of_stock_count=out_of_stock_count,
        latest_product=latest_product
    )


# Cập nhật từ khóa tư vấn & câu trả lời mẫu
@app.post("/admin/chatbot/rules/<int:rule_id>")
@admin_required
def admin_chatbot_update_rule(rule_id):
    rule = db.get_or_404(ChatbotRule, rule_id)
    keywords = request.form.get("keywords", "").strip()
    reply_template = request.form.get("reply_template", "").strip()

    if not keywords or not reply_template:
        flash("Từ khóa và câu trả lời mẫu không được để trống.", "danger")
        return redirect(url_for("admin_chatbot"))

    rule.keywords = keywords
    rule.reply_template = reply_template
    db.session.commit()
    flash(f"Đã cập nhật cấu hình tư vấn cho nhóm '{rule.intent_name}'.", "success")
    return redirect(url_for("admin_chatbot"))


# Đồng bộ & làm mới dữ liệu sản phẩm cho Chatbot
@app.post("/admin/chatbot/sync-products")
@admin_required
def admin_chatbot_sync_products():
    # Làm sạch bộ nhớ đệm session của SQLAlchemy để đảm bảo đọc dữ liệu mới nhất từ DB
    db.session.expire_all()
    in_stock = Product.query.filter(Product.stock > 0).count()
    flash(f"Đã đồng bộ dữ liệu sản phẩm mới nhất cho AI Chatbot ({in_stock} sản phẩm còn hàng sẵn sàng tư vấn).", "success")
    return redirect(url_for("admin_chatbot"))


# Xóa lịch sử hội thoại cũ
@app.post("/admin/chatbot/history/clear")
@admin_required
def admin_chatbot_clear_history():
    ChatHistory.query.delete()
    db.session.commit()
    flash("Đã dọn dẹp toàn bộ lịch sử tư vấn của Chatbot.", "info")
    return redirect(url_for("admin_chatbot"))

if __name__ == "__main__":
    app.run(debug=True, port=5000)