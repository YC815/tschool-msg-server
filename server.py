
import socket
import threading
import protocol
from datetime import datetime

HOST = '127.0.0.1'
PORT = 8888

# 儲存客戶端連線的字典: {username: (socket_object, address_tuple)}
clients = {}
client_lock = threading.Lock() # 保護 clients 字典的鎖

def handle_client(conn, addr):
    """
    處理單一客戶端連線的函數，在獨立的執行緒中執行。
    """
    print(f"[NEW CONNECTION] {addr} connected.")
    
    logged_in_user = None # 追蹤當前連線的使用者名稱
    
    try:
        while True:
            # 使用 protocol 模組來安全地接收訊息
            message = protocol.get_message(conn)
            
            if message is None:
                print(f"[CONNECTION CLOSED] {addr} disconnected.")
                break
            
            # 伺服器印出收到的原始訊息
            print(f"[{addr}] Received: {message}")

            if logged_in_user is None: # 尚未登入
                if message.get("action") == "login":
                    username = message.get("payload", {}).get("username")
                    if not username:
                        error_msg = protocol.create_message({"action": "error", "payload": "Login failed: No username provided."})
                        conn.sendall(error_msg)
                        break

                    with client_lock:
                        if username in clients:
                            error_msg = protocol.create_message({"action": "error", "payload": f"Login failed: Username '{username}' already taken."})
                            conn.sendall(error_msg)
                            break
                        clients[username] = (conn, addr)
                        logged_in_user = username
                        print(f"[LOGIN SUCCESS] User '{username}' from {addr} logged in.")
                        success_msg = protocol.create_message({"action": "login_success", "payload": f"Welcome, {username}!"})
                        conn.sendall(success_msg)
                else:
                    error_msg = protocol.create_message({"action": "error", "payload": "Please login first."})
                    conn.sendall(error_msg)
                    break
            else: # 已登入，處理其他訊息
                # --- 第二階段：一對一聊天 (路由實作) ---
                action = message.get("action")
                sender = logged_in_user # 確保 sender 是當前已登入的使用者

                if action == "msg":
                    target = message.get("target")
                    if not target:
                        error_res = protocol.create_message({"action": "error", "payload": "Message failed: No target specified."})
                        conn.sendall(error_res)
                        continue

                    # 更新訊息的 sender 為伺服器確認的登入使用者
                    message["sender"] = sender 
                    
                    if target == "ALL":
                        # 廣播給所有客戶端 (除了發送者自己)
                        with client_lock:
                            for user, (client_conn, client_addr) in clients.items():
                                if user != sender:
                                    try:
                                        client_conn.sendall(protocol.create_message(message))
                                        print(f"[{sender}] Broadcasted to [{user}]: {message}")
                                    except Exception as e:
                                        print(f"[ERROR] Failed to broadcast to {user}: {e}")
                                        # 廣播失敗時，可能需要將該客戶端標記為斷線
                    else:
                        # 一對一訊息
                        with client_lock:
                            target_client = clients.get(target)
                            if target_client:
                                target_conn, _ = target_client
                                try:
                                    target_conn.sendall(protocol.create_message(message))
                                    print(f"[{sender}] Forwarded to [{target}]: {message}")
                                except Exception as e:
                                    print(f"[ERROR] Failed to forward to {target}: {e}")
                                    # 轉發失敗時，可能需要將該客戶端標記為斷線
                                    error_res = protocol.create_message({"action": "error", "payload": f"Message failed: Could not deliver to {target}."})
                                    conn.sendall(error_res)
                            else:
                                error_res = protocol.create_message({"action": "error", "payload": f"Message failed: User '{target}' not found or offline."})
                                conn.sendall(error_res)
                elif action == "list_users": # 處理列出使用者清單的請求
                    with client_lock:
                        user_list = list(clients.keys())
                    list_res = protocol.create_message({"action": "user_list", "payload": user_list})
                    conn.sendall(list_res)
                    print(f"[{sender}] Requested user list. Sent: {user_list}")
                else:
                    error_res = protocol.create_message({"action": "error", "payload": f"Unknown action: {action}"})
                    conn.sendall(error_res)
                    print(f"[{sender}] Sent error for unknown action: {action}")

    except ConnectionError as e:
        print(f"[ERROR] Connection lost with {addr}: {e}")
    except Exception as e:
        print(f"[ERROR] An error occurred with {addr}: {e}")
    finally:
        # 清理工作：從 clients 字典中移除已登入的使用者
        if logged_in_user:
            with client_lock:
                if logged_in_user in clients:
                    del clients[logged_in_user]
                    print(f"[LOGOUT] User '{logged_in_user}' disconnected.")
        conn.close()
        print(f"[CONNECTION END] {addr} connection closed.")


def start_server():
    """
    啟動伺服器並開始監聽連線。
    """
    server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    # 允許重複使用地址
    server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server_socket.bind((HOST, PORT))
    server_socket.listen()
    print(f"[LISTENING] Server is listening on {HOST}:{PORT}")

    while True:
        # 等待新的連線
        conn, addr = server_socket.accept()
        
        # 為每個客戶端建立一個新的執行緒來處理
        thread = threading.Thread(target=handle_client, args=(conn, addr))
        thread.start()

if __name__ == "__main__":
    start_server()
