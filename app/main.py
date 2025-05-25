import socket  # noqa: F401


def main():
    with socket.create_server(("lcoalhost",4221)) as serve_sockt:
        connection, addr =serve_sockt.accept()
        print(f"Address: {addr}")


if __name__ == "__main__":
    main()
