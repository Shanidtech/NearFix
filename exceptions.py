"""
Custom exception hierarchy for the Local Service Booking & Management System.
Demonstrates Python exception-handling concepts requested in the project spec:
login errors, duplicate registration, invalid booking, database errors.
"""


class AppError(Exception):
    """Base class for all application-level errors."""
    pass


class AuthError(AppError):
    """Raised on invalid login credentials."""
    pass


class DuplicateUserError(AppError):
    """Raised when a username already exists at registration time."""
    pass


class InvalidBookingError(AppError):
    """Raised when a booking request is invalid (bad date, inactive worker, etc.)."""
    pass


class DatabaseError(AppError):
    """Raised when a database operation fails unexpectedly."""
    pass
