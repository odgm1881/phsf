import asyncio

from collections import namedtuple

from phs.model.http import Connection, Router
from phs.model.protocols import ClientScheduler

from phs.infrastructure.reader import ReaderImpl
from phs.infrastructure.worker import WorkerImpl
from phs.infrastructure.writer import WriterImpl


from phs.infrastructure.exceptions import (
    RequestQueueFullyError,
    TooManyRequestsError,
    RequestFullTimeoutError,
)

Tasks = namedtuple("Tasks", ["reader", "worker", "writer"])


class ClientSchedulerImpl(ClientScheduler):
    def __init__(
        self,
        connection: Connection,
        routers: list[Router],
        stream_reader: asyncio.StreamReader,
        stream_writer: asyncio.StreamWriter,
    ):
        self.connection = connection
        self.routers = routers

        self.stream_reader = stream_reader
        self.stream_writer = stream_writer

        self.client_timeouts = self.connection.timeouts

        self.request_queue = asyncio.Queue(maxsize=connection.limit_request)
        self.response_queue = asyncio.Queue()

    async def run(self) -> None:
        reader = ReaderImpl(
            stream_reader=self.stream_reader,
            connection=self.connection,
            read_timeout=self.client_timeouts.read_timeout,
            queue_timeout=self.client_timeouts.queue_timeout,
            request_queue=self.request_queue,
        )

        writer = WriterImpl(
            stream_writer=self.stream_writer,
            connection=self.connection,
            response_queue=self.response_queue,
            timeout=self.client_timeouts.write_timeout,
        )

        worker = WorkerImpl(
            connection=self.connection,
            routers=self.routers,
            timeout=self.client_timeouts.worker_timeout,
            request_queue=self.request_queue,
            response_queue=self.response_queue,
        )

        tasks = Tasks(
            reader=asyncio.create_task(reader.run()),
            worker=asyncio.create_task(worker.run()),
            writer=asyncio.create_task(writer.run()),
        )

        done_tasks, pending_tasks = await asyncio.wait(
            tasks, return_when=asyncio.FIRST_EXCEPTION
        )

        for task in done_tasks:
            if not task.cancelled() and task.exception() is not None:
                exc = task.exception()

                tasks.reader.cancel()

                if isinstance(
                    exc,
                    (
                        TooManyRequestsError,
                        RequestQueueFullyError,
                        RequestFullTimeoutError,
                    ),
                ):
                    await self.request_queue.put(None)

                    await tasks.worker

                    await self.response_queue.join()
                else:
                    tasks.worker.cancel()

                try:
                    self.stream_writer.close()
                    await self.stream_writer.wait_closed()
                except (ConnectionResetError, BrokenPipeError, ConnectionAbortedError):
                    pass

                break

        for task in pending_tasks:
            task.cancel()
