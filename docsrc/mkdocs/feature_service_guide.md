# Feature Service Implementation Guide

This guide explains how to create and deploy GeoServices-compliant feature services backed by Azure Cosmos DB using the `geoservice-on-azure` package.

## Overview

The `geoservice-on-azure` package provides a complete framework for building feature services that:

- ✅ Comply with the [GeoServices REST specification](https://geoservices.github.io/)
- ✅ Store geospatial data in Azure Cosmos DB with optimized partitioning
- ✅ Deploy as serverless Azure Functions
- ✅ Support full CRUD operations (Create, Read, Update, Delete)
- ✅ Handle spatial and attribute queries
- ✅ Provide pagination and result ordering
- ✅ Configure entirely through YAML files

## Quick Start

### 1. Create a Configuration File

Create a feature service configuration file (e.g., `config/my_service.yml`):

```yaml
service:
    name: CityPointsService
    description: Feature service for city locations and attributes
    copyright_text: "Copyright (c) 2026"
    max_record_count: 2000
    supported_query_formats:
        - JSON
        - GeoJSON

cosmos:
    database_name: geospatial_data
    container_name: city_features
    partition_key_path: /layer_id

geometry:
    geometry_field: geometry
    geometry_type: esriGeometryPoint
    spatial_reference: 4326

fields:
    object_id_field:
        name: OBJECTID
        type: esriFieldTypeOID
        alias: Object ID
        nullable: false
    global_id_field:
        name: GlobalID
        type: esriFieldTypeGlobalID
        alias: Global ID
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

advanced:
    max_batch_size: 100
    default_page_size: 1000
    cache_max_age: 0
```

### 2. Set Up Credentials

Create `config/secrets.yml` (or use environment variables):

```yaml
cosmos:
    endpoint: https://your-account.documents.azure.com:443/
    key: your-primary-key-here
```

**Important:** Never commit secrets.yml to version control! Add it to `.gitignore`.

Alternatively, set environment variables:
```bash
export COSMOS_ENDPOINT="https://your-account.documents.azure.com:443/"
export COSMOS_KEY="your-primary-key-here"
```

### 3. Use the Feature Service

#### Python Script Example

```python
from geoservice_on_azure import FeatureService

# Initialize from configuration file
service = FeatureService.from_config_file("config/my_service.yml")

# Get service metadata
metadata = service.get_service_metadata()
print(f"Service: {metadata['name']}")
print(f"Capabilities: {metadata['capabilities']}")

# Query features
results = service.query(
    where="population > 100000",
    out_fields="name,population,state",
    max_records=50
)
print(f"Found {len(results['features'])} features")

# Create new features
new_features = [
    {
        "geometry": {"type": "Point", "coordinates": [-122.33, 47.61]},
        "attributes": {
            "layer_id": "cities",
            "name": "Seattle",
            "population": 753675,
            "state": "Washington"
        }
    },
    {
        "geometry": {"type": "Point", "coordinates": [-122.68, 45.52]},
        "attributes": {
            "layer_id": "cities",
            "name": "Portland",
            "population": 652503,
            "state": "Oregon"
        }
    }
]
result = service.create_features(new_features)
print(f"Created {len(result['addResults'])} features")

# Update features
updates = [
    {
        "attributes": {
            "OBJECTID": "feature-id-here",
            "layer_id": "cities",
            "population": 755078
        }
    }
]
result = service.update_features(updates)

# Delete features
result = service.delete_features(where="status = 'archived'")
```

## Azure Functions Deployment

### 1. Create Azure Function Project

```bash
# Install Azure Functions Core Tools
brew install azure-functions-core-tools@4  # macOS

# Create function app
func init MyFeatureServiceApp --python
cd MyFeatureServiceApp
```

### 2. Create Function Endpoints

Create individual functions for each endpoint:

```bash
func new --name QueryFunction --template "HTTP trigger"
func new --name AddFeaturesFunction --template "HTTP trigger"
func new --name UpdateFeaturesFunction --template "HTTP trigger"
func new --name DeleteFeaturesFunction --template "HTTP trigger"
```

### 3. Implement Handlers

Use the example handlers from `examples/azure_function_handlers.py`:

```python
# QueryFunction/__init__.py
import azure.functions as func
from geoservice_on_azure import FeatureService

def main(req: func.HttpRequest) -> func.HttpResponse:
    service = FeatureService.from_config_file(\"config/feature_service.yml\")
    
    # Parse query parameters
    where = req.params.get("where", "1=1")
    max_records = int(req.params.get("maxRecordCount", "1000"))
    
    # Execute query
    results = service.query(where=where, max_records=max_records)
    
    return func.HttpResponse(
        body=json.dumps(results),
        mimetype="application/json"
    )
```

### 4. Configure Function Bindings

Update `function.json` for each function:

```json
{
  "scriptFile": "__init__.py",
  "bindings": [
    {
      "authLevel": "function",
      "type": "httpTrigger",
      "direction": "in",
      "name": "req",
      "methods": ["get", "post"],
      "route": "FeatureServer/0/query"
    },
    {
      "type": "http",
      "direction": "out",
      "name": "$return"
    }
  ]
}
```

### 5. Deploy to Azure

```bash
# Login to Azure
az login

# Create resource group
az group create --name MyFeatureServiceRG --location eastus

# Create storage account
az storage account create \
    --name myfeatureservicestorage \
    --resource-group MyFeatureServiceRG \
    --location eastus

# Create function app
az functionapp create \
    --resource-group MyFeatureServiceRG \
    --consumption-plan-location eastus \
    --runtime python \
    --runtime-version 3.11 \
    --functions-version 4 \
    --name myfeatureserviceapp \
    --storage-account myfeatureservicestorage

# Set environment variables
az functionapp config appsettings set \
    --name myfeatureserviceapp \
    --resource-group MyFeatureServiceRG \
    --settings \
        COSMOS_ENDPOINT="https://your-account.documents.azure.com:443/" \
        COSMOS_KEY="your-key-here"

# Deploy functions
func azure functionapp publish myfeatureserviceapp
```

## Configuration Reference

### Service Section

| Option | Type | Required | Description |
|--------|------|----------|-------------|
| `name` | string | Yes | Service name |
| `description` | string | Yes | Service description |
| `copyright_text` | string | No | Copyright information |
| `max_record_count` | int | No | Maximum records per query (default: 2000) |
| `supported_query_formats` | string | No | Comma-separated formats (default: JSON,GeoJSON) |

### Cosmos Section

| Option | Type | Required | Description |
|--------|------|----------|-------------|
| `database_name` | string | Yes | Cosmos DB database name |
| `container_name` | string | Yes | Cosmos DB container name |
| `partition_key_path` | string | No | Partition key path (default: /layer_id) |
| `hierarchical_partition_keys` | string | No | Comma-separated hierarchical keys |

### Geometry Section

| Option | Type | Required | Description |
|--------|------|----------|-------------|
| `geometry_field` | string | No | Geometry field name (default: geometry) |
| `geometry_type` | string | No | Geometry type (default: esriGeometryPoint) |
| `spatial_reference` | int | No | WKID (default: 4326) |
| `enable_spatial_index` | bool | No | Enable spatial indexing (default: true) |

Valid geometry types:
- `esriGeometryPoint`
- `esriGeometryMultipoint`
- `esriGeometryPolyline`
- `esriGeometryPolygon`
- `esriGeometryEnvelope`

### Fields Section

Define fields with pattern: `{field_name}_field` and `{field_name}_field_config`

Configuration format: `field_type,alias,nullable`

Example:
```ini
city_name_field = name
city_name_field_config = esriFieldTypeString,City Name,false
```

Valid field types:
- `esriFieldTypeOID`
- `esriFieldTypeGlobalID`
- `esriFieldTypeString`
- `esriFieldTypeInteger`
- `esriFieldTypeDouble`
- `esriFieldTypeDate`

### Capabilities Section

| Option | Type | Default | Description |
|--------|------|---------|-------------|
| `query` | bool | true | Enable query operations |
| `create` | bool | true | Enable feature creation |
| `update` | bool | true | Enable feature updates |
| `delete` | bool | true | Enable feature deletion |
| `sync` | bool | false | Enable sync operations |
| `extract` | bool | false | Enable data extraction |

### Advanced Section

| Option | Type | Default | Description |
|--------|------|---------|-------------|
| `enable_z_values` | bool | false | Support Z coordinates |
| `enable_m_values` | bool | false | Support M values |
| `has_attachments` | bool | false | Support attachments |
| `max_batch_size` | int | 100 | Maximum features per batch |
| `default_page_size` | int | 1000 | Default pagination size |
| `cache_max_age` | int | 0 | Cache control (seconds) |

## Configuration Validation

Validate configuration before deployment:

```python
from geoservice_on_azure import validate_config_file, print_validation_report
from pathlib import Path

config_path = Path("config/my_service.yml")
secrets_path = Path("config/secrets.yml")

is_valid, errors = validate_config_file(config_path, secrets_path)
print_validation_report(is_valid, errors)
```

## API Endpoints

When deployed as Azure Functions, the feature service exposes these endpoints:

### Service Metadata
```
GET /api/FeatureServer/0
```

Returns service metadata including capabilities, fields, and spatial reference.

### Query Features
```
GET/POST /api/FeatureServer/0/query
```

Parameters:
- `where`: SQL WHERE clause (e.g., `population > 100000`)
- `outFields`: Comma-separated field names or `*`
- `returnGeometry`: `true` or `false`
- `maxRecordCount`: Maximum records to return
- `resultOffset`: Number of records to skip
- `returnCountOnly`: Return only count, not features
- `orderByFields`: Field names for sorting

### Add Features
```
POST /api/FeatureServer/0/addFeatures
```

Request body:
```json
{
  "features": [
    {
      "geometry": {"type": "Point", "coordinates": [-122.33, 47.61]},
      "attributes": {
        "layer_id": "cities",
        "name": "Seattle",
        "population": 753675
      }
    }
  ]
}
```

### Update Features
```
POST /api/FeatureServer/0/updateFeatures
```

Request body:
```json
{
  "features": [
    {
      "attributes": {
        "OBJECTID": "feature-id",
        "layer_id": "cities",
        "population": 755078
      }
    }
  ]
}
```

### Delete Features
```
POST /api/FeatureServer/0/deleteFeatures
```

Parameters:
- `objectIds`: Comma-separated feature IDs
- `where`: SQL WHERE clause

## Best Practices

### 1. Partition Key Selection

Choose a partition key that:
- Has high cardinality (many unique values)
- Supports common query patterns
- Distributes data evenly

Good examples: `layer_id`, `region_id`, `user_id`
Bad examples: `status`, `country` (low cardinality)

### 2. Data Modeling

- **Embed related data** in a single document if always accessed together
- Keep documents under 2 MB limit
- Use **hierarchical partition keys** for complex scenarios

### 3. Performance Optimization

- Always provide partition key in queries when possible
- Use pagination for large result sets
- Enable spatial indexing for geometry-based queries
- Monitor Request Units (RUs) consumption

### 4. Security

- Never commit secrets to version control
- Use environment variables for credentials
- Implement authentication on Azure Functions
- Use role-based access control (RBAC)

### 5. Monitoring

- Enable Application Insights for Azure Functions
- Monitor Cosmos DB metrics (RU consumption, latency)
- Log query patterns for optimization
- Set up alerts for errors and throttling

## Troubleshooting

### Connection Issues

```python
# Test Cosmos DB connection
from geoservice_on_azure import CosmosDBClient

client = CosmosDBClient(
    endpoint=endpoint,
    key=key,
    database_name="test_db",
    container_name="test_container"
)
client.connect()
```

### Configuration Errors

Use validation to catch configuration issues:
```python
from geoservice_on_azure import validate_config_file

is_valid, errors = validate_config_file("config/service.yml")
if not is_valid:
    for error in errors:
        print(f"ERROR: {error}")
```

### Query Performance

- Provide partition key to avoid cross-partition queries
- Use appropriate indexing in Cosmos DB
- Limit result set size with `max_records`
- Consider using pagination for large datasets

## Examples

See the `examples/` directory for:
- `azure_function_handlers.py` - Complete Azure Function implementation
- `config/feature_service_example.yml` - Comprehensive configuration example

## Additional Resources

- [GeoServices REST Specification](https://geoservices.github.io/)
- [Azure Cosmos DB Best Practices](https://learn.microsoft.com/azure/cosmos-db/)
- [Azure Functions Python Guide](https://learn.microsoft.com/azure/azure-functions/functions-reference-python)
- [ArcGIS Feature Services](https://developers.arcgis.com/rest/services-reference/enterprise/feature-service.htm)

## Support

For issues or questions:
1. Check the configuration validation output
2. Review Azure Function logs in Application Insights
3. Check Cosmos DB metrics in Azure Portal
4. Review this documentation
