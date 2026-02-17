"""
Unit tests for shared utility modules.
"""

import json
import pytest
from unittest.mock import Mock, patch, MagicMock
import azure.functions as func

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from shared.request_parser import (
    parse_query_params,
    parse_features_from_request,
    create_json_response,
    create_error_response
)
from shared.auth import validate_api_key, validate_bearer_token


class TestRequestParser:
    """Test request parsing utilities."""
    
    def test_parse_query_params_defaults(self):
        """Test parsing query parameters with defaults."""
        req = func.HttpRequest(
            method="GET",
            url="/api/query",
            body=b"",
            params={}
        )
        
        params = parse_query_params(req)
        
        assert params["where"] == "1=1"
        assert params["return_geometry"] is True
        assert params["result_offset"] == 0
        assert params["return_count_only"] is False
        assert params["spatial_rel"] == "esriSpatialRelIntersects"
    
    def test_parse_query_params_with_values(self):
        """Test parsing query parameters with provided values."""
        req = func.HttpRequest(
            method="GET",
            url="/api/query",
            body=b"",
            params={
                "where": "name='Seattle'",
                "outFields": "name,category",
                "returnGeometry": "false",
                "maxRecordCount": "100",
                "resultOffset": "50",
                "returnCountOnly": "true",
                "orderByFields": "name ASC"
            }
        )
        
        params = parse_query_params(req)
        
        assert params["where"] == "name='Seattle'"
        assert params["out_fields"] == "name,category"
        assert params["return_geometry"] is False
        assert params["max_records"] == 100
        assert params["result_offset"] == 50
        assert params["return_count_only"] is True
        assert params["order_by_fields"] == "name ASC"
    
    def test_parse_query_params_geometry(self):
        """Test parsing geometry parameter."""
        geometry = {"type": "Point", "coordinates": [-122.33, 47.61]}
        
        req = func.HttpRequest(
            method="GET",
            url="/api/query",
            body=b"",
            params={
                "where": "1=1",
                "geometry": json.dumps(geometry)
            }
        )
        
        params = parse_query_params(req)
        
        assert params["geometry"] == geometry
    
    def test_parse_query_params_invalid_geometry(self):
        """Test parsing invalid geometry JSON."""
        req = func.HttpRequest(
            method="GET",
            url="/api/query",
            body=b"",
            params={
                "where": "1=1",
                "geometry": "invalid-json"
            }
        )
        
        with pytest.raises(ValueError, match="Invalid geometry JSON"):
            parse_query_params(req)
    
    def test_parse_features_from_request(self):
        """Test parsing features from request body."""
        features = [
            {
                "geometry": {"type": "Point", "coordinates": [-122.33, 47.61]},
                "attributes": {"name": "Seattle"}
            }
        ]
        
        request_body = {"features": features}
        
        req = func.HttpRequest(
            method="POST",
            url="/api/addFeatures",
            body=json.dumps(request_body).encode("utf-8"),
            params={}
        )
        
        parsed_features = parse_features_from_request(req)
        
        assert len(parsed_features) == 1
        assert parsed_features[0]["attributes"]["name"] == "Seattle"
    
    def test_parse_features_invalid_json(self):
        """Test parsing invalid JSON in request body."""
        req = func.HttpRequest(
            method="POST",
            url="/api/addFeatures",
            body=b"invalid-json",
            params={}
        )
        
        with pytest.raises(ValueError, match="Invalid JSON"):
            parse_features_from_request(req)
    
    def test_create_json_response(self):
        """Test creating JSON HTTP response."""
        data = {"test": "value", "number": 42}
        
        response = create_json_response(data, 200)
        
        assert response.status_code == 200
        assert response.mimetype == "application/json"
        assert json.loads(response.get_body()) == data
    
    def test_create_error_response(self):
        """Test creating error response."""
        response = create_error_response("Test error", 404)
        
        assert response.status_code == 404
        data = json.loads(response.get_body())
        assert data["error"]["message"] == "Test error"
        assert data["error"]["code"] == 404


class TestAuth:
    """Test authentication utilities."""
    
    def test_validate_bearer_token_valid(self):
        """Test validating a valid bearer token."""
        with patch.dict('os.environ', {'API_BEARER_TOKEN': 'secret-token'}):
            assert validate_bearer_token('secret-token') is True
    
    def test_validate_bearer_token_invalid(self):
        """Test validating an invalid bearer token."""
        with patch.dict('os.environ', {'API_BEARER_TOKEN': 'secret-token'}):
            assert validate_bearer_token('wrong-token') is False
    
    def test_validate_bearer_token_no_env(self):
        """Test validation when no token configured (should allow)."""
        with patch.dict('os.environ', {}, clear=True):
            # When no token is configured, allow all (rely on Function auth)
            assert validate_bearer_token('any-token') is True
    
    def test_validate_api_key_bearer(self):
        """Test API key validation with Bearer token in header."""
        req = func.HttpRequest(
            method="GET",
            url="/api/test",
            body=b"",
            params={},
            headers={"Authorization": "Bearer secret-token"}
        )
        
        with patch('shared.auth.validate_bearer_token', return_value=True):
            assert validate_api_key(req) is True
    
    def test_validate_api_key_query_param(self):
        """Test API key validation with token in query parameter."""
        req = func.HttpRequest(
            method="GET",
            url="/api/test",
            body=b"",
            params={"token": "secret-token"},
            headers={}
        )
        
        with patch('shared.auth.validate_bearer_token', return_value=True):
            assert validate_api_key(req) is True
