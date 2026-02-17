"""
Authentication and authorization utilities.

This module provides helpers for authentication and authorization
in Azure Functions, including API key validation and user identity.
"""

import logging
import os
from typing import Optional, Dict, Any

import azure.functions as func  # type: ignore[import-untyped]

logger = logging.getLogger(__name__)


def validate_api_key(req: func.HttpRequest) -> bool:
    """
    Validate API key from request.

    Checks for API key in:
        1. 'code' query parameter (Azure Functions default)
        2. 'token' query parameter
        3. 'Authorization' header (Bearer token)

    Args:
        req: HTTP request object.

    Returns:
        bool: True if valid API key, False otherwise.

    !!! note
        Azure Functions automatically validates the 'code' parameter
        when auth_level is set to FUNCTION or ADMIN. This function
        provides additional validation for custom authentication schemes.
    """
    # Azure Functions handles 'code' parameter validation automatically
    # This is a placeholder for additional custom authentication logic
    
    # Check for custom token in header
    auth_header = req.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        token = auth_header[7:]  # Remove "Bearer " prefix
        return validate_bearer_token(token)
    
    # Check for token in query parameters
    token = req.params.get("token")
    if token:
        return validate_bearer_token(token)
    
    # If no custom auth, rely on Azure Functions auth_level
    return True


def validate_bearer_token(token: str) -> bool:
    """
    Validate a bearer token.

    Args:
        token: Bearer token to validate.

    Returns:
        bool: True if valid, False otherwise.

    !!! note
        This is a placeholder implementation. In production, you should
        integrate with Azure AD, API Management, or another identity provider.
    """
    # Placeholder: Check against environment variable
    valid_token = os.environ.get("API_BEARER_TOKEN")
    
    if valid_token:
        return token == valid_token
    
    # If no token configured, allow all (rely on Function auth_level)
    return True


def get_user_identity(req: func.HttpRequest) -> Optional[Dict[str, Any]]:
    """
    Extract user identity from request.

    When Azure Functions authentication is enabled (Easy Auth), this
    extracts the authenticated user's information.

    Args:
        req: HTTP request object.

    Returns:
        Dictionary with user identity information, or None if not authenticated.

    Example:
        ```python
        user = get_user_identity(req)
        if user:
            user_id = user['userId']
            logger.info(f"Request from user: {user_id}")
        ```
    """
    # Azure Functions Easy Auth provides identity in headers
    client_principal_header = req.headers.get("x-ms-client-principal")
    
    if not client_principal_header:
        return None
    
    try:
        import base64
        import json
        
        # Decode base64-encoded identity
        decoded = base64.b64decode(client_principal_header).decode("utf-8")
        principal = json.loads(decoded)
        
        return {
            "userId": principal.get("userId"),
            "userRoles": principal.get("userRoles", []),
            "identityProvider": principal.get("identityProvider"),
            "claims": principal.get("claims", [])
        }
    except Exception as e:
        logger.warning(f"Failed to parse client principal: {e}")
        return None


def check_permission(
    req: func.HttpRequest,
    required_permission: str
) -> bool:
    """
    Check if the request has the required permission.

    This is a placeholder for role-based access control (RBAC).
    In production, integrate with Azure AD roles or custom authorization.

    Args:
        req: HTTP request object.
        required_permission: Permission to check (e.g., 'create', 'update', 'delete').

    Returns:
        bool: True if user has permission, False otherwise.
    """
    user = get_user_identity(req)
    
    if not user:
        # If no user identity, rely on service configuration capabilities
        return True
    
    # Check user roles for permission
    user_roles = user.get("userRoles", [])
    
    # Placeholder role mapping
    role_permissions = {
        "admin": ["create", "read", "update", "delete"],
        "editor": ["create", "read", "update"],
        "viewer": ["read"]
    }
    
    for role in user_roles:
        if required_permission in role_permissions.get(role, []):
            return True
    
    return False
