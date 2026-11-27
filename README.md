# Hệ thống Công việc và Báo cáo TAG

Kiến trúc tối giản 1 tầng: **Django 5.2 LTS (Python) + SQLite (WAL) + HTMX + DaisyUI v5** — chạy 1 tiến trình duy nhất trên `localhost:4100`, ánh xạ ra ngoài qua **Cloudflare Tunnel**, hỗ trợ cài **PWA** trực tiếp trên điện thoại iOS/Android.

---

## 1. Cài đặt lần đầu (Windows)

```powershell
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe manage.py migrate
```

### Khởi tạo dữ liệu theo 1 trong 2 chế độ (Đặc tả 12.1)
- **Tổ chức sạch** (6 phòng ban + 18 tài khoản nhân sự thật TAG, mật khẩu mặc định `123456`, chưa có dự án mẫu):
  ```powershell
  .\.venv\Scripts\python.exe manage.py seed_clean
  ```
- **Chế độ trình diễn / thử nghiệm** (kèm dự án mẫu 4 tầng dịch mốc ngày theo hôm nay):
  ```powershell
  .\.venv\Scripts\python.exe manage.py seed_demo
  ```

---

## 2. Chạy ứng dụng

- Chạy nhanh bằng script: nhấp đúp `start_tag.bat` hoặc chạy:
  ```powershell
  .\.venv\Scripts\python.exe run_server.py
  ```
- Truy cập cục bộ: `http://127.0.0.1:4100`
- Trang Quản trị nhân sự / đặt lại mật khẩu / xem Audit Log (dành cho tài khoản `admin`): `http://127.0.0.1:4100/admin/`

---

## 3. Ánh xạ Cloudflare Tunnel & Chạy 24/7 trên máy chủ Windows

1. Chỉnh tệp `.env` khi đưa lên tên miền thật (ví dụ `https://work.tag-company.vn`):
   ```env
   TAG_DEBUG=0
   TAG_PORT=4100
   TAG_HOST=127.0.0.1
   TAG_SECRET_KEY=<chuoi-ngau-nhien-64-ky-tu>
   TAG_ALLOWED_HOSTS=127.0.0.1,localhost,work.tag-company.vn
   TAG_CSRF_TRUSTED_ORIGINS=https://work.tag-company.vn
   TAG_SECURE_PROXY=1
   ```
2. Trong cấu hình **Cloudflare Tunnel** đã có sẵn, thêm 1 tuyến Public Hostname:
   - `work.tag-company.vn` → `http://127.0.0.1:4100`
3. Cài chạy ngầm 24/7 (tự khởi động lại khi mất điện) bằng **NSSM** (hoặc **WinSW**):
   - Application: `C:\duong-dan\tag-pcong\.venv\Scripts\python.exe`
   - Arguments: `run_server.py`
   - Startup directory: `C:\duong-dan\tag-pcong`
4. **Cài trên điện thoại**: Mở đường dẫn Cloudflare Tunnel trên Safari (iPhone) hoặc Chrome (Android) → chọn **Thêm vào Màn hình chính (Add to Home Screen)**.

---

## 4. Kiểm thử & Biên dịch lại CSS (chỉ khi sửa giao diện)

- Chạy toàn bộ bộ kiểm thử tự động (8 kịch bản nghiệm thu + 10 tình huống biên):
  ```powershell
  .\.venv\Scripts\python.exe manage.py test
  ```
- Biên dịch lại `static/css/app.css` nếu chỉnh sửa lớp Tailwind/DaisyUI trong `templates/` (không cần cài Node.js):
  ```powershell
  .\tools\tailwindcss.exe -i .\static\src\input.css -o .\static\css\app.css --minify
  ```
