"""Custom exceptions for MediPhi-MedCode application."""


class MediPhiError(Exception):
    """Base exception for all MediPhi errors."""
    pass


class ModelLoadError(MediPhiError):
    """Raised when model fails to load."""
    pass


class ModelInferenceError(MediPhiError):
    """Raised when model inference fails."""
    pass


class InvalidInputError(MediPhiError):
    """Raised when user input is invalid or potentially malicious."""
    pass


class ConfigurationError(MediPhiError):
    """Raised when configuration is invalid."""
    pass


class RateLimitError(MediPhiError):
    """Raised when rate limit is exceeded."""
    pass


class TokenLimitError(MediPhiError):
    """Raised when token limit is exceeded."""
    pass
