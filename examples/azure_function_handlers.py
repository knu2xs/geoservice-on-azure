"""
Example Azure Functions handlers for feature service endpoints.

This module demonstrates how to implement Azure Function HTTP triggers
for a GeoServices-compliant feature service backed by Azure Cosmos DB.
"""

import azure.functions as func
import json
import logging
from pathlib import Path
from typing import Dict, Any

from geoservice_on_azure import FeatureService

# Initialize logger
logger = logging.getLogger(__name__)

# Initialize feature service (singleton pattern for connection reuse)
# Configuration file path should be set via environment variable or deployment
CONFIG_PATH = Path(__file__).parent / "config" / "feature_service.yml"
feature_service: FeatureService = None


def get_feature_service() -> FeatureService:
    """
    Get or initialize the feature service singleton.

    Returns:
        FeatureService: Initialized feature service instance.
    """
    global feature_service
    if feature_service is None:
        feature_service = FeatureService.from_config_file(CONFIG_PATH)
    return feature_service


def main(req: func.HttpRequest) -> func.HttpResponse:
    """
    Main Azure Function HTTP trigger for feature service root endpoint.

    This endpoint returns service metadata compatible with GeoServices specification.

    Args:
        req: HTTP request object.

    Returns:
        HTTP response with service metadata.
    """
    logger.info("Feature service root endpoint called")
    
    try:
        service = get_feature_service()
        metadata = service.get_service_metadata()
        
        return func.HttpResponse(
            body=json.dumps(metadata, indent=2),
            status_code=200,
            mimetype="application/json"
        )
    except Exception as e:
        logger.error(f"Error getting service metadata: {e}")
        return func.HttpResponse(
            body=json.dumps({"error": str(e)}),
            status_code=500,
            mimetype="application/json"
        )


def query_handler(req: func.HttpRequest) -> func.HttpResponse:
    """
    Azure Function HTTP trigger for query endpoint.

    Implements the GeoServices query operation:
    GET/POST /FeatureServer/0/query

    Supported query parameters:
        - where: SQL WHERE clause
        - geometry: Geometry for spatial query (GeoJSON)
        - geometryType: Type of geometry
        - spatialRel: Spatial relationship
        - outFields: Comma-separated list of fields
        - returnGeometry: true/false
        - maxRecordCount: Maximum records to return
        - resultOffset: Skip N records
        - returnCountOnly: true/false
        - orderByFields: Field(s) to sort by

    Args:
        req: HTTP request object.

    Returns:
        HTTP response with query results.
    """
    logger.info("Query endpoint called")
    
    try:
        service = get_feature_service()
        
        # Parse query parameters
        params = _parse_query_params(req)
        
        # Execute query
        results = service.query(**params)
        
        return func.HttpResponse(
            body=json.dumps(results, indent=2),
            status_code=200,
            mimetype="application/json"
        )
    except Exception as e:
        logger.error(f"Query error: {e}")
        return func.HttpResponse(
            body=json.dumps({"error": str(e)}),
            status_code=500,
            mimetype="application/json"
        )


def add_features_handler(req: func.HttpRequest) -> func.HttpResponse:
    """
    Azure Function HTTP trigger for adding features.

    Implements the GeoServices addFeatures operation:
    POST /FeatureServer/0/addFeatures

    Request body should be JSON with 'features' array:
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
        HTTP response with add results.
    """
    logger.info("Add features endpoint called")
    
    try:
        service = get_feature_service()
        
        # Parse request body
        try:
            body = req.get_json()
        except ValueError:
            return func.HttpResponse(
                body=json.dumps({"error": "Invalid JSON in request body"}),
                status_code=400,
                mimetype="application/json"
            )
        
        features = body.get("features", [])
        if not features:
            return func.HttpResponse(
                body=json.dumps({"error": "No features provided"}),
                status_code=400,
                mimetype="application/json"
            )
        
        # Add features
        results = service.create_features(features)
        
        return func.HttpResponse(
            body=json.dumps(results, indent=2),
            status_code=200,
            mimetype="application/json"
        )
    except PermissionError as e:
        return func.HttpResponse(
            body=json.dumps({"error": str(e)}),
            status_code=403,
            mimetype="application/json"
        )
    except Exception as e:
        logger.error(f"Add features error: {e}")
        return func.HttpResponse(
            body=json.dumps({"error": str(e)}),
            status_code=500,
            mimetype="application/json"
        )


def update_features_handler(req: func.HttpRequest) -> func.HttpResponse:
    """
    Azure Function HTTP trigger for updating features.

    Implements the GeoServices updateFeatures operation:
    POST /FeatureServer/0/updateFeatures

    Request body should be JSON with 'features' array:
    {
        "features": [
            {
                "attributes": {
                    "OBJECTID": "feature-id",
                    "field1": "new value"
                }
            }
        ]
    }

    Args:
        req: HTTP request object.

    Returns:
        HTTP response with update results.
    """
    logger.info("Update features endpoint called")
    
    try:
        service = get_feature_service()
        
        # Parse request body
        try:
            body = req.get_json()
        except ValueError:
            return func.HttpResponse(
                body=json.dumps({"error": "Invalid JSON in request body"}),
                status_code=400,
                mimetype="application/json"
            )
        
        features = body.get("features", [])
        if not features:
            return func.HttpResponse(
                body=json.dumps({"error": "No features provided"}),
                status_code=400,
                mimetype="application/json"
            )
        
        # Update features
        results = service.update_features(features)
        
        return func.HttpResponse(
            body=json.dumps(results, indent=2),
            status_code=200,
            mimetype="application/json"
        )
    except PermissionError as e:
        return func.HttpResponse(
            body=json.dumps({"error": str(e)}),
            status_code=403,
            mimetype="application/json"
        )
    except Exception as e:
        logger.error(f"Update features error: {e}")
        return func.HttpResponse(
            body=json.dumps({"error": str(e)}),
            status_code=500,
            mimetype="application/json"
        )


def delete_features_handler(req: func.HttpRequest) -> func.HttpResponse:
    """
    Azure Function HTTP trigger for deleting features.

    Implements the GeoServices deleteFeatures operation:
    POST /FeatureServer/0/deleteFeatures

    Query parameters:
        - objectIds: Comma-separated list of OBJECTIDs
        - where: SQL WHERE clause

    Args:
        req: HTTP request object.

    Returns:
        HTTP response with delete results.
    """
    logger.info("Delete features endpoint called")
    
    try:
        service = get_feature_service()
        
        # Parse parameters
        object_ids_str = req.params.get("objectIds")
        where = req.params.get("where")
        
        object_ids = None
        if object_ids_str:
            object_ids = [oid.strip() for oid in object_ids_str.split(",")]
        
        if not object_ids and not where:
            return func.HttpResponse(
                body=json.dumps({"error": "Must provide objectIds or where parameter"}),
                status_code=400,
                mimetype="application/json"
            )
        
        # Delete features
        results = service.delete_features(object_ids=object_ids, where=where)
        
        return func.HttpResponse(
            body=json.dumps(results, indent=2),
            status_code=200,
            mimetype="application/json"
        )
    except PermissionError as e:
        return func.HttpResponse(
            body=json.dumps({"error": str(e)}),
            status_code=403,
            mimetype="application/json"
        )
    except Exception as e:
        logger.error(f"Delete features error: {e}")
        return func.HttpResponse(
            body=json.dumps({"error": str(e)}),
            status_code=500,
            mimetype="application/json"
        )


def _parse_query_params(req: func.HttpRequest) -> Dict[str, Any]:
    """
    Parse query parameters from HTTP request.

    Args:
        req: HTTP request object.

    Returns:
        Dictionary of query parameters for FeatureService.query().
    """
    params = {}
    
    # WHERE clause
    where = req.params.get("where", "1=1")
    params["where"] = where
    
    # Geometry (if provided)
    geometry_str = req.params.get("geometry")
    if geometry_str:
        try:
            params["geometry"] = json.loads(geometry_str)
        except json.JSONDecodeError:
            logger.warning(f"Invalid geometry JSON: {geometry_str}")
    
    # Geometry type
    geom_type = req.params.get("geometryType")
    if geom_type:
        params["geometry_type"] = geom_type
    
    # Spatial relationship
    spatial_rel = req.params.get("spatialRel", "esriSpatialRelIntersects")
    params["spatial_rel"] = spatial_rel
    
    # Output fields
    out_fields = req.params.get("outFields", "*")
    params["out_fields"] = out_fields
    
    # Return geometry
    return_geom = req.params.get("returnGeometry", "true").lower() == "true"
    params["return_geometry"] = return_geom
    
    # Max records
    max_records_str = req.params.get("maxRecordCount")
    if max_records_str:
        try:
            params["max_records"] = int(max_records_str)
        except ValueError:
            logger.warning(f"Invalid maxRecordCount: {max_records_str}")
    
    # Result offset
    result_offset_str = req.params.get("resultOffset", "0")
    try:
        params["result_offset"] = int(result_offset_str)
    except ValueError:
        params["result_offset"] = 0
    
    # Return count only
    return_count = req.params.get("returnCountOnly", "false").lower() == "true"
    params["return_count_only"] = return_count
    
    # Order by fields
    order_by = req.params.get("orderByFields")
    if order_by:
        params["order_by_fields"] = order_by
    
    return params
