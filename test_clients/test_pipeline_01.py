import socket
import time


def read_exact(sock, n: int) -> bytes:
    data = b""
    while len(data) < n:
        chunk = sock.recv(n - len(data))
        if not chunk:
            raise ConnectionError("Socket closed while reading body")
        data += chunk
    return data


def read_until(sock, delimiter: bytes) -> bytes:
    data = b""
    while delimiter not in data:
        chunk = sock.recv(4096)
        if not chunk:
            raise ConnectionError("Socket closed while reading headers")
        data += chunk
    return data


def parse_headers(raw_headers: bytes) -> dict:
    lines = raw_headers.split(b"\r\n")
    headers = {}
    for line in lines[1:]:
        if b":" in line:
            k, v = line.split(b":", 1)
            headers[k.strip().lower()] = v.strip()
    return headers


def pipelined_client(
    host="127.0.0.1",
    port=8080,
    num_requests=20,
    client_id=1,
):
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.connect((host, port))

    requests = []
    for i in range(num_requests):
        req = (
            f"GET /test/{client_id}-{i} HTTP/1.1\r\n"
            f"Host: {host}:{port}\r\n"
            f"Connection: keep-alive\r\n"
            f"\r\n"
        )
        requests.append(req.encode())

    start = time.time()
    for req in requests:
        sock.sendall(req)

    responses = []

    for _ in range(num_requests):
        # 1. читаем headers
        raw = read_until(sock, b"\r\n\r\n")
        header_part, rest = raw.split(b"\r\n\r\n", 1)

        headers = parse_headers(header_part)
        content_length = int(headers.get(b"content-length", b"0"))

        body = rest
        if len(body) < content_length:
            body += read_exact(sock, content_length - len(body))
        else:
            body = body[:content_length]

        responses.append(body)

    end = time.time()

    sock.close()

    print(f"Получено {len(responses)} ответов за {end - start:.3f}s")
    print("Первые ответы:")
    for i, body in enumerate(responses[:5]):
        print(f"{i}: body={body!r}")

    return responses


if __name__ == "__main__":
    pipelined_client(num_requests=20, client_id=7)
