import socket
import re

from dataclasses import dataclass
from collections import namedtuple
from typing import Any, Callable, Awaitable

StatusCode = namedtuple("StatusCode", ["num_status", "msg_status"])

ClientTimeouts = namedtuple(
    "ClientTimeouts",
    [
        "time_conn", # макс.время при попытке чтения данных от клиента - после подключения
        "max_time_conn", # макс.время при попытке чтения данных вообще
        "read_timeout", # макс.время при попытке чтения после отправки неполных данных от клиента
        "write_timeout", # макс.время при попытке отправки данных клиенту
        "worker_timeout", # макс.время обработки endpoint клиента
        "queue_timeout", # макс.время при попытке положить в очередь элемент
    ],
)


@dataclass
class Connection:
    """
    Объект соединения между клиентом и сервером.
    """
    client_socket: socket.socket
    limit_request: int  # Максимальное количество запросов
    max_body_size: int  # Максимальный размер тело в запросе
    timeouts: ClientTimeouts # Таймауты при работе с клиентом


@dataclass(eq=False)
class Request:
    method: str
    url: str
    query: dict | None = None
    path_params: dict | None = None
    content_length: int | None = None
    content_type: str | None = None
    body: Any | None = None

    def __eq__(self, other: "Request"):
        return (
            other.method == self.method
            and other.url == self.url
            and other.query == self.query
        )


@dataclass
class Response:
    status_code: StatusCode
    connection: str
    keep_alive: dict | None
    content_type: str | None = None
    body: Any | None = None


@dataclass
class Router:
    url_pattern: str
    method: str
    endpoint: Callable[[Request], Awaitable[Any]]

    def __post_init__(self):
        pattern = re.sub(r"\{(\w+)\}", r"(?P<\1>[^/]+)", self.url_pattern)
        self.regex = re.compile(f"^{pattern}$")

    def match(self, url: str) -> dict | None:
        match = self.regex.match(url)
        if match:
            return match.groupdict()
        return None
