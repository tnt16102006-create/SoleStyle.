import json
import os
import re
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
INDEX_FILE = os.path.join(BASE_DIR, "index.html")


def create_default_products():
    brands_cfg = [
        ("Nike", [
            "https://images.unsplash.com/photo-1595950653106-6c9ebd614d3a?w=500&auto=format&fit=crop",
            "https://images.unsplash.com/photo-1542291026-7eec264c27ff?w=500&auto=format&fit=crop",
            "https://images.unsplash.com/photo-1597045566677-8cf032ed6634?w=500&auto=format&fit=crop",
        ]),
        ("Adidas", [
            "https://images.unsplash.com/photo-1584735935682-2f2b69dff9d2?w=500&auto=format&fit=crop",
            "https://images.unsplash.com/photo-1518002171953-a080ee817e1f?w=500&auto=format&fit=crop",
            "https://images.unsplash.com/photo-1552346154-21d32810aba3?w=500&auto=format&fit=crop",
        ]),
        ("Asics", [
            "https://images.unsplash.com/photo-1560769629-975ec94e6a86?w=500&auto=format&fit=crop",
            "https://images.unsplash.com/photo-1539185441755-769473a23570?w=500&auto=format&fit=crop",
        ]),
        ("Puma", [
            "https://images.unsplash.com/photo-1608231387042-66d1773070a5?w=500&auto=format&fit=crop",
            "https://images.unsplash.com/photo-1600185365483-26d7a4cc7519?w=500&auto=format&fit=crop",
        ]),
        ("Lacoste", [
            "https://images.unsplash.com/photo-1525966222134-fcfa99b8ae77?w=500&auto=format&fit=crop",
            "https://images.unsplash.com/photo-1628413993904-94ecb60f1239?w=500&auto=format&fit=crop",
        ]),
        ("New Balance", [
            "https://images.unsplash.com/photo-1539185441755-769473a23570?w=500&auto=format&fit=crop",
            "https://images.unsplash.com/photo-1552346154-21d32810aba3?w=500&auto=format&fit=crop",
        ]),
        ("Pickleball", [
            "https://images.unsplash.com/photo-1600185365483-26d7a4cc7519?w=500&auto=format&fit=crop",
        ]),
    ]
    items = []
    pid = 1
    for i in range(1, 16):
        for b_idx, (b_name, imgs) in enumerate(brands_cfg):
            price = 1500000 + ((i * 137 + b_idx * 311) % 35) * 100000
            stock = ((i + b_idx) % 20) + 2
            img = imgs[(i + b_idx) % len(imgs)]
            items.append({
                "id": pid,
                "name": f"{b_name} Pro Edition Tech v{i}",
                "brand": b_name,
                "price": price,
                "stock": stock,
                "image": img,
                "sizes": ["36", "37", "38", "39", "40", "41", "42", "43"],
            })
            pid += 1
    return items


PRODUCTS = create_default_products()
ORDERS = []
USERS = [
    {"email": "admin@solestyle.vn", "password": "admin123", "name": "Quản trị viên", "role": "admin"},
    {"email": "khach1@solestyle.vn", "password": "user123", "name": "Khách hàng 1", "role": "user"},
]
TOKENS = {
    "token-admin-solestyle-2026": {"email": "admin@solestyle.vn", "name": "Quản trị viên", "role": "admin"},
    "token-user-solestyle-2026": {"email": "khach1@solestyle.vn", "name": "Khách hàng 1", "role": "user"},
}


class SoleStyleHandler(BaseHTTPRequestHandler):
    def _set_cors_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PUT, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")

    def _send_json(self, status_code, data):
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self._set_cors_headers()
        self.end_headers()
        self.wfile.write(json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8"))

    def _send_html(self, html_text):
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self._set_cors_headers()
        self.end_headers()
        self.wfile.write(html_text.encode("utf-8"))

    def _read_body(self):
        length = int(self.headers.get("Content-Length", 0))
        if length == 0:
            return {}, None
        raw = self.rfile.read(length).decode("utf-8")
        try:
            return json.loads(raw), None
        except json.JSONDecodeError:
            return None, "Dữ liệu JSON không hợp lệ"

    def _get_current_user(self):
        auth = self.headers.get("Authorization", "")
        if not auth.startswith("Bearer "):
            return None
        tok = auth.replace("Bearer ", "", 1).strip()
        return TOKENS.get(tok)

    def do_OPTIONS(self):
        self.send_response(204)
        self._set_cors_headers()
        self.end_headers()

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"
        qs = parse_qs(parsed.query)

        # Phục vụ giao diện web index.html khi mở http://127.0.0.1:8000/
        if path == "/" or path == "/index.html":
            if os.path.exists(INDEX_FILE):
                with open(INDEX_FILE, "r", encoding="utf-8") as f:
                    self._send_html(f.read())
            else:
                self._send_json(200, {"message": "SoleStyle API đang chạy (chưa có index.html cạnh server.py)"})
            return

        # API 1: Lấy danh sách sản phẩm + lọc + phân trang
        if path == "/api/products":
            brand = qs.get("brand", [None])[0]
            q = qs.get("q", [None])[0]
            size = qs.get("size", [None])[0]
            min_p_raw = qs.get("min_price", [None])[0]
            max_p_raw = qs.get("max_price", [None])[0]
            page_raw = qs.get("page", ["1"])[0]
            limit_raw = qs.get("limit", ["12"])[0]

            items = list(PRODUCTS)
            if brand and brand.lower() != "all":
                items = [p for p in items if p["brand"].lower() == brand.lower()]
            if q:
                if any(bad in q.lower() for bad in ["<script", "' or ", "--", "drop table"]):
                    self._send_json(400, {"status": "error", "message": "Từ khóa tìm kiếm chứa ký tự không hợp lệ"})
                    return
                items = [p for p in items if q.lower() in p["name"].lower()]
            if size:
                items = [p for p in items if str(size) in p.get("sizes", [])]

            min_p = 0
            max_p = None
            if min_p_raw is not None and min_p_raw != "":
                try:
                    min_p = int(min_p_raw)
                    if min_p < 0:
                        self._send_json(400, {"status": "error", "message": "Giá tối thiểu không được nhỏ hơn 0"})
                        return
                except ValueError:
                    self._send_json(400, {"status": "error", "message": "min_price phải là số nguyên"})
                    return

            if max_p_raw is not None and max_p_raw != "":
                try:
                    max_p = int(max_p_raw)
                    if max_p < 0:
                        self._send_json(400, {"status": "error", "message": "Giá tối đa không được nhỏ hơn 0"})
                        return
                except ValueError:
                    self._send_json(400, {"status": "error", "message": "max_price phải là số nguyên"})
                    return

            items = [p for p in items if p["price"] >= min_p and (max_p is None or p["price"] <= max_p)]

            try:
                page = max(1, int(page_raw))
                limit = max(1, min(200, int(limit_raw)))
            except ValueError:
                self._send_json(400, {"status": "error", "message": "page và limit phải là số nguyên"})
                return

            total = len(items)
            start = (page - 1) * limit
            paged_items = items[start:start + limit]

            self._send_json(200, {
                "status": "success",
                "total": total,
                "page": page,
                "limit": limit,
                "data": paged_items,
            })
            return

        # Xem danh sách đơn hàng (chỉ Admin)
        if path == "/api/orders":
            user = self._get_current_user()
            if not user:
                self._send_json(401, {"status": "error", "message": "Vui lòng đăng nhập"})
                return
            if user["role"] != "admin":
                self._send_json(403, {"status": "error", "message": "Chỉ Admin mới được xem toàn bộ đơn hàng"})
                return
            self._send_json(200, {"status": "success", "total": len(ORDERS), "data": ORDERS})
            return

        self._send_json(404, {"status": "error", "message": "Endpoint không tồn tại"})

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/")

        # API 2: Đăng nhập lấy token
        if path == "/api/auth/login":
            body, err = self._read_body()
            if err:
                self._send_json(400, {"status": "error", "message": err})
                return
            email = str(body.get("email", "")).strip().lower()
            password = str(body.get("password", "")).strip()
            if not email or not password:
                self._send_json(400, {"status": "error", "message": "Vui lòng nhập email và mật khẩu"})
                return

            matched = next((u for u in USERS if u["email"].lower() == email and u["password"] == password), None)
            if not matched:
                self._send_json(401, {"status": "error", "message": "Email hoặc mật khẩu không đúng"})
                return

            token = "token-admin-solestyle-2026" if matched["role"] == "admin" else f"token-{matched['email']}-2026"
            TOKENS[token] = {"email": matched["email"], "name": matched["name"], "role": matched["role"]}
            self._send_json(200, {
                "status": "success",
                "token": token,
                "user": {
                    "email": matched["email"],
                    "name": matched["name"],
                    "role": matched["role"],
                },
            })
            return

        # API 3: Tạo đơn hàng & trừ tồn kho
        if path == "/api/orders":
            body, err = self._read_body()
            if err:
                self._send_json(400, {"status": "error", "message": err})
                return

            customer_name = str(body.get("customer_name", "")).strip()
            phone = str(body.get("phone", "")).strip()
            address = str(body.get("address", "")).strip()
            payment_method = str(body.get("payment_method", "COD")).strip()
            items = body.get("items", [])

            if not customer_name or not phone or not address:
                self._send_json(400, {"status": "error", "message": "Thiếu họ tên, số điện thoại hoặc địa chỉ"})
                return
            if not re.match(r"^0\d{9}$", phone):
                self._send_json(400, {"status": "error", "message": "Số điện thoại phải gồm 10 chữ số bắt đầu bằng 0"})
                return
            if payment_method not in ["COD", "QR"]:
                self._send_json(400, {"status": "error", "message": "Phương thức thanh toán chỉ hỗ trợ COD hoặc QR"})
                return
            if not isinstance(items, list) or len(items) == 0:
                self._send_json(400, {"status": "error", "message": "Giỏ hàng trống"})
                return

            total_price = 0
            order_lines = []
            for entry in items:
                pid = entry.get("id")
                qty = entry.get("qty", 0)
                if not isinstance(qty, int) or qty <= 0:
                    self._send_json(400, {"status": "error", "message": "Số lượng phải là số nguyên dương"})
                    return
                prod = next((p for p in PRODUCTS if p["id"] == pid), None)
                if not prod:
                    self._send_json(404, {"status": "error", "message": f"Không tìm thấy sản phẩm id={pid}"})
                    return
                if qty > prod["stock"]:
                    self._send_json(400, {"status": "error", "message": f"Sản phẩm {prod['name']} chỉ còn {prod['stock']} đôi"})
                    return
                total_price += prod["price"] * qty
                order_lines.append({
                    "id": prod["id"],
                    "name": prod["name"],
                    "size": str(entry.get("size", "40")),
                    "qty": qty,
                    "price": prod["price"],
                })

            for line in order_lines:
                prod = next(p for p in PRODUCTS if p["id"] == line["id"])
                prod["stock"] -= line["qty"]

            order = {
                "order_id": f"SS-{1000 + len(ORDERS) + 1}",
                "customer_name": customer_name,
                "phone": phone,
                "address": address,
                "payment_method": payment_method,
                "items": order_lines,
                "total_price": total_price,
                "status": "CREATED",
            }
            ORDERS.append(order)
            self._send_json(201, {"status": "success", "data": order})
            return

        # API 4: Admin thêm sản phẩm mới
        if path == "/api/products":
            user = self._get_current_user()
            if not user:
                self._send_json(401, {"status": "error", "message": "Chưa đăng nhập hoặc Token không hợp lệ"})
                return
            if user["role"] != "admin":
                self._send_json(403, {"status": "error", "message": "Bạn không có quyền thêm sản phẩm"})
                return

            body, err = self._read_body()
            if err:
                self._send_json(400, {"status": "error", "message": err})
                return

            name = str(body.get("name", "")).strip()
            brand = str(body.get("brand", "")).strip()
            price = body.get("price")
            stock = body.get("stock", 10)
            image = str(body.get("image", "")).strip() or "https://images.unsplash.com/photo-1542291026-7eec264c27ff?w=500&auto=format&fit=crop"

            if not name or not brand:
                self._send_json(400, {"status": "error", "message": "Tên sản phẩm và hãng không được để trống"})
                return
            if not isinstance(price, int) or price <= 0:
                self._send_json(400, {"status": "error", "message": "Giá sản phẩm phải là số nguyên dương"})
                return
            if not isinstance(stock, int) or stock < 0:
                self._send_json(400, {"status": "error", "message": "Tồn kho phải >= 0"})
                return

            new_id = max([p["id"] for p in PRODUCTS], default=0) + 1
            new_prod = {
                "id": new_id,
                "name": name,
                "brand": brand,
                "price": price,
                "stock": stock,
                "image": image,
                "sizes": body.get("sizes", ["38", "39", "40", "41", "42"]),
            }
            PRODUCTS.insert(0, new_prod)
            self._send_json(201, {"status": "success", "data": new_prod})
            return

        # Khôi phục dữ liệu mặc định (Admin)
        if path == "/api/products/reset":
            user = self._get_current_user()
            if not user:
                self._send_json(401, {"status": "error", "message": "Chưa xác thực"})
                return
            if user["role"] != "admin":
                self._send_json(403, {"status": "error", "message": "Chỉ Admin mới được khôi phục dữ liệu"})
                return
            PRODUCTS[:] = create_default_products()
            ORDERS.clear()
            self._send_json(200, {"status": "success", "message": "Đã khôi phục dữ liệu sản phẩm mặc định"})
            return

        self._send_json(404, {"status": "error", "message": "Endpoint không tồn tại"})

    def do_PUT(self):
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/")

        # API 5: Admin cập nhật tồn kho / giá sản phẩm
        if path.startswith("/api/products/"):
            user = self._get_current_user()
            if not user:
                self._send_json(401, {"status": "error", "message": "Chưa xác thực"})
                return
            if user["role"] != "admin":
                self._send_json(403, {"status": "error", "message": "Không có quyền cập nhật sản phẩm"})
                return

            try:
                pid = int(path.split("/")[-1])
            except ValueError:
                self._send_json(400, {"status": "error", "message": "ID sản phẩm không hợp lệ"})
                return

            body, err = self._read_body()
            if err:
                self._send_json(400, {"status": "error", "message": err})
                return

            prod = next((p for p in PRODUCTS if p["id"] == pid), None)
            if not prod:
                self._send_json(404, {"status": "error", "message": "Không tìm thấy sản phẩm"})
                return

            if "stock" in body:
                if not isinstance(body["stock"], int) or body["stock"] < 0:
                    self._send_json(400, {"status": "error", "message": "Tồn kho phải là số nguyên >= 0"})
                    return
                prod["stock"] = body["stock"]

            if "price" in body:
                if not isinstance(body["price"], int) or body["price"] <= 0:
                    self._send_json(400, {"status": "error", "message": "Giá phải là số nguyên dương"})
                    return
                prod["price"] = body["price"]

            self._send_json(200, {"status": "success", "data": prod})
            return

        self._send_json(404, {"status": "error", "message": "Endpoint không tồn tại"})

    def do_DELETE(self):
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/")

        # API 6: Admin xóa sản phẩm
        if path.startswith("/api/products/"):
            user = self._get_current_user()
            if not user:
                self._send_json(401, {"status": "error", "message": "Chưa xác thực"})
                return
            if user["role"] != "admin":
                self._send_json(403, {"status": "error", "message": "Không có quyền xóa sản phẩm"})
                return

            try:
                pid = int(path.split("/")[-1])
            except ValueError:
                self._send_json(400, {"status": "error", "message": "ID sản phẩm không hợp lệ"})
                return

            prod = next((p for p in PRODUCTS if p["id"] == pid), None)
            if not prod:
                self._send_json(404, {"status": "error", "message": "Không tìm thấy sản phẩm"})
                return

            PRODUCTS.remove(prod)
            self._send_json(200, {"status": "success", "message": f"Đã xóa sản phẩm id={pid}"})
            return

        self._send_json(404, {"status": "error", "message": "Endpoint không tồn tại"})

    def log_message(self, fmt, *args):
        print(f"[SoleStyle Fullstack] {self.address_string()} - {fmt % args}")


if __name__ == "__main__":
    host = "127.0.0.1"
    port = 8000
    print("=" * 56)
    print(f" Web + API SoleStyle đang chạy tại: http://{host}:{port}")
    print(f" Mở trình duyệt tại http://{host}:{port} để xem giao diện")
    print(f" Gọi API tại http://{host}:{port}/api/products")
    print("=" * 56)
    HTTPServer((host, port), SoleStyleHandler).serve_forever()
