
import json
import struct

def create_message(data: dict) -> bytes:
    """
    將 Python 字典序列化為 JSON，並在前面加上 4-byte 的長度標頭。

    Args:
        data (dict): 要傳送的資料字典。

    Returns:
        bytes: 包含長度標頭和 JSON 資料的位元組字串。
    """
    json_bytes = json.dumps(data, ensure_ascii=False).encode('utf-8')
    # '!' 表示網路位元組順序 (big-endian)
    # 'I' 表示一個 4-byte 的無號整數
    header = struct.pack('!I', len(json_bytes))
    return header + json_bytes

def get_message(sock) -> dict | None:
    """
    從 socket 讀取一個完整的訊息（標頭 + JSON）。
    解決 TCP 黏包/斷包問題。

    Args:
        sock: 用於接收的 socket 物件。

    Returns:
        dict | None: 解析後的 Python 字典，如果連線中斷則返回 None。
    """
    # 1. 讀取固定 4-byte 的標頭
    header_bytes = sock.recv(4)
    if not header_bytes:
        return None  # 連線已關閉
    
    # 2. 解析標頭以取得訊息長度
    msg_len = struct.unpack('!I', header_bytes)[0]

    # 3. 根據長度，完整讀取訊息本體
    # 必須用一個迴圈來確保收完所有資料
    chunks = []
    bytes_recd = 0
    while bytes_recd < msg_len:
        # 每次最多讀取剩餘的部分，或一個標準的緩衝區大小
        chunk = sock.recv(min(msg_len - bytes_recd, 4096))
        if chunk == b'':
            # 在讀取訊息中途連線被中斷
            raise ConnectionError("Socket connection broken")
        chunks.append(chunk)
        bytes_recd += len(chunk)
    
    json_bytes = b''.join(chunks)
    
    # 4. 解碼並反序列化 JSON
    return json.loads(json_bytes.decode('utf-8'))
