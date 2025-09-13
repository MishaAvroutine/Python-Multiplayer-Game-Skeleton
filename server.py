import socket
import threading
import time
import json
from PositionClass import *

clients = {}
client_lock = threading.Lock()
IP = "127.0.0.1"
PORT = 5000
FPS = 1 / 144
BUFFER_SIZE = 4096
PLAYER_START_POS = Position(100,100)

def receive_loop(sock: socket.socket) -> None:
    """
    function to receive data and parse it into the correct player and client data
    :param sock: the socket that receives the data
    :type sock: socket.socket
    :return: None
    :rtype: None
    """
    global clients
    while True:
        try:
            data, addr = sock.recvfrom(BUFFER_SIZE)
            msg = data.decode().strip()
            msg_json = json.loads(msg)
            if addr not in clients:
                with client_lock:
                    clients[addr] = PLAYER_START_POS.copy()
                    print(f"[NEW CLIENT] {addr} joined")
            if msg_json["type"] == "Update":
                with client_lock:
                    clients[addr] = Position(int(msg_json["x"]),int(msg_json["y"]))
                print(f"[UPDATE] {addr} -> {clients[addr]}")
        except Exception as e:
            print(f"[RECV ERROR] {e}")
            continue


def broadcast_loop(sock: socket.socket) -> None:
    """
    function to broadcast changes to all clients
    :param sock: the socket
    :type sock: socket.socket
    :return: None
    :rtype: None
    """
    global clients
    while True:
        with client_lock:
            state_dict = {f"{addr[0]}:{addr[1]}": {"x": p.x, "y": p.y} for addr, p in clients.items()}
            state = json.dumps(state_dict).encode()
            for addr in list(clients.keys()):
                try:
                    sock.sendto(state, addr)
                except Exception as e:
                    print(f"[SEND ERROR] {e}")
        time.sleep(FPS)


def server() -> None:
    """
    function to run the server
    :return: None
    :rtype: None
    """
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.bind((IP, PORT))
        print(f"[SERVER] Listening on {IP}:{PORT}")
        threading.Thread(target=receive_loop, args=(sock,), daemon=True).start()
        threading.Thread(target=broadcast_loop,args=(sock,),daemon=True).start()


def main():
    server()
    while True:
        time.sleep(1)

if __name__ == "__main__":
    main()
