"""
Unit tests for Azure Functions endpoints.

Tests the HTTP trigger functions for GeoServices feature service endpoints.
"""

import json
import pytest
from unittest.mock import Mock, patch, MagicMock
import azure.functions as func

# Import the function app module
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from function_app import (
    service_metadata,
    query_features,
    add_features,
    update_features,
    delete_features,
    apply_edits
)


@pytest.fixture
def mock_feature_service():
    """Create a mock FeatureService for testing."""
    with patch('shared.service_manager.get_feature_service') as mock:
        service = MagicMock()
        mock.return_value = service
        yield service


class TestServiceMetadata:
    """Test service metadata endpoint."""
    
    def test_service_metadata_success(self, mock_feature_service):
        """Test successful service metadata retrieval."""
        # Mock service response
        mock_feature_service.get_service_metadata.return_value = {
            "name": "TestService",
            "currentVersion": 10.91,
            "serviceDescription": "Test feature service"
        }
        
        # Create mock request
        req = func.HttpRequest(
            method="GET",
            url="/api/FeatureServer/0",
            body=b"",
            params={}
        )
        
        # Call endpoint
        response = service_metadata(req)
        
        # Assertions
        assert response.status_code == 200
        data = json.loads(response.get_body())
        assert data["name"] == "TestService"
        mock_feature_service.get_service_metadata.assert_called_once()
    
    def test_service_metadata_error(self, mock_feature_service):
        """Test service metadata error handling."""
        # Mock service error
        mock_feature_service.get_service_metadata.side_effect = Exception("Database error")
        
        # Create mock request
        req = func.HttpRequest(
            method="GET",
            url="/api/FeatureServer/0",
            body=b"",
            params={}
        )
        
        # Call endpoint
        response = service_metadata(req)
        
        # Assertions
        assert response.status_code == 500
        data = json.loads(response.get_body())
        assert "error" in data


class TestQueryFeatures:
    """Test query features endpoint."""
    
    def test_query_basic_success(self, mock_feature_service):
        """Test successful basic query."""
        # Mock service response
        mock_feature_service.query.return_value = {
            "features": [
                {
                    "geometry": {"type": "Point", "coordinates": [-122.33, 47.61]},
                    "attributes": {"OBJECTID": "1", "name": "Seattle"}
                }
            ],
            "count": 1
        }
        
        # Create mock request
        req = func.HttpRequest(
            method="GET",
            url="/api/FeatureServer/0/query",
            body=b"",
            params={"where": "1=1"}
        )
        
        # Call endpoint
        response = query_features(req)
        
        # Assertions
        assert response.status_code == 200
        data = json.loads(response.get_body())
        assert len(data["features"]) == 1
        assert data["features"][0]["attributes"]["name"] == "Seattle"
    
    def test_query_with_pagination(self, mock_feature_service):
        """Test query with pagination parameters."""
        # Mock service response
        mock_feature_service.query.return_value = {
            "features": [],
            "count": 0
        }
        
        # Create mock request with pagination
        req = func.HttpRequest(
            method="GET",
            url="/api/FeatureServer/0/query",
            body=b"",
            params={
                "where": "1=1",
                "resultOffset": "10",
                "maxRecordCount": "5"
            }
        )
        
        # Call endpoint
        response = query_features(req)
        
        # Assertions
        assert response.status_code == 200
        # Verify service was called with correct parameters
        call_args = mock_feature_service.query.call_args[1]
        assert call_args["result_offset"] == 10
        assert call_args["max_records"] == 5
    
    def test_query_invalid_parameters(self, mock_feature_service):
        """Test query with invalid parameters."""
        # Create mock request with invalid geometry
        req = func.HttpRequest(
            method="GET",
            url="/api/FeatureServer/0/query",
            body=b"",
            params={
                "where": "1=1",
                "geometry": "invalid-json"
            }
        )
        
        # Call endpoint
        response = query_features(req)
        
        # Assertions
        assert response.status_code == 400
        data = json.loads(response.get_body())
        assert "error" in data


class TestAddFeatures:
    """Test add features endpoint."""
    
    def test_add_features_success(self, mock_feature_service):
        """Test successful feature creation."""
        # Mock service response
        mock_feature_service.create_features.return_value = {
            "addResults": [
                {"objectId": "1", "globalId": "uuid-1", "success": True}
            ]
        }
        
        # Create mock request
        request_body = {
            "features": [
                {
                    "geometry": {"type": "Point", "coordinates": [-122.33, 47.61]},
                    "attributes": {"name": "Seattle", "layer_id": "cities"}
                }
            ]
        }
        
        req = func.HttpRequest(
            method="POST",
            url="/api/FeatureServer/0/addFeatures",
            body=json.dumps(request_body).encode("utf-8"),
            params={}
        )
        
        # Call endpoint
        response = add_features(req)
        
        # Assertions
        assert response.status_code == 200
        data = json.loads(response.get_body())
        assert len(data["addResults"]) == 1
        assert data["addResults"][0]["success"] is True
    
    def test_add_features_no_features(self, mock_feature_service):
        """Test add with no features in request."""
        # Create mock request with empty features array
        request_body = {"features": []}
        
        req = func.HttpRequest(
            method="POST",
            url="/api/FeatureServer/0/addFeatures",
            body=json.dumps(request_body).encode("utf-8"),
            params={}
        )
        
        # Call endpoint
        response = add_features(req)
        
        # Assertions
        assert response.status_code == 400
        data = json.loads(response.get_body())
        assert "error" in data
    
    def test_add_features_permission_denied(self, mock_feature_service):
        """Test add features with permission denied."""
        # Mock permission error
        mock_feature_service.create_features.side_effect = PermissionError(
            "Create capability not enabled"
        )
        
        # Create mock request
        request_body = {
            "features": [
                {
                    "geometry": {"type": "Point", "coordinates": [-122.33, 47.61]},
                    "attributes": {"name": "Seattle"}
                }
            ]
        }
        
        req = func.HttpRequest(
            method="POST",
            url="/api/FeatureServer/0/addFeatures",
            body=json.dumps(request_body).encode("utf-8"),
            params={}
        )
        
        # Call endpoint
        response = add_features(req)
        
        # Assertions
        assert response.status_code == 403
        data = json.loads(response.get_body())
        assert "error" in data


class TestUpdateFeatures:
    """Test update features endpoint."""
    
    def test_update_features_success(self, mock_feature_service):
        """Test successful feature update."""
        # Mock service response
        mock_feature_service.update_features.return_value = {
            "updateResults": [
                {"objectId": "1", "success": True}
            ]
        }
        
        # Create mock request
        request_body = {
            "features": [
                {
                    "attributes": {
                        "OBJECTID": "1",
                        "name": "Seattle Updated"
                    }
                }
            ]
        }
        
        req = func.HttpRequest(
            method="POST",
            url="/api/FeatureServer/0/updateFeatures",
            body=json.dumps(request_body).encode("utf-8"),
            params={}
        )
        
        # Call endpoint
        response = update_features(req)
        
        # Assertions
        assert response.status_code == 200
        data = json.loads(response.get_body())
        assert data["updateResults"][0]["success"] is True


class TestDeleteFeatures:
    """Test delete features endpoint."""
    
    def test_delete_by_object_ids(self, mock_feature_service):
        """Test delete by object IDs."""
        # Mock service response
        mock_feature_service.delete_features.return_value = {
            "deleteResults": [
                {"objectId": "1", "success": True},
                {"objectId": "2", "success": True}
            ]
        }
        
        # Create mock request
        req = func.HttpRequest(
            method="POST",
            url="/api/FeatureServer/0/deleteFeatures",
            body=b"",
            params={"objectIds": "1,2"}
        )
        
        # Call endpoint
        response = delete_features(req)
        
        # Assertions
        assert response.status_code == 200
        data = json.loads(response.get_body())
        assert len(data["deleteResults"]) == 2
    
    def test_delete_by_where_clause(self, mock_feature_service):
        """Test delete by WHERE clause."""
        # Mock service response
        mock_feature_service.delete_features.return_value = {
            "deleteResults": []
        }
        
        # Create mock request
        req = func.HttpRequest(
            method="POST",
            url="/api/FeatureServer/0/deleteFeatures",
            body=b"",
            params={"where": "name='Seattle'"}
        )
        
        # Call endpoint
        response = delete_features(req)
        
        # Assertions
        assert response.status_code == 200
        # Verify service was called with WHERE clause
        call_args = mock_feature_service.delete_features.call_args[1]
        assert call_args["where"] == "name='Seattle'"
    
    def test_delete_no_parameters(self, mock_feature_service):
        """Test delete with no object IDs or WHERE clause."""
        # Create mock request without parameters
        req = func.HttpRequest(
            method="POST",
            url="/api/FeatureServer/0/deleteFeatures",
            body=b"",
            params={}
        )
        
        # Call endpoint
        response = delete_features(req)
        
        # Assertions
        assert response.status_code == 400
        data = json.loads(response.get_body())
        assert "error" in data


class TestApplyEdits:
    """Test apply edits (batch operations) endpoint."""
    
    def test_apply_edits_combined(self, mock_feature_service):
        """Test apply edits with adds, updates, and deletes."""
        # Mock service responses
        mock_feature_service.create_features.return_value = {
            "addResults": [{"objectId": "1", "success": True}]
        }
        mock_feature_service.update_features.return_value = {
            "updateResults": [{"objectId": "2", "success": True}]
        }
        mock_feature_service.delete_features.return_value = {
            "deleteResults": [{"objectId": "3", "success": True}]
        }
        
        # Create mock request
        request_body = {
            "adds": [
                {
                    "geometry": {"type": "Point", "coordinates": [-122.33, 47.61]},
                    "attributes": {"name": "New Feature"}
                }
            ],
            "updates": [
                {
                    "attributes": {"OBJECTID": "2", "name": "Updated"}
                }
            ],
            "deletes": ["3"]
        }
        
        req = func.HttpRequest(
            method="POST",
            url="/api/FeatureServer/0/applyEdits",
            body=json.dumps(request_body).encode("utf-8"),
            params={}
        )
        
        # Call endpoint
        response = apply_edits(req)
        
        # Assertions
        assert response.status_code == 200
        data = json.loads(response.get_body())
        assert len(data["addResults"]) == 1
        assert len(data["updateResults"]) == 1
        assert len(data["deleteResults"]) == 1
        
        # Verify all operations were called
        mock_feature_service.create_features.assert_called_once()
        mock_feature_service.update_features.assert_called_once()
        mock_feature_service.delete_features.assert_called_once()
