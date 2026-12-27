import threading
import customtkinter as ctk
from tkinter import messagebox
from client.network import NetworkClient

class AuthView(ctk.CTkFrame):
    def __init__(self, parent, on_login_success):
        super().__init__(parent)
        self.on_login_success = on_login_success

        self.tabview = ctk.CTkTabview(self, width=400, height=460)
        self.tabview.pack(padx=20, pady=(20, 8), fill="both", expand=True)

        self.tab_login = self.tabview.add("Đăng Nhập")
        self.tab_register = self.tabview.add("Đăng Ký")

        self.setup_login_tab()
        self.setup_register_tab()

        # Thanh trạng thái kết nối Server
        status_bar = ctk.CTkFrame(self, height=34, fg_color="transparent")
        status_bar.pack(fill="x", padx=20, pady=(0, 12))

        self.lbl_conn = ctk.CTkLabel(status_bar, text="🟡 Đang kiểm tra kết nối Server...", font=("Arial", 11))
        self.lbl_conn.pack(side="left")

        btn_recheck = ctk.CTkButton(status_bar, text="↻ Kiểm tra", width=80, height=24, fg_color="gray", command=self.check_connection)
        btn_recheck.pack(side="right")

        self.check_connection()

    def check_connection(self):
        self.lbl_conn.configure(text="🟡 Đang kiểm tra kết nối Server...", text_color="orange")

        def worker():
            online = NetworkClient.ping()
            self.after(0, lambda: self._update_conn_status(online))

        threading.Thread(target=worker, daemon=True).start()

    def _update_conn_status(self, online):
        if not self.winfo_exists():
            return
        if online:
            self.lbl_conn.configure(text="🟢 Server: Online", text_color="green")
        else:
            self.lbl_conn.configure(text="🔴 Server: Offline (kiểm tra server)", text_color="red")

    def setup_login_tab(self):
        title = ctk.CTkLabel(self.tab_login, text="ĐĂNG NHẬP", font=("Arial", 22, "bold"))
        title.pack(pady=(20, 15))

        self.login_user = ctk.CTkEntry(self.tab_login, placeholder_text="Tên đăng nhập", width=280)
        self.login_user.pack(pady=8)

        self.login_pass = ctk.CTkEntry(self.tab_login, placeholder_text="Mật khẩu", show="*", width=280)
        self.login_pass.pack(pady=8)
        self.login_pass.bind("<Return>", lambda event: self.handle_login())

        btn_login = ctk.CTkButton(self.tab_login, text="Đăng Nhập", command=self.handle_login, width=280)
        btn_login.pack(pady=10)

        btn_guest = ctk.CTkButton(self.tab_login, text="🚶 Vào xem với tư cách Khách (Guest)", fg_color="transparent", border_width=1, text_color="gray", command=self.handle_guest, width=280)
        btn_guest.pack(pady=10)

    def setup_register_tab(self):
        title = ctk.CTkLabel(self.tab_register, text="ĐĂNG KÝ TÀI KHOẢN", font=("Arial", 20, "bold"))
        title.pack(pady=(10, 15))

        self.reg_user = ctk.CTkEntry(self.tab_register, placeholder_text="Tên đăng nhập (*)", width=280)
        self.reg_user.pack(pady=8)

        self.reg_pass = ctk.CTkEntry(self.tab_register, placeholder_text="Mật khẩu (*)", show="*", width=280)
        self.reg_pass.pack(pady=8)

        self.reg_name = ctk.CTkEntry(self.tab_register, placeholder_text="Họ và tên", width=280)
        self.reg_name.pack(pady=8)

        self.reg_uni = ctk.CTkEntry(self.tab_register, placeholder_text="Trường ĐH (VD: ĐHBK Hà Nội)", width=280)
        self.reg_uni.pack(pady=8)

        btn_register = ctk.CTkButton(self.tab_register, text="Đăng Ký Ngay", fg_color="green", hover_color="darkgreen", command=self.handle_register, width=280)
        btn_register.pack(pady=20)

    def handle_login(self):
        username = self.login_user.get().strip()
        password = self.login_pass.get().strip()

        if not username or not password:
            messagebox.showwarning("Cảnh báo", "Vui lòng nhập đầy đủ thông tin!")
            return

        res = NetworkClient.send_request("LOGIN", {"username": username, "password": password})
        if res and res.get("status") == 200:
            payload = res.get("payload", {})
            self.on_login_success(payload.get("token"), payload.get("user"))
        else:
            messagebox.showerror("Thất bại", res.get("message") if res else "Lỗi không xác định")

    def handle_guest(self):
        guest_user = {"id": 0, "username": "Guest", "full_name": "Khách Vãng Lai", "university": "Chưa đăng nhập", "role": "GUEST"}
        self.on_login_success(None, guest_user)

    def handle_register(self):
        username = self.reg_user.get().strip()
        password = self.reg_pass.get().strip()
        if not username or not password:
            messagebox.showwarning("Cảnh báo", "Vui lòng nhập Tên đăng nhập và Mật khẩu!")
            return

        res = NetworkClient.send_request("REGISTER", {
            "username": username, "password": password,
            "full_name": self.reg_name.get().strip(),
            "university": self.reg_uni.get().strip()
        })
        if res and res.get("status") == 200:
            messagebox.showinfo("Thành công", res.get("message"))
            self.tabview.set("Đăng Nhập")
        else:
            messagebox.showerror("Thất bại", res.get("message") if res else "Lỗi không xác định")