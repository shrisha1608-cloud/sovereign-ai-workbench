"""Errors that main.py turns into an HTTP response. Every message is safe to show."""

class ServiceError(Exception):
    status_code = 500

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message

class UnavailableError(ServiceError):
    """Something this server depends on (model server, vector store) is not usable now."""
    status_code = 503

class ModelOutputError(ServiceError):
    """The model answered, but not in a form that can be used."""
    status_code = 502
