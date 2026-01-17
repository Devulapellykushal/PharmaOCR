"""Time utility functions."""
from datetime import datetime, timedelta, timezone
from typing import Optional


def utc_now() -> datetime:
    """Get current UTC datetime."""
    return datetime.now(timezone.utc)


def add_days(dt: datetime, days: int) -> datetime:
    """Add days to a datetime."""
    return dt + timedelta(days=days)


def is_expired(dt: datetime, retention_days: int) -> bool:
    """
    Check if a datetime is expired based on retention period.
    
    Args:
        dt: Datetime to check
        retention_days: Retention period in days
        
    Returns:
        True if expired, False otherwise
    """
    expiry_date = add_days(dt, retention_days)
    return utc_now() > expiry_date


def format_iso(dt: datetime) -> str:
    """Format datetime as ISO 8601 string."""
    return dt.isoformat()


def parse_iso(iso_string: str) -> datetime:
    """Parse ISO 8601 string to datetime."""
    return datetime.fromisoformat(iso_string.replace("Z", "+00:00"))

