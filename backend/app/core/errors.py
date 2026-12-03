class AppError(Exception):
    """Domain error that maps to a structured HTTP response."""

    def __init__(self, message: str, *, status_code: int = 400, code: str = "bad_request"):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code


class NotFoundError(AppError):
    def __init__(self, message: str = "Resource not found"):
        super().__init__(message, status_code=404, code="not_found")


class ValidationError(AppError):
    def __init__(self, message: str):
        super().__init__(message, status_code=422, code="validation_error")


class NotImplementedYet(AppError):
    def __init__(self, message: str):
        super().__init__(message, status_code=501, code="not_implemented")
