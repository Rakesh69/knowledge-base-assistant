"""Domain errors. API handlers turn these into HTTP responses."""

from __future__ import annotations


class AppError(Exception):
    """Base class. `status_code` is the HTTP status the API should answer with."""

    status_code = 500

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class NotFoundError(AppError):
    status_code = 404


class ConflictError(AppError):
    status_code = 409


class ValidationFailed(AppError):
    status_code = 422


class AuthenticationError(AppError):
    status_code = 401


class PermissionDenied(AppError):
    status_code = 403


class UnsupportedFileTypeError(AppError):
    status_code = 415


class FileTooLargeError(AppError):
    status_code = 413


class DocumentLoadError(AppError):
    """A file could not be parsed or contained no text."""

    status_code = 422


class ConfigurationError(AppError):
    """A required setting (for example an API key) is missing or inconsistent."""

    status_code = 503


class ProviderError(AppError):
    """The LLM or embedding provider failed."""

    status_code = 502
