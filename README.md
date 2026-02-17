# Geoservice on Azure

<!--start-->
Build GeoServices REST API-compliant feature services using Azure Functions (Python) and Cosmos DB.

## Overview

This package provides a complete framework for creating feature services that:

- ✅ **Comply with GeoServices REST specification** - Full compatibility with ArcGIS and other GIS clients
- ✅ **Azure Cosmos DB backend** - Scalable NoSQL storage with optimized partitioning for geospatial data
- ✅ **Serverless deployment** - Deploy as Azure Functions for automatic scaling and cost efficiency
- ✅ **Configuration-driven** - Define entire service through simple YAML files
- ✅ **Full CRUD operations** - Create, Read, Update, and Delete features with rich query capabilities
- ✅ **Production-ready** - Includes validation, error handling, and best practices

## Quick Start


### 1. Installation

Install the core package (minimal dependencies):

```bash
pip install -e .
```

For Azure Functions deployment:

```bash
pip install -e ".[functions]"
```

For data loading utilities (GeoParquet/GeoJSON support):

```bash
pip install -e ".[loaders]"
```

For development (all dev tools, docs, and test dependencies):

```bash
pip install -e ".[dev]"
```

**ArcPy/FeatureClassLoader support:**

ArcPy is only available in Esri's proprietary Python environments (e.g., ArcGIS Pro). To use ArcPy-dependent features (such as `FeatureClassLoader`), install this package inside an ArcGIS Pro Python environment. ArcPy cannot be installed via pip or conda-forge.

```bash
# In ArcGIS Pro Python prompt:
pip install -e .
```

!!! note
    ArcPy is not pip-installable. See the Data Loading Guide for details.

### 2. Create Configuration

Create `config/my_service.yml`:

```yaml
service:
    name: MyFeatureService
    description: A feature service for managing geospatial data
    max_record_count: 2000

cosmos:
    database_name: geospatial_data
    container_name: features
    partition_key_path: /layer_id

geometry:
    geometry_type: esriGeometryPoint
    spatial_reference: 4326

fields:
    object_id_field:
        name: OBJECTID
        type: esriFieldTypeOID
        alias: Object ID
        nullable: false
    additional_fields:
        - name: layer_id
          type: esriFieldTypeString
          alias: Layer ID
          nullable: false

capabilities:
    query: true
    create: true
    update: true
    delete: true
```

### 3. Set Credentials

```bash
export COSMOS_ENDPOINT="https://your-account.documents.azure.com:443/"
export COSMOS_KEY="your-primary-key-here"
```

### 4. Use the Service

``` python
from geoservice_on_azure import FeatureService

# Initialize from configuration
service = FeatureService.from_config_file("config/my_service.yml")

# Query features
results = service.query(where="population > 100000", max_records=50)

# Create features
new_features = [{
    "geometry": {"type": "Point", "coordinates": [-122.33, 47.61]},
    "attributes": {"layer_id": "cities", "name": "Seattle", "population": 753675}
}]
service.create_features(new_features)
```

### 5. Deploy to Azure Functions

Deploy a production-ready REST API:

```bash

# Deploy using the automated script
./scripts/deploy_feature_service.sh \
    --name my-feature-service \
    --resource-group my-rg \
    --config config/my_service.yml

# Test the deployed service
curl "https://my-feature-service.azurewebsites.net/api/FeatureServer/0?code=YOUR_KEY"
```

The `functions/` directory contains a complete Azure Functions implementation using Python v2 programming model. See [Azure Functions Deployment Guide](docsrc/mkdocs/azure_functions_deployment.md) for details.

## Features

### Configuration-Driven Architecture

Everything needed to create a feature service is defined in a single configuration file:

- Service metadata (name, description, capabilities)
- Cosmos DB connection settings
- Geometry configuration
- Field definitions with types and aliases
- Query and operation capabilities
- Advanced options (pagination, caching, batching)

### GeoServices REST API Compliance

Implements the complete [GeoServices specification](https://geoservices.github.io/):

- **Query** - Attribute and spatial queries with pagination
- **Create** - Batch feature creation
- **Update** - Update existing features by ID or query
- **Delete** - Delete by ID or WHERE clause
- **Metadata** - Service discovery and field information

### Azure Cosmos DB Integration

Optimized for Azure Cosmos DB with:

- Connection pooling and reuse
- Partition key configuration
- Hierarchical partition keys support
- Efficient point reads and queries
- Batch operations
- Request Unit (RU) optimization

### Production Features

- **Configuration validation** - Catch errors before deployment
- **Comprehensive documentation** - Google-style docstrings with examples
- **Type hints** - Full type safety throughout
- **Error handling** - Graceful error handling with detailed logging
- **Best practices** - Follows Azure Cosmos DB and Python conventions

## Documentation

- **[Feature Service Guide](docsrc/mkdocs/feature_service_guide.md)** - Complete implementation guide
- **[Configuration Reference](config/feature_service_example.yml)** - Fully documented example configuration
- **[Azure Functions Deployment](docsrc/mkdocs/azure_functions_deployment.md)** - Deploy to production
- **[Functions Directory](functions/README.md)** - Python v2 Functions implementation
- **[Basic Usage Example](examples/basic_usage_example.py)** - Step-by-step usage demonstration
- **[Data Loading Examples](examples/load_data_example.py)** - Loading data from various formats

## Architecture

```mermaid
graph TD
    A["GIS Clients<br/>(ArcGIS, QGIS, Web Apps)"]
    B["Azure Functions<br/>(Serverless compute)"]
    C["FeatureService<br/>(This package)"]
    D["Cosmos DB<br/>(Geospatial data storage)"]
    
    A -->|GeoServices REST API| B
    B --> C
    C --> D
```

## Examples

### Query Features

```python
# Attribute query
results = service.query(
    where="population > 100000 AND state = 'Washington'",
    out_fields="name,population",
    max_records=50
)

# Count only
count = service.get_feature_count("status = 'active'")

# Pagination
page1 = service.query(max_records=100, result_offset=0)
page2 = service.query(max_records=100, result_offset=100)
```

### Create Features

```python
features = [
    {
        "geometry": {"type": "Point", "coordinates": [-122.33, 47.61]},
        "attributes": {
            "layer_id": "cities",
            "name": "Seattle",
            "population": 753675
        }
    }
]
result = service.create_features(features)
```

### Update Features

```python
updates = [{
    "attributes": {
        "OBJECTID": "feature-123",
        "layer_id": "cities",
        "population": 755078
    }
}]
result = service.update_features(updates)
```

### Load Data from Various Formats

```python
from geoservice_on_azure import GeoParquetLoader, GeoJSONLoader, FeatureClassLoader

# Load from GeoParquet
loader = GeoParquetLoader(
    cosmos_endpoint=COSMOS_ENDPOINT,
    cosmos_key=COSMOS_KEY,
    database_name="poi_database",
    container_name="poi_container"
)
result = loader.load_file(
    file_path="data/features.parquet",
    partition_key_field="category"
)

# Load from GeoJSON
loader = GeoJSONLoader(COSMOS_ENDPOINT, COSMOS_KEY, "poi_database", "poi_container")
result = loader.load_file("data/features.geojson", partition_key_field="category")


# Load from Feature Class (requires ArcPy, only in Esri Python environments)
if FeatureClassLoader.is_available():
    loader = FeatureClassLoader(COSMOS_ENDPOINT, COSMOS_KEY, "poi_database", "poi_container")
    result = loader.load_file(
        file_path=r"C:\data\geodatabase.gdb\points",
        partition_key_field="category"
    )
else:
    print("ArcPy not available. Run in ArcGIS Pro Python environment.")
```

### Validate Configuration

```python
from geoservice_on_azure import validate_config_file, print_validation_report

is_valid, errors = validate_config_file("config/my_service.yml")
print_validation_report(is_valid, errors)
```

## Getting Started

1. Clone this repository
2. Create an environment: `make env` (or use your preferred Python environment)
3. Install dependencies as needed (see Installation above)
4. Copy and configure `config/feature_service_example.yml`
5. Set Cosmos DB credentials (environment variables or secrets.yml)
6. Run the example: `python examples/basic_usage_example.py`
7. Read the [Feature Service Guide](docsrc/mkdocs/feature_service_guide.md)
<!--end-->


## ArcPy and Esri Environments

Some advanced data loading features (such as loading from ArcGIS Feature Classes) require ArcPy, which is only available in Esri's proprietary Python environments (e.g., ArcGIS Pro). ArcPy cannot be installed via pip or conda-forge. If you need to use these features:

- Install this package in the ArcGIS Pro Python environment.
- Use `FeatureClassLoader.is_available()` to check for ArcPy support at runtime.
- All other features (GeoParquet, GeoJSON, Azure Functions, Cosmos DB) work in any standard Python 3.9+ environment.

## Contributing

Contributions welcome! Please ensure code follows the standards in [AGENTS.md](AGENTS.md).

## License

Apache 2.0

<p><small>Project based on the <a target="_blank" href="https://github.com/knu2xs/cookiecutter-geoai">cookiecutter 
GeoAI project template</a>. This template, in turn, is simply an extension and light modification of the 
<a target="_blank" href="https://drivendata.github.io/cookiecutter-data-science/">cookiecutter data science project 
template</a>. #cookiecutterdatascience</small></p>
