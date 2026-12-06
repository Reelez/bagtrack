"""Domain exceptions raised by services and mapped to HTTP codes (ADR-0003)."""


class DomainError(Exception):
    """Base class for domain errors."""

    def __init__(self, message: str = "") -> None:
        super().__init__(message)
        self.message = message


class NotFoundError(DomainError):
    """The requested resource does not exist or is not visible to the caller (404)."""


class ConflictError(DomainError):
    """The operation conflicts with the current state of a resource (409)."""


class BusinessRuleError(DomainError):
    """A business rule (BR-01 to BR-10) forbids the operation (422)."""


class PermissionDeniedError(DomainError):
    """The caller's role does not allow the operation (403)."""


class AuthenticationError(DomainError):
    """Missing, invalid or expired credentials (401)."""


class RateLimitedError(DomainError):
    """Too many failed attempts: locked out for `retry_after` seconds (429)."""

    def __init__(self, message: str = "", retry_after: int = 1) -> None:
        super().__init__(message)
        self.retry_after = retry_after
