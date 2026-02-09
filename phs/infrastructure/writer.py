import asyncio

from phs.infrastructure.http_formater import CreateResponse, response_to_http
from phs.infrastructure.exceptions import SendResponseTimeoutError

from phs.model.protocols import Writer
from phs.model.http import Response, Connection


class WriterImpl(Writer):
    def __init__(
        self,
        stream_writer: asyncio.StreamWriter,
        connection: Connection,
        response_queue: asyncio.Queue,
        timeout: int,
    ) -> None:
        self.stream_writer = stream_writer
        self.connection = connection
        self.response_queue = response_queue
        self.timeout = timeout

    async def run(self):
        while True:
            response: Response = await self.response_queue.get()

            try:
                http_response: bytes = response_to_http(response)
            except Exception as e:
                http_response = response_to_http(CreateResponse(500)(e))

            try:
                self.stream_writer.write(http_response)

                await asyncio.wait_for(
                    self.stream_writer.drain(), timeout=self.timeout
                )
            except asyncio.TimeoutError:
                raise SendResponseTimeoutError
            finally:
                self.response_queue.task_done()

