"""
Example: Loading Data into Azure Cosmos DB

This script demonstrates loading geospatial data from various formats
(GeoParquet, GeoJSON, Feature Class) into Azure Cosmos DB.
"""

import os
from pathlib import Path
from geoservice_on_azure.data_loaders import (
    GeoParquetLoader,
    GeoJSONLoader,
    FeatureClassLoader,
    DataLoaderError
)

# Get Cosmos DB credentials from environment
COSMOS_ENDPOINT = os.environ.get("COSMOS_ENDPOINT")
COSMOS_KEY = os.environ.get("COSMOS_KEY")
DATABASE_NAME = "poi_database"
CONTAINER_NAME = "poi_container"

# Validate credentials
if not COSMOS_ENDPOINT or not COSMOS_KEY:
    print("ERROR: Set COSMOS_ENDPOINT and COSMOS_KEY environment variables")
    print("Example:")
    print('  export COSMOS_ENDPOINT="https://account.documents.azure.com:443/"')
    print('  export COSMOS_KEY="your-primary-key"')
    exit(1)


def load_from_geoparquet():
    """Load data from GeoParquet file."""
    print("\n" + "="*60)
    print("Loading from GeoParquet")
    print("="*60)
    
    try:
        loader = GeoParquetLoader(
            cosmos_endpoint=COSMOS_ENDPOINT,
            cosmos_key=COSMOS_KEY,
            database_name=DATABASE_NAME,
            container_name=CONTAINER_NAME,
            batch_size=100
        )
        
        # Load file
        result = loader.load_file(
            file_path="data/features.parquet",
            partition_key_field="category",
            object_id_field="OBJECTID",
            layer_id_value="points"
        )
        
        print(f"✓ Successfully loaded {result['success_count']} features")
        if result['error_count'] > 0:
            print(f"✗ Failed to load {result['error_count']} features")
            print(f"  Errors: {result['errors'][:5]}")  # Show first 5 errors
        
    except DataLoaderError as e:
        print(f"✗ GeoParquet loader error: {e}")
    except FileNotFoundError:
        print("✗ File not found: data/features.parquet")
        print("  Create sample data first or adjust path")


def load_from_geojson():
    """Load data from GeoJSON file."""
    print("\n" + "="*60)
    print("Loading from GeoJSON")
    print("="*60)
    
    try:
        loader = GeoJSONLoader(
            cosmos_endpoint=COSMOS_ENDPOINT,
            cosmos_key=COSMOS_KEY,
            database_name=DATABASE_NAME,
            container_name=CONTAINER_NAME,
            batch_size=100
        )
        
        # Example with field mapping
        field_mapping = {
            "name": "poi_name",
            "type": "category"
        }
        
        result = loader.load_file(
            file_path="data/features.geojson",
            partition_key_field="category",
            object_id_field="OBJECTID",
            layer_id_value="points",
            field_mapping=field_mapping
        )
        
        print(f"✓ Successfully loaded {result['success_count']} features")
        if result['error_count'] > 0:
            print(f"✗ Failed to load {result['error_count']} features")
        
    except DataLoaderError as e:
        print(f"✗ GeoJSON loader error: {e}")
    except FileNotFoundError:
        print("✗ File not found: data/features.geojson")


def load_from_feature_class():
    """Load data from ArcGIS Feature Class."""
    print("\n" + "="*60)
    print("Loading from Feature Class")
    print("="*60)
    
    # Check if arcpy is available
    if not FeatureClassLoader.is_available():
        print("✗ arcpy not available")
        print("  Install ArcGIS Pro or run in ArcGIS Server environment")
        return
    
    try:
        loader = FeatureClassLoader(
            cosmos_endpoint=COSMOS_ENDPOINT,
            cosmos_key=COSMOS_KEY,
            database_name=DATABASE_NAME,
            container_name=CONTAINER_NAME,
            batch_size=100
        )
        
        # Load feature class
        result = loader.load_feature_class(
            feature_class=r"C:\data\geodatabase.gdb\points_of_interest",
            partition_key_field="category",
            object_id_field="OBJECTID",
            layer_id_value="poi",
            where_clause="status = 'active'",  # Optional filter
            output_sr=4326  # Output as WGS84
        )
        
        print(f"✓ Successfully loaded {result['success_count']} features")
        if result['error_count'] > 0:
            print(f"✗ Failed to load {result['error_count']} features")
        
    except DataLoaderError as e:
        print(f"✗ Feature Class loader error: {e}")


def advanced_example():
    """Advanced example with custom processing."""
    print("\n" + "="*60)
    print("Advanced Example: Custom Processing")
    print("="*60)
    
    try:
        from geoservice_on_azure.data_loaders import GeoJSONLoader
        
        # Initialize loader
        loader = GeoJSONLoader(
            cosmos_endpoint=COSMOS_ENDPOINT,
            cosmos_key=COSMOS_KEY,
            database_name=DATABASE_NAME,
            container_name=CONTAINER_NAME,
            batch_size=50  # Smaller batches
        )
        
        # Load with complex field mapping
        field_mapping = {
            "name": "poi_name",
            "type": "category",
            "rating": "user_rating",
            "reviews": "review_count"
        }
        
        result = loader.load_file(
            file_path="data/features.geojson",
            partition_key_field="category",
            object_id_field="id",
            layer_id_field="layer",
            layer_id_value="restaurants",
            field_mapping=field_mapping
        )
        
        print(f"✓ Loaded {result['success_count']} features")
        
        # Analyze results
        if result['errors']:
            print(f"\n⚠ Encountered {len(result['errors'])} errors:")
            for error in result['errors'][:3]:  # Show first 3
                print(f"  - {error}")
        
    except Exception as e:
        print(f"✗ Error: {e}")


if __name__ == "__main__":
    print("="*60)
    print("Data Loading Examples")
    print("="*60)
    print(f"Target: {DATABASE_NAME}/{CONTAINER_NAME}")
    print(f"Endpoint: {COSMOS_ENDPOINT}")
    
    # Try each loader
    load_from_geoparquet()
    load_from_geojson()
    load_from_feature_class()
    advanced_example()
    
    print("\n" + "="*60)
    print("Complete!")
    print("="*60)
