"""
Multiplayer UDP Game Server

This server handles multiple clients for a 2D multiplayer game using UDP.
Each client can join, send position updates, and disconnect gracefully.
The server broadcasts all player positions to every connected client at a fixed FPS.
It also handles client timeouts and generates unique colors for each player.

Modules:
- socket: For UDP communication.
- threading: For running receive, broadcast, and cleanup loops concurrently.
- time: For tracking client activity and enforcing timeouts.
- json: For serializing and deserializing game state messages.
- hashlib: For generating unique RGB colors based on client address.
- PositionClass: Defines a Position class with x, y coordinates.
"""

import socket
import threading
import time
import json
from PositionClass import *
import hashlib

# --- Global server state ---
clients = {}  # {addr: {"position": Position, "color": (r,g,b), "last_seen": float}}
client_lock = threading.Lock()

# --- Network constants ---
IP = "127.0.0.1"
PORT = 5000
BUFFER_SIZE = 4096
FPS = 1 / 144  # Broadcast updates at 144 Hz

# --- Game constants ---
PLAYER_START_POS = Position(100.0, 100.0)
CLIENT_TIMEOUT = 3.0  # Seconds before a client is considered disconnected


def generate_color_for_player(addr: tuple[str, int]) -> tuple[int, int, int]:
    """
    Generate a unique RGB color for a player based on their IP and port.

    Uses an MD5 hash of the string "{ip}:{port}" to produce deterministic RGB values,
    and ensures minimum brightness for visibility.

    :param addr: Tuple containing client IP and port.
    :type addr: tuple[str, int]
    :return: RGB color tuple (r, g, b)
    :rtype: tuple[int, int, int]
    """
    addr_str = f"{addr[0]}:{addr[1]}"
    player_md5_hash = hashlib.md5(addr_str.encode()).hexdigest()
    r = int(player_md5_hash[0:2], 16)
    g = int(player_md5_hash[8:10], 16)
    b = int(player_md5_hash[16:18], 16)

    # Increase the max channel slightly for better visibility
    max_val = max(r, g, b)
    if max_val < 180:
        if r == max_val:
            r = min(255, r + 75)
        elif g == max_val:
            g = min(255, g + 75)
        else:
            b = min(255, b + 75)

    # Ensure minimum brightness
    min_brightness = 80
    r = max(r, min_brightness)
    g = max(g, min_brightness)
    b = max(b, min_brightness)

    return r, g, b


def cleanup_disconnected_clients():
    """
    Periodically checks for clients that haven't sent data in the last CLIENT_TIMEOUT seconds
    and removes them from the server's active client list.

    Runs in a background thread.
    """
    global clients

    while True:
        current_time = time.time()
        with client_lock:
            disconnected = [
                addr for addr, client_data in clients.items()
                if current_time - client_data["last_seen"] > CLIENT_TIMEOUT
            ]
            for addr in disconnected:
                print(f"[TIMEOUT] Client {addr} disconnected (timeout)")
                del clients[addr]

        time.sleep(1.0)


def receive_loop(sock: socket.socket) -> None:
    """
    Receives messages from clients and updates the server state.

    Handles three message types:
    - JOIN: Adds a new client with a starting position and generated color.
    - Update: Updates the client's position and timestamp.
    - DISCONNECT: Removes the client gracefully.

    Any malformed messages or errors are ignored to maintain server stability.

    :param sock: UDP socket bound to the server address.
    :type sock: socket.socket
    """
    global clients

    while True:
        try:
            data, addr = sock.recvfrom(BUFFER_SIZE)
            msg = data.decode().strip()
            msg_json = json.loads(msg)
            current_time = time.time()

            # Handle JOIN messages
            if addr not in clients and msg_json.get("type") == "JOIN":
                with client_lock:
                    clients[addr] = {
                        "position": PLAYER_START_POS.copy(),
                        "color": generate_color_for_player(addr),
                        "last_seen": current_time
                    }
                    print(f"[NEW CLIENT] {addr} joined with color {clients[addr]['color']}")

            # Handle DISCONNECT messages
            elif msg_json.get("type") == "DISCONNECT":
                with client_lock:
                    if addr in clients:
                        print(f"[DISCONNECT] Client {addr} disconnected gracefully")
                        del clients[addr]

            # Handle position updates
            elif msg_json.get("type") == "Update":
                with client_lock:
                    if addr in clients:
                        clients[addr]["position"] = Position(float(msg_json["x"]), float(msg_json["y"]))
                        clients[addr]["last_seen"] = current_time
                    else:
                        # Auto-add unknown clients sending position updates
                        clients[addr] = {
                            "position": Position(float(msg_json["x"]), float(msg_json["y"])),
                            "color": generate_color_for_player(addr),
                            "last_seen": current_time
                        }
                        print(f"[AUTO-ADD] {addr} added automatically")

        except socket.error:
            # Ignore transient socket errors
            pass
        except json.JSONDecodeError:
            # Ignore invalid JSON
            pass
        except Exception as e:
            # Log unexpected errors
            print(f"[RECV ERROR] {e}")


def broadcast_loop(sock: socket.socket) -> None:
    """
    Periodically sends the full state of all connected clients to every client.

    Each broadcast includes the position and color of every player.
    If sending fails to a client, it is removed immediately from the server state.

    :param sock: UDP socket bound to the server address.
    :type sock: socket.socket
    """
    global clients

    while True:
        with client_lock:
            if clients:
                state_dict = {
                    f"{addr[0]}:{addr[1]}": {
                        "x": client_data["position"].x,
                        "y": client_data["position"].y,
                        "color": client_data["color"]
                    }
                    for addr, client_data in clients.items()
                }
                state = json.dumps(state_dict).encode()

                # Send to all clients
                failed_clients = []
                for addr in list(clients.keys()):
                    try:
                        sock.sendto(state, addr)
                    except Exception as e:
                        failed_clients.append(addr)
                        print(f"[SEND FAILED] {addr} - {e}")

                # Remove clients that failed immediately
                for addr in failed_clients:
                    if addr in clients:
                        print(f"[REMOVED] Client {addr} removed due to send failure")
                        del clients[addr]

        time.sleep(FPS)


def server() -> None:
    """
    Main server function that initializes the UDP socket and starts background threads.

    Threads started:
    - receive_loop: handles incoming messages from clients.
    - broadcast_loop: sends updates to all clients at a fixed FPS.
    - cleanup_disconnected_clients: removes inactive clients periodically.

    Runs indefinitely until KeyboardInterrupt (Ctrl+C) is pressed.
    """
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.setblocking(False)
    sock.bind((IP, PORT))
    print(f"[SERVER] Listening on {IP}:{PORT}")

    # Start background threads
    threading.Thread(target=receive_loop, args=(sock,), daemon=True).start()
    threading.Thread(target=broadcast_loop, args=(sock,), daemon=True).start()
    threading.Thread(target=cleanup_disconnected_clients, daemon=True).start()

    try:
        while True:
            time.sleep(5)
            with client_lock:
                if clients:
                    print(f"[INFO] Active clients: {len(clients)} - {list(clients.keys())}")
                else:
                    print("[INFO] No active clients")
    except KeyboardInterrupt:
        print("[SERVER] Shutting down...")
    finally:
        sock.close()


def main():
    server()


if __name__ == "__main__":
    main()
