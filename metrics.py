"""Monitoring and metrics for MediPhi-MedCode application."""

import time
from typing import Dict, Optional, List
from dataclasses import dataclass, field
from datetime import datetime
from collections import defaultdict

from logger import setup_logger


logger = setup_logger(__name__)


@dataclass
class Metrics:
    """Application metrics."""
    
    total_requests: int = 0
    successful_requests: int = 0
    failed_requests: int = 0
    total_tokens_generated: int = 0
    total_inference_time: float = 0.0
    start_time: datetime = field(default_factory=datetime.now)
    
    error_counts: Dict[str, int] = field(default_factory=lambda: defaultdict(int))
    recent_queries: List[str] = field(default_factory=list)
    
    def record_request(self, success: bool, tokens: int = 0, inference_time: float = 0.0, query: Optional[str] = None):
        """Record a request."""
        self.total_requests += 1
        if query:
            self.recent_queries.append(query)
            if len(self.recent_queries) > 10:
                self.recent_queries.pop(0)
                
        if success:
            self.successful_requests += 1
            self.total_tokens_generated += tokens
            self.total_inference_time += inference_time
        else:
            self.failed_requests += 1
    
    def record_error(self, error_type: str):
        """Record an error."""
        self.error_counts[error_type] += 1
    
    def get_summary(self) -> Dict:
        """Get metrics summary."""
        uptime = (datetime.now() - self.start_time).total_seconds()
        avg_inference_time = (
            self.total_inference_time / self.successful_requests
            if self.successful_requests > 0 else 0
        )
        avg_tokens_per_request = (
            self.total_tokens_generated / self.successful_requests
            if self.successful_requests > 0 else 0
        )
        
        return {
            "uptime_seconds": uptime,
            "total_requests": self.total_requests,
            "successful_requests": self.successful_requests,
            "successful_responses": self.successful_requests, # UI compatibility
            "failed_requests": self.failed_requests,
            "error_responses": self.failed_requests, # UI compatibility
            "success_rate": (
                self.successful_requests / self.total_requests * 100
                if self.total_requests > 0 else 0
            ),
            "total_tokens_generated": self.total_tokens_generated,
            "avg_tokens_per_request": avg_tokens_per_request,
            "avg_inference_time_seconds": avg_inference_time,
            "avg_response_time": int(avg_inference_time * 1000), # UI compatibility (ms)
            "error_counts": dict(self.error_counts),
            "recent_queries": self.recent_queries
        }
    
    def reset(self):
        """Reset all metrics."""
        self.__init__()


class PerformanceMonitor:
    """Monitor performance of operations."""
    
    def __init__(self):
        """Initialize performance monitor."""
        self.start_time: Optional[float] = None
        self.operation_name: Optional[str] = None
    
    def __enter__(self):
        """Start monitoring."""
        self.start_time = time.time()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Stop monitoring and log results."""
        if self.start_time:
            elapsed = time.time() - self.start_time
            if self.operation_name:
                logger.info(f"{self.operation_name} completed in {elapsed:.2f}s")
            return False
    
    def set_operation(self, name: str):
        """Set the operation name for logging."""
        self.operation_name = name
        return self


# Global metrics instance
global_metrics = Metrics()
