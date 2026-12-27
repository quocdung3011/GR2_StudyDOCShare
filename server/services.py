import os
import uuid
import sys
import threading
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from shared.protocol import Protocol
from server.database import BASE_DIR, get_db_connection, hash_password

STORAGE_DIR = os.path.join(BASE_DIR, 'server', 'storage')
os.makedirs(STORAGE_DIR, exist_ok=True)

SESSIONS = {}
SESSIONS_LOCK = threading.Lock()


def create_session(user_info):
    token = str(uuid.uuid4())
    with SESSIONS_LOCK:
        SESSIONS[token] = user_info
    return token


def get_session(token):
    if not token:
        return None
    with SESSIONS_LOCK:
        user_info = SESSIONS.get(token)
        return dict(user_info) if user_info else None


def remove_session(token):
    if not token:
        return None
    with SESSIONS_LOCK:
        return SESSIONS.pop(token, None)

def log_activity(user_id, action, detail, ip_address="127.0.0.1"):
    conn = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO logs (user_id, action, detail, created_at)
            VALUES (?, ?, ?, CURRENT_TIMESTAMP)
        ''', (user_id, action, f"[{ip_address}] {detail}"))
        conn.commit()
    except Exception as e:
        print(f"[LOG ERROR] {e}")
    finally:
        if conn is not None:
            conn.close()

def handle_register(data):
    username = str(data.get("username", "")).strip()
    password = str(data.get("password", ""))
    full_name = str(data.get("full_name", "")).strip()
    university = str(data.get("university", "")).strip()

    if not username or not password:
        return Protocol.create_response(400, "Tên đăng nhập và mật khẩu không được để trống!")

    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT id FROM users WHERE username = ?", (username,))
        if cursor.fetchone():
            return Protocol.create_response(400, "Tên đăng nhập đã tồn tại!")

        pwd_hash = hash_password(password)
        cursor.execute(
            "INSERT INTO users (username, password_hash, full_name, university, role) VALUES (?, ?, ?, ?, 'STUDENT')",
            (username, pwd_hash, full_name, university)
        )
        conn.commit()
        return Protocol.create_response(200, "Đăng ký thành công! Bạn có thể đăng nhập ngay.")
    finally:
        conn.close()

def handle_login(data):
    username = str(data.get("username", "")).strip()
    password = str(data.get("password", ""))

    if not username or not password:
        return Protocol.create_response(400, "Vui lòng nhập đầy đủ thông tin!")

    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        pwd_hash = hash_password(password)
        cursor.execute("SELECT * FROM users WHERE username = ? AND password_hash = ?", (username, pwd_hash))
        user = cursor.fetchone()
    finally:
        conn.close()

    if user:
        user_info = {
            "id": user["id"],
            "username": user["username"],
            "full_name": user["full_name"],
            "university": user["university"],
            "role": user["role"]
        }
        session_token = create_session(user_info)
        log_activity(user["id"], "LOGIN", f"User '{username}' đăng nhập thành công")
        return Protocol.create_response(200, "Đăng nhập thành công!", {"token": session_token, "user": user_info})
    else:
        return Protocol.create_response(401, "Sai tên đăng nhập hoặc mật khẩu!")


def handle_logout(token):
    user_info = remove_session(token)
    if user_info:
        log_activity(user_info["id"], "LOGOUT", f"User '{user_info['username']}' đăng xuất")
    return Protocol.create_response(200, "Đăng xuất thành công!")

def handle_list_files(data, user_info):
    parent_id = data.get("parent_id", 0)
    user_id = user_info.get("id", 0) if user_info else 0
    is_admin = bool(user_info and user_info.get("role") == "ADMIN")

    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        if is_admin:
            cursor.execute('''
                SELECT d.*, u.full_name as owner_name
                FROM documents d
                JOIN users u ON d.owner_id = u.id
                WHERE d.parent_id = ?
                ORDER BY d.is_directory DESC, d.title ASC
            ''', (parent_id,))
        else:
            cursor.execute('''
                SELECT d.*, u.full_name as owner_name
                FROM documents d
                JOIN users u ON d.owner_id = u.id
                WHERE d.parent_id = ? AND (d.permission >= 755 OR d.owner_id = ?)
                ORDER BY d.is_directory DESC, d.title ASC
            ''', (parent_id, user_id))
        rows = cursor.fetchall()
    finally:
        conn.close()

    files_list = [dict(row) for row in rows]
    return Protocol.create_response(200, "Thành công", {"files": files_list})

def handle_create_folder(data, user_info):
    folder_name = str(data.get("folder_name", "")).strip()
    parent_id = data.get("parent_id", 0)

    if not folder_name:
        return Protocol.create_response(400, "Tên thư mục không được để trống!")

    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO documents (title, file_name, storage_path, owner_id, parent_id, is_directory, permission)
            VALUES (?, ?, '', ?, ?, 1, 755)
        ''', (folder_name, folder_name, user_info['id'], parent_id))
        conn.commit()
    finally:
        conn.close()

    log_activity(user_info['id'], "CREATE_FOLDER", f"Tạo thư mục '{folder_name}'")
    return Protocol.create_response(200, "Tạo thư mục thành công!")

def handle_search_files(data, user_info):
    keyword = str(data.get("keyword", "")).strip()
    user_id = user_info.get("id", 0) if user_info else 0
    is_admin = bool(user_info and user_info.get("role") == "ADMIN")
    pattern = f"%{keyword}%"

    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        if is_admin:
            cursor.execute('''
                SELECT d.*, u.full_name as owner_name
                FROM documents d
                JOIN users u ON d.owner_id = u.id
                WHERE (d.title LIKE ? OR d.file_name LIKE ? OR d.course_name LIKE ? OR d.description LIKE ?)
                  AND d.is_directory = 0
                ORDER BY d.created_at DESC
            ''', (pattern, pattern, pattern, pattern))
        else:
            cursor.execute('''
                SELECT d.*, u.full_name as owner_name
                FROM documents d
                JOIN users u ON d.owner_id = u.id
                WHERE (d.title LIKE ? OR d.file_name LIKE ? OR d.course_name LIKE ? OR d.description LIKE ?)
                  AND d.is_directory = 0
                  AND (d.permission >= 755 OR d.owner_id = ?)
                ORDER BY d.created_at DESC
            ''', (pattern, pattern, pattern, pattern, user_id))
        rows = cursor.fetchall()
    finally:
        conn.close()

    if user_id > 0:
        log_activity(user_id, "SEARCH", f"Tìm kiếm từ khóa: '{keyword}'")

    return Protocol.create_response(200, "Tìm kiếm thành công", {"files": [dict(row) for row in rows]})

def _collect_subtree_nodes(cursor, root_doc):
    """Thu thập node gốc và toàn bộ node con (file/folder) bằng BFS."""
    nodes = [root_doc]
    queue = [root_doc["id"]] if root_doc["is_directory"] else []

    while queue:
        current_id = queue.pop(0)
        cursor.execute(
            "SELECT id, is_directory, storage_path FROM documents WHERE parent_id = ?",
            (current_id,)
        )
        for child in cursor.fetchall():
            nodes.append(child)
            if child["is_directory"]:
                queue.append(child["id"])
    return nodes

def handle_delete_node(data, user_info):
    node_id = data.get("node_id")
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT id, owner_id, is_directory, storage_path FROM documents WHERE id = ?", (node_id,))
        doc = cursor.fetchone()

        if not doc:
            return Protocol.create_response(404, "Tài liệu không tồn tại!")

        # Admin xóa được mọi thứ. Sinh viên chỉ xóa được file/folder do mình đăng.
        is_admin = user_info.get("role") == "ADMIN"
        is_owner = doc["owner_id"] == user_info.get("id")

        if not (is_admin or is_owner):
            return Protocol.create_response(403, "Bạn không có quyền xóa tài liệu của người khác!")

        nodes_to_delete = _collect_subtree_nodes(cursor, doc)
        ids_to_delete = [n["id"] for n in nodes_to_delete]

        placeholders = ",".join("?" for _ in ids_to_delete)
        cursor.execute(f"DELETE FROM documents WHERE id IN ({placeholders})", ids_to_delete)
        conn.commit()
    finally:
        conn.close()

    # Dọn file vật lý sau khi commit DB thành công
    for n in nodes_to_delete:
        if not n["is_directory"] and n["storage_path"] and os.path.exists(n["storage_path"]):
            try:
                os.remove(n["storage_path"])
            except OSError:
                pass

    log_activity(user_info['id'], "DELETE", f"Xóa node ID {node_id} (tổng {len(ids_to_delete)} mục)")
    return Protocol.create_response(200, f"Xóa thành công ({len(ids_to_delete)} mục)!")

def handle_rename_node(data, user_info):
    node_id = data.get("node_id")
    new_title = str(data.get("new_title", "")).strip()

    if not new_title:
        return Protocol.create_response(400, "Tên mới không được để trống!")

    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM documents WHERE id = ?", (node_id,))
        doc = cursor.fetchone()

        if not doc:
            return Protocol.create_response(404, "Tài liệu không tồn tại!")

        is_admin = user_info.get("role") == "ADMIN"
        is_owner = doc["owner_id"] == user_info.get("id")

        if not (is_admin or is_owner):
            return Protocol.create_response(403, "Bạn không có quyền đổi tên tài liệu này!")

        cursor.execute("UPDATE documents SET title = ? WHERE id = ?", (new_title, node_id))
        conn.commit()
    finally:
        conn.close()

    log_activity(user_info['id'], "RENAME", f"Đổi tên ID {node_id} -> '{new_title}'")
    return Protocol.create_response(200, "Đổi tên thành công!")

def handle_chmod_node(data, user_info):
    node_id = data.get("node_id")
    permission = data.get("permission", 755)

    if permission not in (700, 755):
        return Protocol.create_response(400, "Mức phân quyền không hợp lệ (chỉ hỗ trợ 700 hoặc 755)!")

    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM documents WHERE id = ?", (node_id,))
        doc = cursor.fetchone()

        if not doc:
            return Protocol.create_response(404, "Tài liệu không tồn tại!")

        if doc["owner_id"] != user_info["id"] and user_info["role"] != "ADMIN":
            return Protocol.create_response(403, "Không có quyền đổi mức chia sẻ!")

        cursor.execute("UPDATE documents SET permission = ? WHERE id = ?", (permission, node_id))
        conn.commit()
    finally:
        conn.close()

    log_activity(user_info['id'], "CHMOD", f"Đổi permission ID {node_id} -> {permission}")
    return Protocol.create_response(200, "Đổi phân quyền thành công!")

def handle_upload_file(client_socket, data, user_info):
    raw_file_name = data.get("file_name")
    file_name = os.path.basename(raw_file_name) if isinstance(raw_file_name, str) else ""
    file_size = data.get("file_size", 0)
    parent_id = data.get("parent_id", 0)
    course_name = str(data.get("course_name", "")).strip()
    description = str(data.get("description", "")).strip()

    if not file_name or not isinstance(file_size, int) or file_size <= 0:
        Protocol.send_response(client_socket, 400, "File không hợp lệ!")
        return

    unique_file_name = f"{str(uuid.uuid4())[:8]}_{file_name}"
    save_path = os.path.join(STORAGE_DIR, unique_file_name)

    Protocol.send_response(client_socket, 200, "READY")

    received_bytes = 0
    conn = None
    try:
        with open(save_path, "wb") as f:
            while received_bytes < file_size:
                chunk_size = min(64 * 1024, file_size - received_bytes)
                chunk = client_socket.recv(chunk_size)
                if not chunk:
                    raise ConnectionError(f"Upload bị ngắt giữa chừng ({received_bytes}/{file_size} bytes).")
                f.write(chunk)
                received_bytes += len(chunk)

        if received_bytes != file_size:
            raise IOError(f"Kích thước file không khớp ({received_bytes}/{file_size} bytes).")

        # Lưu thêm course_name và description vào Database
        conn = get_db_connection()
        cursor = conn.cursor()

        # Tạo tiêu đề đẹp hiển thị kèm môn học nếu có
        display_title = f"[{course_name}] {file_name}" if course_name else file_name

        cursor.execute('''
            INSERT INTO documents (title, file_name, file_size, storage_path, owner_id, parent_id, is_directory, permission, course_name, description)
            VALUES (?, ?, ?, ?, ?, ?, 0, 755, ?, ?)
        ''', (display_title, file_name, file_size, save_path, user_info['id'], parent_id, course_name, description))
        conn.commit()

        log_activity(user_info['id'], "UPLOAD", f"Upload file '{file_name}' - Môn: '{course_name}'")
        Protocol.send_response(client_socket, 200, f"Upload file '{file_name}' thành công!")
    except Exception as e:
        if os.path.exists(save_path):
            try:
                os.remove(save_path)
            except OSError:
                pass
        try:
            Protocol.send_response(client_socket, 500, f"Lỗi lưu trữ: {e}")
        except OSError:
            pass
    finally:
        if conn is not None:
            conn.close()


def handle_download_file(client_socket, data, user_info):
    file_id = data.get("file_id")
    if not user_info or user_info.get("id", 0) <= 0:
        Protocol.send_response(client_socket, 401, "Bạn cần đăng nhập để tải tài liệu!")
        return

    user_id = user_info.get("id", 0)
    is_admin = user_info.get("role") == "ADMIN"

    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM documents WHERE id = ? AND is_directory = 0", (file_id,))
        doc = cursor.fetchone()

        if not doc:
            Protocol.send_response(client_socket, 404, "Tài liệu không tồn tại!")
            return

        if not is_admin and doc["permission"] < 755 and doc["owner_id"] != user_id:
            Protocol.send_response(client_socket, 403, "Không có quyền tải tài liệu này!")
            return

        file_path = doc["storage_path"]
        if not os.path.exists(file_path):
            Protocol.send_response(client_socket, 404, "File không tồn tại trên máy chủ!")
            return

        actual_size = os.path.getsize(file_path)
        Protocol.send_response(client_socket, 200, "START_DOWNLOAD", {
            "file_name": doc["file_name"],
            "file_size": actual_size
        })

        ack = Protocol.recv_message(client_socket)
        if not ack or ack.get("action") != "ACK":
            return

        with open(file_path, "rb") as f:
            while True:
                chunk = f.read(64 * 1024)
                if not chunk:
                    break
                client_socket.sendall(chunk)

        cursor.execute("UPDATE documents SET download_count = download_count + 1 WHERE id = ?", (file_id,))
        conn.commit()
    finally:
        conn.close()

    if user_id > 0:
        log_activity(user_id, "DOWNLOAD", f"Tải file '{doc['file_name']}'")