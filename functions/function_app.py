"""
Azure Functions app for GeoServices-compliant feature service.

This module implements all required REST endpoints for a feature service
following the GeoServices specification, backed by Azure Cosmos DB.

Endpoints:
    - GET /api/FeatureServer/0 - Service metadata
    - GET/POST /api/FeatureServer/0/query - Query features
    - POST /api/FeatureServer/0/addFeatures - Create features
    - POST /api/FeatureServer/0/updateFeatures - Update features
    - POST /api/FeatureServer/0/deleteFeatures - Delete features
"""

import azure.functions as func
import logging

from typing import Any, Dict, List

from shared.service_manager import get_feature_service
from shared.request_parser import (
    parse_query_params,
    create_json_response,
    parse_features_from_request
)

# Initialize Function App with function-level authentication
app = func.FunctionApp(http_auth_level=func.AuthLevel.FUNCTION)

# Configure logging
logger = logging.getLogger(__name__)


@app.route(route="FeatureServer/0", methods=["GET"])
def service_metadata(req: func.HttpRequest) -> func.HttpResponse:
    """
    Get service metadata endpoint.

    Returns service configuration, field definitions, supported capabilities,
    and spatial reference information following GeoServices specification.

    Args:
        req: HTTP request object.

    Returns:
        func.HttpResponse: JSON response with service metadata.
    """
    logger.info("Service metadata endpoint called")
    
    try:
        service = get_feature_service()
        metadata = service.get_service_metadata()
        
        return create_json_response(metadata, 200)
    except Exception as e:
        logger.error(f"Error getting service metadata: {e}", exc_info=True)
        return create_json_response(
            {"error": {"message": str(e), "code": 500}},
            500
        )


@app.route(route="FeatureServer/0/query", methods=["GET", "POST"])
def query_features(req: func.HttpRequest) -> func.HttpResponse:
    """
    Query features endpoint.

    Implements the GeoServices query operation supporting:
    - Attribute queries (WHERE clause)
    - Spatial queries (geometry + spatial relationship)
    - Field selection (outFields)
    - Pagination (resultOffset, maxRecordCount)
    - Sorting (orderByFields)
    - Count-only queries (returnCountOnly)

    Args:
        req: HTTP request object.

    Returns:
        func.HttpResponse: JSON response with query results.
    """
    logger.info("Query endpoint called")
    
    try:
        service = get_feature_service()
        params = parse_query_params(req)
        
        # Execute query
        results = service.query(**params)
        
        return create_json_response(results, 200)
    except ValueError as e:
        logger.warning(f"Invalid query parameters: {e}")
        return create_json_response(
            {"error": {"message": str(e), "code": 400}},
            400
        )
    except Exception as e:
        logger.error(f"Query error: {e}", exc_info=True)
        return create_json_response(
            {"error": {"message": str(e), "code": 500}},
            500
        )


@app.route(route="FeatureServer/0/addFeatures", methods=["POST"])
def add_features(req: func.HttpRequest) -> func.HttpResponse:
    """
    Add features endpoint.

    Creates new features in the feature service. Requires 'create' capability
    to be enabled in the service configuration.

    Request body format:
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
        func.HttpResponse: JSON response with add results including success/failure for each feature.
    """
    logger.info("Add features endpoint called")
    
    try:
        service = get_feature_service()
        
        # Parse features from request
        features = parse_features_from_request(req)
        
        if not features:
            return create_json_response(
                {"error": {"message": "No features provided", "code": 400}},
                400
            )
        
        # Create features
        results = service.create_features(features)
        
        return create_json_response(results, 200)
    except PermissionError as e:
        logger.warning(f"Permission denied: {e}")
        return create_json_response(
            {"error": {"message": str(e), "code": 403}},
            403
        )
    except ValueError as e:
        logger.warning(f"Invalid request: {e}")
        return create_json_response(
            {"error": {"message": str(e), "code": 400}},
            400
        )
    except Exception as e:
        logger.error(f"Add features error: {e}", exc_info=True)
        return create_json_response(
            {"error": {"message": str(e), "code": 500}},
            500
        )


@app.route(route="FeatureServer/0/updateFeatures", methods=["POST"])
def update_features(req: func.HttpRequest) -> func.HttpResponse:
    """
    Update features endpoint.

    Updates existing features in the feature service. Requires 'update' capability
    to be enabled in the service configuration.

    Request body format:
        {
            "features": [
                {
                    "attributes": {
                        "OBJECTID": "feature-id",
                        "field1": "new value",
                        ...
                    }
                }
            ]
        }

    Args:
        req: HTTP request object.

    Returns:
        func.HttpResponse: JSON response with update results.
    """
    logger.info("Update features endpoint called")
    
    try:
        service = get_feature_service()
        
        # Parse features from request
        features = parse_features_from_request(req)
        
        if not features:
            return create_json_response(
                {"error": {"message": "No features provided", "code": 400}},
                400
            )
        
        # Update features
        results = service.update_features(features)
        
        return create_json_response(results, 200)
    except PermissionError as e:
        logger.warning(f"Permission denied: {e}")
        return create_json_response(
            {"error": {"message": str(e), "code": 403}},
            403
        )
    except ValueError as e:
        logger.warning(f"Invalid request: {e}")
        return create_json_response(
            {"error": {"message": str(e), "code": 400}},
            400
        )
    except Exception as e:
        logger.error(f"Update features error: {e}", exc_info=True)
        return create_json_response(
            {"error": {"message": str(e), "code": 500}},
            500
        )


@app.route(route="FeatureServer/0/deleteFeatures", methods=["POST"])
def delete_features(req: func.HttpRequest) -> func.HttpResponse:
    """
    Delete features endpoint.

    Deletes features from the feature service by OBJECTID or WHERE clause.
    Requires 'delete' capability to be enabled in the service configuration.

    Query parameters:
        - objectIds: Comma-separated list of OBJECTIDs to delete
        - where: SQL WHERE clause to select features for deletion

    Args:
        req: HTTP request object.

    Returns:
        func.HttpResponse: JSON response with delete results.
    """
    logger.info("Delete features endpoint called")
    
    try:
        service = get_feature_service()
        
        # Parse parameters (support both query params and form data)
        object_ids_str = req.params.get("objectIds") or req.form.get("objectIds")
        where = req.params.get("where") or req.form.get("where")
        
        object_ids = None
        if object_ids_str:
            object_ids = [oid.strip() for oid in object_ids_str.split(",")]
        
        if not object_ids and not where:
            return create_json_response(
                {
                    "error": {
                        "message": "Must provide objectIds or where parameter",
                        "code": 400
                    }
                },
                400
            )
        
        # Delete features
        results = service.delete_features(object_ids=object_ids, where=where)
        
        return create_json_response(results, 200)
    except PermissionError as e:
        logger.warning(f"Permission denied: {e}")
        return create_json_response(
            {"error": {"message": str(e), "code": 403}},
            403
        )
    except ValueError as e:
        logger.warning(f"Invalid request: {e}")
        return create_json_response(
            {"error": {"message": str(e), "code": 400}},
            400
        )
    except Exception as e:
        logger.error(f"Delete features error: {e}", exc_info=True)
        return create_json_response(
            {"error": {"message": str(e), "code": 500}},
            500
        )


@app.route(route="FeatureServer/0/applyEdits", methods=["POST"])
def apply_edits(req: func.HttpRequest) -> func.HttpResponse:
    """
    Apply edits endpoint (batch operations).

    Allows adding, updating, and deleting features in a single transaction.
    This is an optional endpoint supporting batch operations.

    Request body format:
        {
            "adds": [...],
            "updates": [...],
            "deletes": [objectId1, objectId2, ...]
        }

    Args:
        req: HTTP request object.

    Returns:
        func.HttpResponse: JSON response with combined results.
    """
    logger.info("Apply edits endpoint called")
    
    try:
        service = get_feature_service()
        
        # Parse request body
        try:
            body = req.get_json()
        except ValueError:
            return create_json_response(
                {"error": {"message": "Invalid JSON in request body", "code": 400}},
                400
            )
        
        adds = body.get("adds", [])
        updates = body.get("updates", [])
        deletes = body.get("deletes", [])
        
        results: Dict[str, List[Any]] = {
            "addResults": [],
            "updateResults": [],
            "deleteResults": []
        }
        
        # Process adds
        if adds:
            add_result = service.create_features(adds)
            results["addResults"] = add_result.get("addResults", [])
        
        # Process updates
        if updates:
            update_result = service.update_features(updates)
            results["updateResults"] = update_result.get("updateResults", [])
        
        # Process deletes
        if deletes:
            delete_result = service.delete_features(object_ids=deletes)
            results["deleteResults"] = delete_result.get("deleteResults", [])
        
        return create_json_response(results, 200)
    except PermissionError as e:
        logger.warning(f"Permission denied: {e}")
        return create_json_response(
            {"error": {"message": str(e), "code": 403}},
            403
        )
    except Exception as e:
        logger.error(f"Apply edits error: {e}", exc_info=True)
        return create_json_response(
            {"error": {"message": str(e), "code": 500}},
            500
        )
