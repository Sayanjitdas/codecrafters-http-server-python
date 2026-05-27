import socket  # noqa: F401


def main():
    with socket.create_server(("localhost",4221)) as serve_sockt:
        connection, addr =serve_sockt.accept()
        connection.sendall(b"HTTP/1.1 404 Not Found\r\n\r\n")
        print(f"Address: {addr}")


if __name__ == "__main__":
    main()
