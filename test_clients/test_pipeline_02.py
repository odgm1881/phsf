import socket
import time
from multiprocessing import Process, current_process


def parse_http_responses(buffer: bytes):
    responses = []

    while True:
        header_end = buffer.find(b"\r\n\r\n")
        if header_end == -1:
            break

        headers = buffer[:header_end].decode(errors="ignore")
        body_start = header_end + 4

        content_length = None
        for line in headers.split("\r\n"):
            if line.lower().startswith("content-length"):
                content_length = int(line.split(":")[1].strip())
                break

        if content_length is None:
            raise RuntimeError("No Content-Length")

        total_len = body_start + content_length
        if len(buffer) < total_len:
            break

        body = buffer[body_start:total_len]
        responses.append(body)

        buffer = buffer[total_len:]

    return responses, buffer


def test_pipelining(client_id: int, num_requests: int):
    pname = current_process().name
    print(f"[{pname}] Клиент {client_id} старт")

    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.connect(("127.0.0.1", 8080))

    for i in range(num_requests):
        req = (
            f"GET /test/{client_id}-{i} HTTP/1.1\r\n"
            f"Host: localhost\r\n"
            f"Connection: keep-alive\r\n"
            f"\r\n"
        )
        sock.sendall(req.encode())

    start = time.time()

    buffer = b""
    bodies = []

    while len(bodies) < num_requests:
        chunk = sock.recv(4096)
        if not chunk:
            break

        buffer += chunk
        new_responses, buffer = parse_http_responses(buffer)
        bodies.extend(new_responses)

    elapsed = time.time() - start

    print(f"[{pname}] Клиент {client_id} получил {len(bodies)} ответов за {elapsed:.3f}s")

    for i, body in enumerate(bodies[:5]):
        print(f"[{pname}]   {i}: body={body}")

    sock.close()


def run_concurrent_clients(num_clients=10, requests_per_client=20):
    print(f"Запуск {num_clients} клиентов × {requests_per_client} pipelined запросов\n")

    processes = []
    start = time.time()

    for i in range(num_clients):
        p = Process(target=test_pipelining, args=(i, requests_per_client))
        p.start()
        processes.append(p)

    for p in processes:
        p.join()

    print(f"\nВсе клиенты завершились за {time.time() - start:.3f}s")


if __name__ == "__main__":
    run_concurrent_clients()
