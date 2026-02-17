"""
Data loading utilities for importing features into Azure Cosmos DB.

This module provides loaders for various geospatial data formats including
GeoParquet, GeoJSON, and ArcGIS Feature Classes.
"""

import json
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Dict, List, Optional, Union, Any, Iterator
from datetime import datetime

try:
    import geopandas as gpd
    GEOPANDAS_AVAILABLE = True
except ImportError:
    GEOPANDAS_AVAILABLE = False  # type: ignore[misc]
    gpd = None

try:
    import arcpy
    ARCPY_AVAILABLE = True
except ImportError:
    ARCPY_AVAILABLE = False  # type: ignore[misc]
    arcpy = None

from .utils import CosmosDBClient, get_logger

logger = get_logger(__name__, level="DEBUG", add_stream_handler=False)
"""Module level logger for data loading operations"""


class DataLoaderError(Exception):
    """Base exception for data loader errors."""
    pass


class FeatureLoader(ABC):
    """
    Abstract base class for loading features into Azure Cosmos DB.
    
    This class provides the common interface and shared functionality for all
    feature loaders. Concrete implementations must define how to load and convert
    their specific data formats.
    
    All loaders share the same initialization parameters and batch loading logic,
    but differ in how they read and convert source data to the internal feature format.
    """
    
    def __init__(
        self,
        cosmos_endpoint: str,
        cosmos_key: str,
        database_name: str,
        container_name: str,
        batch_size: int = 100
    ):
        """
        Initialize feature loader.
        
        Args:
            cosmos_endpoint: Azure Cosmos DB endpoint URL
            cosmos_key: Cosmos DB primary key
            database_name: Target database name
            container_name: Target container name
            batch_size: Number of features to batch together (default: 100)
        """
        self.batch_size = batch_size
        self.database_name = database_name
        self.container_name = container_name
        
        # Initialize Cosmos DB client with error handling
        self.cosmos_client = self._initialize_cosmos_client(
            endpoint=cosmos_endpoint,
            key=cosmos_key,
            database_name=database_name,
            container_name=container_name
        )
        
        logger.info(
            f"Initialized {self.__class__.__name__} for {database_name}/{container_name}"
        )
    
    def _initialize_cosmos_client(
        self,
        endpoint: str,
        key: str,
        database_name: str,
        container_name: str
    ) -> CosmosDBClient:
        """
        Initialize Cosmos DB client with error handling for common connection issues.
        
        Args:
            endpoint: Azure Cosmos DB endpoint URL
            key: Cosmos DB primary key
            database_name: Target database name
            container_name: Target container name
        
        Returns:
            CosmosDBClient: Initialized Cosmos DB client
        
        Raises:
            DataLoaderError: If client initialization fails with detailed error message
        """
        try:
            # Validate endpoint format
            if not endpoint or not endpoint.strip():
                raise DataLoaderError("Cosmos DB endpoint cannot be empty")
            
            if not endpoint.startswith(("https://", "http://")):
                raise DataLoaderError(
                    f"Invalid Cosmos DB endpoint format: '{endpoint}'. "
                    "Expected URL starting with https:// or http://"
                )
            
            # Validate key
            if not key or not key.strip():
                raise DataLoaderError("Cosmos DB key cannot be empty")
            
            # Validate database and container names
            if not database_name or not database_name.strip():
                raise DataLoaderError("Database name cannot be empty")
            
            if not container_name or not container_name.strip():
                raise DataLoaderError("Container name cannot be empty")
            
            logger.debug(f"Initializing Cosmos DB client for {endpoint}")
            
            # Create the client
            client = CosmosDBClient(
                endpoint=endpoint,
                key=key,
                database_name=database_name,
                container_name=container_name
            )
            
            logger.debug("Cosmos DB client initialized successfully")
            return client
            
        except DataLoaderError:
            # Re-raise our validation errors as-is
            raise
        except ValueError as e:
            raise DataLoaderError(
                f"Invalid Cosmos DB configuration: {str(e)}"
            )
        except ImportError as e:
            raise DataLoaderError(
                f"Missing required Azure Cosmos DB SDK. "
                f"Install with: pip install azure-cosmos. Error: {str(e)}"
            )
        except Exception as e:
            # Catch authentication, network, and other initialization errors
            error_msg = str(e)
            
            # Provide helpful hints for common errors
            if "unauthorized" in error_msg.lower() or "forbidden" in error_msg.lower():
                raise DataLoaderError(
                    f"Authentication failed. Please verify your Cosmos DB key is correct. "
                    f"Error: {error_msg}"
                )
            elif "not found" in error_msg.lower() or "404" in error_msg:
                raise DataLoaderError(
                    f"Cosmos DB account not found at endpoint: {endpoint}. "
                    f"Error: {error_msg}"
                )
            elif "timeout" in error_msg.lower() or "connection" in error_msg.lower():
                raise DataLoaderError(
                    f"Failed to connect to Cosmos DB. Check network connectivity "
                    f"and firewall settings. Error: {error_msg}"
                )
            else:
                raise DataLoaderError(
                    f"Failed to initialize Cosmos DB client: {error_msg}"
                )
    
    @abstractmethod
    def load_file(
        self,
        file_path: Union[str, Path],
        partition_key_field: str,
        object_id_field: str = "OBJECTID",
        layer_id_field: Optional[str] = None,
        layer_id_value: Optional[str] = None,
        field_mapping: Optional[Dict[str, str]] = None,
        **kwargs: Any
    ) -> Dict[str, Any]:
        """
        Load features from a file into Cosmos DB.
        
        Args:
            file_path: Path to source file or feature class
            partition_key_field: Field to use as Cosmos DB partition key
            object_id_field: Field to use as OBJECTID (default: "OBJECTID")
            layer_id_field: Optional field for layer ID
            layer_id_value: Value to set for layer_id if not in data
            field_mapping: Optional dict to rename fields {old_name: new_name}
            **kwargs: Additional loader-specific arguments
        
        Returns:
            dict: Results with success_count, error_count, and errors list
        
        Raises:
            DataLoaderError: If file cannot be read or data is invalid
        """
        pass
    
    def _batch_load(self, features: Iterator[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Load features to Cosmos DB in batches.
        
        This method is shared across all loaders and handles the common logic
        for batching and uploading features to Cosmos DB.
        
        Args:
            features: Iterator of feature dicts
        
        Returns:
            dict: Results with success_count, error_count, and errors
        """
        self.cosmos_client.connect()
        
        success_count = 0
        error_count = 0
        errors = []
        batch = []
        
        for feature in features:
            batch.append(feature)
            
            if len(batch) >= self.batch_size:
                result = self.cosmos_client.batch_create_features(batch)
                success_count += result['success_count']
                error_count += result['error_count']
                errors.extend(result['errors'])
                
                logger.info(
                    f"Batch loaded: {result['success_count']} succeeded, "
                    f"{result['error_count']} failed"
                )
                batch = []
        
        # Load remaining features
        if batch:
            result = self.cosmos_client.batch_create_features(batch)
            success_count += result['success_count']
            error_count += result['error_count']
            errors.extend(result['errors'])
            logger.info(
                f"Final batch: {result['success_count']} succeeded, "
                f"{result['error_count']} failed"
            )
        
        logger.info(
            f"Load complete: {success_count} total succeeded, "
            f"{error_count} total failed"
        )
        
        return {
            'success_count': success_count,
            'error_count': error_count,
            'errors': errors
        }


class GeoParquetLoader(FeatureLoader):
    """
    Load features from GeoParquet files into Azure Cosmos DB.
    
    GeoParquet is an OGC standard for storing geospatial vector data in
    Apache Parquet format. This loader reads GeoParquet files and converts
    them to GeoJSON-compatible features for storage in Cosmos DB.
    
    !!! note
        Requires `geopandas` and `pyarrow` packages to be installed.
    
    ``` python
    from geoservice_on_azure.data_loaders import GeoParquetLoader
    
    loader = GeoParquetLoader(
        cosmos_endpoint="https://account.documents.azure.com:443/",
        cosmos_key="your-key",
        database_name="poi_database",
        container_name="poi_container"
    )
    
    result = loader.load_file(
        file_path="data/features.parquet",
        partition_key_field="category",
        object_id_field="id"
    )
    
    print(f"Loaded {result['success_count']} features")
    ```
    """
    
    def __init__(
        self,
        cosmos_endpoint: str,
        cosmos_key: str,
        database_name: str,
        container_name: str,
        batch_size: int = 100
    ):
        """
        Initialize GeoParquet loader.
        
        Args:
            cosmos_endpoint: Azure Cosmos DB endpoint URL
            cosmos_key: Cosmos DB primary key
            database_name: Target database name
            container_name: Target container name
            batch_size: Number of features to batch together (default: 100)
        
        Raises:
            DataLoaderError: If geopandas/pyarrow not installed
        """
        if not GEOPANDAS_AVAILABLE:
            raise DataLoaderError(
                "GeoParquet loader requires geopandas and pyarrow. "
                "Install with: pip install geopandas pyarrow"
            )
        
        super().__init__(
            cosmos_endpoint=cosmos_endpoint,
            cosmos_key=cosmos_key,
            database_name=database_name,
            container_name=container_name,
            batch_size=batch_size
        )
    
    def load_file(
        self,
        file_path: Union[str, Path],
        partition_key_field: str,
        object_id_field: str = "OBJECTID",
        layer_id_field: Optional[str] = None,
        layer_id_value: Optional[str] = None,
        field_mapping: Optional[Dict[str, str]] = None,
        **kwargs: Any
    ) -> Dict[str, Any]:
        """
        Load features from a GeoParquet file into Cosmos DB.
        
        Args:
            file_path: Path to GeoParquet file
            partition_key_field: Field to use as Cosmos DB partition key
            object_id_field: Field to use as OBJECTID (default: "OBJECTID")
            layer_id_field: Optional field for layer ID
            layer_id_value: Value to set for layer_id if not in data
            field_mapping: Optional dict to rename fields {old_name: new_name}
        
        Returns:
            dict: Results with success_count, error_count, and errors list
        
        Raises:
            DataLoaderError: If file cannot be read or data is invalid
        """
        file_path = Path(file_path)
        if not file_path.exists():
            raise DataLoaderError(f"File not found: {file_path}")
        
        logger.info(f"Loading GeoParquet file: {file_path}")
        
        try:
            # Read GeoParquet file
            gdf = gpd.read_parquet(file_path)  # type: ignore[union-attr]
            logger.info(f"Read {len(gdf)} features from {file_path}")
        except Exception as e:
            raise DataLoaderError(f"Failed to read GeoParquet file: {e}")
        
        # Convert to WGS84 if needed
        if gdf.crs and gdf.crs.to_epsg() != 4326:  # type: ignore[union-attr]
            logger.info(f"Reprojecting from {gdf.crs.to_epsg()} to EPSG:4326")  # type: ignore[union-attr]
            gdf = gdf.to_crs(epsg=4326)
        
        # Convert to features
        features = self._gdf_to_features(
            gdf=gdf,
            partition_key_field=partition_key_field,
            object_id_field=object_id_field,
            layer_id_field=layer_id_field,
            layer_id_value=layer_id_value,
            field_mapping=field_mapping
        )
        
        # Load to Cosmos DB
        return self._batch_load(features)
    
    def _gdf_to_features(
        self,
        gdf: Any,
        partition_key_field: str,
        object_id_field: str,
        layer_id_field: Optional[str],
        layer_id_value: Optional[str],
        field_mapping: Optional[Dict[str, str]]
    ) -> Iterator[Dict[str, Any]]:
        """
        Convert GeoDataFrame to feature dicts.
        
        Args:
            gdf: GeoDataFrame to convert
            partition_key_field: Partition key field name
            object_id_field: Object ID field name
            layer_id_field: Layer ID field name
            layer_id_value: Default layer ID value
            field_mapping: Field name mapping
        
        Yields:
            dict: Feature in GeoJSON-like format with id and attributes
        """
        for idx, row in gdf.iterrows():
            # Get geometry as GeoJSON dict
            geom = json.loads(gpd.GeoSeries([row.geometry]).to_json())['features'][0]['geometry']  # type: ignore[union-attr]
            
            # Build attributes
            attributes = {}
            for col in gdf.columns:
                if col == gdf.geometry.name:
                    continue
                
                # Apply field mapping if provided
                field_name = field_mapping.get(col, col) if field_mapping else col
                value = row[col]
                
                # Handle pandas NA/NaT
                if value is None or (hasattr(value, 'isna') and value.isna()):
                    attributes[field_name] = None
                # Handle timestamps
                elif isinstance(value, (datetime, type(row[col]))) and hasattr(value, 'isoformat'):
                    attributes[field_name] = value.isoformat()
                else:
                    attributes[field_name] = value
            
            # Ensure object ID exists
            if object_id_field not in attributes:
                attributes[object_id_field] = str(idx)
            
            # Add layer_id if specified
            if layer_id_value and (layer_id_field or 'layer_id' not in attributes):
                field_name = layer_id_field or 'layer_id'
                attributes[field_name] = layer_id_value
            
            # Validate partition key exists
            if partition_key_field not in attributes:
                raise DataLoaderError(
                    f"Partition key field '{partition_key_field}' not found in data. "
                    f"Available fields: {list(attributes.keys())}"
                )
            
            feature = {
                "id": str(attributes[object_id_field]),
                "geometry": geom,
                "attributes": attributes
            }
            
            yield feature


class GeoJSONLoader(FeatureLoader):
    """
    Load features from GeoJSON files into Azure Cosmos DB.
    
    GeoJSON is a standard format for encoding geographic data structures.
    This loader reads GeoJSON files (including FeatureCollections) and
    loads them into Cosmos DB.
    
    ``` python
    from geoservice_on_azure.data_loaders import GeoJSONLoader
    
    loader = GeoJSONLoader(
        cosmos_endpoint="https://account.documents.azure.com:443/",
        cosmos_key="your-key",
        database_name="poi_database",
        container_name="poi_container"
    )
    
    result = loader.load_file(
        file_path="data/features.geojson",
        partition_key_field="category",
        object_id_field="id"
    )
    ```
    """
    
    def __init__(
        self,
        cosmos_endpoint: str,
        cosmos_key: str,
        database_name: str,
        container_name: str,
        batch_size: int = 100
    ):
        """
        Initialize GeoJSON loader.
        
        Args:
            cosmos_endpoint: Azure Cosmos DB endpoint URL
            cosmos_key: Cosmos DB primary key
            database_name: Target database name
            container_name: Target container name
            batch_size: Number of features to batch together (default: 100)
        """
        super().__init__(
            cosmos_endpoint=cosmos_endpoint,
            cosmos_key=cosmos_key,
            database_name=database_name,
            container_name=container_name,
            batch_size=batch_size
        )
    
    def load_file(
        self,
        file_path: Union[str, Path],
        partition_key_field: str,
        object_id_field: str = "OBJECTID",
        layer_id_field: Optional[str] = None,
        layer_id_value: Optional[str] = None,
        field_mapping: Optional[Dict[str, str]] = None,
        **kwargs: Any
    ) -> Dict[str, Any]:
        """
        Load features from a GeoJSON file into Cosmos DB.
        
        Args:
            file_path: Path to GeoJSON file
            partition_key_field: Field to use as Cosmos DB partition key
            object_id_field: Field to use as OBJECTID (default: "OBJECTID")
            layer_id_field: Optional field for layer ID
            layer_id_value: Value to set for layer_id if not in data
            field_mapping: Optional dict to rename fields {old_name: new_name}
        
        Returns:
            dict: Results with success_count, error_count, and errors list
        
        Raises:
            DataLoaderError: If file cannot be read or data is invalid
        """
        file_path = Path(file_path)
        if not file_path.exists():
            raise DataLoaderError(f"File not found: {file_path}")
        
        logger.info(f"Loading GeoJSON file: {file_path}")
        
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                geojson_data = json.load(f)
        except Exception as e:
            raise DataLoaderError(f"Failed to read GeoJSON file: {e}")
        
        # Handle FeatureCollection or single Feature
        if geojson_data.get('type') == 'FeatureCollection':
            features = geojson_data.get('features', [])
        elif geojson_data.get('type') == 'Feature':
            features = [geojson_data]
        else:
            raise DataLoaderError(
                f"Invalid GeoJSON: expected FeatureCollection or Feature, "
                f"got {geojson_data.get('type')}"
            )
        
        logger.info(f"Read {len(features)} features from {file_path}")
        
        # Convert to internal feature format
        converted_features = self._convert_features(
            features=features,
            partition_key_field=partition_key_field,
            object_id_field=object_id_field,
            layer_id_field=layer_id_field,
            layer_id_value=layer_id_value,
            field_mapping=field_mapping
        )
        
        # Load to Cosmos DB
        return self._batch_load(converted_features)
    
    def _convert_features(
        self,
        features: List[Dict[str, Any]],
        partition_key_field: str,
        object_id_field: str,
        layer_id_field: Optional[str],
        layer_id_value: Optional[str],
        field_mapping: Optional[Dict[str, str]]
    ) -> Iterator[Dict[str, Any]]:
        """
        Convert GeoJSON features to internal format.
        
        Args:
            features: List of GeoJSON features
            partition_key_field: Partition key field name
            object_id_field: Object ID field name
            layer_id_field: Layer ID field name
            layer_id_value: Default layer ID value
            field_mapping: Field name mapping
        
        Yields:
            dict: Feature in internal format
        """
        for idx, feature in enumerate(features):
            if feature.get('type') != 'Feature':
                logger.warning(f"Skipping non-feature: {feature.get('type')}")
                continue
            
            # Get geometry
            geom = feature.get('geometry')
            if not geom:
                logger.warning(f"Feature {idx} has no geometry, skipping")
                continue
            
            # Get properties
            properties = feature.get('properties', {})
            
            # Apply field mapping if provided
            if field_mapping:
                properties = {
                    field_mapping.get(k, k): v
                    for k, v in properties.items()
                }
            
            # Ensure object ID exists
            if object_id_field not in properties:
                # Use GeoJSON id if available, otherwise index
                if 'id' in feature:
                    properties[object_id_field] = str(feature['id'])
                else:
                    properties[object_id_field] = str(idx)
            
            # Add layer_id if specified
            if layer_id_value and (layer_id_field or 'layer_id' not in properties):
                field_name = layer_id_field or 'layer_id'
                properties[field_name] = layer_id_value
            
            # Validate partition key exists
            if partition_key_field not in properties:
                raise DataLoaderError(
                    f"Partition key field '{partition_key_field}' not found in feature {idx}. "
                    f"Available fields: {list(properties.keys())}"
                )
            
            converted = {
                "id": str(properties[object_id_field]),
                "geometry": geom,
                "attributes": properties
            }
            
            yield converted


class FeatureClassLoader(FeatureLoader):
    """
    Load features from ArcGIS Feature Class into Azure Cosmos DB.
    
    !!! note
        Requires `arcpy` to be installed. Will fail gracefully if not available.
    
    !!! warning
        This loader requires an active ArcGIS Pro or ArcGIS Server environment
        with arcpy available. It will not work in standard Python environments.
    
    ``` python
    from geoservice_on_azure.data_loaders import FeatureClassLoader
    
    # Check if arcpy is available
    if FeatureClassLoader.is_available():
        loader = FeatureClassLoader(
            cosmos_endpoint="https://account.documents.azure.com:443/",
            cosmos_key="your-key",
            database_name="poi_database",
            container_name="poi_container"
        )
        
        result = loader.load_file(
            file_path="C:/data/geodatabase.gdb/points",
            partition_key_field="category",
            object_id_field="OBJECTID"
        )
    else:
        print("arcpy not available")
    ```
    """
    
    def __init__(
        self,
        cosmos_endpoint: str,
        cosmos_key: str,
        database_name: str,
        container_name: str,
        batch_size: int = 100
    ):
        """
        Initialize Feature Class loader.
        
        Args:
            cosmos_endpoint: Azure Cosmos DB endpoint URL
            cosmos_key: Cosmos DB primary key
            database_name: Target database name
            container_name: Target container name
            batch_size: Number of features to batch together (default: 100)
        
        Raises:
            DataLoaderError: If arcpy is not available
        """
        if not ARCPY_AVAILABLE:
            raise DataLoaderError(
                "FeatureClassLoader requires arcpy. "
                "Install ArcGIS Pro or use ArcGIS Server environment."
            )
        
        super().__init__(
            cosmos_endpoint=cosmos_endpoint,
            cosmos_key=cosmos_key,
            database_name=database_name,
            container_name=container_name,
            batch_size=batch_size
        )
    
    @staticmethod
    def is_available() -> bool:
        """
        Check if arcpy is available.
        
        Returns:
            bool: True if arcpy is installed and available
        """
        return ARCPY_AVAILABLE
    
    def load_file(
        self,
        file_path: Union[str, Path],
        partition_key_field: str,
        object_id_field: str = "OBJECTID",
        layer_id_field: Optional[str] = None,
        layer_id_value: Optional[str] = None,
        field_mapping: Optional[Dict[str, str]] = None,
        where_clause: Optional[str] = None,
        output_sr: int = 4326,
        **kwargs: Any
    ) -> Dict[str, Any]:
        """
        Load features from an ArcGIS Feature Class into Cosmos DB.
        
        !!! note
            For FeatureClassLoader, `file_path` refers to a feature class path,
            which can be a file geodatabase, enterprise geodatabase, shapefile, etc.
        
        Args:
            file_path: Path to feature class (file gdb, enterprise gdb, shapefile, etc.)
            partition_key_field: Field to use as Cosmos DB partition key
            object_id_field: Field to use as OBJECTID (default: "OBJECTID")
            layer_id_field: Optional field for layer ID
            layer_id_value: Value to set for layer_id if not in data
            field_mapping: Optional dict to rename fields {old_name: new_name}
            where_clause: Optional SQL where clause to filter features
            output_sr: Output spatial reference WKID (default: 4326 for WGS84)
        
        Returns:
            dict: Results with success_count, error_count, and errors list
        
        Raises:
            DataLoaderError: If feature class cannot be accessed or data is invalid
        """
        feature_class = str(file_path)
        
        if not arcpy.Exists(feature_class):  # type: ignore[union-attr]
            raise DataLoaderError(f"Feature class not found: {feature_class}")
        
        logger.info(f"Loading feature class: {feature_class}")
        
        # Get feature class info
        desc = arcpy.Describe(feature_class)  # type: ignore[union-attr]
        logger.info(f"Feature type: {desc.shapeType}, SR: {desc.spatialReference.name}")
        
        # Get field names
        field_names = [f.name for f in arcpy.ListFields(feature_class)]  # type: ignore[union-attr]
        if "SHAPE@JSON" not in field_names:
            field_names.append("SHAPE@JSON")
        
        logger.info(f"Fields: {', '.join([f for f in field_names if f != 'SHAPE@JSON'])}")
        
        # Create spatial reference for output
        out_sr = arcpy.SpatialReference(output_sr)  # type: ignore[union-attr]
        
        # Convert features
        features = self._cursor_to_features(
            feature_class=feature_class,
            field_names=field_names,
            partition_key_field=partition_key_field,
            object_id_field=object_id_field,
            layer_id_field=layer_id_field,
            layer_id_value=layer_id_value,
            where_clause=where_clause,
            field_mapping=field_mapping,
            spatial_reference=out_sr
        )
        
        # Load to Cosmos DB
        return self._batch_load(features)
    
    def _cursor_to_features(
        self,
        feature_class: str,
        field_names: List[str],
        partition_key_field: str,
        object_id_field: str,
        layer_id_field: Optional[str],
        layer_id_value: Optional[str],
        where_clause: Optional[str],
        field_mapping: Optional[Dict[str, str]],
        spatial_reference: Any
    ) -> Iterator[Dict[str, Any]]:
        """
        Convert feature class rows to feature dicts using arcpy.da.SearchCursor.
        
        Args:
            feature_class: Feature class path
            field_names: List of field names to read
            partition_key_field: Partition key field name
            object_id_field: Object ID field name
            layer_id_field: Layer ID field name
            layer_id_value: Default layer ID value
            where_clause: SQL where clause
            field_mapping: Field name mapping
            spatial_reference: Output spatial reference
        
        Yields:
            dict: Feature in GeoJSON-like format
        """
        feature_count = 0
        
        with arcpy.da.SearchCursor(  # type: ignore[union-attr]
            feature_class,
            field_names,
            where_clause=where_clause,
            spatial_reference=spatial_reference
        ) as cursor:
            for row in cursor:
                # Build attributes dict
                attributes = {}
                for i, field_name in enumerate(field_names):
                    if field_name == "SHAPE@JSON":
                        continue
                    
                    # Apply field mapping if provided
                    mapped_name = field_mapping.get(field_name, field_name) if field_mapping else field_name
                    value = row[i]
                    
                    # Handle dates
                    if isinstance(value, datetime):
                        value = value.isoformat()
                    
                    attributes[mapped_name] = value
                
                # Get geometry as GeoJSON
                shape_json_idx = field_names.index("SHAPE@JSON")
                geom_json = row[shape_json_idx]
                
                if not geom_json:
                    logger.warning(f"Feature {feature_count} has no geometry, skipping")
                    feature_count += 1
                    continue
                
                geom = json.loads(geom_json)
                
                # Add layer_id if specified
                if layer_id_value and (layer_id_field or 'layer_id' not in attributes):
                    field_name = layer_id_field or 'layer_id'
                    attributes[field_name] = layer_id_value
                
                # Validate partition key exists
                if partition_key_field not in attributes:
                    raise DataLoaderError(
                        f"Partition key field '{partition_key_field}' not found in feature {feature_count}. "
                        f"Available fields: {list(attributes.keys())}"
                    )
                
                feature = {
                    "id": str(attributes[object_id_field]),
                    "geometry": geom,
                    "attributes": attributes
                }
                
                feature_count += 1
                yield feature
        
        logger.info(f"Read {feature_count} features from {feature_class}")
