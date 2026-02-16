"""
Main module for geoservice_on_azure package.

This module provides the core FeatureService class for managing geospatial
feature services backed by Azure Cosmos DB and exposed through Azure Functions.
"""

from typing import Dict, List, Any, Optional, Union
import yaml
import os
from pathlib import Path

from .utils import CosmosDBClient, get_logger

# configure module logging, the same logger as the package-level logger
logger = get_logger("geoservice_on_azure", level="DEBUG", add_stream_handler=False)


class FeatureService:
    """
    Azure-based feature service for managing geospatial data.

    This class implements a GeoServices REST specification-compliant feature
    service backed by Azure Cosmos DB. It handles configuration, data access,
    and query operations for geospatial features.

    !!! note
        The feature service follows the GeoServices REST specification for
        structured geospatial data: https://geoservices.github.io/

    !!! tip
        All service configuration can be managed through a YAML configuration
        file, making it easy to deploy multiple feature services with different
        settings.

    Attributes:
        config: Parsed configuration from YAML file.
        cosmos_client: Azure Cosmos DB client for data operations.
        service_metadata: Service-level metadata (name, description, capabilities).
        field_definitions: Field schema definitions for features.
        geometry_config: Geometry configuration (type, spatial reference).

    ``` python
    # Create a feature service from configuration
    service = FeatureService.from_config_file("config/my_service.yml")
    
    # Query features
    features = service.query(where="population > 100000", max_records=100)
    
    # Create a new feature
    new_feature = {
        "geometry": {"type": "Point", "coordinates": [-122.33, 47.61]},
        "attributes": {"name": "Seattle", "population": 753675}
    }
    result = service.create_features([new_feature])
    
    # Get service metadata
    metadata = service.get_service_metadata()
    ```
    """

    def __init__(self, config: Dict[str, Any], secrets_config: Optional[Dict[str, Any]] = None) -> None:
        """
        Initialize a feature service from configuration.

        Args:
            config: Dictionary with service configuration.
            secrets_config: Optional dictionary with sensitive credentials.
                If not provided, credentials are read from environment variables.

        !!! warning
            Never commit secrets to source control. Always use environment
            variables or a separate secrets.yml file excluded from version control.
        """
        self.config: Dict[str, Any] = config
        self.secrets_config: Optional[Dict[str, Any]] = secrets_config
        
        # Initialize Cosmos DB client
        self.cosmos_client: Optional[CosmosDBClient] = None
        self._initialize_cosmos_client()
        
        # Parse and store configuration sections
        self.service_metadata: Dict[str, Any] = self._parse_service_config()
        self.field_definitions: List[Dict[str, Any]] = self._parse_field_definitions()
        self.geometry_config: Dict[str, Any] = self._parse_geometry_config()
        self.capabilities: Dict[str, bool] = self._parse_capabilities()
        self.advanced_config: Dict[str, Any] = self._parse_advanced_config()
        
        logger.info(f"Initialized feature service: {self.service_metadata['name']}")

    def _initialize_cosmos_client(self) -> None:
        """
        Initialize the Azure Cosmos DB client from configuration.

        Reads connection details from config and secrets, prioritizing
        environment variables for sensitive credentials.
        """
        # Get endpoint and key from secrets or environment
        endpoint = os.environ.get(
            "COSMOS_ENDPOINT",
            self.secrets_config.get("cosmos", {}).get("endpoint") if self.secrets_config else None
        )
        key = os.environ.get(
            "COSMOS_KEY",
            self.secrets_config.get("cosmos", {}).get("key") if self.secrets_config else None
        )
        
        # Also check cosmos_db section in secrets for backwards compatibility
        if not endpoint:
            endpoint = self.secrets_config.get("cosmos_db", {}).get("endpoint") if self.secrets_config else None
        if not key:
            key = self.secrets_config.get("cosmos_db", {}).get("key") if self.secrets_config else None
        
        if not endpoint or not key:
            raise ValueError(
                "Cosmos DB endpoint and key must be provided via environment variables "
                "(COSMOS_ENDPOINT, COSMOS_KEY) or secrets configuration"
            )
        
        # Get database and container names from config
        cosmos_config = self.config.get("cosmos", {})
        database_name = cosmos_config.get("database_name")
        container_name = cosmos_config.get("container_name")
        partition_key_path = cosmos_config.get("partition_key_path", "/layer_id")
        
        # Parse hierarchical partition keys if provided
        hierarchical_keys = cosmos_config.get("hierarchical_partition_keys")
        if isinstance(hierarchical_keys, str):
            # Support comma-separated string for backwards compatibility
            hierarchical_keys = [k.strip() for k in hierarchical_keys.split(",")]
        
        self.cosmos_client = CosmosDBClient(
            endpoint=endpoint,
            key=key,
            database_name=database_name,
            container_name=container_name,
            partition_key_path=partition_key_path,
            hierarchical_partition_keys=hierarchical_keys
        )
        
        # Connect to database and container
        self.cosmos_client.connect()

    def _parse_service_config(self) -> Dict[str, Any]:
        """
        Parse service-level metadata from configuration.

        Returns:
            Dictionary containing service metadata.
        """
        service_config = self.config.get("service", {})
        supported_formats = service_config.get("supported_query_formats", ["JSON", "GeoJSON"])
        
        # Handle both list and comma-separated string formats
        if isinstance(supported_formats, str):
            supported_formats = [fmt.strip() for fmt in supported_formats.split(",")]
        
        return {
            "name": service_config.get("name"),
            "description": service_config.get("description"),
            "copyrightText": service_config.get("copyright_text", ""),
            "maxRecordCount": service_config.get("max_record_count", 2000),
            "supportedQueryFormats": supported_formats,
        }

    def _parse_field_definitions(self) -> List[Dict[str, Any]]:
        """
        Parse field definitions from configuration.

        Returns:
            List of field definition dictionaries compatible with GeoServices spec.
        """
        fields = []
        fields_config = self.config.get("fields", {})
        
        # Parse OBJECTID field
        if "object_id_field" in fields_config:
            oid_field = fields_config["object_id_field"]
            fields.append({
                "name": oid_field.get("name", "OBJECTID"),
                "type": oid_field.get("type", "esriFieldTypeOID"),
                "alias": oid_field.get("alias", oid_field.get("name", "OBJECTID")),
                "nullable": oid_field.get("nullable", False),
            })
        
        # Parse GlobalID field
        if "global_id_field" in fields_config:
            gid_field = fields_config["global_id_field"]
            fields.append({
                "name": gid_field.get("name", "GlobalID"),
                "type": gid_field.get("type", "esriFieldTypeGlobalID"),
                "alias": gid_field.get("alias", gid_field.get("name", "GlobalID")),
                "nullable": gid_field.get("nullable", False),
            })
        
        # Parse additional fields
        if "additional_fields" in fields_config:
            for field_def in fields_config["additional_fields"]:
                fields.append({
                    "name": field_def.get("name"),
                    "type": field_def.get("type"),
                    "alias": field_def.get("alias", field_def.get("name")),
                    "nullable": field_def.get("nullable", True),
                })
        
        return fields

    def _parse_geometry_config(self) -> Dict[str, Any]:
        """
        Parse geometry configuration from configuration file.

        Returns:
            Dictionary containing geometry configuration.
        """
        geometry_config = self.config.get("geometry", {})
        return {
            "geometryField": geometry_config.get("geometry_field", "geometry"),
            "geometryType": geometry_config.get("geometry_type", "esriGeometryPoint"),
            "spatialReference": {
                "wkid": geometry_config.get("spatial_reference", 4326)
            },
            "enableSpatialIndex": geometry_config.get("enable_spatial_index", True),
        }

    def _parse_capabilities(self) -> Dict[str, bool]:
        """
        Parse service capabilities from configuration.

        Returns:
            Dictionary of capability flags.
        """
        capabilities_config = self.config.get("capabilities", {})
        return {
            "query": capabilities_config.get("query", True),
            "create": capabilities_config.get("create", True),
            "update": capabilities_config.get("update", True),
            "delete": capabilities_config.get("delete", True),
            "sync": capabilities_config.get("sync", False),
            "extract": capabilities_config.get("extract", False),
        }

    def _parse_advanced_config(self) -> Dict[str, Any]:
        """
        Parse advanced configuration options.

        Returns:
            Dictionary of advanced configuration options.
        """
        advanced_config = self.config.get("advanced", {})
        return {
            "enableZValues": advanced_config.get("enable_z_values", False),
            "enableMValues": advanced_config.get("enable_m_values", False),
            "hasAttachments": advanced_config.get("has_attachments", False),
            "maxBatchSize": advanced_config.get("max_batch_size", 100),
            "defaultPageSize": advanced_config.get("default_page_size", 1000),
            "cacheMaxAge": advanced_config.get("cache_max_age", 0),
        }

    @classmethod
    def from_config_file(
        cls,
        config_path: Union[str, Path],
        secrets_path: Optional[Union[str, Path]] = None
    ) -> "FeatureService":
        """
        Create a feature service from configuration file(s).

        Args:
            config_path: Path to the service configuration YAML file.
            secrets_path: Optional path to secrets YAML file. If not provided,
                looks for 'secrets.yml' in the same directory as config_path.

        Returns:
            FeatureService: Initialized feature service instance.

        !!! tip
            This is the recommended way to instantiate a feature service,
            as it handles configuration file loading and validation.

        ``` python
        # Load from config file
        service = FeatureService.from_config_file("config/my_service.yml")
        
        # Load with explicit secrets file
        service = FeatureService.from_config_file(
            "config/my_service.yml",
            "config/secrets.yml"
        )
        ```
        """
        config_path = Path(config_path)
        if not config_path.exists():
            raise FileNotFoundError(f"Configuration file not found: {config_path}")
        
        # Load main configuration
        with open(config_path, 'r') as f:
            config = yaml.safe_load(f)
        
        # Load secrets configuration
        secrets_config = None
        if secrets_path:
            secrets_path = Path(secrets_path)
            if secrets_path.exists():
                with open(secrets_path, 'r') as f:
                    secrets_config = yaml.safe_load(f)
        else:
            # Try to find secrets.yml in same directory
            default_secrets_path = config_path.parent / "secrets.yml"
            if default_secrets_path.exists():
                with open(default_secrets_path, 'r') as f:
                    secrets_config = yaml.safe_load(f)
        
        logger.info(f"Loading feature service from config: {config_path}")
        return cls(config, secrets_config)

    def get_service_metadata(self) -> Dict[str, Any]:
        """
        Get comprehensive service metadata in GeoServices format.

        Returns:
            Dictionary containing service metadata including capabilities,
            fields, geometry configuration, and spatial reference.

        !!! note
            This method returns metadata in a format compatible with the
            GeoServices REST specification, suitable for service discovery.

        ``` python
        service = FeatureService.from_config_file("config/service.yml")
        metadata = service.get_service_metadata()
        print(f"Service: {metadata['name']}")
        print(f"Capabilities: {metadata['capabilities']}")
        ```
        """
        return {
            "name": self.service_metadata["name"],
            "description": self.service_metadata["description"],
            "copyrightText": self.service_metadata["copyrightText"],
            "maxRecordCount": self.service_metadata["maxRecordCount"],
            "supportedQueryFormats": ",".join(self.service_metadata["supportedQueryFormats"]),
            "capabilities": ",".join([k.capitalize() for k, v in self.capabilities.items() if v]),
            "geometryType": self.geometry_config["geometryType"],
            "spatialReference": self.geometry_config["spatialReference"],
            "fields": self.field_definitions,
            "hasZ": self.advanced_config["enableZValues"],
            "hasM": self.advanced_config["enableMValues"],
            "hasAttachments": self.advanced_config["hasAttachments"],
        }

    def query(
        self,
        where: str = "1=1",
        geometry: Optional[Dict[str, Any]] = None,
        geometry_type: Optional[str] = None,
        spatial_rel: str = "esriSpatialRelIntersects",
        out_fields: str = "*",
        return_geometry: bool = True,
        max_records: Optional[int] = None,
        result_offset: int = 0,
        return_count_only: bool = False,
        order_by_fields: Optional[str] = None,
        out_sr: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Query features from the service.

        Implements the GeoServices query operation with support for attribute
        and spatial queries, result pagination, and multiple output formats.

        Args:
            where: SQL WHERE clause (default: "1=1" returns all features).
            geometry: Geometry object for spatial query (GeoJSON format).
            geometry_type: Type of input geometry (esriGeometryPoint, etc.).
            spatial_rel: Spatial relationship for query (default: intersects).
            out_fields: Comma-separated list of fields to return (* for all).
            return_geometry: Whether to include geometry in results.
            max_records: Maximum number of records to return.
            result_offset: Number of records to skip (for pagination).
            return_count_only: If True, only return count of matching features.
            order_by_fields: Comma-separated list of fields to sort by.
            out_sr: Output spatial reference WKID (for coordinate transformation).

        Returns:
            Dictionary containing query results in GeoServices format with
            features array, geometry type, spatial reference, and field aliases.

        !!! tip
            Use result_offset and max_records for efficient pagination of large
            result sets.

        !!! warning
            Spatial queries (using geometry parameter) may require additional
            processing and consume more Request Units in Cosmos DB.

        ``` python
        # Attribute query
        results = service.query(
            where="population > 100000",
            out_fields="name,population",
            max_records=50
        )
        
        # Spatial query with point geometry
        point_geom = {"type": "Point", "coordinates": [-122.33, 47.61]}
        results = service.query(
            geometry=point_geom,
            geometry_type="esriGeometryPoint",
            spatial_rel="esriSpatialRelWithin"
        )
        
        # Count only query
        count_result = service.query(
            where="state = 'Washington'",
            return_count_only=True
        )
        print(f"Found {count_result['count']} features")
        ```
        """
        if not self.capabilities["query"]:
            raise PermissionError("Query capability is not enabled for this service")
        
        # Validate max_records
        if max_records is None:
            max_records = self.service_metadata["maxRecordCount"]
        max_records = min(max_records, self.service_metadata["maxRecordCount"])
        
        # Convert WHERE clause to Cosmos DB query syntax
        # Note: This is a simplified conversion; production code would need
        # more sophisticated parsing to handle all SQL expressions
        cosmos_where = self._convert_where_clause(where)
        
        # Handle count-only query
        if return_count_only:
            count = self.cosmos_client.count_features(where_clause=cosmos_where)
            return {"count": count}
        
        # Query features from Cosmos DB
        features_raw = self.cosmos_client.query_features(
            where_clause=cosmos_where,
            max_items=max_records
        )
        
        # Convert to GeoServices format
        features = self._format_features_for_response(
            features_raw,
            out_fields=out_fields,
            return_geometry=return_geometry,
            result_offset=result_offset,
            max_records=max_records
        )
        
        # Apply ordering if specified
        if order_by_fields:
            features = self._sort_features(features, order_by_fields)
        
        # Build response
        response = {
            "geometryType": self.geometry_config["geometryType"],
            "spatialReference": self.geometry_config["spatialReference"],
            "fields": self.field_definitions,
            "features": features,
        }
        
        return response

    def _convert_where_clause(self, where: str) -> Optional[str]:
        """
        Convert SQL WHERE clause to Cosmos DB query syntax.

        Args:
            where: SQL WHERE clause.

        Returns:
            Cosmos DB-compatible WHERE clause, or None for "1=1".

        !!! note
            This is a simplified converter. Production implementations should
            use a proper SQL parser for complete WHERE clause support.
        """
        if where == "1=1":
            return None
        
        # Simple conversion: replace field names with c.attributes.fieldname
        # This is a placeholder for more sophisticated parsing
        cosmos_where = where
        
        # Handle common patterns
        for field_def in self.field_definitions:
            field_name = field_def["name"]
            # Replace fieldname with c.attributes.fieldname
            cosmos_where = cosmos_where.replace(
                f" {field_name} ",
                f" c.attributes.{field_name} "
            )
            cosmos_where = cosmos_where.replace(
                f"({field_name} ",
                f"(c.attributes.{field_name} "
            )
        
        return cosmos_where

    def _format_features_for_response(
        self,
        features_raw: List[Dict[str, Any]],
        out_fields: str = "*",
        return_geometry: bool = True,
        result_offset: int = 0,
        max_records: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        """
        Format Cosmos DB features for GeoServices response.

        Args:
            features_raw: Raw feature documents from Cosmos DB.
            out_fields: Comma-separated list of fields to include.
            return_geometry: Whether to include geometry.
            result_offset: Number of records to skip.
            max_records: Maximum number of records to return.

        Returns:
            List of formatted feature dictionaries.
        """
        # Apply offset and limit
        features_subset = features_raw[result_offset:]
        if max_records:
            features_subset = features_subset[:max_records]
        
        # Parse out_fields
        requested_fields = None
        if out_fields != "*":
            requested_fields = [f.strip() for f in out_fields.split(",")]
        
        formatted = []
        for feature_raw in features_subset:
            feature = {}
            
            # Add geometry if requested
            if return_geometry and "geometry" in feature_raw:
                feature["geometry"] = feature_raw["geometry"]
            
            # Add attributes
            attributes = feature_raw.get("attributes", {})
            if requested_fields:
                attributes = {k: v for k, v in attributes.items() if k in requested_fields}
            feature["attributes"] = attributes
            
            formatted.append(feature)
        
        return formatted

    def _sort_features(self, features: List[Dict[str, Any]], order_by: str) -> List[Dict[str, Any]]:
        """
        Sort features by specified fields.

        Args:
            features: List of features to sort.
            order_by: Comma-separated list of field names (append " DESC" for descending).

        Returns:
            Sorted list of features.
        """
        # Parse order by fields
        order_fields = []
        for field_spec in order_by.split(","):
            parts = field_spec.strip().split()
            field_name = parts[0]
            descending = len(parts) > 1 and parts[1].upper() == "DESC"
            order_fields.append((field_name, descending))
        
        # Sort features
        for field_name, descending in reversed(order_fields):
            features.sort(
                key=lambda f: f["attributes"].get(field_name, ""),
                reverse=descending
            )
        
        return features

    def create_features(self, features: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Create new features in the service.

        Args:
            features: List of feature dictionaries with geometry and attributes.
                Each feature should have structure:
                {
                    "geometry": {...},
                    "attributes": {...}
                }

        Returns:
            Dictionary with addResults array containing success/failure for each feature.

        !!! warning
            Ensure the Create capability is enabled in the service configuration
            before calling this method.

        !!! tip
            Features are created in batches for improved performance. The batch
            size is controlled by the max_batch_size configuration option.

        ``` python
        features = [
            {
                "geometry": {"type": "Point", "coordinates": [-122.33, 47.61]},
                "attributes": {"name": "Seattle", "population": 753675}
            },
            {
                "geometry": {"type": "Point", "coordinates": [-122.68, 45.52]},
                "attributes": {"name": "Portland", "population": 652503}
            }
        ]
        result = service.create_features(features)
        print(f"Added {len(result['addResults'])} features")
        ```
        """
        if not self.capabilities["create"]:
            raise PermissionError("Create capability is not enabled for this service")
        
        add_results = []
        
        # Process features in batches
        batch_size = self.advanced_config["maxBatchSize"]
        for i in range(0, len(features), batch_size):
            batch = features[i:i + batch_size]
            
            # Convert to Cosmos DB format and create
            for feature in batch:
                try:
                    # Prepare feature document
                    feature_doc = self._prepare_feature_document(feature)
                    
                    # Create in Cosmos DB
                    created = self.cosmos_client.create_feature(feature_doc)
                    
                    add_results.append({
                        "objectId": created.get("id"),
                        "globalId": created.get("attributes", {}).get("GlobalID"),
                        "success": True
                    })
                except Exception as e:
                    logger.error(f"Failed to create feature: {e}")
                    add_results.append({
                        "success": False,
                        "error": {
                            "code": 500,
                            "description": str(e)
                        }
                    })
        
        return {"addResults": add_results}

    def _prepare_feature_document(self, feature: Dict[str, Any]) -> Dict[str, Any]:
        """
        Prepare a feature for storage in Cosmos DB.

        Args:
            feature: Feature dictionary with geometry and attributes.

        Returns:
            Feature document ready for Cosmos DB storage.
        """
        import uuid
        
        # Extract partition key value from attributes
        partition_field = self.cosmos_client.partition_key_path.lstrip("/")
        partition_value = feature.get("attributes", {}).get(partition_field)
        
        if not partition_value:
            raise ValueError(f"Feature must include partition key field: {partition_field}")
        
        # Generate IDs
        feature_id = str(uuid.uuid4())
        global_id = str(uuid.uuid4())
        
        # Build document
        doc = {
            "id": feature_id,
            partition_field: partition_value,
            "geometry": feature.get("geometry"),
            "attributes": {
                **feature.get("attributes", {}),
                "OBJECTID": feature_id,
                "GlobalID": global_id,
            }
        }
        
        return doc

    def update_features(
        self,
        features: List[Dict[str, Any]],
        use_global_ids: bool = False
    ) -> Dict[str, Any]:
        """
        Update existing features in the service.

        Args:
            features: List of feature dictionaries with attributes to update.
                Each must include OBJECTID or GlobalID for identification.
            use_global_ids: If True, use GlobalID instead of OBJECTID for identification.

        Returns:
            Dictionary with updateResults array containing success/failure for each feature.

        !!! warning
            Ensure the Update capability is enabled in the service configuration.

        ``` python
        features = [
            {
                "attributes": {
                    "OBJECTID": "feature-123",
                    "population": 755078
                }
            }
        ]
        result = service.update_features(features)
        ```
        """
        if not self.capabilities["update"]:
            raise PermissionError("Update capability is not enabled for this service")
        
        update_results = []
        partition_field = self.cosmos_client.partition_key_path.lstrip("/")
        
        for feature in features:
            try:
                attributes = feature.get("attributes", {})
                
                # Get feature ID
                if use_global_ids:
                    feature_id = attributes.get("GlobalID")
                else:
                    feature_id = attributes.get("OBJECTID")
                
                if not feature_id:
                    raise ValueError("Feature must include OBJECTID or GlobalID")
                
                # Get partition key
                partition_key = attributes.get(partition_field)
                if not partition_key:
                    raise ValueError(f"Feature must include partition key: {partition_field}")
                
                # Update in Cosmos DB
                updates = {}
                if "geometry" in feature:
                    updates["geometry"] = feature["geometry"]
                if attributes:
                    updates["attributes"] = attributes
                
                updated = self.cosmos_client.update_feature(feature_id, partition_key, updates)
                
                update_results.append({
                    "objectId": updated.get("id"),
                    "globalId": updated.get("attributes", {}).get("GlobalID"),
                    "success": True
                })
            except Exception as e:
                logger.error(f"Failed to update feature: {e}")
                update_results.append({
                    "objectId": feature.get("attributes", {}).get("OBJECTID"),
                    "success": False,
                    "error": {
                        "code": 500,
                        "description": str(e)
                    }
                })
        
        return {"updateResults": update_results}

    def delete_features(
        self,
        object_ids: Optional[List[str]] = None,
        where: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Delete features from the service.

        Args:
            object_ids: List of OBJECTIDs to delete.
            where: WHERE clause to identify features to delete.

        Returns:
            Dictionary with deleteResults array containing success/failure for each deletion.

        !!! warning
            Ensure the Delete capability is enabled in the service configuration.
            Be careful with WHERE clause deletions as they can affect many features.

        ``` python
        # Delete by IDs
        result = service.delete_features(object_ids=["feature-123", "feature-456"])
        
        # Delete by query
        result = service.delete_features(where="status = 'archived'")
        ```
        """
        if not self.capabilities["delete"]:
            raise PermissionError("Delete capability is not enabled for this service")
        
        delete_results = []
        partition_field = self.cosmos_client.partition_key_path.lstrip("/")
        
        # If WHERE clause provided, query for features first
        if where and not object_ids:
            cosmos_where = self._convert_where_clause(where)
            features = self.cosmos_client.query_features(where_clause=cosmos_where)
            object_ids = [f.get("id") for f in features]
        
        if not object_ids:
            return {"deleteResults": []}
        
        # Delete each feature
        for object_id in object_ids:
            try:
                # Need to get partition key - query the feature first
                feature = self.cosmos_client.query_features(
                    where_clause=f"c.id = '{object_id}'"
                )
                if not feature:
                    raise ValueError(f"Feature {object_id} not found")
                
                partition_key = feature[0].get(partition_field)
                deleted = self.cosmos_client.delete_feature(object_id, partition_key)
                
                delete_results.append({
                    "objectId": object_id,
                    "success": deleted
                })
            except Exception as e:
                logger.error(f"Failed to delete feature {object_id}: {e}")
                delete_results.append({
                    "objectId": object_id,
                    "success": False,
                    "error": {
                        "code": 500,
                        "description": str(e)
                    }
                })
        
        return {"deleteResults": delete_results}

    def get_feature_count(self, where: str = "1=1") -> int:
        """
        Get count of features matching a query.

        Args:
            where: SQL WHERE clause (default: "1=1" counts all features).

        Returns:
            Number of features matching the query.

        ``` python
        total_count = service.get_feature_count()
        filtered_count = service.get_feature_count("population > 100000")
        ```
        """
        cosmos_where = self._convert_where_clause(where)
        return self.cosmos_client.count_features(where_clause=cosmos_where)

    def close(self) -> None:
        """
        Close the feature service and release resources.

        !!! note
            This method is typically not needed in Azure Functions as the
            runtime manages resource lifecycle automatically.
        """
        if self.cosmos_client:
            self.cosmos_client.close()
        logger.info(f"Closed feature service: {self.service_metadata['name']}")
