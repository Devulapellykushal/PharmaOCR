"""ID generation utilities."""
import uuid
from typing import Literal


def generate_uuid() -> str:
    """Generate a UUID v4."""
    return str(uuid.uuid4())


def generate_document_id() -> str:
    """Generate a prefixed document ID."""
    return f"doc_{generate_uuid()}"


def generate_job_id() -> str:
    """Generate a prefixed job ID."""
    return f"job_{generate_uuid()}"


def extract_uuid_from_id(prefixed_id: str) -> str:
    """
    Extract UUID from prefixed ID.
    
    Args:
        prefixed_id: ID with prefix (e.g., "doc_<uuid>")
        
    Returns:
        UUID string without prefix
    """
    if "_" in prefixed_id:
        return prefixed_id.split("_", 1)[1]
    return prefixed_id


def validate_id_format(id_str: str, prefix: Literal["doc", "job"]) -> bool:
    """
    Validate ID format.
    
    Args:
        id_str: ID string to validate
        prefix: Expected prefix
        
    Returns:
        True if valid, False otherwise
    """
    if not id_str.startswith(f"{prefix}_"):
        return False
    
    uuid_part = extract_uuid_from_id(id_str)
    try:
        uuid.UUID(uuid_part)
        return True
    except ValueError:
        return False

