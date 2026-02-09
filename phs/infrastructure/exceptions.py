

class TooManyRequestsError(Exception):
    """HTTP 429 Too Many Requests"""
    pass


class BadRequestError(Exception):
    """HTTP 400 Bad Request"""
    pass


class RequestTimeoutError(Exception):
    """HTTP 408 Request Timeout"""
    pass


class InternalServerError(Exception):
    """HTTP 500 Internal Server Error"""
    pass

class SendResponseTimeoutError(Exception):
    pass

class RequestQueueFullyError(Exception):
    pass

class RequestFullTimeoutError(Exception):
    pass