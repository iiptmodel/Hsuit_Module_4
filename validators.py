"""Input validation and security utilities."""

import re
from typing import Optional
from datetime import datetime, timedelta
from collections import defaultdict

from exceptions import InvalidInputError, RateLimitError
from config import SecurityConfig
from logger import setup_logger


logger = setup_logger(__name__)


class InputValidator:
    """Validates and sanitizes user inputs."""
    
    def __init__(self, config: Optional[SecurityConfig] = None):
        """Initialize validator with security configuration."""
        if config is None:
            from config import default_config
            config = default_config.security
        
        self.config = config
        self.blocked_patterns = [
            re.compile(pattern, re.IGNORECASE) 
            for pattern in config.blocked_patterns
        ]
    
    def validate_input(self, user_input: str) -> str:
        """
        Validate and sanitize user input.
        
        Args:
            user_input: Raw user input string
            
        Returns:
            Sanitized input string
            
        Raises:
            InvalidInputError: If input is invalid or potentially malicious
        """
        if not user_input or not user_input.strip():
            raise InvalidInputError("Input cannot be empty")
        
        # Check length
        if len(user_input) > self.config.max_input_length:
            raise InvalidInputError(
                f"Input exceeds maximum length of {self.config.max_input_length} characters"
            )
        
        # Check for prompt injection patterns
        for pattern in self.blocked_patterns:
            if pattern.search(user_input):
                logger.warning(f"Blocked potential prompt injection: {pattern.pattern}")
                raise InvalidInputError(
                    "Input contains potentially unsafe content. Please rephrase your query."
                )
        
        # Sanitize input
        sanitized = user_input.strip()
        
        # Remove excessive whitespace
        sanitized = re.sub(r'\s+', ' ', sanitized)
        
        return sanitized
    
    def validate_max_tokens(self, max_tokens: int) -> int:
        """Validate max_tokens parameter."""
        if max_tokens < 1:
            raise InvalidInputError("max_tokens must be positive")
        if max_tokens > 2048:
            logger.warning(f"max_tokens {max_tokens} is very high, capping at 2048")
            return 2048
        return max_tokens


class RateLimiter:
    """Simple in-memory rate limiter."""
    
    def __init__(self, max_requests: int = 10, window_seconds: int = 60):
        """
        Initialize rate limiter.
        
        Args:
            max_requests: Maximum requests allowed in the time window
            window_seconds: Time window in seconds
        """
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.requests = defaultdict(list)
    
    def check_rate_limit(self, identifier: str = "default") -> bool:
        """
        Check if request is within rate limit.
        
        Args:
            identifier: Unique identifier for the requester
            
        Returns:
            True if within limit, False otherwise
            
        Raises:
            RateLimitError: If rate limit is exceeded
        """
        now = datetime.now()
        cutoff_time = now - timedelta(seconds=self.window_seconds)
        
        # Remove old requests
        self.requests[identifier] = [
            req_time for req_time in self.requests[identifier]
            if req_time > cutoff_time
        ]
        
        # Check limit
        if len(self.requests[identifier]) >= self.max_requests:
            wait_time = (self.requests[identifier][0] + timedelta(seconds=self.window_seconds) - now).seconds
            raise RateLimitError(
                f"Rate limit exceeded. Please wait {wait_time} seconds before trying again."
            )
        
        # Add current request
        self.requests[identifier].append(now)
        return True
    
    def reset(self, identifier: str = "default"):
        """Reset rate limit for an identifier."""
        if identifier in self.requests:
            del self.requests[identifier]
