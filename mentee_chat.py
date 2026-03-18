"""Mentee terminal chat - connects to the mentor server on port 9000."""
import socket
import threading
import sys

HOST = '127.0.0.1'
PORT = 52304

def receive_messages(sock):
    """Listen for incoming messages from the mentor."""
    while True:
        try:
            data = sock.recv(4096)
            if not data:
                print('\n[Mentor disconnected]')
                break
            print(f'\r\033[92m[Mentor] {data.decode()}\033[0m')
            print('You > ', end='', flush=True)
        except (ConnectionResetError, OSError):
            print('\n[Connection lost]')
            break

def main():
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)

    print(f'=== Mentee Chat Client ===')
    print(f'Connecting to mentor at {HOST}:{PORT}...\n')

    try:
        sock.connect((HOST, PORT))
    except ConnectionRefusedError:
        print('Could not connect. Make sure mentor_chat.py is running first.')
        sys.exit(1)

    print('Connected to mentor!')
    print('Type your messages below. Press Ctrl+C to quit.\n')

    listener = threading.Thread(target=receive_messages, args=(sock,), daemon=True)
    listener.start()

    try:
        while True:
            msg = input('You > ')
            if msg.strip():
                sock.sendall(msg.encode())
    except (KeyboardInterrupt, EOFError):
        print('\nDisconnecting...')
    finally:
        sock.close()

if __name__ == '__main__':
    main()
