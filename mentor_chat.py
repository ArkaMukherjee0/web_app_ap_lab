"""Mentor terminal chat - runs as the server on port 9000."""
import socket
import threading
import sys

HOST = '127.0.0.1'
PORT = 52304

def receive_messages(conn):
    """Listen for incoming messages from the mentee."""
    while True:
        try:
            data = conn.recv(4096)
            if not data:
                print('\n[Mentee disconnected]')
                break
            print(f'\r\033[94m[Mentee] {data.decode()}\033[0m')
            print('You > ', end='', flush=True)
        except (ConnectionResetError, OSError):
            print('\n[Connection lost]')
            break

def main():
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind((HOST, PORT))
    server.listen(1)

    print(f'=== Mentor Chat Server ===')
    print(f'Listening on {HOST}:{PORT}...')
    print('Waiting for mentee to connect...\n')

    conn, addr = server.accept()
    print(f'Mentee connected from {addr}')
    print('Type your messages below. Press Ctrl+C to quit.\n')

    listener = threading.Thread(target=receive_messages, args=(conn,), daemon=True)
    listener.start()

    try:
        while True:
            msg = input('You > ')
            if msg.strip():
                conn.sendall(msg.encode())
    except (KeyboardInterrupt, EOFError):
        print('\nShutting down...')
    finally:
        conn.close()
        server.close()

if __name__ == '__main__':
    main()
