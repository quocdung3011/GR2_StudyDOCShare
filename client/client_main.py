import customtkinter as ctk
import os
import sys

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from client.views.auth_view import AuthView
from client.views.dashboard_view import DashboardView

ctk.set_appearance_mode("System")
ctk.set_default_color_theme("blue")

def get_resource_path(relative_path):
    """Lấy đường dẫn tài nguyên (hỗ trợ cả chạy script lẫn PyInstaller)."""
    base_path = getattr(sys, '_MEIPASS', os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
    return os.path.join(base_path, relative_path)

class App(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("StudyDocShare - Chia sẻ Tài liệu Học tập")
        self.geometry("450x550")
        self.resizable(False, False)

        icon_path = get_resource_path(os.path.join("assets", "app.ico"))
        if os.path.exists(icon_path):
            try:
                self.iconbitmap(icon_path)
            except Exception:
                pass

        self.show_auth()

    def show_auth(self):
        if hasattr(self, 'dashboard_view'):
            self.dashboard_view.destroy()
            del self.dashboard_view

        self.minsize(450, 550)
        self.geometry("450x550")
        self.resizable(False, False)
        self.auth_view = AuthView(self, on_login_success=self.show_dashboard)
        self.auth_view.pack(fill="both", expand=True)

    def show_dashboard(self, session_token, current_user):
        if hasattr(self, 'auth_view'):
            self.auth_view.destroy()
            del self.auth_view

        self.resizable(True, True)
        self.minsize(820, 520)
        self.geometry("980x620")
        self.dashboard_view = DashboardView(self, session_token, current_user, on_logout=self.show_auth)
        self.dashboard_view.pack(fill="both", expand=True)

if __name__ == "__main__":
    app = App()
    app.mainloop()