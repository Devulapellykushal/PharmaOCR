"""Test endpoints for development only."""
import uuid
from typing import Optional
from fastapi import APIRouter, HTTPException, status
import jwt
from datetime import datetime, timedelta

from app.core.config import settings

router = APIRouter()


@router.post("/test/generate-token")
async def generate_test_token(user_id: Optional[str] = None):
    """
    Generate a test JWT token for development.
    
    ⚠️ WARNING: This endpoint should ONLY be available in development mode!
    Do NOT expose this in production.
    
    Args:
        user_id: Optional UUID for the user. If not provided, generates a random UUID.
        
    Returns:
        Token and user_id for testing
    """
    # Check if in development mode
    if settings.environment != "development":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Test endpoint only available in development mode"
        )
    
    # Generate or use provided user_id
    if not user_id:
        user_id = str(uuid.uuid4())
    else:
        # Validate UUID format
        try:
            uuid.UUID(user_id)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid UUID format for user_id"
            )
    
    # Create JWT payload matching the expected format
    payload = {
        "sub": user_id,
        "user_id": user_id,
        "aud": "ocr-service",
        "iat": datetime.utcnow(),
        "exp": datetime.utcnow() + timedelta(days=365)  # Long expiration for dev
    }
    
    # Generate token
    token = jwt.encode(payload, settings.jwt_service_secret, algorithm="HS256")
    
    return {
        "token": token,
        "user_id": user_id,
        "expires_in_days": 365,
        "usage": {
            "header": "Authorization",
            "value": f"Bearer {token}"
        },
        "example_curl": f'curl -X POST "http://localhost:8000/api/v1/documents" \\\n  -H "Authorization: Bearer {token}" \\\n  -F "file=@your_document.pdf"'
    }

