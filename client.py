import socket
import threading
import sys


DEFAULT_HOST = "92.5.49.165"
DEFAULT_PORT = 5000


class MessengerClient:
    def __init__(self, host: str, port: int):
        self.host = host
        self.port = port

        self.socket = socket.socket(
            socket.AF_INET,
            socket.SOCK_STREAM
        )

        self.running = True

    def connect(self):
        print(f"Connecting to {self.host}:{self.port}...")

        try:
            self.socket.connect(
                (self.host, self.port)
            )
        except ConnectionRefusedError:
            print("Connection refused.")
            return False

        except TimeoutError:
            print("Connection timed out.")
            return False

        except OSError as e:
            print(f"Connection error: {e}")
            return False

        print("Connected!")
        return True

    def receive_loop(self):
        """
        Постійно слухає сервер.
        Повідомлення можуть приходити у будь-який момент.
        """

        while self.running:
            try:
                data = self.socket.recv(4096)

                if not data:
                    print("\nServer disconnected.")
                    self.running = False
                    break

                message = data.decode(
                    "utf-8",
                    errors="replace"
                )

                print(message, end="")

                print("> ", end="", flush=True)

            except ConnectionResetError:
                print("\nConnection reset by server.")
                self.running = False
                break

            except OSError:
                self.running = False
                break

    def send(self, message: str):
        try:
            self.socket.sendall(
                (message + "\n").encode("utf-8")
            )
        except OSError:
            self.running = False

    def start(self):
        if not self.connect():
            return

        # Окремий потік для отримання повідомлень
        receiver = threading.Thread(
            target=self.receive_loop,
            daemon=True
        )

        receiver.start()

        try:
            while self.running:
                message = input("> ")

                if not message:
                    continue

                self.send(message)

                if message == "/quit":
                    break

        except KeyboardInterrupt:
            print("\nDisconnecting...")

        finally:
            self.running = False

            try:
                self.socket.shutdown(
                    socket.SHUT_RDWR
                )
            except OSError:
                pass

            try:
                self.socket.close()
            except OSError:
                pass

            print("Disconnected.")


def main():
    # Можна передати IP і порт через аргументи:
    #
    # python client.py 92.5.49.165 5000

    host = DEFAULT_HOST
    port = DEFAULT_PORT

    if len(sys.argv) >= 2:
        host = sys.argv[1]

    if len(sys.argv) >= 3:
        port = int(sys.argv[2])

    client = MessengerClient(
        host,
        port
    )

    client.start()


if __name__ == "__main__":
    main()