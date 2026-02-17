# Azure Functions Deployment Guide

This guide covers deploying the GeoServices feature service to Azure Functions using the new Python v2 programming model.

## Quick Start

### 1. Prerequisites

- Azure CLI installed and authenticated (`az login`)
- Azure Functions Core Tools v4
- Python 3.11+
- Azure Cosmos DB account with credentials

### 2. Local Development

Test the functions locally before deploying:

```bash
cd functions

# Install dependencies
pip install -r requirements.txt

# Configure local settings
# Edit local.settings.json with your Cosmos DB credentials

# Run locally
func start
```

The API will be available at `http://localhost:7071/api/FeatureServer/0`.

### 3. Deploy to Azure

Use the deployment script:

```bash
# Set credentials as environment variables
export COSMOS_ENDPOINT="https://your-account.documents.azure.com:443/"
export COSMOS_KEY="your-primary-key"

# Deploy
./scripts/deploy_feature_service.sh \
  --name my-feature-service \
  --resource-group my-rg \
  --location eastus \
  --config config/my_service.yml
```

## Directory Structure

The `functions/` directory uses the **Python v2 programming model**:

```
functions/
├── function_app.py          # All endpoints (decorator-based routing)
├── host.json                # Function host configuration
├── local.settings.json      # Local development settings
├── requirements.txt         # Dependencies
├── shared/                  # Shared utilities
│   ├── service_manager.py   # FeatureService singleton
│   ├── request_parser.py    # Request/response helpers
│   └── auth.py              # Authentication utilities
├── config/                  # Configuration files
│   └── feature_service.yml  # Service configuration
└── tests/                   # Unit tests
```

### Key Differences from v1 Model

- ✅ **No `function.json` files** - Routing defined in Python decorators
- ✅ **Single `function_app.py`** - All endpoints in one file
- ✅ **Cleaner structure** - No individual function folders
- ✅ **Better IDE support** - Full type hints and IntelliSense

## Deployment Options

### Option 1: Automated Script (Recommended)

```bash
./scripts/deploy_feature_service.sh \
  --name my-feature-service \
  --resource-group my-rg \
  --config config/my_service.yml
```

**Options**:
- `--name` - Function app name (required)
- `--resource-group` - Resource group name
- `--location` - Azure region (default: eastus)
- `--config` - Path to feature service config file (required)
- `--cosmos-endpoint` - Cosmos DB endpoint (or use env var)
- `--cosmos-key` - Cosmos DB key (or use env var)
- `--plan-type` - Plan type: `flexconsumption`, `consumption`, `premium`
- `--skip-resources` - Skip resource creation if already exists

### Option 2: Manual Deployment

1. **Create resources**:

    ```bash
    # Resource group
    az group create --name my-rg --location eastus
    
    # Storage account
    az storage account create \
      --name mystorageaccount \
      --resource-group my-rg \
      --location eastus \
      --sku Standard_LRS
    
    # Function app (Flex Consumption - recommended)
    az functionapp create \
      --name my-feature-service \
      --resource-group my-rg \
      --storage-account mystorageaccount \
      --runtime python \
      --runtime-version 3.11 \
      --functions-version 4 \
      --os-type Linux \
      --flexconsumption-location eastus
    ```

2. **Configure settings**:

    ```bash
    az functionapp config appsettings set \
      --name my-feature-service \
      --resource-group my-rg \
      --settings \
        COSMOS_ENDPOINT="https://your-account.documents.azure.com:443/" \
        COSMOS_KEY="your-key" \
        FEATURE_SERVICE_CONFIG="config/feature_service.yml"
    ```

3. **Deploy code**:

    ```bash
    cd functions
    
    # Copy your config file
    cp ../config/my_service.yml config/feature_service.yml
    
    # Publish
    func azure functionapp publish my-feature-service
    ```

## Hosting Plans

### Flex Consumption (Recommended)

**Best for**: Production workloads with variable traffic

- ✅ **Fast scale-out** - Millisecond-level scaling
- ✅ **Cost-effective** - Pay only for what you use
- ✅ **Better performance** - Improved cold start times
- ✅ **Per-function scaling** - Each endpoint scales independently

```bash
--plan-type flexconsumption
```

### Standard Consumption

**Best for**: Development and testing

- ✅ **Free tier available** - 1M requests/month free
- ⚠️ **Slower cold starts** - Can take several seconds
- ⚠️ **Limited performance** - Lower throughput limits

```bash
--plan-type consumption
```

### Premium (EP1+)

**Best for**: Enterprise workloads requiring VNet integration

- ✅ **No cold starts** - Pre-warmed instances
- ✅ **VNet integration** - Private endpoints and isolation
- ✅ **Unlimited execution time** - No timeout limits
- ⚠️ **Higher cost** - Always-on billing

```bash
--plan-type premium
```

## Testing Deployment

### Get Function URL and Key

```bash
# Get URL
FUNCTION_URL=$(az functionapp show \
  --name my-feature-service \
  --resource-group my-rg \
  --query defaultHostName -o tsv)

# Get default function key
FUNCTION_KEY=$(az functionapp keys list \
  --name my-feature-service \
  --resource-group my-rg \
  --query functionKeys.default -o tsv)
```

### Test Endpoints

```bash
# Service metadata
curl "https://$FUNCTION_URL/api/FeatureServer/0?code=$FUNCTION_KEY"

# Query features
curl "https://$FUNCTION_URL/api/FeatureServer/0/query?where=1=1&code=$FUNCTION_KEY"

# Add features (POST)
curl -X POST "https://$FUNCTION_URL/api/FeatureServer/0/addFeatures?code=$FUNCTION_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "features": [{
      "geometry": {"type": "Point", "coordinates": [-122.33, 47.61]},
      "attributes": {"name": "Seattle", "layer_id": "cities"}
    }]
  }'
```

## Monitoring

### View Logs

```bash
# Stream logs in real-time
func azure functionapp logstream my-feature-service

# Or use Azure CLI
az webapp log tail \
  --name my-feature-service \
  --resource-group my-rg
```

### Application Insights

The deployment script automatically enables Application Insights for:

- Request telemetry
- Dependency tracking (Cosmos DB calls)
- Exception tracking
- Custom metrics

Access in Azure Portal:
1. Navigate to Function App
2. Click **Application Insights**
3. View **Live Metrics**, **Failures**, **Performance**

## Configuration

### Environment Variables

Set these in Azure Function App Configuration:

| Variable | Required | Description |
|----------|----------|-------------|
| `COSMOS_ENDPOINT` | Yes | Azure Cosmos DB endpoint URL |
| `COSMOS_KEY` | Yes | Azure Cosmos DB primary key |
| `FEATURE_SERVICE_CONFIG` | No | Path to config file (default: `config/feature_service.yml`) |
| `APPLICATIONINSIGHTS_CONNECTION_STRING` | No | Application Insights connection string |

### Feature Service Configuration

The `config/feature_service.yml` file defines:

- Service metadata (name, description)
- Cosmos DB settings (database, container, partition keys)
- Geometry configuration (type, spatial reference)
- Field definitions (OBJECTID, additional fields)
- Capabilities (query, create, update, delete)

See [Feature Service Guide](feature_service_guide.md) for detailed configuration options.

## Troubleshooting

### Common Issues

**"Module not found" errors**

Ensure dependencies are in `requirements.txt` and rebuild:

```bash
cd functions
pip install -r requirements.txt
func azure functionapp publish my-feature-service --build remote
```

**"Cosmos DB connection failed"**

Check environment variables are set correctly:

```bash
az functionapp config appsettings list \
  --name my-feature-service \
  --resource-group my-rg \
  --query "[?name=='COSMOS_ENDPOINT' || name=='COSMOS_KEY']"
```

**"Function not found" errors**

Verify `function_app.py` is in the root of the functions directory and routes are correctly defined.

**Cold start performance**

Consider upgrading to Premium plan or using Flex Consumption for better cold start times.

### Debug Mode

Enable debug logging:

```bash
az functionapp config appsettings set \
  --name my-feature-service \
  --resource-group my-rg \
  --settings PYTHON_ENABLE_DEBUG_LOGGING="1"
```

## Security Best Practices

### 1. Use Managed Identity

Avoid storing Cosmos DB keys:

```bash
# Enable managed identity
az functionapp identity assign \
  --name my-feature-service \
  --resource-group my-rg

# Grant access to Cosmos DB
PRINCIPAL_ID=$(az functionapp identity show \
  --name my-feature-service \
  --resource-group my-rg \
  --query principalId -o tsv)

az cosmosdb sql database create \
  --account-name your-cosmos-account \
  --resource-group my-rg \
  --name your-database

# Assign role
az cosmosdb sql role assignment create \
  --account-name your-cosmos-account \
  --resource-group my-rg \
  --scope "/" \
  --principal-id $PRINCIPAL_ID \
  --role-definition-name "Cosmos DB Built-in Data Contributor"
```

### 2. Use Azure Key Vault

Store secrets in Key Vault and reference them:

```bash
# Create Key Vault
az keyvault create \
  --name my-keyvault \
  --resource-group my-rg \
  --location eastus

# Store secret
az keyvault secret set \
  --vault-name my-keyvault \
  --name cosmos-key \
  --value "your-cosmos-key"

# Reference in Function App
az functionapp config appsettings set \
  --name my-feature-service \
  --resource-group my-rg \
  --settings COSMOS_KEY="@Microsoft.KeyVault(SecretUri=https://my-keyvault.vault.azure.net/secrets/cosmos-key/)"
```

### 3. Enable HTTPS Only

```bash
az functionapp update \
  --name my-feature-service \
  --resource-group my-rg \
  --set httpsOnly=true
```

## Performance Optimization

### 1. Connection Pooling

The `shared/service_manager.py` singleton pattern ensures connection reuse across function invocations.

### 2. Cosmos DB Optimization

- Use appropriate partition keys
- Enable hierarchical partition keys for better distribution
- Configure RU/s based on workload
- Use query metrics to optimize

### 3. Function App Configuration

Edit `host.json`:

```json
{
  "extensions": {
    "http": {
      "maxOutstandingRequests": 200,
      "maxConcurrentRequests": 100
    }
  }
}
```

## CI/CD Integration

### GitHub Actions

```yaml
name: Deploy Azure Functions

on:
  push:
    branches: [main]

jobs:
  deploy:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      
      - name: Setup Python
        uses: actions/setup-python@v4
        with:
          python-version: '3.11'
      
      - name: Install dependencies
        run: |
          cd functions
          pip install -r requirements.txt
      
      - name: Deploy to Azure
        env:
          AZURE_FUNCTIONAPP_NAME: my-feature-service
        run: |
          cd functions
          func azure functionapp publish $AZURE_FUNCTIONAPP_NAME
```

## Related Documentation

- [Feature Service Guide](feature_service_guide.md)
- [Local Testing](local_testing.md)
- [Data Loading](data_loading.md)
- [Functions README](../functions/README.md)
