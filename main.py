import asyncio
import hashlib
import json
import os
import secrets
from dataclasses import dataclass, field


HOST = "0.0.0.0"
PORT = int(os.getenv("PORT", "5000"))

PASSWORD = os.getenv("CHAT_PASSWORD", "")

if not PASSWORD:
    raise RuntimeError("CHAT_PASSWORD is not set")


def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()


PASSWORD_HASH = hash_password(PASSWORD)


@dataclass
class Client:
    reader: asyncio.StreamReader
    writer: asyncio.StreamWriter
    username: str = ""
    authenticated: bool = False
    id: str = field(default_factory=lambda: secrets.token_hex(4))


clients: dict[str, Client] = {}


async def send(client: Client, message: str):
    try:
        client.writer.write((message + "\n").encode())
        await client.writer.drain()
    except Exception:
        pass


async def broadcast(message: str, exclude: Client | None = None):
    for client in list(clients.values()):
        if client.authenticated and client is not exclude:
            await send(client, message)


async def send_user_list(client: Client):
    users = [
        c.username
        for c in clients.values()
        if c.authenticated
    ]

    await send(
        client,
        "ONLINE: " + ", ".join(users)
    )


async def authenticate(client: Client) -> bool:
    await send(client, "=== Python Messenger ===")
    await send(client, "Password:")

    try:
        data = await asyncio.wait_for(
            client.reader.readline(),
            timeout=30
        )
    except asyncio.TimeoutError:
        return False

    password = data.decode(errors="ignore").strip()

    if hash_password(password) != PASSWORD_HASH:
        await send(client, "AUTH FAILED")
        return False

    await send(client, "AUTH OK")
    return True


async def handle_client(
    reader: asyncio.StreamReader,
    writer: asyncio.StreamWriter
):
    address = writer.get_extra_info("peername")

    client = Client(
        reader=reader,
        writer=writer
    )

    clients[client.id] = client

    print(f"[+] Connection: {address}")

    try:
        authenticated = await authenticate(client)

        if not authenticated:
            return

        await send(client, "Username:")

        data = await asyncio.wait_for(
            reader.readline(),
            timeout=30
        )

        username = data.decode(errors="ignore").strip()

        if not username:
            return

        if len(username) > 32:
            await send(client, "Username too long")
            return

        # Забороняємо дублікати
        if any(
            c.username.lower() == username.lower()
            for c in clients.values()
            if c.authenticated
        ):
            await send(client, "Username already exists")
            return

        client.username = username
        client.authenticated = True

        await send(
            client,
            f"Welcome, {username}!"
        )

        await send(
            client,
            "Commands:"
        )

        await send(
            client,
            "/users - online users"
        )

        await send(
            client,
            "/all <message> - broadcast"
        )

        await send(
            client,
            "/msg <username> <message> - private message"
        )

        await send(
            client,
            "/quit - disconnect"
        )

        await broadcast(
            f"* {username} joined the chat *",
            exclude=client
        )

        await send_user_list(client)

        while True:
            data = await reader.readline()

            if not data:
                break

            message = data.decode(
                errors="ignore"
            ).strip()

            if not message:
                continue

            # -------------------------
            # USERS
            # -------------------------

            if message == "/users":
                await send_user_list(client)
                continue

            # -------------------------
            # QUIT
            # -------------------------

            if message == "/quit":
                break

            # -------------------------
            # BROADCAST
            # -------------------------

            if message.startswith("/all "):
                text = message[5:].strip()

                if text:
                    await broadcast(
                        f"[{client.username}] {text}"
                    )

                continue

            # -------------------------
            # PRIVATE MESSAGE
            # -------------------------

            if message.startswith("/msg "):
                parts = message.split(" ", 2)

                if len(parts) < 3:
                    await send(
                        client,
                        "Usage: /msg <username> <message>"
                    )
                    continue

                target_username = parts[1]
                text = parts[2]

                target = None

                for c in clients.values():
                    if (
                        c.authenticated
                        and c.username.lower()
                        == target_username.lower()
                    ):
                        target = c
                        break

                if target is None:
                    await send(
                        client,
                        "User not found"
                    )
                    continue

                await send(
                    target,
                    f"[PM from {client.username}] {text}"
                )

                await send(
                    client,
                    f"[PM to {target.username}] {text}"
                )

                continue

            # -------------------------
            # UNKNOWN COMMAND
            # -------------------------

            if message.startswith("/"):
                await send(
                    client,
                    "Unknown command"
                )
                continue

            # -------------------------
            # NORMAL MESSAGE
            # -------------------------

            await broadcast(
                f"[{client.username}] {message}"
            )

    except (
        asyncio.TimeoutError,
        ConnectionResetError,
        BrokenPipeError
    ):
        pass

    except Exception as e:
        print(
            f"[!] Client error {address}: {e}"
        )

    finally:
        clients.pop(client.id, None)

        if client.authenticated:
            await broadcast(
                f"* {client.username} left the chat *",
                exclude=client
            )

        try:
            writer.close()
            await writer.wait_closed()
        except Exception:
            pass

        print(f"[-] Disconnected: {address}")


async def main():
    server = await asyncio.start_server(
        handle_client,
        HOST,
        PORT
    )

    addresses = ", ".join(
        str(sock.getsockname())
        for sock in server.sockets
    )

    print(
        f"Messenger listening on {addresses}"
    )

    async with server:
        await server.serve_forever()


if __name__ == "__main__":
    asyncio.run(main())