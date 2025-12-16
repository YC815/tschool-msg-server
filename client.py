import socket
import threading
import protocol
from datetime import datetime
import sys

HOST = '127.0.0.1'
PORT = 8888

PROMPT_STR = ''

def get_display_time():
    """ 取得格式化的時間字串 """
    return datetime.now().strftime('%H:%M:%S')

def receive_messages(sock, username):
    """
    在背景執行緒中持續接收來自伺服器的訊息並顯示。
    """
    while True:
        try:
            message = protocol.get_message(sock)
            if message is None:
                print("\n[SYSTEM] Connection to server has been lost. Press Enter to exit.")
                break

            # --- 清除當前行，為顯示新訊息做準備 ---
            sys.stdout.write('\r' + ' ' * (len(PROMPT_STR)) + '\r')

            action = message.get("action")
            payload = message.get("payload")
            sender = message.get("sender", "Server")
            
            if action == "msg":
                target = message.get("target")
                if target == "ALL":
                    print(f"[{get_display_time()}] {sender} (to ALL): {payload}")
                else: # 私訊
                    print(f"[{get_display_time()}] {sender} (private): {payload}")
            elif action == "user_list":
                print(f"[SYSTEM] Online users: {', '.join(payload)}")
            elif action == "error":
                print(f"[SERVER ERROR] {payload}")
            elif action == "login_success":
                print(f"[SYSTEM] Successfully logged in as {username}. {payload}")
            else:
                print(f"[{get_display_time()}] [SERVER] {message}")

            # --- 重新顯示輸入提示 ---
            sys.stdout.write(PROMPT_STR)
            sys.stdout.flush()

        except ConnectionError:
            print("\n[SYSTEM] Disconnected from server. Press Enter to exit.")
            break
        except Exception as e:
            # 可能是 json 解碼錯誤等
            print(f"\n[ERROR] An error occurred in receiver thread: {e}")
            break

def start_client():
    """
    啟動客戶端，處理使用者登入和訊息發送。
    """
    global PROMPT_STR
    
    username = input("Enter your username: ")
    if not username:
        print("Username cannot be empty.")
        return

    PROMPT_STR = f"({username})> "

    client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        client_socket.connect((HOST, PORT))
        print(f"[SYSTEM] Connected to server at {HOST}:{PORT}")
    except ConnectionRefusedError:
        print("[ERROR] Connection refused. Is the server running?")
        return
    except Exception as e:
        print(f"[ERROR] Failed to connect to server: {e}")
        return

    # 1. 發送登入封包
    login_packet = {
        "action": "login",
        "payload": {"username": username}
    }
    try:
        client_socket.sendall(protocol.create_message(login_packet))
    except Exception as e:
        print(f"[ERROR] Failed to send login request: {e}")
        client_socket.close()
        return


    # 2. 啟動背景執行緒來接收訊息
    receiver = threading.Thread(target=receive_messages, args=(client_socket, username), daemon=True)
    receiver.start()

    # 3. 主執行緒處理使用者輸入
    print("\n--- Welcome to PIM (Python Instant Messenger) ---")
    print("Commands:")
    print("  - To broadcast: just type your message and press Enter")
    print("  - To whisper:   @username <your message>")
    print("  - List users:   .list")
    print("  - To quit:      .quit\n")

    try:
        while True:
            raw_input = input(PROMPT_STR)
            
            if not receiver.is_alive():
                # 如果接收執行緒已死 (例如斷線)，主迴圈就該結束
                break

            if raw_input.lower() == '.quit':
                break
            
            if raw_input.lower() == '.list':
                packet = {"action": "list_users"}
                client_socket.sendall(protocol.create_message(packet))
                continue

            target = "ALL"
            payload = raw_input

            if raw_input.startswith('@'):
                try:
                    target_user, message_text = raw_input[1:].split(' ', 1)
                    target = target_user
                    payload = message_text
                except ValueError:
                    # 如果 @ 後沒有空白，就當作是廣播訊息
                    pass
            
            # 根據協議建立封包
            packet = {
                "action": "msg",
                "target": target,
                "data_type": "text",
                "payload": payload
                # sender 和 time 會由伺服器端填寫/覆蓋
            }
            
            # 使用 protocol 模組傳送訊息
            client_socket.sendall(protocol.create_message(packet))

    except (KeyboardInterrupt, EOFError):
        print("\n[SYSTEM] Client shutting down.")
    finally:
        client_socket.close()
        print("[SYSTEM] Connection closed.")

if __name__ == "__main__":
    start_client()