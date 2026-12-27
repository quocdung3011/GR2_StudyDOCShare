import socket
import os
import sys

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from shared.protocol import Protocol

SERVER_HOST = '127.0.0.1'
SERVER_PORT = 2100
SOCKET_TIMEOUT = 15.0
TRANSFER_TIMEOUT = 60.0

class NetworkClient:
    @staticmethod
    def ping():
        res = NetworkClient.send_request("PING")
        return bool(res and res.get("status") == 200)

    @staticmethod
    def logout(token):
        if not token:
            return {"status": 200, "message": "Đã đăng xuất."}
        return NetworkClient.send_request("LOGOUT", token=token)

    @staticmethod
    def send_request(action, data=None, token=None):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as client:
                client.settimeout(SOCKET_TIMEOUT)
                client.connect((SERVER_HOST, SERVER_PORT))

                Protocol.send_request(client, action, data, token)
                response = Protocol.recv_message(client)
                if response is None:
                    return {"status": 500, "message": "Server đã đóng kết nối đột ngột."}
                return response
        except Exception as e:
            return {"status": 500, "message": f"Không thể kết nối tới Server: {e}"}

    @staticmethod
    def upload_file(file_path, parent_id, token, course_name="", description="", progress_callback=None):
        if not os.path.isfile(file_path):
            return {"status": 400, "message": "File không tồn tại!"}

        file_name = os.path.basename(file_path)
        file_size = os.path.getsize(file_path)
        if file_size <= 0:
            return {"status": 400, "message": "File rỗng không thể upload!"}

        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as client:
                client.settimeout(TRANSFER_TIMEOUT)
                client.connect((SERVER_HOST, SERVER_PORT))

                Protocol.send_request(client, "UPLOAD_FILE", {
                    "file_name": file_name,
                    "file_size": file_size,
                    "parent_id": parent_id,
                    "course_name": course_name,
                    "description": description
                }, token=token)

                res = Protocol.recv_message(client)
                if not res or res.get("status") != 200:
                    return res or {"status": 500, "message": "Server không phản hồi lệnh upload."}

                sent_bytes = 0
                with open(file_path, "rb") as f:
                    while True:
                        chunk = f.read(64 * 1024)
                        if not chunk:
                            break
                        client.sendall(chunk)
                        sent_bytes += len(chunk)
                        if progress_callback:
                            progress_callback(sent_bytes, file_size)

                done_res = Protocol.recv_message(client)
                return done_res or {"status": 500, "message": "Server không gửi xác nhận hoàn tất."}
        except Exception as e:
            return {"status": 500, "message": f"Lỗi truyền file: {e}"}

    @staticmethod
    def download_file(file_id, save_path, token, progress_callback=None):
        partial_created = False
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as client:
                client.settimeout(TRANSFER_TIMEOUT)
                client.connect((SERVER_HOST, SERVER_PORT))

                Protocol.send_request(client, "DOWNLOAD_FILE", {"file_id": file_id}, token=token)
                res = Protocol.recv_message(client)
                if not res or res.get("status") != 200:
                    return res or {"status": 500, "message": "Server không phản hồi lệnh download."}

                file_size = res.get("payload", {}).get("file_size", 0)
                Protocol.send_request(client, "ACK")

                received_bytes = 0
                partial_created = True
                with open(save_path, "wb") as f:
                    while received_bytes < file_size:
                        chunk_size = min(64 * 1024, file_size - received_bytes)
                        chunk = client.recv(chunk_size)
                        if not chunk:
                            raise ConnectionError(
                                f"Tải file bị ngắt giữa chừng ({received_bytes}/{file_size} bytes)."
                            )
                        f.write(chunk)
                        received_bytes += len(chunk)
                        if progress_callback:
                            progress_callback(received_bytes, file_size)

                if received_bytes != file_size:
                    raise IOError(f"Kích thước file tải về không khớp ({received_bytes}/{file_size} bytes).")

                return {"status": 200, "message": "Tải file thành công!"}
        except Exception as e:
            if partial_created and os.path.exists(save_path):
                try:
                    os.remove(save_path)
                except OSError:
                    pass
            return {"status": 500, "message": f"Lỗi download: {e}"}