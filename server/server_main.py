import socket
import threading
import os
import sys

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from shared.protocol import Protocol
from server.database import init_db
from server.services import (
    get_session, handle_register, handle_login, handle_logout, handle_list_files,
    handle_create_folder, handle_search_files, handle_delete_node,
    handle_rename_node, handle_chmod_node, handle_upload_file, handle_download_file
)

HOST = '0.0.0.0'
PORT = 2100
CLIENT_TIMEOUT = 60.0

def handle_client(client_socket, client_address):
    print(f"[*] [MỚI] Client kết nối từ: {client_address}")
    client_socket.settimeout(CLIENT_TIMEOUT)
    try:
        while True:
            try:
                request = Protocol.recv_message(client_socket)
            except ValueError as e:
                Protocol.send_response(client_socket, 400, f"Gói tin không hợp lệ: {e}")
                continue

            if request is None:
                break

            action = request.get("action")
            req_data = request.get("data", {})
            if not isinstance(req_data, dict):
                req_data = {}
            token = request.get("token")
            user_info = get_session(token)

            if action == "PING":
                Protocol.send_response(client_socket, 200, "PONG")
                continue
            elif action == "REGISTER":
                Protocol.send_raw(client_socket, handle_register(req_data))
                continue
            elif action == "LOGIN":
                Protocol.send_raw(client_socket, handle_login(req_data))
                continue
            elif action == "LOGOUT":
                Protocol.send_raw(client_socket, handle_logout(token))
                continue

            login_required = ["CREATE_FOLDER", "UPLOAD_FILE", "DOWNLOAD_FILE", "DELETE_NODE", "RENAME_NODE", "CHMOD_NODE"]
            if action in login_required and not user_info:
                Protocol.send_response(client_socket, 401, "Bạn cần đăng nhập để thực hiện chức năng này!")
                continue

            if action == "LIST_FILES":
                Protocol.send_raw(client_socket, handle_list_files(req_data, user_info))
            elif action == "SEARCH_FILES":
                Protocol.send_raw(client_socket, handle_search_files(req_data, user_info))
            elif action == "CREATE_FOLDER":
                Protocol.send_raw(client_socket, handle_create_folder(req_data, user_info))
            elif action == "DELETE_NODE":
                Protocol.send_raw(client_socket, handle_delete_node(req_data, user_info))
            elif action == "RENAME_NODE":
                Protocol.send_raw(client_socket, handle_rename_node(req_data, user_info))
            elif action == "CHMOD_NODE":
                Protocol.send_raw(client_socket, handle_chmod_node(req_data, user_info))
            elif action == "UPLOAD_FILE":
                handle_upload_file(client_socket, req_data, user_info)
                continue
            elif action == "DOWNLOAD_FILE":
                handle_download_file(client_socket, req_data, user_info)
                continue
            else:
                Protocol.send_response(client_socket, 404, "Lệnh không hỗ trợ.")

    except socket.timeout:
        print(f"[TIMEOUT] Client {client_address} quá thời gian chờ.")
    except ConnectionError as e:
        print(f"[NGẮT KẾT NỐI] Client {client_address}: {e}")
    except Exception as e:
        print(f"[LỖI] Client {client_address}: {e}")
    finally:
        client_socket.close()
        print(f"[-] [RỜI MẠNG] Client {client_address} ngắt kết nối.")

def main():
    init_db()
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind((HOST, PORT))
    server.listen(5)
    print(f"=== SERVER STUDYDOCSHARE ĐÃ KHỞI ĐỘNG CỔNG {PORT} ===")

    while True:
        client_socket, client_address = server.accept()
        thread = threading.Thread(target=handle_client, args=(client_socket, client_address))
        thread.start()

if __name__ == "__main__":
    main()