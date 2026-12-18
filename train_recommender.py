import os
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
import joblib

# Import app và model Product từ chính app.py
from app import app, Product

print("--> Đang trích xuất dữ liệu sản phẩm từ cơ sở dữ liệu...")

with app.app_context():
    products = Product.query.all()
    data = []
    for p in products:
        name = p.name or ''
        brand = p.brand or ''
        # Lấy mô tả sản phẩm nếu có
        desc = getattr(p, 'description', '') or ''
        
        # Tạo chuỗi đặc trưng tổng hợp (metadata) cho thuật toán TF-IDF
        # Nhân đôi từ khóa hãng (brand) để tăng trọng số thương hiệu
        metadata = f"{name} {brand} {brand} {desc}".strip().lower()

        data.append({
            'id': p.id,
            'name': p.name,
            'brand': p.brand,
            'price': p.price,
            'metadata': metadata
        })

df = pd.DataFrame(data)

# 1. Xuất Dataset ra thư mục dataset/ để nộp báo cáo đồ án
os.makedirs('dataset', exist_ok=True)
csv_path = os.path.join('dataset', 'products_content_dataset.csv')
df.to_csv(csv_path, index=False, encoding='utf-8-sig')
print(f"--> Đã xuất Dataset thành công: {csv_path} ({len(df)} sản phẩm)")

# 2. Huấn luyện mô hình TF-IDF chuyển văn bản thành ma trận vector
tfidf = TfidfVectorizer(token_pattern=r'(?u)\b\w+\b')
tfidf_matrix = tfidf.fit_transform(df['metadata'])

# 3. Tính ma trận Cosine Similarity giữa toàn bộ các cặp sản phẩm
cosine_sim = cosine_similarity(tfidf_matrix, tfidf_matrix)

# 4. Lưu ma trận và bảng chỉ mục ID sản phẩm vào thư mục models/
os.makedirs('models', exist_ok=True)
joblib.dump(cosine_sim, os.path.join('models', 'cosine_sim.pkl'))
joblib.dump(df[['id', 'name']].to_dict('records'), os.path.join('models', 'product_indices.pkl'))

print("--> Đã huấn luyện và lưu mô hình Content-Based thành công vào 'models/'!")