import socket  # noqa: F401

def handle_request(request_text):
    lines = request_text.splitlines()
    method, path, version = lines[0].split()
    print(f"Method: {method}")
    print(f"Path: {path}")
    print(f"Version: {version}")
    if path == "/":
        return "HTTP/1.1 200 OK\r\n\r\n"
    elif path.startswith("/echo/"):
        echo_text = path[len("/echo/"):]
        print(f"Echo text: {echo_text}")
        return f"HTTP/1.1 200 OK\r\nContent-Type: text/plain\r\nContent-Length: {len(echo_text)}\r\n\r\n{echo_text}"
    else:
        return "HTTP/1.1 404 Not Found\r\n\r\n"

def main():
    with socket.create_server(("localhost",4221)) as serve_sockt:
        print("Server is listening on localhost:4221")
        connection, addr =serve_sockt.accept()
        request_text = (connection.recv(1024).decode('utf-8'))
        response_text = handle_request(request_text)
        connection.sendall(response_text.encode('utf-8'))
        print(f"Address: {addr}")


if __name__ == "__main__":
    main()
