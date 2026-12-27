# StudyDocShare

Ứng dụng chia sẻ tài liệu học tập theo mô hình **Client – Server** sử dụng **Python 3**, **TCP Socket**, **JSON Protocol (length-prefix framing)**, **SQLite3 (WAL mode)** và giao diện **CustomTkinter**.

Đề tài **Nghiên cứu tốt nghiệp 2** — **Hồ Quốc Dũng** (MSSV: `20225612`), ngành Công nghệ thông tin Việt Nhật K67, Khoa Công nghệ thông tin Việt Nhật, Trường Công nghệ thông tin và Truyền thông – Đại học Bách khoa Hà Nội.  
Giảng viên hướng dẫn: **Ngô Văn Linh**.

---

## Tính năng chính

- **Giao thức TCP có đóng khung độ dài (Length-Prefix Framing):** Header 4 byte big-endian (`!I`) + JSON UTF-8 (giới hạn 16 MB), khắc phục lỗi cắt cụt gói tin khi phản hồi lớn hơn 4 KB.
- **Truyền file nhị phân tin cậy:** Handshake `READY` / `ACK` qua framing, truyền theo chunk `64 KB`, kiểm tra đủ `file_size`, tự dọn file tạm nếu ngắt kết nối giữa chừng.
- **Server đa luồng an toàn:** Mỗi client một thread riêng, bảo vệ phiên đăng nhập bằng `SESSIONS_LOCK = threading.Lock()`, hỗ trợ `PING` và `LOGOUT` thu hồi token.
- **SQLite3 ở chế độ WAL:** Tự động tạo và nâng cấp lược đồ (`course_name`, `description`) tại `data/docshare.db`, cấu hình `timeout=15.0`, `PRAGMA journal_mode=WAL`, `PRAGMA foreign_keys=ON`.
- **Phân quyền RBAC (755 / 700):**
  - `GUEST`: chỉ xem/tìm tài liệu công khai (`755`), bị chặn tải về (`401`) ở phía server.
  - `STUDENT`: tạo thư mục, upload/download, đổi tên, đổi quyền (`755`/`700`) và xóa tài liệu do mình sở hữu.
  - `ADMIN`: toàn quyền xem, tìm, tải, sửa, đổi quyền và xóa mọi tài liệu (kể cả `700`).
- **Xóa đệ quy thư mục (BFS):** Xóa toàn bộ cây thư mục con trong một transaction SQLite và dọn sạch tệp vật lý trong `server/storage/`.
- **Giao diện CustomTkinter:** Thanh trạng thái kết nối (`Online` / `Offline`), upload/download chạy nền trên daemon thread kèm `CTkProgressBar` `%`, stack quay lại thư mục cha, gợi ý tên file (`initialfile`) khi tải về, icon riêng `assets/app.ico`.
- **Đóng gói Windows bằng PyInstaller:** Cấu hình sẵn `server_main.spec` và `client_main.spec` (tự động nhận `sys.frozen` để lưu DB và `storage/` cạnh file `.exe`).

---

## Cấu trúc thư mục

```text
GR2_StudyDOCShare-main/
├── assets/
│   └── app.ico              # Icon đa kích thước (16–256 px)
├── client/
│   ├── client_main.py       # Điểm vào ứng dụng CustomTkinter
│   ├── network.py           # Kết nối TCP, PING/LOGOUT, upload/download async
│   └── views/
│       ├── auth_view.py     # Màn hình Đăng nhập / Đăng ký / Guest
│       └── dashboard_view.py# Màn hình quản lý tài liệu & tiến trình
├── data/
│   ├── requirements.txt
│   └── schema.sql           # Lược đồ SQL chuẩn (4 bảng)
├── server/
│   ├── database.py          # Kết nối SQLite3 WAL & migration an toàn
│   ├── server_main.py       # TCP Server đa luồng (cổng 2100)
│   ├── services.py          # 12 hàm nghiệp vụ, RBAC, BFS delete
│   └── storage/             # Kho lưu file tải lên (ignored trong Git)
├── shared/
│   └── protocol.py          # Đóng gói/giải mã TCP length-prefix JSON
├── client_main.spec         # Cấu hình PyInstaller cho Client
├── server_main.spec         # Cấu hình PyInstaller cho Server
├── requirements.txt
└── README.md
```

---

## Cài đặt & chạy từ mã nguồn

Yêu cầu: **Python 3.10+** (khuyến nghị Python 3.13 trên Windows).

```powershell
# 1. Cài đặt thư viện
pip install -r requirements.txt

# 2. Cửa sổ PowerShell 1 — Khởi động Server (cổng 2100)
python server/server_main.py

# 3. Cửa sổ PowerShell 2 — Khởi động Client
python client/client_main.py
```

Tài khoản quản trị mặc định (tự tạo khi khởi chạy lần đầu):
- **Username:** `admin`
- **Password:** `admin123`

Tài khoản sinh viên có thể tự tạo trực tiếp ở tab **Đăng Ký**.

> **Chạy qua mạng LAN:** Trong `client/network.py`, đổi `SERVER_HOST = '127.0.0.1'` thành địa chỉ IPv4 của máy chạy Server (mở cổng TCP `2100` trên Firewall nếu cần).

---

## Đóng gói thành file `.exe` (PyInstaller)

```powershell
pyinstaller server_main.spec --noconfirm
pyinstaller client_main.spec --noconfirm
```

Kết quả xuất ra tại:
- `dist/server_main/server_main.exe` *(lần chạy đầu tự tạo `data/docshare.db` và `server/storage/` cạnh file `.exe`)*
- `dist/client_main/client_main.exe`

---

## Ghi chú Git

Các file/thư mục sau được loại trừ khỏi repository qua `.gitignore`:
- `build/`, `dist/`, `__pycache__/`
- `data/*.db`, `data/*.db-wal`, `data/*.db-shm`
- `server/storage/*` (chỉ giữ lại `.gitkeep`)
- File tạm / khóa của Office (`~$*`, `*.tmp`)
