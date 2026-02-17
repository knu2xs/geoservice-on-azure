# Data Loading Guide

This guide explains how to load geospatial data from various formats into Azure Cosmos DB for use with feature services.

## Overview

The package provides three data loaders for importing features:

- **GeoParquetLoader** - Load from GeoParquet files (OGC standard)
- **GeoJSONLoader** - Load from GeoJSON files
- **FeatureClassLoader** - Load from ArcGIS Feature Classes (requires arcpy)

All loaders provide:

- Batch processing for efficient loading
- Field mapping and transformation
- Partition key validation
- Detailed error reporting
- Progress logging

## Installation

### Base Package

```bash
pip install -e .
```

### With GeoParquet/GeoJSON Support

```bash
pip install -e ".[loaders]"
```

This installs `geopandas` which handles both GeoParquet and enhances GeoJSON processing.


### With ArcGIS FeatureClass Support (ArcPy)

The `FeatureClassLoader` requires `arcpy`, which is **only available in Esri's proprietary Python environments** (such as ArcGIS Pro or ArcGIS Server). ArcPy cannot be installed via pip or conda-forge.

- To use `FeatureClassLoader`, install this package in the ArcGIS Pro Python environment:

    ```bash
    # In ArcGIS Pro Python prompt:
    pip install -e .
    ```

!!! note
    The `FeatureClassLoader` will gracefully fail if ArcPy is not available, allowing the other loaders to work in standard Python environments. Use `FeatureClassLoader.is_available()` to check for ArcPy support at runtime.

## GeoParquet Loader

GeoParquet is an OGC standard for storing geospatial vector data in Apache Parquet format, providing excellent compression and fast columnar access.

### Basic Usage

```python
from geoservice_on_azure import GeoParquetLoader
import os

# Initialize loader
loader = GeoParquetLoader(
    cosmos_endpoint=os.environ["COSMOS_ENDPOINT"],
    cosmos_key=os.environ["COSMOS_KEY"],
    database_name="poi_database",
    container_name="poi_container",
    batch_size=100  # Load 100 features at a time
)

# Load file
result = loader.load_file(
    file_path="data/points_of_interest.parquet",
    partition_key_field="category",
    object_id_field="OBJECTID"
)

print(f"Successfully loaded {result['success_count']} features")
print(f"Failed: {result['error_count']}")
```

### With Field Mapping

Rename fields during import:

```python
# Map source field names to target field names
field_mapping = {
    "name": "poi_name",
    "type": "category",
    "lat": "latitude",
    "lon": "longitude"
}

result = loader.load_file(
    file_path="data/points.parquet",
    partition_key_field="category",
    field_mapping=field_mapping
)
```

### With Layer ID

Add a layer identifier to all features:

```python
result = loader.load_file(
    file_path="data/restaurants.parquet",
    partition_key_field="category",
    layer_id_value="restaurants"  # Adds layer_id="restaurants" to all features
)
```

### Advanced Options

```python
result = loader.load_file(
    file_path="data/features.parquet",
    partition_key_field="category",
    object_id_field="feature_id",  # Use custom object ID field
    layer_id_field="layer",  # Use custom layer ID field name
    layer_id_value="my_layer",
    field_mapping={
        "old_name": "new_name",
        "source_field": "target_field"
    }
)
```

### Coordinate System Handling

GeoParquet files include coordinate system information. The loader automatically reprojects to WGS84 (EPSG:4326):

```python
# If your data is in Web Mercator (EPSG:3857), it will be automatically
# converted to WGS84 for storage in Cosmos DB
result = loader.load_file(
    file_path="data/webmercator_features.parquet",
    partition_key_field="category"
)
# Features are now in WGS84 (latitude/longitude)
```

## GeoJSON Loader

GeoJSON is a widely-used format for encoding geographic data structures using JSON.

### Basic Usage

```python
from geoservice_on_azure import GeoJSONLoader
import os

# Initialize loader
loader = GeoJSONLoader(
    cosmos_endpoint=os.environ["COSMOS_ENDPOINT"],
    cosmos_key=os.environ["COSMOS_KEY"],
    database_name="poi_database",
    container_name="poi_container"
)

# Load FeatureCollection
result = loader.load_file(
    file_path="data/features.geojson",
    partition_key_field="category"
)
```

### Loading Single Features

The loader handles both FeatureCollection and individual Feature objects:

```python
# Works with both:
# {"type": "FeatureCollection", "features": [...]}
# {"type": "Feature", "geometry": {...}, "properties": {...}}

result = loader.load_file(
    file_path="data/single_feature.geojson",
    partition_key_field="category"
)
```

### Field Mapping Example

```python
# Source GeoJSON has properties: {name, type, rating, visitors}
# Map to different field names
field_mapping = {
    "name": "poi_name",
    "type": "category",
    "rating": "user_rating",
    "visitors": "visitor_count"
}

result = loader.load_file(
    file_path="data/pois.geojson",
    partition_key_field="category",
    field_mapping=field_mapping
)
```

### Using GeoJSON Feature IDs

If your GeoJSON features have `id` properties, they can be used as the OBJECTID:

```python
# GeoJSON with IDs:
# {
#   "type": "Feature",
#   "id": "poi-123",
#   "geometry": {...},
#   "properties": {...}
# }

result = loader.load_file(
    file_path="data/features_with_ids.geojson",
    partition_key_field="category",
    object_id_field="id"  # Use the GeoJSON id as OBJECTID
)
```

### Batch Size Tuning

Adjust batch size based on feature complexity:

```python
# For large, complex features (multipolygons with many vertices)
loader = GeoJSONLoader(
    cosmos_endpoint=os.environ["COSMOS_ENDPOINT"],
    cosmos_key=os.environ["COSMOS_KEY"],
    database_name="parcels_db",
    container_name="parcels",
    batch_size=25  # Smaller batches for large features
)

# For simple features (points with few attributes)
loader = GeoJSONLoader(
    cosmos_endpoint=os.environ["COSMOS_ENDPOINT"],
    cosmos_key=os.environ["COSMOS_KEY"],
    database_name="poi_db",
    container_name="points",
    batch_size=500  # Larger batches for simple features
)
```

## Feature Class Loader

Load data directly from ArcGIS Feature Classes including file geodatabases, enterprise geodatabases, and shapefiles.

### Check Availability

Always check if ArcPy is available before using:

```python
from geoservice_on_azure import FeatureClassLoader

if FeatureClassLoader.is_available():
    print("ArcPy is available - can load feature classes")
else:
    print("ArcPy not available. Run in ArcGIS Pro Python environment for FeatureClassLoader support.")
```

### Basic Usage

```python
from geoservice_on_azure import FeatureClassLoader
import os

if not FeatureClassLoader.is_available():

    print("ArcPy not available. Run this script from ArcGIS Pro Python environment:")
    print('  "C:\\Program Files\\ArcGIS\\Pro\\bin\\Python\\envs\\arcgispro-py3\\python.exe" script.py')
    exit(1)

# Initialize loader
loader = FeatureClassLoader(
    cosmos_endpoint=os.environ["COSMOS_ENDPOINT"],
    cosmos_key=os.environ["COSMOS_KEY"],
    database_name="poi_database",
    container_name="poi_container"
)

# Load feature class from file geodatabase
result = loader.load_file(
    file_path=r"C:\data\my_geodatabase.gdb\points_of_interest",
    partition_key_field="category"
)

print(f"Loaded {result['success_count']} features")
```

### Loading from Different Sources

=== "File Geodatabase"

    ```python
    result = loader.load_file(
        file_path=r"C:\data\geodatabase.gdb\feature_class_name",
        partition_key_field="category"
    )
    ```

=== "Enterprise Geodatabase"

    ```python
    # Requires SDE connection file
    result = loader.load_file(
        file_path=r"C:\connections\database.sde\schema.feature_class",
        partition_key_field="category"
    )
    ```

=== "Shapefile"

    ```python
    result = loader.load_file(
        file_path=r"C:\data\shapefiles\features.shp",
        partition_key_field="category"
    )
    ```

=== "Feature Service"

    ```python
    # Can also load from feature service URL
    result = loader.load_file(
        file_path="https://services.arcgis.com/.../FeatureServer/0",
        partition_key_field="category"
    )
    ```

### Filtering with WHERE Clause

Only load features matching criteria:

```python
result = loader.load_file(
    file_path=r"C:\data\geodatabase.gdb\parcels",
    partition_key_field="zone_type",
    where_clause="zone_type = 'residential' AND value > 100000"
)
```

### Spatial Reference Conversion

Automatically reproject features during load:

```python
# Load features and convert to WGS84
result = loader.load_file(
    file_path=r"C:\data\geodatabase.gdb\state_plane_features",
    partition_key_field="category",
    output_sr=4326  # EPSG:4326 = WGS84
)

# Or use Web Mercator
result = loader.load_file(
    file_path=r"C:\data\geodatabase.gdb\features",
    partition_key_field="category",
    output_sr=3857  # EPSG:3857 = Web Mercator
)
```

### Field Mapping

Rename fields from the source feature class:

```python
field_mapping = {
    "FACILITY_NAME": "name",
    "FACILITY_TYPE": "category",
    "PARCEL_ID": "parcel_number"
}

result = loader.load_file(
    file_path=r"C:\data\geodatabase.gdb\facilities",
    partition_key_field="category",
    field_mapping=field_mapping
)
```

### Complete Example

```python
import os
from geoservice_on_azure import FeatureClassLoader

# Verify arcpy availability
if not FeatureClassLoader.is_available():
    print("ERROR: arcpy not available")
    print("Run this script from ArcGIS Pro Python environment:")
    print('  "C:\\Program Files\\ArcGIS\\Pro\\bin\\Python\\envs\\arcgispro-py3\\python.exe" script.py')
    exit(1)

# Initialize
loader = FeatureClassLoader(
    cosmos_endpoint=os.environ["COSMOS_ENDPOINT"],
    cosmos_key=os.environ["COSMOS_KEY"],
    database_name="facilities_db",
    container_name="facilities",
    batch_size=100
)

# Load with all options
result = loader.load_file(
    file_path=r"C:\data\CityData.gdb\PublicFacilities",
    partition_key_field="facility_type",
    object_id_field="OBJECTID",
    layer_id_value="public_facilities",
    where_clause="status = 'Active'",
    field_mapping={
        "FACILITY_NAME": "name",
        "FACILITY_TYPE": "facility_type",
        "ADDRESS": "street_address"
    },
    output_sr=4326
)

print(f"✓ Successfully loaded {result['success_count']} facilities")
if result['error_count'] > 0:
    print(f"✗ Failed to load {result['error_count']} facilities")
    for error in result['errors'][:5]:
        print(f"  - {error}")
```

## Error Handling

All loaders return detailed results:

```python
result = loader.load_file(
    file_path="data/features.geojson",
    partition_key_field="category"
)

# Check results
if result['error_count'] == 0:
    print(f"✓ All {result['success_count']} features loaded successfully")
else:
    print(f"✓ Loaded {result['success_count']} features")
    print(f"✗ Failed to load {result['error_count']} features")
    
    # Examine errors
    for error in result['errors']:
        print(f"  Error: {error}")
```

### Common Errors

**Partition key not found**:
```python
try:
    result = loader.load_file(
        file_path="data/features.geojson",
        partition_key_field="category"  # Field doesn't exist
    )
except Exception as e:
    print(f"Error: {e}")
    # Error: Partition key field 'category' not found in data.
    # Available fields: ['name', 'type', 'rating']
```

**File not found**:
```python
from geoservice_on_azure.data_loaders import DataLoaderError

try:
    result = loader.load_file(
        file_path="data/missing.geojson",
        partition_key_field="category"
    )
except DataLoaderError as e:
    print(f"Loader error: {e}")
```

## Best Practices

### Partition Key Selection

Choose a partition key with high cardinality:

```python
# ✓ Good: High cardinality
partition_key_field="category"  # 50+ unique values

# ✓ Good: Composite key
partition_key_field="region_code"  # Many regions

# ✗ Poor: Low cardinality
partition_key_field="active"  # Only true/false

# ✗ Poor: Too granular
partition_key_field="OBJECTID"  # Unique per feature
```

### Batch Size Optimization

Adjust based on feature size and network:

```python
# Simple point features with few attributes
batch_size=500

# Complex polygons or many attributes
batch_size=50

# Very large features (multi-GB datasets)
batch_size=10
```

### Memory Management

For very large datasets, consider loading in chunks:

```python
import pandas as pd
from pathlib import Path

def load_large_dataset(file_path: str, chunk_size: int = 10000):
    """Load very large GeoParquet file in chunks."""
    
    total_success = 0
    total_errors = 0
    
    # Read parquet in chunks
    parquet_file = pq.ParquetFile(file_path)
    
    for batch in parquet_file.iter_batches(batch_size=chunk_size):
        # Convert batch to GeoDataFrame
        gdf = gpd.GeoDataFrame(batch.to_pandas())
        
        # Process this chunk
        # ... (implement chunked loading logic)
        
        total_success += result['success_count']
        total_errors += result['error_count']
    
    return {'success_count': total_success, 'error_count': total_errors}
```

### Logging

Enable detailed logging for troubleshooting:

```python
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

# Now loader operations will log progress
loader = GeoParquetLoader(...)
result = loader.load_file(...)
```

### Field Name Conventions

Use consistent naming:

```python
field_mapping = {
    # Convert to snake_case
    "FacilityName": "facility_name",
    "FacilityType": "facility_type",
    
    # Standardize abbreviations
    "Addr": "address",
    "Num": "number",
    
    # Use descriptive names
    "Cat": "category",
    "Val": "value"
}
```

### Validation Before Loading

Validate data before loading to Cosmos DB:

```python
import geopandas as gpd

# Read and validate
gdf = gpd.read_parquet("data/features.parquet")

# Check required fields
required_fields = ['name', 'category', 'geometry']
missing = set(required_fields) - set(gdf.columns)
if missing:
    print(f"Missing required fields: {missing}")
    exit(1)

# Check for invalid geometries
invalid = ~gdf.geometry.is_valid
if invalid.any():
    print(f"Found {invalid.sum()} invalid geometries")
    gdf = gdf[~invalid]  # Filter out invalid

# Check coordinate system
if gdf.crs is None:
    print("Warning: No CRS defined, assuming EPSG:4326")
    gdf = gdf.set_crs(epsg=4326)

# Now load
loader = GeoParquetLoader(...)
result = loader.load_file(...)
```

## Complete Workflow Example

```python
"""
Complete data loading workflow with error handling and validation.
"""

import os
import logging
from pathlib import Path
from geoservice_on_azure import GeoParquetLoader, DataLoaderError

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def load_poi_data(
    file_path: str,
    cosmos_endpoint: str,
    cosmos_key: str
) -> dict:
    """
    Load POI data from GeoParquet into Cosmos DB.
    
    Args:
        file_path: Path to GeoParquet file
        cosmos_endpoint: Cosmos DB endpoint
        cosmos_key: Cosmos DB key
    
    Returns:
        dict: Results with success/error counts
    """
    # Validate file exists
    file_path = Path(file_path)
    if not file_path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")
    
    logger.info(f"Starting data load from {file_path}")
    
    try:
        # Initialize loader
        loader = GeoParquetLoader(
            cosmos_endpoint=cosmos_endpoint,
            cosmos_key=cosmos_key,
            database_name="poi_database",
            container_name="poi_container",
            batch_size=100
        )
        
        # Define field mapping
        field_mapping = {
            "name": "poi_name",
            "type": "category",
            "rating": "user_rating",
            "reviews": "review_count",
            "address": "street_address"
        }
        
        # Load data
        result = loader.load_file(
            file_path=str(file_path),
            partition_key_field="category",
            object_id_field="OBJECTID",
            layer_id_value="points_of_interest",
            field_mapping=field_mapping
        )
        
        # Log results
        logger.info(f"Load complete:")
        logger.info(f"  Success: {result['success_count']} features")
        logger.info(f"  Errors: {result['error_count']} features")
        
        if result['errors']:
            logger.warning("Errors encountered:")
            for error in result['errors'][:10]:  # Show first 10
                logger.warning(f"  - {error}")
        
        return result
        
    except DataLoaderError as e:
        logger.error(f"Data loader error: {e}")
        raise
    except Exception as e:
        logger.error(f"Unexpected error: {e}")
        raise

if __name__ == "__main__":
    # Get credentials from environment
    endpoint = os.environ.get("COSMOS_ENDPOINT")
    key = os.environ.get("COSMOS_KEY")
    
    if not endpoint or not key:
        print("ERROR: Set COSMOS_ENDPOINT and COSMOS_KEY environment variables")
        exit(1)
    
    # Load data
    result = load_poi_data(
        file_path="data/points_of_interest.parquet",
        cosmos_endpoint=endpoint,
        cosmos_key=key
    )
    
    # Check success
    if result['error_count'] == 0:
        print(f"✓ Successfully loaded all {result['success_count']} features")
    else:
        print(f"⚠ Loaded {result['success_count']} with {result['error_count']} errors")
```

## Performance Tips

### 1. Batch Size Tuning

Test different batch sizes for your data:

```python
import time

for batch_size in [50, 100, 200, 500]:
    loader = GeoJSONLoader(
        cosmos_endpoint=endpoint,
        cosmos_key=key,
        database_name="test_db",
        container_name="test_container",
        batch_size=batch_size
    )
    
    start = time.time()
    result = loader.load_file("data/features.geojson", "category")
    duration = time.time() - start
    
    print(f"Batch size {batch_size}: {duration:.2f}s")
```

### 2. Cosmos DB Throughput

Temporarily increase RU/s for bulk loading:

```bash
# Increase throughput before loading
az cosmosdb sql container throughput update \
    --account-name my-account \
    --database-name poi_database \
    --name poi_container \
    --throughput 10000

# Load data (faster with more RUs)
python load_data.py

# Reduce throughput after loading
az cosmosdb sql container throughput update \
    --account-name my-account \
    --database-name poi_database \
    --name poi_container \
    --throughput 400
```

### 3. Parallel Loading

Load multiple files in parallel:

```python
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

def load_file_wrapper(file_path: Path) -> dict:
    """Load a single file."""
    loader = GeoParquetLoader(
        cosmos_endpoint=endpoint,
        cosmos_key=key,
        database_name="poi_database",
        container_name="poi_container"
    )
    return loader.load_file(str(file_path), "category")

# Get all parquet files
files = list(Path("data").glob("*.parquet"))

# Load in parallel
with ThreadPoolExecutor(max_workers=4) as executor:
    results = list(executor.map(load_file_wrapper, files))

# Aggregate results
total_success = sum(r['success_count'] for r in results)
total_errors = sum(r['error_count'] for r in results)

print(f"Total: {total_success} succeeded, {total_errors} failed")
```

## Troubleshooting

### geopandas Not Available

```
DataLoaderError: GeoParquet loader requires geopandas and pyarrow
```

**Solution**:
```bash
pip install geopandas pyarrow
# or
pip install -e ".[loaders]"
```

### arcpy Not Available

```
DataLoaderError: FeatureClassLoader requires arcpy
```

**Solution**: Use ArcGIS Pro Python environment:
```bash
"C:\Program Files\ArcGIS\Pro\bin\Python\envs\arcgispro-py3\python.exe" script.py
# or launch the ArcGIS Pro Python Command Prompt and run your script there
```

### Partition Key Not Found

```
DataLoaderError: Partition key field 'category' not found in data
```

**Solution**: Check field names in source data or use field mapping:
```python
field_mapping = {"type": "category"}  # Map "type" to "category"
```

### Request Too Large

```
Error: Request entity too large
```

**Solution**: Reduce batch size:
```python
loader = GeoParquetLoader(..., batch_size=25)  # Smaller batches
```

### Rate Limiting

```
Error: Request rate too large (429)
```

**Solution**: The loader automatically retries with exponential backoff. To prevent this, reduce batch size or increase Cosmos DB RU/s.

## Next Steps

- [Configuration Guide](deployment.md#configuration-file) - Set up feature service configuration
- [Deployment Guide](deployment.md) - Deploy feature service to Azure
- [API Reference](api.md) - Detailed API documentation
- [Quick Reference](quick_reference.md) - Common patterns and examples
