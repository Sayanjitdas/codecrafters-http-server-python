import os
import sys
import socket  # noqa: F401
import threading  # noqa: F401
import gzip  # noqa: F401

STATUS_MESSAGES = {
    200: "OK",
    201: "Created",
    400: "Bad Request",
    404: "Not Found"
}

ENCODINGS = ["gzip", "deflate", "br"]

def parse_accept_encoding(header_value):
    """
    Parse an Accept-Encoding header value into a list of encodings.
    - Handles a single token or a comma-separated list.
    - Strips optional quality values like `;q=0.8`.
    - Normalizes to lowercase and ignores empty tokens.
    Returns a list of encoding tokens (strings).
    """
    if not header_value:
        return []
    parts = [p.strip() for p in header_value.split(',')]
    encs = []
    for p in parts:
        if not p:
            continue
        enc = p.split(';', 1)[0].strip().lower()
        if enc:
            encs.append(enc)
    return encs

def parse_headers(connection, buffer):
    headers = {}
    raw_bytes = buffer
    while b'\r\n\r\n' not in raw_bytes:
        chunk = connection.recv(1024)
        if not chunk:
            break
        raw_bytes += chunk

    header_end = raw_bytes.find(b'\r\n\r\n')
    if header_end == -1:
        return headers, raw_bytes

    header_bytes = raw_bytes[:header_end]
    remaining_bytes = raw_bytes[header_end + 4:]
    raw_data = header_bytes.decode('utf-8')
    lines = raw_data.splitlines()
    if lines:
        request_line = lines[0]
        method, path, version = request_line.split()
        headers['method'] = method
        headers['path'] = path
        headers['version'] = version
        for line in lines[1:]:
            if line.strip() == "":
                break
            key, value = line.split(":", 1)
            headers[key.strip().lower()] = value.strip()

    return headers, remaining_bytes


def parse_request(connection, buffer):
    headers, remaining_bytes = parse_headers(connection, buffer)
    if not headers:
        return headers, b"", remaining_bytes

    content_length = headers.get("content-length")
    if not content_length:
        return headers, b"", remaining_bytes

    content_length = int(content_length)
    while len(remaining_bytes) < content_length:
        chunk = connection.recv(1024)
        if not chunk:
            break
        remaining_bytes += chunk

    raw_body = remaining_bytes[:content_length]
    next_buffer = remaining_bytes[content_length:]
    return headers, raw_body, next_buffer

def get_content_encoding(request_headers):
    client_encoding = request_headers.get("accept-encoding") if request_headers else None
    accepted_encodings = parse_accept_encoding(client_encoding)
    for encoding in accepted_encodings:
        if encoding == "*":
            return "gzip"  # Default to gzip if any encoding is accepted
        if encoding in ENCODINGS:
            return encoding
    return None

def get_connection_closed(request_headers):
    print("Request Headers for Connection Check:", request_headers)
    if request_headers is None:
        return False
    else:
        connection_header = request_headers.get("connection","") if request_headers else ""
        print(connection_header.lower() == "close")
        return connection_header.lower() == "close"

def compress_and_encode_body(body, encoding):
    if encoding == "gzip":
        return gzip.compress(body.encode('utf-8'))  # Compress the body using gzip
    return body.encode('utf-8')

def header_response(content_type="text/plain",content_length=0, request_headers=None):
    crlf = "\r\n"
    header_lines = [
        f"Content-Type: {content_type}",
        f"Content-Length: {content_length}"
    ]
    content_encoding = get_content_encoding(request_headers)
    connection_closed = get_connection_closed(request_headers)
    if content_encoding:
        header_lines.append(f"Content-Encoding: {content_encoding}")
    if connection_closed:
        header_lines.append("Connection: close")
    return crlf.join(header_lines) + crlf + crlf

def str_response(status_code, body="", content_type="text/plain",request_headers=None):
    status_message = STATUS_MESSAGES.get(status_code, "Unknown Status")
    response_line = f"HTTP/1.1 {status_code} {status_message}\r\n"
    body = compress_and_encode_body(body, get_content_encoding(request_headers))
    headers = header_response(content_type=content_type, content_length=len(body), request_headers=request_headers)
    return response_line.encode('utf-8') + headers.encode('utf-8') + body

def bytes_response(status_code, body=b"", content_type="application/octet-stream",request_headers=None):
    status_message = STATUS_MESSAGES.get(status_code, "Unknown Status")
    response_line = f"HTTP/1.1 {status_code} {status_message}\r\n"
    headers = header_response(content_type=content_type, content_length=len(body), request_headers=request_headers)
    return response_line.encode('utf-8') + headers.encode('utf-8') + body

def handle_request(headers, raw_body, base_dir):
    path = headers.get("path")
    method = headers.get("method")
    request_body = raw_body.decode('utf-8') if raw_body else ""
    if path == "/" and method == "GET":
        return str_response(200,request_headers=headers)
    elif path.startswith("/echo/") and method == "GET":
        echo_text = path[len("/echo/"):]
        print(f"Echo text: {echo_text}")
        return str_response(200, body=echo_text, content_type="text/plain",request_headers=headers)
    elif path == "/user-agent" and method == "GET":
        if "user-agent" in headers:
            return str_response(200, body=headers["user-agent"], content_type="text/plain",request_headers=headers)
        else:
            return str_response(400,request_headers=headers)
    elif path.startswith("/files/") and method == "GET":
        filename = path[len("/files/"):]
        file_path = os.path.join(base_dir, filename)
        if os.path.isfile(file_path):
            with open(file_path, "rb") as f:
                body = f.read()
            return bytes_response(200, body=body, content_type="application/octet-stream",request_headers=headers)
        return str_response(404,request_headers=headers)
    elif path.startswith("/files/") and method == "POST":
        file_name = path[len("/files/"):]
        if not file_name:
            return str_response(400,request_headers=headers)
        file_path = os.path.join(base_dir, file_name)
        with open(file_path, "w") as f:
            f.write(request_body)
        return str_response(201,request_headers=headers)
    else:
        return str_response(404,request_headers=headers)

def is_connection_closed(headers):
    connection_header = headers.get("connection","")
    http_version = headers.get("version","")
    if http_version == "HTTP/1.0" and connection_header.lower() != "keep-alive":
        return True
    if connection_header.lower() == "close":
        return True
    return False

def handle_client(connection, addr, base_dir):
    buffer=b""
    while True:
        headers, raw_body, buffer = parse_request(connection,buffer)
        if not headers:
            connection.sendall(b"HTTP/1.1 400 Bad Request\r\n\r\n")
            connection.close()
            break
        print(f"Received request from {addr}: {headers}")
        response = handle_request(headers,raw_body,base_dir)
        connection.sendall(response)
        if is_connection_closed(headers):
            connection.close()
            break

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
