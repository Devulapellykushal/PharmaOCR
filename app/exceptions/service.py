"""Service-related exceptions."""


class ServiceUnavailableError(Exception):
    """Raised when a required service (Google Vision, OpenAI) is not available."""
    
    def __init__(self, service_name: str, reason: str = None):
        """
        Initialize service unavailable error.
        
        Args:
            service_name: Name of the unavailable service (e.g., "Google Cloud Vision", "OpenAI")
            reason: Optional reason for unavailability
        """
        self.service_name = service_name
        self.reason = reason
        
        message = f"{service_name} service is currently not available."
        if reason:
            message += f" Reason: {reason}"
        message += " Please contact support for assistance."
        
        super().__init__(message)

