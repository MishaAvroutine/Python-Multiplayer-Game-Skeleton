"""
Multiplayer UDP Client

This client connects to a UDP-based multiplayer server, sends position updates,
receives the global state of all players, and renders the game in a Pygame window.

Features:
- Join the server
- Send position updates at ~60 FPS
- Heartbeat to maintain connection
- Graceful disconnect on quit
- Render all players with unique colors
- Highlight local player with white border
"""

import socket
import sys
import threading
import json
import time
import pygame
from PositionClass import *

# --- Network constants ---
IP = "127.0.0.1"
PORT = 5000
ADDRESS = (IP, PORT)
BUFFER_SIZE = 4096

# --- Global variables ---
players = {}  # Dictionary of all players {player_id: {"position": Position, "color": (r,g,b)}}
running = True  # Flag to control threads and game loop

# --- Game constants ---
WIDTH = 800
HEIGHT = 600
RED = (255, 0, 0)
GREEN = (0, 255, 0)
BLUE = (0, 0, 255)
WHITE = (255, 255, 255)
DEFAULT_PLAYER_COLOR = GREEN
SPEED = 300  # Player movement speed in pixels per second


def create_update_pos_packet(player_pos: Position) -> str:
    """
    Creates a JSON string representing a player's position update.

    :param player_pos: Current position of the local player
    :type player_pos: Position
    :return: JSON string with type "Update" and x, y coordinates
    :rtype: str
    """
    return json.dumps({
        "type": "Update",
        "x": player_pos.x,
        "y": player_pos.y
    })


def create_join_game_request() -> str:
    """
    Creates a JSON string to request joining the game.

    :return: JSON string with type "JOIN"
    :rtype: str
    """
    return json.dumps({"type": "JOIN"})


def create_disconnect_packet() -> str:
    """
    Creates a JSON string to notify the server of a graceful disconnect.

    :return: JSON string with type "DISCONNECT"
    :rtype: str
    """
    return json.dumps({"type": "DISCONNECT"})


def send_message(client_sock: socket.socket, message: str):
    """
    Sends a UDP message to the server.

    :param client_sock: UDP socket used for communication
    :type client_sock: socket.socket
    :param message: Message to send (JSON string)
    :type message: str
    """
    try:
        client_sock.sendto(message.encode(), ADDRESS)
    except Exception as e:
        print(f"[ERROR] Server disconnected! Error: {e}")


def heartbeat_loop(client_sock: socket.socket, local_pos: Position):
    """
    Periodically sends the local player's position as a heartbeat to the server.

    Runs in a background thread to maintain connection alive and update position.

    :param client_sock: UDP socket for sending messages
    :type client_sock: socket.socket
    :param local_pos: Current position of the local player
    :type local_pos: Position
    """
    global running
    while running:
        try:
            send_message(client_sock, create_update_pos_packet(local_pos))
            time.sleep(0.1)  # 10 updates per second
        except Exception:
            break


def receive_loop(client_sock: socket.socket):
    """
    Continuously receives server broadcasts and updates the local players dictionary.

    Runs in a background thread. Handles JSON messages containing player positions and colors.

    :param client_sock: UDP socket to listen for server messages
    :type client_sock: socket.socket
    """
    global players, running
    while running:
        try:
            data, _ = client_sock.recvfrom(BUFFER_SIZE)
            msg = data.decode()
            state_dict = json.loads(msg)

            new_players = {}
            for pid_str, player_data in state_dict.items():
                new_players[pid_str] = {
                    "position": Position(player_data["x"], player_data["y"]),
                    "color": tuple(player_data.get("color", DEFAULT_PLAYER_COLOR))
                }
            players = new_players

        except Exception as e:
            if running:
                print(f"[RECV ERROR] {e}")
                sys.exit(1)


def init_network() -> socket.socket:
    """
    Initializes the UDP client socket, sends a join request, and starts the receive loop.

    :return: Initialized UDP socket ready for sending messages
    :rtype: socket.socket
    """
    client_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    # Send join request
    send_message(client_sock, create_join_game_request())
    print("[CLIENT] Sent join request to server")

    # Start background thread to receive broadcasts
    threading.Thread(target=receive_loop, args=(client_sock,), daemon=True).start()

    return client_sock


def run_game(sock: socket.socket) -> None:
    """
    Main game loop: handles local input, sends position updates, and renders all players.

    :param sock: UDP socket for communication with the server
    :type sock: socket.socket
    """
    global running
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Multiplayer")
    clock = pygame.time.Clock()

    # Local player position
    local_pos = Position(WIDTH // 2, HEIGHT // 2)
    client_id = f"{sock.getsockname()[0]}:{sock.getsockname()[1]}"
    font = pygame.font.Font(None, 36)
    print(f"[CLIENT] Your player ID: {client_id}")

    # Start heartbeat thread
    threading.Thread(target=heartbeat_loop, args=(sock, local_pos), daemon=True).start()

    last_position_send = 0

    while running:
        dt = clock.tick(60) / 1000.0

        # Handle input
        vx, vy = 0, 0
        keys = pygame.key.get_pressed()
        if keys[pygame.K_w] or keys[pygame.K_UP]:
            vy = -SPEED
        if keys[pygame.K_s] or keys[pygame.K_DOWN]:
            vy = SPEED
        if keys[pygame.K_a] or keys[pygame.K_LEFT]:
            vx = -SPEED
        if keys[pygame.K_d] or keys[pygame.K_RIGHT]:
            vx = SPEED

        # Update local position with boundary check
        old_x, old_y = local_pos.x, local_pos.y
        local_pos.set_x(max(0, min(WIDTH - 40, local_pos.x + vx * dt)))
        local_pos.set_y(max(0, min(HEIGHT - 40, local_pos.y + vy * dt)))

        # Send position update if moved significantly (~60fps)
        current_time = time.time()
        if (abs(local_pos.x - old_x) > 1 or abs(local_pos.y - old_y) > 1) and current_time - last_position_send > 0.016:
            send_message(sock, create_update_pos_packet(local_pos))
            last_position_send = current_time

        # --- Drawing ---
        screen.fill((30, 30, 30))
        for pid, player_data in players.items():
            pos = player_data["position"]
            color = player_data["color"]

            if pid == client_id:
                pygame.draw.rect(screen, WHITE, (int(pos.x) - 2, int(pos.y) - 2, 44, 44))
            pygame.draw.rect(screen, color, (int(pos.x), int(pos.y), 40, 40))

        player_count_text = font.render(f"Players: {len(players)}", True, WHITE)
        screen.blit(player_count_text, (10, 10))
        controls_text = font.render("WASD or Arrow Keys to move", True, WHITE)
        screen.blit(controls_text, (10, HEIGHT - 30))

        pygame.display.flip()

        # Handle window events
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
                try:
                    send_message(sock, create_disconnect_packet())
                    print("[CLIENT] Sent disconnect message to server")
                except Exception as e:
                    print(f"[CLIENT] Error sending disconnect: {e}")

    pygame.quit()


def main():
    global running
    print("[CLIENT] Starting multiplayer client...")
    sock = init_network()

    try:
        run_game(sock)
    except KeyboardInterrupt:
        print("\n[CLIENT] Shutting down...")
    finally:
        running = False
        try:
            send_message(sock, create_disconnect_packet())
            print("[CLIENT] Sent disconnect message to server")
        except Exception as e:
            print(f"[CLIENT] Error sending disconnect: {e}")
        sock.close()


if __name__ == "__main__":
    main()
