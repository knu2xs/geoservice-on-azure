# Feature Service Quick Reference

## Basic Usage

```python
from geoservice_on_azure import FeatureService

# Initialize
service = FeatureService.from_config_file("config/service.yml")

# Get metadata
metadata = service.get_service_metadata()

# Query all
results = service.query()

# Query with WHERE
results = service.query(where="population > 100000")

# Count
count = service.get_feature_count("status = 'active'")

# Create
features = [{
    "geometry": {"type": "Point", "coordinates": [-122.33, 47.61]},
    "attributes": {"layer_id": "cities", "name": "Seattle"}
}]
service.create_features(features)

# Update
service.update_features([{
    "attributes": {"OBJECTID": "id", "layer_id": "cities", "population": 755078}
}])

# Delete
service.delete_features(object_ids=["id1", "id2"])
service.delete_features(where="status = 'archived'")
```

## Installation Notes

- For core functionality: `pip install -e .`
- For Azure Functions: `pip install -e ".[functions]"`
- For GeoParquet/GeoJSON loading: `pip install -e ".[loaders]"`
- For development: `pip install -e ".[dev]"`
- **For ArcPy/FeatureClassLoader support:** Install in ArcGIS Pro Python environment. ArcPy is not pip-installable.

```bash
# In ArcGIS Pro Python prompt:
pip install -e .
```

!!! note
    ArcPy is only available in Esri's proprietary Python environments. Use `FeatureClassLoader.is_available()` to check for support.

## Configuration Template

```ini
[service]
name = ServiceName
description = Service description
max_record_count = 2000

[cosmos]
database_name = db_name
container_name = container_name
partition_key_path = /layer_id

[geometry]
geometry_type = esriGeometryPoint
spatial_reference = 4326

[fields]
object_id_field = OBJECTID
object_id_field_config = esriFieldTypeOID,Object ID,false
layer_id_field = layer_id
layer_id_field_config = esriFieldTypeString,Layer ID,false

[capabilities]
query = true
create = true
update = true
delete = true
```

## Environment Variables

```bash
export COSMOS_ENDPOINT="https://account.documents.azure.com:443/"
export COSMOS_KEY="your-key"
```

## Query Parameters

| Parameter | Type | Description |
|-----------|------|-------------|
| `where` | str | SQL WHERE clause |
| `out_fields` | str | Comma-separated field list or * |
| `return_geometry` | bool | Include geometry in results |
| `max_records` | int | Maximum records to return |
| `result_offset` | int | Skip N records (pagination) |
| `return_count_only` | bool | Return only count |
| `order_by_fields` | str | Sort by fields |

## Field Types

- `esriFieldTypeOID` - Object ID
- `esriFieldTypeGlobalID` - Global ID
- `esriFieldTypeString` - Text
- `esriFieldTypeInteger` - Integer
- `esriFieldTypeDouble` - Double precision
- `esriFieldTypeDate` - Date/time

## Geometry Types

- `esriGeometryPoint` - Point
- `esriGeometryMultipoint` - Multipoint
- `esriGeometryPolyline` - Line
- `esriGeometryPolygon` - Polygon

## Common Spatial References

- `4326` - WGS 84 (GPS coordinates)
- `3857` - Web Mercator (web maps)
- `102100` - Web Mercator (ArcGIS)

## Azure Functions Routes

```
GET  /api/FeatureServer/0              -> Service metadata
GET  /api/FeatureServer/0/query        -> Query features
POST /api/FeatureServer/0/addFeatures  -> Create features
POST /api/FeatureServer/0/updateFeatures -> Update features
POST /api/FeatureServer/0/deleteFeatures -> Delete features
```

## Validation

```python
from geoservice_on_azure import validate_config_file, print_validation_report

is_valid, errors = validate_config_file("config/service.yml")
print_validation_report(is_valid, errors)
```

## Common Patterns

### Pagination

```python
page_size = 100
offset = 0
while True:
    results = service.query(max_records=page_size, result_offset=offset)
    features = results['features']
    if not features:
        break
    # Process features
    offset += page_size
```

### Batch Creation

```python
batch_size = 100
for i in range(0, len(all_features), batch_size):
    batch = all_features[i:i + batch_size]
    service.create_features(batch)
```

### Error Handling

```python
try:
    results = service.query(where="invalid SQL")
except Exception as e:
    print(f"Query failed: {e}")
```

## Deployment to Azure Functions

### Prerequisites

- Azure CLI installed and authenticated (`az login`)
- Azure Functions Core Tools installed
- Valid feature service configuration file
- Azure Cosmos DB credentials

### Linux/macOS Deployment

```bash
# Basic deployment
./scripts/deploy_feature_service.sh \
    --name myfeatureservice \
    --config config/my_service.ini

# Full deployment with all options
./scripts/deploy_feature_service.sh \
    --name myfeatureservice \
    --resource-group my-rg \
    --location westus2 \
    --config config/my_service.ini \
    --cosmos-endpoint "https://account.documents.azure.com:443/" \
    --cosmos-key "your-primary-key"

# Using environment variables for credentials
export COSMOS_ENDPOINT="https://account.documents.azure.com:443/"
export COSMOS_KEY="your-key"
./scripts/deploy_feature_service.sh \
    --name myfeatureservice \
    --config config/my_service.ini
```

### Windows Deployment

```powershell
# Basic deployment
.\scripts\deploy_feature_service.ps1 `
    -Name myfeatureservice `
    -Config config\my_service.ini

# Full deployment with all options
.\scripts\deploy_feature_service.ps1 `
    -Name myfeatureservice `
    -ResourceGroup my-rg `
    -Location westus2 `
    -Config config\my_service.ini `
    -CosmosEndpoint "https://account.documents.azure.com:443/" `
    -CosmosKey "your-primary-key"

# Using environment variables for credentials
$env:COSMOS_ENDPOINT = "https://account.documents.azure.com:443/"
$env:COSMOS_KEY = "your-key"
.\scripts\deploy_feature_service.ps1 `
    -Name myfeatureservice `
    -Config config\my_service.ini

# Deploy with Azure API Management
.\scripts\deploy_feature_service.ps1 `
    -Name myfeatureservice `
    -Config config\my_service.ini `
    -EnableApim `
    -ApimPublisherEmail "admin@example.com" `
    -ApimPublisherName "My Company"
```

### Deployment Options

| Option | Description | Default |
|--------|-------------|---------|
| `-n, --name` / `-Name` | Function app name (required) | - |
| `-g, --resource-group` / `-ResourceGroup` | Resource group name | feature-service-rg |
| `-l, --location` / `-Location` | Azure region | eastus |
| `-c, --config` / `-Config` | Path to config file (required) | - |
| `-e, --cosmos-endpoint` / `-CosmosEndpoint` | Cosmos DB endpoint URL | From env |
| `-k, --cosmos-key` / `-CosmosKey` | Cosmos DB primary key | From env |
| `--runtime-version` / `-RuntimeVersion` | Python runtime version | 3.11 |
| `--skip-resources` / `-SkipResources` | Skip resource creation | false |
| `--enable-apim` / `-EnableApim` | Enable API Management | false |
| `--apim-sku` / `-ApimSku` | API Management SKU | Consumption |
| `--apim-publisher-email` / `-ApimPublisherEmail` | Publisher email (required with APIM) | - |
| `--apim-publisher-name` / `-ApimPublisherName` | Publisher name (required with APIM) | - |
| `--apim-rate-limit` / `-ApimRateLimit` | Rate limit calls/minute (0=disabled) | 10000 |

### What the Script Does

1. Validates prerequisites (Azure CLI, Function Tools)
2. Creates Azure resource group
3. Creates storage account for function app
4. Creates function app with Python runtime
5. Configures environment variables (Cosmos DB credentials)
6. Creates function endpoints (query, add, update, delete)
7. Deploys function code
8. (Optional) Creates Azure API Management instance
9. (Optional) Imports APIs into APIM with policies
10. Provides access URLs and testing instructions

### API Management Benefits

When enabled, Azure API Management provides:

- **Rate Limiting**: Prevent API abuse with configurable quotas
- **Authentication**: Subscription keys for API access
- **CORS**: Automatic CORS handling
- **Analytics**: Built-in API usage analytics
- **Documentation**: Auto-generated API documentation
- **Versioning**: API version management
- **Caching**: Response caching for improved performance

### Update Existing Deployment

```bash
# Linux/macOS
./scripts/deploy_feature_service.sh \
    --name my-geo-service \
    --config config/my_service.ini \
    --skip-resources

# Windows
.\scripts\deploy_feature_service.ps1 `
    -Name my-geo-service `
    -Config config\my_service.ini `
    -SkipResources
```

## Tips

- Always provide partition key in queries when possible
- Use pagination for large result sets
- Validate configuration before deployment
- Monitor Cosmos DB Request Units (RUs)
- Keep documents under 2 MB
- Choose partition keys with high cardinality
- Use environment variables for credentials
- Enable Application Insights for monitoring
- Function app names must be globally unique
- Test locally before deploying to Azure
- Use APIM Consumption tier for cost-effective API gateway
- APIM Standard/Premium tiers take 30-45 minutes to provision
