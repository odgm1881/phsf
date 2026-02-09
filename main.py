import asyncio

from phs.model.http import Request, Router, ClientTimeouts
from phs.infrastructure.server import Server


async def hello_world(request: Request):
    return {"Hello": "World!"}


async def test(request: Request):
    return request.path_params["id"]


routers = [
    Router("/hello", method="GET", endpoint=hello_world),
    Router("/test/{id}", method="GET", endpoint=test),
]

server = Server(
    localhost="127.0.0.1",
    port=8080,
    routers=routers,
    limit_requests_client=100,
    max_body_size_request=10_000_000,
    client_timeouts=ClientTimeouts(
        time_conn=60,
        max_time_conn=300,
        read_timeout=40,
        write_timeout=60,
        worker_timeout=100,
        queue_timeout=60,
    ),
)


asyncio.run(server.main())
