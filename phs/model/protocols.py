from typing import Protocol
from phs.model.http import Request, Response


class ClientScheduler(Protocol):
    async def run(self) -> None: ...


class Reader(Protocol):
    async def read(self) -> None: ...

    async def transform_to_request(self) -> Request: ...


class Worker(Protocol):
    async def handle_request(self) -> bool: ...

    async def transform_to_response(self) -> Response: ...


class Writer(Protocol):
    async def write(self) -> None: ...
