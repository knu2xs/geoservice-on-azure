# Configuration and Deployment Guide

This guide covers configuring and deploying feature services to Azure Functions using Azure Cosmos DB as the backend.

## Overview

The deployment process creates a complete GeoServices-compliant REST API using:

- **Azure Functions** - Serverless compute for API endpoints
- **Azure Cosmos DB** - NoSQL database for feature storage
- **Azure Storage** - Required for Azure Functions runtime
- **Azure API Management** (optional) - API gateway for advanced features

## Prerequisites

### Required Tools

Install the following tools before deployment:

=== "macOS/Linux"

    ```bash
    # Azure CLI
    brew install azure-cli
    
    # Azure Functions Core Tools
    brew tap azure/functions
    brew install azure-functions-core-tools@4
    
    # Python 3.9+
    brew install python@3.11
    ```

=== "Windows"

    ```powershell
    # Azure CLI (MSI installer)
    # Download from: https://aka.ms/installazurecliwindows
    
    # Azure Functions Core Tools
    npm install -g azure-functions-core-tools@4 --unsafe-perm true
    
    # Or use Chocolatey
    choco install azure-functions-core-tools
    
    # Python 3.9+
    # Download from: https://www.python.org/downloads/
    ```

### Azure Authentication

```bash
# Login to Azure
az login

# Set default subscription (optional)
az account set --subscription "My Subscription"

# Verify authentication
az account show
```

### Azure Cosmos DB Setup

You need an existing Cosmos DB account or create a new one:

```bash
# Create a new Cosmos DB account
az cosmosdb create \
    --name my-cosmos-account \
    --resource-group my-rg \
    --locations regionName=eastus

# Get connection details
az cosmosdb show \
    --name my-cosmos-account \
    --resource-group my-rg \
    --query documentEndpoint -o tsv

az cosmosdb keys list \
    --name my-cosmos-account \
    --resource-group my-rg \
    --query primaryMasterKey -o tsv
```

## Configuration File

Create a feature service configuration file (`.ini` format) with your service specifications.

### Basic Configuration

```ini
[service]
name = MyFeatureService
description = Points of interest for my application
max_record_count = 2000

[cosmos]
database_name = poi_database
container_name = poi_container
partition_key_path = /category

[geometry]
geometry_type = esriGeometryPoint
spatial_reference = 4326
has_z = false
has_m = false

[fields]
object_id_field = OBJECTID
object_id_field_config = esriFieldTypeOID,Object ID,false

[capabilities]
query = true
create = true
update = false
delete = false
```

### Field Definitions

Define custom fields in the `[fields]` section:

```ini
[fields]
# Required: Object ID field
object_id_field = OBJECTID
object_id_field_config = esriFieldTypeOID,Object ID,false

# Custom fields
name = esriFieldTypeString,Name,false
category = esriFieldTypeString,Category,false
rating = esriFieldTypeDouble,Rating,true
visitor_count = esriFieldTypeInteger,Visitor Count,true
opening_date = esriFieldTypeDate,Opening Date,true
is_active = esriFieldTypeString,Active Status,true
```

**Field configuration format**: `type,alias,nullable`

**Available field types**:

- `esriFieldTypeOID` - Object ID (required, one field only)
- `esriFieldTypeGlobalID` - Global unique identifier
- `esriFieldTypeString` - Text/string data
- `esriFieldTypeInteger` - 32-bit integer
- `esriFieldTypeDouble` - Double precision float
- `esriFieldTypeDate` - Date/time (ISO 8601)

### Geometry Types

Specify the geometry type for your features:

- `esriGeometryPoint` - Point locations
- `esriGeometryMultipoint` - Multiple points
- `esriGeometryPolyline` - Lines and paths
- `esriGeometryPolygon` - Polygons and areas

### Spatial References

Common spatial reference systems:

- `4326` - WGS84 (lat/long)
- `3857` - Web Mercator
- `102100` - Web Mercator (alternative)

### Capabilities

Control which operations are available:

```ini
[capabilities]
query = true          # Enable query/read operations
create = true         # Enable feature creation
update = true         # Enable feature updates
delete = true         # Enable feature deletion
```

!!! warning "Security Consideration"
    Consider disabling `create`, `update`, and `delete` for public-facing services. Use Azure API Management subscription keys for authentication.

### Advanced Options

```ini
[advanced]
enable_geometry_validation = true
default_spatial_reference = 4326
date_format = %Y-%m-%dT%H:%M:%S.%fZ
coordinate_precision = 6
```

## Deployment

### Quick Deployment

Deploy with minimal configuration:

=== "Linux/macOS"

    ```bash
    # Set Cosmos DB credentials
    export COSMOS_ENDPOINT="https://account.documents.azure.com:443/"
    export COSMOS_KEY="your-primary-key"
    
    # Deploy
    ./scripts/deploy_feature_service.sh \
        --name my-feature-service \
        --config config/my_service.ini
    ```

=== "Windows"

    ```powershell
    # Set Cosmos DB credentials
    $env:COSMOS_ENDPOINT = "https://account.documents.azure.com:443/"
    $env:COSMOS_KEY = "your-primary-key"
    
    # Deploy
    .\scripts\deploy_feature_service.ps1 `
        -Name my-feature-service `
        -Config config\my_service.ini
    ```

### Full Deployment Options

=== "Linux/macOS"

    ```bash
    ./scripts/deploy_feature_service.sh \
        --name my-feature-service \
        --resource-group my-rg \
        --location westus2 \
        --config config/my_service.ini \
        --cosmos-endpoint "https://account.documents.azure.com:443/" \
        --cosmos-key "your-primary-key" \
        --runtime-version 3.11
    ```

=== "Windows"

    ```powershell
    .\scripts\deploy_feature_service.ps1 `
        -Name my-feature-service `
        -ResourceGroup my-rg `
        -Location westus2 `
        -Config config\my_service.ini `
        -CosmosEndpoint "https://account.documents.azure.com:443/" `
        -CosmosKey "your-primary-key" `
        -RuntimeVersion 3.11
    ```

### Deployment with API Management

For production deployments with API gateway features:

=== "Linux/macOS"

    ```bash
    ./scripts/deploy_feature_service.sh \
        --name my-feature-service \
        --config config/my_service.ini \
        --enable-apim \
        --apim-publisher-email "admin@example.com" \
        --apim-publisher-name "My Company" \
        --apim-rate-limit 50000
    ```

=== "Windows"

    ```powershell
    .\scripts\deploy_feature_service.ps1 `
        -Name my-feature-service `
        -Config config\my_service.ini `
        -EnableApim `
        -ApimPublisherEmail "admin@example.com" `
        -ApimPublisherName "My Company" `
        -ApimRateLimit 50000
    ```

### Deployment Parameters

| Parameter | Description | Default |
|-----------|-------------|---------|
| `--name` / `-Name` | Function app name (globally unique) | Required |
| `--resource-group` / `-ResourceGroup` | Azure resource group | feature-service-rg |
| `--location` / `-Location` | Azure region | eastus |
| `--config` / `-Config` | Configuration file path | Required |
| `--cosmos-endpoint` / `-CosmosEndpoint` | Cosmos DB endpoint URL | From env |
| `--cosmos-key` / `-CosmosKey` | Cosmos DB key | From env |
| `--runtime-version` / `-RuntimeVersion` | Python version | 3.11 |
| `--skip-resources` / `-SkipResources` | Skip Azure resource creation | false |
| `--enable-apim` / `-EnableApim` | Enable API Management | false |
| `--apim-sku` / `-ApimSku` | APIM tier | Consumption |
| `--apim-publisher-email` / `-ApimPublisherEmail` | APIM publisher email | Required with APIM |
| `--apim-publisher-name` / `-ApimPublisherName` | APIM publisher name | Required with APIM |
| `--apim-rate-limit` / `-ApimRateLimit` | Rate limit calls/min | 10000 |

## What Gets Deployed

### Azure Resources

The deployment script creates:

1. **Resource Group** - Container for all resources
2. **Storage Account** - Required for Azure Functions
3. **Function App** - Hosts the API endpoints
4. **Application Insights** (optional) - Monitoring and diagnostics
5. **API Management** (optional) - API gateway

### API Endpoints

The following REST endpoints are created:

#### Service Metadata
```
GET /api/FeatureServer/0
```

Returns service configuration, field definitions, and capabilities.

#### Query Features
```
GET/POST /api/FeatureServer/0/query
```

Query features with WHERE clause, spatial filters, and pagination.

**Parameters**:
- `where` - SQL WHERE clause
- `outFields` - Comma-separated field list
- `returnGeometry` - Include geometry (true/false)
- `maxRecords` - Maximum features to return
- `resultOffset` - Skip N records

#### Add Features
```
POST /api/FeatureServer/0/addFeatures
```

Create new features (if `create = true`).

**Body**:
```json
{
  "features": [
    {
      "geometry": {"type": "Point", "coordinates": [-122.33, 47.61]},
      "attributes": {"name": "Seattle", "category": "city"}
    }
  ]
}
```

#### Update Features
```
POST /api/FeatureServer/0/updateFeatures
```

Update existing features (if `update = true`).

#### Delete Features
```
POST /api/FeatureServer/0/deleteFeatures
```

Delete features by ID or WHERE clause (if `delete = true`).

## Post-Deployment

### Verify Deployment

```bash
# Get function app URL
FUNCTION_URL=$(az functionapp show \
    --name my-feature-service \
    --resource-group feature-service-rg \
    --query defaultHostName -o tsv)

# Get function key
FUNCTION_KEY=$(az functionapp keys list \
    --name my-feature-service \
    --resource-group feature-service-rg \
    --query functionKeys.default -o tsv)

# Test service metadata
curl "https://$FUNCTION_URL/api/FeatureServer/0?code=$FUNCTION_KEY"
```

### API Management Access

If using API Management:

```bash
# Create subscription
az apim product subscription create \
    --resource-group feature-service-rg \
    --service-name my-feature-service-apim \
    --product-id feature-service-product \
    --name my-subscription

# Get subscription key
SUBSCRIPTION_KEY=$(az apim product subscription list \
    --resource-group feature-service-rg \
    --service-name my-feature-service-apim \
    --product-id feature-service-product \
    --query "[0].primaryKey" -o tsv)

# Access via APIM
curl "https://my-feature-service-apim.azure-api.net/featureservice/FeatureServer/0" \
    -H "Ocp-Apim-Subscription-Key: $SUBSCRIPTION_KEY"
```

### Configure CORS

For web applications, configure CORS in Azure Portal:

1. Navigate to Function App → CORS
2. Add allowed origins (e.g., `https://example.com`)
3. Enable Access-Control-Allow-Credentials if needed

Or use Azure CLI:

```bash
az functionapp cors add \
    --name my-feature-service \
    --resource-group feature-service-rg \
    --allowed-origins "https://example.com"
```

### Enable Application Insights

```bash
# Create Application Insights
az monitor app-insights component create \
    --app my-feature-service-insights \
    --location eastus \
    --resource-group feature-service-rg

# Link to Function App
INSTRUMENTATION_KEY=$(az monitor app-insights component show \
    --app my-feature-service-insights \
    --resource-group feature-service-rg \
    --query instrumentationKey -o tsv)

az functionapp config appsettings set \
    --name my-feature-service \
    --resource-group feature-service-rg \
    --settings "APPINSIGHTS_INSTRUMENTATIONKEY=$INSTRUMENTATION_KEY"
```

## Update Existing Deployment

To update code without recreating resources:

=== "Linux/macOS"

    ```bash
    ./scripts/deploy_feature_service.sh \
        --name my-feature-service \
        --config config/my_service.ini \
        --skip-resources
    ```

=== "Windows"

    ```powershell
    .\scripts\deploy_feature_service.ps1 `
        -Name my-feature-service `
        -Config config\my_service.ini `
        -SkipResources
    ```

## Troubleshooting

### Deployment Fails

**Check prerequisites**:
```bash
# Verify Azure CLI
az --version

# Verify Functions Core Tools
func --version

# Verify Python
python --version
```

**Check authentication**:
```bash
az account show
```

### Function App Not Responding

**Check logs**:
```bash
# Stream live logs
az webapp log tail \
    --name my-feature-service \
    --resource-group feature-service-rg

# View recent logs
az webapp log download \
    --name my-feature-service \
    --resource-group feature-service-rg \
    --log-file logs.zip
```

### Cosmos DB Connection Issues

**Verify credentials**:
```bash
# Test endpoint
curl -I https://account.documents.azure.com:443/

# Verify environment variables
echo $COSMOS_ENDPOINT
echo $COSMOS_KEY
```

**Check firewall settings** in Azure Portal:
- Cosmos DB → Networking → Firewall
- Allow Azure services or add specific IP addresses

### High Latency

**Monitor Request Units (RUs)**:
```bash
az cosmosdb show \
    --name my-cosmos-account \
    --resource-group my-rg \
    --query "writeLocations[0].provisionedThroughput"
```

**Optimization tips**:

- Include partition key in queries
- Use pagination for large result sets
- Increase provisioned throughput
- Use query result caching
- Consider hierarchical partition keys

### API Management Issues

**Check APIM status**:
```bash
az apim show \
    --name my-feature-service-apim \
    --resource-group feature-service-rg \
    --query provisioningState
```

!!! note "APIM Provisioning Time"
    - **Consumption tier**: 1-2 minutes
    - **Developer/Basic**: 5-10 minutes
    - **Standard/Premium**: 30-45 minutes

## Best Practices

### Security

1. **Use Azure Key Vault** for sensitive configuration
2. **Enable authentication** via API Management subscription keys
3. **Implement IP restrictions** for management endpoints
4. **Use managed identities** instead of connection strings when possible
5. **Enable HTTPS only** (default in Azure Functions)

### Performance

1. **Choose appropriate partition keys** with high cardinality
2. **Monitor and scale Cosmos DB RUs** based on usage
3. **Use consumption plan** for variable workloads
4. **Cache frequently accessed data** at API Management layer
5. **Implement pagination** for large datasets

### Cost Optimization

1. **Use Consumption tier** for both Functions and APIM
2. **Set appropriate TTL** on Cosmos DB documents
3. **Use reserved capacity** for predictable Cosmos DB workloads
4. **Monitor function execution time** and optimize code
5. **Implement request caching** to reduce backend calls

### Monitoring

1. **Enable Application Insights** for all deployments
2. **Set up alerts** for high error rates or latency
3. **Monitor Cosmos DB metrics** (RU consumption, throttling)
4. **Track API usage** via APIM analytics
5. **Review logs regularly** for optimization opportunities

## Next Steps

- [API Reference](api.md) - Detailed API documentation
- [Quick Reference](quick_reference.md) - Common operations and examples
- [Feature Service Guide](feature_service_guide.md) - Implementation details
- [Azure Best Practices](https://learn.microsoft.com/azure/architecture/best-practices/) - Azure architecture guidance
