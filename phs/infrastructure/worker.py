import asyncio

from phs.infrastructure.http_formater import CreateResponse

from phs.model.protocols import Worker
from phs.model.http import Request, Router, Connection, StatusCode


class WorkerImpl(Worker):
    def __init__(
        self,
        connection: Connection,
        routers: list[Router],
        timeout: int,
        request_queue: asyncio.Queue,
        response_queue: asyncio.Queue,
    ) -> None:
        self.connection = connection
        self.routers = routers
        self.timeout = timeout
        self.request_queue = request_queue
        self.response_queue = response_queue

    async def run(self) -> bool:
        while True:
            request = await self.request_queue.get()

            if request is None:
                self.request_queue.task_done()
                break

            if isinstance(request, StatusCode):
                num_stat, msg_stat = request.num_status, request.msg_status
                response = CreateResponse(num_stat)(msg_stat)

                await self.response_queue.put(response)

                self.request_queue.task_done()

                continue

            try:
                found_rout = self.find_router(request)

                if not found_rout:
                    response = CreateResponse(404)()

                    await self.response_queue.put(response)

                    continue

                router, path_params = found_rout

                request.path_params = path_params

                try:
                    data = await asyncio.wait_for(
                        router.endpoint(request), timeout=self.timeout
                    )
                except asyncio.TimeoutError:
                    response = CreateResponse(504)()

                    await self.response_queue.put(response)

                    continue

                except Exception as e:
                    response = CreateResponse(500)(e)
                    await self.response_queue.put(response)

                    continue

                response = CreateResponse(200)(data, self.connection)
                await self.response_queue.put(response)

            finally:
                self.request_queue.task_done()

    def find_router(self, request: Request) -> tuple[Router, dict] | None:
        for router in self.routers:
            if router.method != request.method:
                continue

            path_params = router.match(request.url)

            if path_params is not None:
                return router, path_params

        return None
