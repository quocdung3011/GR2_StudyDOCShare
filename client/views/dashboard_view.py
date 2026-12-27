import os
import threading
import customtkinter as ctk
from tkinter import messagebox, filedialog
from client.network import NetworkClient


def format_file_size(size_bytes):
    if not size_bytes:
        return "0 B"
    if size_bytes < 1024:
        return f"{size_bytes} B"
    if size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.1f} KB"
    return f"{size_bytes / (1024 * 1024):.2f} MB"


class DashboardView(ctk.CTkFrame):
    def __init__(self, parent, session_token, current_user, on_logout):
        super().__init__(parent)
        self.session_token = session_token
        self.current_user = current_user
        self.on_logout = on_logout
        self.current_parent_id = 0
        self.folder_stack = []
        self.is_transferring = False

        self.setup_ui()

    def setup_ui(self):
        # Top Bar
        top_frame = ctk.CTkFrame(self)
        top_frame.pack(fill="x", padx=10, pady=10)

        self.search_entry = ctk.CTkEntry(top_frame, placeholder_text="Nhập tên tài liệu, môn học, mô tả...", width=480)
        self.search_entry.pack(side="left", padx=10, pady=10, fill="x", expand=True)
        self.search_entry.bind("<Return>", lambda event: self.search_files())

        btn_search = ctk.CTkButton(top_frame, text="🔍 Tìm Kiếm", command=self.search_files, width=105)
        btn_search.pack(side="left", padx=5)

        btn_refresh = ctk.CTkButton(top_frame, text="↻ Làm Mới", fg_color="gray", command=self.load_files, width=90)
        btn_refresh.pack(side="left", padx=(5, 10))

        # Status & Progress Bar (Bottom)
        self.status_frame = ctk.CTkFrame(self, height=36)
        self.status_frame.pack(side="bottom", fill="x", padx=10, pady=(0, 10))

        self.lbl_conn_status = ctk.CTkLabel(self.status_frame, text="🟡 Đang kiểm tra kết nối...", font=("Arial", 11))
        self.lbl_conn_status.pack(side="left", padx=10, pady=5)

        btn_ping = ctk.CTkButton(self.status_frame, text="Kiểm tra", width=70, height=22, fg_color="gray", command=self.check_connection)
        btn_ping.pack(side="left", padx=5)

        self.lbl_transfer = ctk.CTkLabel(self.status_frame, text="", font=("Arial", 11))
        self.lbl_transfer.pack(side="right", padx=10)

        self.progress_bar = ctk.CTkProgressBar(self.status_frame, width=220)
        self.progress_bar.set(0)
        self.progress_bar.pack(side="right", padx=5)
        self.progress_bar.pack_forget()

        # Sidebar
        sidebar = ctk.CTkFrame(self, width=200)
        sidebar.pack(side="left", fill="y", padx=10, pady=(0, 10))
        sidebar.pack_propagate(False)

        role_color = "red" if self.current_user['role'] == "ADMIN" else ("green" if self.current_user['role'] == "STUDENT" else "gray")
        lbl_user = ctk.CTkLabel(
            sidebar,
            text=f"👤 {self.current_user['username']}\nRole: {self.current_user['role']}",
            font=("Arial", 14, "bold"),
            text_color=role_color
        )
        lbl_user.pack(pady=20)

        if self.current_user['role'] != "GUEST":
            btn_new_folder = ctk.CTkButton(sidebar, text="+ Tạo Thư Mục", fg_color="orange", hover_color="darkorange", command=self.show_create_folder_dialog)
            btn_new_folder.pack(pady=8, padx=10, fill="x")

            btn_upload = ctk.CTkButton(sidebar, text="⬆ Upload Tài Liệu", fg_color="green", hover_color="darkgreen", command=self.upload_file)
            btn_upload.pack(pady=8, padx=10, fill="x")
        else:
            lbl_guest_note = ctk.CTkLabel(sidebar, text="⚠️ Vui lòng đăng nhập\nđể Upload & Download", font=("Arial", 11, "italic"), text_color="orange")
            lbl_guest_note.pack(pady=10)

        btn_logout = ctk.CTkButton(sidebar, text="🚪 Đăng Xuất", fg_color="darkred", command=self.handle_logout)
        btn_logout.pack(side="bottom", pady=20, padx=10, fill="x")

        # Main Area
        self.main_frame = ctk.CTkScrollableFrame(self, label_text="Danh Sách Tài Liệu Học Tập")
        self.main_frame.pack(side="right", fill="both", expand=True, padx=(0, 10), pady=(0, 10))

        self.check_connection()
        self.load_files()

    def set_conn_status(self, online):
        if not self.winfo_exists():
            return
        if online:
            self.lbl_conn_status.configure(text="🟢 Server: Online", text_color="green")
        else:
            self.lbl_conn_status.configure(text="🔴 Server: Offline", text_color="red")

    def check_connection(self):
        self.lbl_conn_status.configure(text="🟡 Đang kiểm tra...", text_color="orange")

        def worker():
            online = NetworkClient.ping()
            self.after(0, lambda: self.set_conn_status(online))

        threading.Thread(target=worker, daemon=True).start()

    def _show_progress(self, label_text, fraction):
        if not self.winfo_exists():
            return
        if not self.progress_bar.winfo_ismapped():
            self.progress_bar.pack(side="right", padx=5)
        self.progress_bar.set(max(0.0, min(1.0, fraction)))
        self.lbl_transfer.configure(text=label_text)

    def _hide_progress(self, final_text=""):
        if not self.winfo_exists():
            return
        self.progress_bar.pack_forget()
        self.progress_bar.set(0)
        self.lbl_transfer.configure(text=final_text)

    def handle_logout(self):
        if self.session_token:
            NetworkClient.logout(self.session_token)
        self.on_logout()

    def _render_file_card(self, f):
        user_role = self.current_user.get("role", "GUEST")
        current_uid = self.current_user.get("id", 0)

        card = ctk.CTkFrame(self.main_frame)
        card.pack(fill="x", pady=5, padx=5)

        icon = "📁" if f["is_directory"] else "📄"
        perm_text = "🔒 Private" if f["permission"] == 700 else "🌐 Public"
        size_text = "" if f["is_directory"] else f"  |  {format_file_size(f.get('file_size', 0))}"
        lbl_info = ctk.CTkLabel(
            card,
            text=f"{icon} {f['title']}{size_text}  |  Đăng bởi: {f['owner_name']}  |  {perm_text}",
            font=("Arial", 13)
        )
        lbl_info.pack(side="left", padx=10, pady=10)

        # 1. Nút Mở Folder
        if f["is_directory"]:
            btn_open = ctk.CTkButton(card, text="Mở", width=60, height=25, fg_color="darkblue", command=lambda fid=f["id"]: self.open_folder(fid))
            btn_open.pack(side="right", padx=5)

        # 2. Nút Download (Khách Guest không có quyền Tải Về)
        if not f["is_directory"] and user_role != "GUEST":
            btn_download = ctk.CTkButton(
                card,
                text="⬇ Tải Về",
                width=78,
                height=25,
                command=lambda fid=f["id"], fname=f.get("file_name", f["title"]): self.download_file(fid, fname)
            )
            btn_download.pack(side="right", padx=5)

        # 3. Phân quyền Quản trị (ADMIN: mọi file; STUDENT: file mình đăng; GUEST: không)
        is_admin = (user_role == "ADMIN")
        is_owner = (user_role == "STUDENT" and f["owner_id"] == current_uid)

        if is_admin or is_owner:
            btn_del = ctk.CTkButton(card, text="❌ Xóa", width=55, height=25, fg_color="red", hover_color="darkred", command=lambda fid=f["id"]: self.delete_node(fid))
            btn_del.pack(side="right", padx=5)

            btn_rename = ctk.CTkButton(card, text="✏ Đổi tên", width=68, height=25, fg_color="orange", hover_color="darkorange", command=lambda fid=f["id"], old_t=f["title"]: self.rename_node(fid, old_t))
            btn_rename.pack(side="right", padx=5)

            new_perm = 700 if f["permission"] == 755 else 755
            btn_chmod = ctk.CTkButton(
                card,
                text="Riêng tư" if f["permission"] == 755 else "Công khai",
                width=72,
                height=25,
                fg_color="purple",
                hover_color="indigo",
                command=lambda fid=f["id"], p=new_perm: self.chmod_node(fid, p)
            )
            btn_chmod.pack(side="right", padx=5)

    def load_files(self):
        for widget in self.main_frame.winfo_children():
            widget.destroy()

        res = NetworkClient.send_request("LIST_FILES", {"parent_id": self.current_parent_id}, token=self.session_token)
        if res and res.get("status") == 200:
            self.set_conn_status(True)
            files = res.get("payload", {}).get("files", [])

            if self.current_parent_id != 0:
                nav_bar = ctk.CTkFrame(self.main_frame, fg_color="transparent")
                nav_bar.pack(fill="x", pady=(0, 8))
                btn_back = ctk.CTkButton(nav_bar, text="⬅ Quay lại", fg_color="gray", width=110, command=self.go_back)
                btn_back.pack(side="left", padx=(0, 8))
                btn_root = ctk.CTkButton(nav_bar, text="🏠 Thư mục gốc", fg_color="gray", width=120, command=self.go_back_root)
                btn_root.pack(side="left")

            if not files:
                lbl_empty = ctk.CTkLabel(self.main_frame, text="Thư mục này chưa có tài liệu nào.", font=("Arial", 14, "italic"))
                lbl_empty.pack(pady=20)
                return

            for f in files:
                self._render_file_card(f)
        else:
            self.set_conn_status(False)
            msg = res.get("message") if res else "Không thể tải danh sách tài liệu."
            lbl_err = ctk.CTkLabel(self.main_frame, text=f"⚠️ {msg}", font=("Arial", 13), text_color="red")
            lbl_err.pack(pady=20)

    def open_folder(self, folder_id):
        self.folder_stack.append(self.current_parent_id)
        self.current_parent_id = folder_id
        self.load_files()

    def go_back(self):
        self.current_parent_id = self.folder_stack.pop() if self.folder_stack else 0
        self.load_files()

    def go_back_root(self):
        self.folder_stack.clear()
        self.current_parent_id = 0
        self.load_files()

    def show_create_folder_dialog(self):
        dialog = ctk.CTkInputDialog(text="Nhập tên thư mục mới:", title="Tạo Thư Mục")
        folder_name = dialog.get_input()
        if folder_name and folder_name.strip():
            res = NetworkClient.send_request(
                "CREATE_FOLDER",
                {"folder_name": folder_name.strip(), "parent_id": self.current_parent_id},
                token=self.session_token
            )
            if res and res.get("status") == 200:
                self.load_files()
            else:
                messagebox.showerror("Lỗi", res.get("message") if res else "Không thể tạo thư mục!")

    def upload_file(self):
        """Mở cửa sổ điền thông tin phân loại trước khi Upload"""
        if self.is_transferring:
            messagebox.showinfo("Đang truyền dữ liệu", "Vui lòng đợi tác vụ Upload/Download hiện tại hoàn tất.")
            return

        upload_window = ctk.CTkToplevel(self)
        upload_window.title("Upload & Phân Loại Tài Liệu")
        upload_window.geometry("400x420")
        upload_window.resizable(False, False)
        upload_window.grab_set()

        lbl_course = ctk.CTkLabel(upload_window, text="Môn học / Mã môn (VD: IT3080 - Mạng máy tính):", font=("Arial", 12, "bold"))
        lbl_course.pack(padx=20, pady=(15, 5), anchor="w")
        entry_course = ctk.CTkEntry(upload_window, placeholder_text="Nhập tên môn học...", width=360)
        entry_course.pack(padx=20, pady=5)

        lbl_desc = ctk.CTkLabel(upload_window, text="Mô tả ngắn / Ghi chú tài liệu:", font=("Arial", 12, "bold"))
        lbl_desc.pack(padx=20, pady=(10, 5), anchor="w")
        entry_desc = ctk.CTkEntry(upload_window, placeholder_text="VD: Đề thi giữa kỳ 2023, Slide chương 2...", width=360)
        entry_desc.pack(padx=20, pady=5)

        selected_file_path = [""]

        lbl_file = ctk.CTkLabel(upload_window, text="File tài liệu:", font=("Arial", 12, "bold"))
        lbl_file.pack(padx=20, pady=(10, 5), anchor="w")

        lbl_file_name = ctk.CTkLabel(upload_window, text="Chưa chọn file nào", font=("Arial", 11, "italic"), text_color="gray")
        lbl_file_name.pack(padx=20, pady=2)

        def choose_file():
            path = filedialog.askopenfilename(title="Chọn file tài liệu học tập")
            if path:
                selected_file_path[0] = path
                size_str = format_file_size(os.path.getsize(path))
                lbl_file_name.configure(text=f"{os.path.basename(path)} ({size_str})", text_color="green")

        btn_choose = ctk.CTkButton(upload_window, text="📁 Chọn File từ máy tính", fg_color="gray", command=choose_file, width=360)
        btn_choose.pack(padx=20, pady=5)

        def confirm_upload():
            file_path = selected_file_path[0]
            course_name = entry_course.get().strip()
            description = entry_desc.get().strip()

            if not file_path:
                messagebox.showwarning("Cảnh báo", "Vui lòng chọn file tài liệu!")
                return

            upload_window.destroy()
            self.is_transferring = True
            self._show_progress("Đang upload... 0%", 0.0)

            def on_progress(sent, total):
                pct = int((sent / total) * 100) if total else 0
                self.after(0, lambda: self._show_progress(f"Đang upload... {pct}%", sent / total if total else 0))

            def worker():
                res = NetworkClient.upload_file(
                    file_path=file_path,
                    parent_id=self.current_parent_id,
                    token=self.session_token,
                    course_name=course_name,
                    description=description,
                    progress_callback=on_progress
                )
                self.after(0, lambda: self._on_upload_done(res))

            threading.Thread(target=worker, daemon=True).start()

        btn_confirm = ctk.CTkButton(upload_window, text="🚀 XÁC NHẬN UPLOAD", fg_color="green", hover_color="darkgreen", command=confirm_upload, width=360)
        btn_confirm.pack(padx=20, pady=(20, 10))

    def _on_upload_done(self, res):
        self.is_transferring = False
        if res and res.get("status") == 200:
            self._hide_progress("Upload hoàn tất!")
            self.set_conn_status(True)
            messagebox.showinfo("Thành công", res.get("message"))
            self.load_files()
        else:
            self._hide_progress("Upload thất bại.")
            messagebox.showerror("Lỗi", res.get("message") if res else "Upload thất bại")

    def download_file(self, file_id, file_name="document"):
        if self.is_transferring:
            messagebox.showinfo("Đang truyền dữ liệu", "Vui lòng đợi tác vụ Upload/Download hiện tại hoàn tất.")
            return

        save_path = filedialog.asksaveasfilename(title="Chọn nơi lưu file", initialfile=file_name)
        if not save_path:
            return

        self.is_transferring = True
        self._show_progress("Đang tải về... 0%", 0.0)

        def on_progress(received, total):
            pct = int((received / total) * 100) if total else 0
            self.after(0, lambda: self._show_progress(f"Đang tải về... {pct}%", received / total if total else 0))

        def worker():
            res = NetworkClient.download_file(file_id, save_path, self.session_token, progress_callback=on_progress)
            self.after(0, lambda: self._on_download_done(res))

        threading.Thread(target=worker, daemon=True).start()

    def _on_download_done(self, res):
        self.is_transferring = False
        if res and res.get("status") == 200:
            self._hide_progress("Tải về hoàn tất!")
            self.set_conn_status(True)
            messagebox.showinfo("Thành công", "Tải tài liệu về máy thành công!")
        else:
            self._hide_progress("Tải về thất bại.")
            messagebox.showerror("Lỗi", res.get("message") if res else "Lỗi download")

    def delete_node(self, node_id):
        if messagebox.askyesno("Xác nhận", "Bạn có chắc muốn xóa mục này (và toàn bộ file con nếu là thư mục)?"):
            res = NetworkClient.send_request("DELETE_NODE", {"node_id": node_id}, token=self.session_token)
            if res and res.get("status") == 200:
                self.load_files()
            else:
                messagebox.showerror("Lỗi", res.get("message") if res else "Không thể xóa tài liệu!")

    def rename_node(self, node_id, old_title):
        dialog = ctk.CTkInputDialog(text=f"Nhập tên mới cho '{old_title}':", title="Đổi Tên")
        new_title = dialog.get_input()
        if new_title is not None:
            new_title = new_title.strip()
            if not new_title:
                messagebox.showwarning("Cảnh báo", "Tên mới không được để trống!")
                return
            res = NetworkClient.send_request("RENAME_NODE", {"node_id": node_id, "new_title": new_title}, token=self.session_token)
            if res and res.get("status") == 200:
                self.load_files()
            else:
                messagebox.showerror("Lỗi", res.get("message") if res else "Không thể đổi tên tài liệu!")

    def chmod_node(self, node_id, new_permission):
        res = NetworkClient.send_request("CHMOD_NODE", {"node_id": node_id, "permission": new_permission}, token=self.session_token)
        if res and res.get("status") == 200:
            self.load_files()
        else:
            messagebox.showerror("Lỗi", res.get("message") if res else "Không thể đổi phân quyền!")

    def search_files(self):
        keyword = self.search_entry.get().strip()
        if not keyword:
            self.load_files()
            return
        for widget in self.main_frame.winfo_children():
            widget.destroy()

        btn_exit_search = ctk.CTkButton(self.main_frame, text="⬅ Quay lại danh sách", fg_color="gray", width=150, command=self.load_files)
        btn_exit_search.pack(anchor="w", pady=(0, 8))

        res = NetworkClient.send_request("SEARCH_FILES", {"keyword": keyword}, token=self.session_token)
        if res and res.get("status") == 200:
            self.set_conn_status(True)
            files = res.get("payload", {}).get("files", [])
            if not files:
                lbl_empty = ctk.CTkLabel(self.main_frame, text=f"Không tìm thấy tài liệu nào cho '{keyword}'.", font=("Arial", 13, "italic"))
                lbl_empty.pack(pady=20)
                return
            for f in files:
                self._render_file_card(f)
        else:
            self.set_conn_status(False)
            messagebox.showerror("Lỗi", res.get("message") if res else "Lỗi tìm kiếm!")