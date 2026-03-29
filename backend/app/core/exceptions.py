class CampusOSException(Exception):
    """Base exception for all CampusOS errors."""
    pass

class AgentExecutionError(CampusOSException):
    """Raised when agent execution fails."""
    pass

class DatabaseError(CampusOSException):
    """Raised for database operation failures."""
    pass

class LLMError(CampusOSException):
    """Raised when LLM calls fail after all retries."""
    pass

class EventFullError(CampusOSException):
    """Raised when trying to register for a full event."""
    pass

class EventNotFoundError(CampusOSException):
    """Raised when event is not found."""
    pass

class EquipmentUnavailableError(CampusOSException):
    """Raised when lab equipment is fully reserved."""
    pass

class StudentNotFoundError(CampusOSException):
    """Raised when student register number is invalid."""
    pass
