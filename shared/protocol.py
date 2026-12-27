import json
import struct


class Protocol:
    HEADER_FORMAT = "!I"
    HEADER_SIZE = struct.calcsize(HEADER_FORMAT)  # 4 bytes unsigned int (big-endian)
    MAX_MESSAGE_SIZE = 16 * 1024 * 1024  # 16 MB safety limit

    @staticmethod
    def create_request(action, data=None, token=None):
        """Đóng gói yêu cầu từ Client thành định dạng JSON Byte Stream"""
        payload = {
            "action": action,
            "token": token,
            "data": data or {}
        }
        return json.dumps(payload).encode('utf-8')

    @staticmethod
    def create_response(status, message, payload=None):
        """Đóng gói phản hồi từ Server thành định dạng JSON Byte Stream"""
        response = {
            "status": status,
            "message": message,
            "payload": payload or {}
        }
        return json.dumps(response).encode('utf-8')

    @staticmethod
    def parse_message(raw_bytes):
        """Giải mã gói tin JSON từ dòng Byte"""
        try:
            return json.loads(raw_bytes.decode('utf-8'))
        except Exception:
            return None

    @staticmethod
    def send_raw(sock, data_bytes):
        """Gửi bytes có gắn header 4-byte độ dài (big-endian)"""
        length = len(data_bytes)
        if length > Protocol.MAX_MESSAGE_SIZE:
            raise ValueError(f"Gói tin vượt quá giới hạn cho phép ({length} bytes).")
        header = struct.pack(Protocol.HEADER_FORMAT, length)
        sock.sendall(header + data_bytes)

    @staticmethod
    def send_request(sock, action, data=None, token=None):
        """Gửi request JSON có length-prefix qua socket"""
        Protocol.send_raw(sock, Protocol.create_request(action, data, token))

    @staticmethod
    def send_response(sock, status, message, payload=None):
        """Gửi response JSON có length-prefix qua socket"""
        Protocol.send_raw(sock, Protocol.create_response(status, message, payload))

    @staticmethod
    def recv_exact(sock, num_bytes):
        """Đọc chính xác num_bytes từ socket. Trả về None nếu EOF ngay từ byte đầu."""
        chunks = []
        received = 0
        while received < num_bytes:
            chunk = sock.recv(num_bytes - received)
            if not chunk:
                if received == 0:
                    return None
                raise ConnectionError(f"Kết nối bị ngắt giữa chừng (đã nhận {received}/{num_bytes} bytes).")
            chunks.append(chunk)
            received += len(chunk)
        return b"".join(chunks)

    @staticmethod
    def recv_message(sock):
        """Đọc 1 gói tin JSON có length-prefix. Trả về None nếu client đóng kết nối sạch."""
        header = Protocol.recv_exact(sock, Protocol.HEADER_SIZE)
        if header is None:
            return None

        (msg_length,) = struct.unpack(Protocol.HEADER_FORMAT, header)
        if msg_length <= 0 or msg_length > Protocol.MAX_MESSAGE_SIZE:
            raise ValueError(f"Độ dài gói tin không hợp lệ: {msg_length}")

        body = Protocol.recv_exact(sock, msg_length)
        if body is None:
            raise ConnectionError("Kết nối bị ngắt khi đang đọc nội dung gói tin.")

        message = Protocol.parse_message(body)
        if not isinstance(message, dict):
            raise ValueError("Nội dung gói tin JSON không hợp lệ.")
        return message