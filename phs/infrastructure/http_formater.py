import json

from phs.model.http import Response, StatusCode, Connection


def response_to_http(response: Response) -> bytes:
    lines = [
        f"HTTP/1.1 {response.status_code.num_status} {response.status_code.msg_status}"
    ]

    if response.content_type:
        lines.append(f"Content-Type: {response.content_type}")

    lines.append(f"Connection: {response.connection}")

    if response.keep_alive:
        ka = ", ".join(f"{k}={v}" for k, v in response.keep_alive.items())
        lines.append(f"Keep-Alive: {ka}")

    body_length = len(response.body) if response.body else 0
    lines.append(f"Content-Length: {body_length}")

    lines.append("")

    http_header = "\r\n".join(lines).encode()

    if response.body:
        return http_header + b"\r\n" + response.body

    return http_header + b"\r\n"


class CreateResponse:
    def __init__(self, num_status: int) -> None:
        self.num_status = num_status

    def __call__(self, *args, **kwds):
        create_table_status = {
            504: self.create_timeout_response,
            500: self.create_internal_error_response,
            429: self.create_too_many_requests_response,
            408: self.create_request_timeout_response,
            404: self.create_not_found_response,
            400: self.create_bad_request_response,
            200: self.create_success_response,
        }

        if self.num_status not in create_table_status.keys():
            return None

        return create_table_status[self.num_status](*args, **kwds)

    def create_timeout_response(self, error="") -> Response:
        return self.create_error_response(
            504, "Gateway Timeout", error_details=error
        )
    
    def create_request_timeout_response(self, error="") -> Response:
        return self.create_error_response(408, "Request Timeout", error_details=error)

    def create_not_found_response(self, error="") -> Response:
        return self.create_error_response(404, "Not Found", error_details=error)

    def create_too_many_requests_response(self, error=""):
        return self.create_error_response(429, "Too Many Requests", error_details=error)

    def create_bad_request_response(self, error: Exception) -> Response:
        return self.create_error_response(400, "Bad Request Error", error_details=error)

    def create_internal_error_response(self, error: Exception) -> Response:
        return self.create_error_response(
            500, "Internal Server Error", error_details=error
        )

    @staticmethod
    def create_error_response(
        status: int, message: str, error_details: str = ""
    ) -> Response:
        body = f"{message}: {error_details}" if error_details else message
        return Response(
            status_code=StatusCode(status, message),
            connection="close",
            keep_alive=None,
            content_type="text/plain",
            body=body.encode(),
        )

    @staticmethod
    def create_success_response(data, connection: Connection) -> Response:
        match data:
            case dict() | list():
                content_type = "application/json"
                body = json.dumps(data).encode("utf-8")
            case bytes():
                content_type = "application/octet-stream"
                body = data
            case str():
                content_type = "text/plain"
                body = data.encode("utf-8")
            case None:
                content_type = "text/plain"
                body = b""
            case _:
                # int, float, bool, и т.д.
                content_type = "text/plain"
                body = str(data).encode("utf-8")

        return Response(
            status_code=StatusCode(200, "OK"),
            connection="keep-alive",
            keep_alive={
                "timeout": connection.timeouts.time_conn,
                "max": connection.limit_request,
            },
            content_type=content_type,
            body=body,
        )
