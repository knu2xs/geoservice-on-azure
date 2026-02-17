"""
Request parsing and response formatting utilities.

This module provides helpers for parsing Azure Functions HTTP requests
and formatting GeoServices-compliant responses.
"""

import json
import logging
from typing import Dict, Any, List, Optional

import azure.functions as func  # type: ignore[import-untyped]

logger = logging.getLogger(__name__)


def parse_query_params(req: func.HttpRequest) -> Dict[str, Any]:
    """
    Parse query parameters from HTTP request.

    Supports both GET query parameters and POST form data, following
    the GeoServices specification for query operations.

    Args:
        req: HTTP request object.

    Returns:
        Dictionary of query parameters for FeatureService.query().

    Raises:
        ValueError: If parameters are invalid.
    """
    params: Dict[str, Any] = {}
    
    # Helper to get parameter from either query string or form data
    def get_param(name: str, default: Optional[str] = None) -> Optional[str]:
        """Get parameter from query string or form data."""
        value = req.params.get(name) or req.form.get(name)
        return value if value is not None else default
    
    # WHERE clause (default to 1=1 which means all features)
    params["where"] = get_param("where", "1=1")
    
    # Geometry for spatial queries
    geometry_str = get_param("geometry")
    if geometry_str:
        try:
            params["geometry"] = json.loads(geometry_str)
        except json.JSONDecodeError as e:
            logger.warning(f"Invalid geometry JSON: {geometry_str}")
            raise ValueError(f"Invalid geometry JSON: {e}")
    
    # Geometry type
    geom_type = get_param("geometryType")
    if geom_type:
        params["geometry_type"] = geom_type
    
    # Spatial relationship
    spatial_rel = get_param("spatialRel", "esriSpatialRelIntersects")
    params["spatial_rel"] = spatial_rel
    
    # Output fields
    out_fields = get_param("outFields", "*")
    params["out_fields"] = out_fields
    
    # Return geometry flag
    return_geom_str = get_param("returnGeometry", "true")
    params["return_geometry"] = (return_geom_str or "true").lower() == "true"
    
    # Max records (result limit)
    max_records_str = get_param("resultRecordCount") or get_param("maxRecordCount")
    if max_records_str:
        try:
            params["max_records"] = int(max_records_str)
        except ValueError:
            logger.warning(f"Invalid maxRecordCount: {max_records_str}")
            raise ValueError(f"Invalid maxRecordCount: {max_records_str}")
    
    # Result offset (for pagination)
    result_offset_str = get_param("resultOffset", "0")
    try:
        params["result_offset"] = int(result_offset_str or "0")
    except ValueError:
        logger.warning(f"Invalid resultOffset: {result_offset_str}")
        params["result_offset"] = 0
    
    # Return count only flag
    return_count_str = get_param("returnCountOnly", "false")
    params["return_count_only"] = (return_count_str or "false").lower() == "true"
    
    # Order by fields
    order_by = get_param("orderByFields")
    if order_by:
        params["order_by_fields"] = order_by
    
    # Object IDs (for specific feature retrieval)
    object_ids_str = get_param("objectIds")
    if object_ids_str:
        try:
            params["object_ids"] = [oid.strip() for oid in object_ids_str.split(",")]
        except Exception as e:
            logger.warning(f"Invalid objectIds: {object_ids_str}")
            raise ValueError(f"Invalid objectIds: {e}")
    
    # Return IDs only flag
    return_ids_only_str = get_param("returnIdsOnly", "false")
    params["return_ids_only"] = (return_ids_only_str or "false").lower() == "true"
    
    # Format (JSON, GeoJSON, etc.)
    out_format = get_param("f", "json")
    params["format"] = out_format
    
    return params


def parse_features_from_request(req: func.HttpRequest) -> List[Dict[str, Any]]:
    """
    Parse features from HTTP request body.

    Expected request body format:
        {
            "features": [
                {
                    "geometry": {...},
                    "attributes": {...}
                }
            ]
        }

    Args:
        req: HTTP request object.

    Returns:
        List of feature dictionaries.

    Raises:
        ValueError: If request body is invalid.
    """
    try:
        body: Dict[str, Any] = req.get_json()
    except ValueError as e:
        raise ValueError(f"Invalid JSON in request body: {e}")
    
    features: List[Dict[str, Any]] = body.get("features", [])
    
    if not isinstance(features, list):  # type: ignore[unreachable]
        raise ValueError("'features' must be an array")
    
    return features


def create_json_response(
    data: Any,
    status_code: int = 200,
    indent: Optional[int] = None
) -> func.HttpResponse:
    """
    Create a JSON HTTP response.

    Args:
        data: Data to serialize to JSON.
        status_code: HTTP status code (default: 200).
        indent: JSON indentation for pretty printing (default: None for compact).

    Returns:
        func.HttpResponse: JSON response object with appropriate headers.
    """
    # Use compact JSON in production, indented for easier debugging
    try:
        body = json.dumps(data, indent=indent, ensure_ascii=False)
    except (TypeError, ValueError) as e:
        logger.error(f"Failed to serialize response to JSON: {e}")
        # Fallback error response
        body = json.dumps({
            "error": {
                "message": "Internal server error: failed to serialize response",
                "code": 500
            }
        })
        status_code = 500
    
    return func.HttpResponse(
        body=body,
        status_code=status_code,
        mimetype="application/json",
        charset="utf-8",
        headers={
            "Content-Type": "application/json; charset=utf-8",
            "X-Content-Type-Options": "nosniff"
        }
    )


def create_error_response(
    message: str,
    code: int = 500,
    status_code: Optional[int] = None
) -> func.HttpResponse:
    """
    Create a GeoServices-compliant error response.

    Args:
        message: Error message.
        code: Error code (default: 500).
        status_code: HTTP status code (default: same as code).

    Returns:
        func.HttpResponse: Error response object.
    """
    if status_code is None:
        status_code = code
    
    error_data: Dict[str, Dict[str, Any]] = {
        "error": {
            "message": message,
            "code": code
        }
    }
    
    return create_json_response(error_data, status_code)
