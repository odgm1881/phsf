import asyncio
import json

from urllib.parse import unquote

from phs.infrastructure.exceptions import (
    TooManyRequestsError,
    BadRequestError,
    RequestTimeoutError,
    InternalServerError,
    RequestQueueFullyError,
    RequestFullTimeoutError
)

from phs.model.http import Connection, Request, StatusCode
from phs.model.protocols import Reader


class ReaderImpl(Reader):
    def __init__(
        self,
        stream_reader: asyncio.StreamReader,
        connection: Connection,
        read_timeout: int,
        queue_timeout: int,
        request_queue: asyncio.Queue,
    ) -> None:
        self.stream_reader = stream_reader
        self.connection = connection
        
        self.read_timeout = read_timeout
        self.queue_timeout = queue_timeout

        self.request_queue = request_queue

    async def run(self) -> bool:
        buff = b''
        count_requests = 0
        first_read = True

        try:
            while True:

                if count_requests > self.connection.limit_request:
                    raise TooManyRequestsError(f"Too Many Requests: {count_requests}")

                if first_read:
                    timeout = self.connection.timeouts.time_conn
                elif len(buff) == 0:
                    timeout = self.connection.timeouts.max_time_conn
                else:
                    timeout = self.read_timeout


                try:
                    data = await self.read(timeout)
                except RequestTimeoutError as e:
                    if first_read:
                        raise ConnectionError("Idle timeout: client did not send data")
                    elif len(buff) == 0:
                        raise RequestFullTimeoutError
                    
                    buff = b''
                    if not await self.to_queue(StatusCode(408, str(e))):
                        raise RequestQueueFullyError
                    
                    continue

                if first_read:
                    first_read = False

                buff += data

                try:
                    requests, buff = self.transform_to_requests(buff)
                except BadRequestError as e:
                    next_headers_end = buff.find(b"\r\n\r\n", 1)
                    if next_headers_end != -1:
                        buff = buff[next_headers_end + 4:]
                    else:
                        buff = b''

                    if not await self.to_queue(StatusCode(400, str(e))):
                        raise RequestQueueFullyError
                    continue

                count_requests += len(requests)

                for request in requests:
                    if not await self.to_queue(request):
                        raise RequestQueueFullyError
        except (
            TooManyRequestsError,
            ConnectionError,
            RequestQueueFullyError,
            RequestFullTimeoutError,
        ):
            raise
        except Exception as e:
            raise InternalServerError(f"Unexpected error in reader: {e}")    

    async def read(self, timeout: int) -> bytes:
        try:
            data = await asyncio.wait_for(
                self.stream_reader.read(8192),
                timeout=timeout
            )

            if not data:
                raise ConnectionError("Connection closed or empty data")

            return data
        except asyncio.TimeoutError:
            raise RequestTimeoutError("Timeout waiting for data non-fully request")
        except ConnectionError:
            raise
        except Exception as e:
            raise InternalServerError(f"Error reading data: {e}")
        

    async def to_queue(self, request: Request | StatusCode) -> bool:
        try:
            await asyncio.wait_for(
                self.request_queue.put(request),
                timeout=self.queue_timeout
            )
            return True
        except asyncio.TimeoutError:
            return False

    def transform_to_requests(self, buff: bytes) -> tuple[list[Request], bytes]:
        requests = []

        try:
            while True:
                if b"\r\n\r\n" not in buff:
                    break

                header_end = buff.find(b"\r\n\r\n")
                headers_data = buff[:header_end]
                lines = headers_data.split(b"\r\n")

                if not lines:
                    raise BadRequestError("Empty request headers")

                method, url, query = self._parse_request_line(lines[0])
                content_length, content_type = self._parse_headers(lines[1:])

                body_start = header_end + 4
                body, remaining_buff, is_complete = self._extract_body(
                    buff, body_start, content_length, self.connection.max_body_size
                )

                if not is_complete:
                    break

                parsed_body = self._parse_body(body, content_type)

                requests.append(Request(
                    method=method,
                    url=url,
                    query=query,
                    content_length=content_length,
                    content_type=content_type,
                    body=parsed_body,
                ))

                buff = remaining_buff

        except (BadRequestError, TooManyRequestsError):
            raise
        except (IndexError, ValueError) as e:
            raise BadRequestError(f"Failed to parse request: {e}")
        except Exception as e:
            raise InternalServerError(f"Unexpected error parsing request: {e}")

        return requests, buff

    @staticmethod
    def _parse_request_line(first_line: bytes) -> tuple[str, str, dict | None]:
        try:
            decoded_line = first_line.decode()
        except (UnicodeDecodeError, IndexError) as e:
            raise BadRequestError(f"Failed to decode request line: {e}")

        parts = decoded_line.split(" ")

        if len(parts) < 2:
            raise BadRequestError("Invalid HTTP request line")

        method = parts[0]
        url_raw = parts[1]

        # Парсим URL и query параметры
        query = None
        url = url_raw

        if "?" in url_raw:
            try:
                url, query_string = url_raw.split("?", 1)
                query = {}

                if query_string:
                    for param in query_string.split("&"):
                        if "=" in param:
                            key, value = param.split("=", 1)
                            query[unquote(key)] = unquote(value)
                        else:
                            query[unquote(param)] = None
            except Exception as e:
                raise BadRequestError(f"Failed to parse query string: {e}")

        return method, url, query

    @staticmethod
    def _parse_headers(lines: list[bytes]) -> tuple[int | None, str | None]:
        content_length = None
        content_type = None

        for line in lines:
            if b":" in line:
                try:
                    key, value = line.split(b":", 1)
                    key = key.decode().strip().lower()
                    value = value.decode().strip()
                except UnicodeDecodeError as e:
                    raise BadRequestError(f"Failed to decode header: {e}")

                if key == "content-length":
                    try:
                        content_length = int(value)
                    except ValueError:
                        raise BadRequestError(f"Invalid Content-Length: {value}")
                elif key == "content-type":
                    content_type = value

        return content_length, content_type

    @staticmethod
    def _parse_body(body: bytes | None, content_type: str | None):
        """Парсит тело запроса в зависимости от content_type."""
        if body is None:
            return None

        BINARY_PREFIXES = (
            "image/",
            "video/",
            "audio/",
            "application/octet-stream",
            "application/pdf",
            "application/zip",
            "application/gzip",
            "application/vnd",
            "application/x-",
            "multipart/form-data",
        )

        if content_type and any(
            content_type.startswith(prefix) for prefix in BINARY_PREFIXES
        ):
            return body

        try:
            decoded_body = body.decode("utf-8")
        except UnicodeDecodeError:
            raise BadRequestError(
                "Request body must be valid UTF-8 or binary content-type"
            )

        if content_type and "application/json" in content_type:
            try:
                return json.loads(decoded_body)
            except json.JSONDecodeError as e:
                raise BadRequestError(f"Invalid JSON in request body: {e}")
            except RecursionError:
                raise BadRequestError("JSON nesting too deep")

        return decoded_body

    @staticmethod
    def _extract_body(
        buff: bytes, body_start: int, content_length: int | None, max_body_size: int
    ) -> tuple[bytes | None, bytes, bool]:
        body = None

        if content_length is not None:
            if content_length > max_body_size:
                raise BadRequestError(f"Content-Length too large: {content_length}")

            if len(buff) >= body_start + content_length:
                body = buff[body_start : body_start + content_length]
                buff = buff[body_start + content_length :]
                return body, buff, True
            else:
                # Тело неполное
                return None, buff, False
        else:
            buff = buff[body_start:]
            return None, buff, True
