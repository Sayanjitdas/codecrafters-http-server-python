import os
import sys
import socket  # noqa: F401
import threading  # noqa: F401

def url_endpoint_parser(request_text):
    """
    Parses the URL endpoint and returns the decoded path.
    """
    lines = request_text.splitlines()
    method, path, version = lines[0].split()
    print(f"Method: {method}")
    print(f"Path: {path}")
    print(f"Version: {version}")
    return path

def get_user_agent(request_text):
    lines = request_text.splitlines()
    for line in lines:
        line = line.strip().lower()
        if line.startswith("user-agent:"):
            return line[len("user-agent: "):]
    return None

def handle_request(request_text, base_dir):
    path = url_endpoint_parser(request_text)
    if path == "/":
        return "HTTP/1.1 200 OK\r\n\r\n"
    elif path.startswith("/echo/"):
        echo_text = path[len("/echo/"):]
        print(f"Echo text: {echo_text}")
        return f"HTTP/1.1 200 OK\r\nContent-Type: text/plain\r\nContent-Length: {len(echo_text)}\r\n\r\n{echo_text}"
    elif path == "/user-agent":
        user_agent = get_user_agent(request_text)
        if user_agent:
            return f"HTTP/1.1 200 OK\r\nContent-Type: text/plain\r\nContent-Length: {len(user_agent)}\r\n\r\n{user_agent}"
        else:
            return "HTTP/1.1 400 Bad Request\r\n\r\n"
    elif path.startswith("/files/"):
        filename = path[len("/files/"):]
        file_path = os.path.join(base_dir, filename)
        if os.path.isfile(file_path):
            with open(file_path, "rb") as f:
                body = f.read()
            headers = (
                "HTTP/1.1 200 OK\r\n"
                "Content-Type: application/octet-stream\r\n"
                f"Content-Length: {len(body)}\r\n\r\n"
            )
            return headers.encode("utf-8") + body
        return "HTTP/1.1 404 Not Found\r\n\r\n"
    else:
        return "HTTP/1.1 404 Not Found\r\n\r\n"

def handle_client(connection, addr, base_dir):
    request_text = connection.recv(1024).decode('utf-8')
    response = handle_request(request_text,base_dir)
    if isinstance(response, str):
        response = response.encode('utf-8')
    connection.sendall(response)
    print(f"Address: {addr}")
    connection.close()

def get_base_directory():
    base_dir = "/tmp"
    if len(sys.argv) >= 3 and sys.argv[1] == "--directory":
        base_dir = sys.argv[2]
    return base_dir

def main():
    base_dir = get_base_directory()
    with socket.create_server(("localhost",4221)) as serve_sockt:
        print("Server is listening on localhost:4221 with base directory:", base_dir)
        while True:
            connection, addr =serve_sockt.accept()
            client_thread = threading.Thread(target=handle_client, args=(connection, addr, base_dir))
            client_thread.daemon = True # Daemonize thread to ensure it exits when the main program does
            client_thread.start()


if __name__ == "__main__":
    main()
