import asyncio

from phs.infrastructure.scheduler import ClientSchedulerImpl

from phs.model.http import Connection, Router, ClientTimeouts

class Server:
    def __init__(self,
                 localhost: str,
                 port: int,
                 routers: list[Router],
                 limit_requests_client: int,
                 max_body_size_request: int,
                 client_timeouts: ClientTimeouts) -> None:
        self.localhost = localhost
        self.port = port
        self.routers = routers

        self.limit_requests_client = limit_requests_client
        self.max_body_size_request = max_body_size_request

        self.client_timeouts = client_timeouts


    async def handle_client(self, reader: asyncio.StreamReader,
                                  writer: asyncio.StreamWriter):
        client_sock = writer.transport.get_extra_info('socket')

        print(f"Client {writer.transport.get_extra_info('peername')} is connected")

        connection = Connection(
            client_socket=client_sock,
            limit_request=self.limit_requests_client,
            max_body_size=self.max_body_size_request,
            timeouts=self.client_timeouts,
        )

        client_scheduler = ClientSchedulerImpl(
            connection=connection,
            routers=self.routers,
            stream_reader=reader,
            stream_writer=writer,
        )

        await client_scheduler.run()

        print(f"Client {writer.transport.get_extra_info('peername')} is disconnected")


    async def main(self):
        server = await asyncio.start_server(
            self.handle_client, self.localhost, self.port 
        )

        async with server:
            await server.serve_forever()


