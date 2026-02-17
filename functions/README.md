# Azure Functions for GeoServices Feature Service

This directory contains the Azure Functions implementation of a GeoServices-compliant feature service backed by Azure Cosmos DB.

## Directory Structure

```
functions/
├── function_app.py          # Main entry point with all endpoints (Python v2 model)
├── host.json                # Function host configuration
├── local.settings.json      # Local development settings (template)
├── requirements.txt         # Python dependencies
├── .funcignore              # Files to exclude from deployment
├── shared/                  # Shared utilities
│   ├── __init__.py
│   ├── service_manager.py   # FeatureService singleton
│   ├── request_parser.py    # Request/response helpers
│   └── auth.py              # Authentication utilities
├── config/                  # Configuration files
│   └── feature_service.yml  # Feature service configuration
└── tests/                   # Unit tests
    ├── conftest.py
    ├── test_endpoints.py
    └── test_shared_utils.py
```

## Endpoints

The function app implements the following GeoServices REST endpoints:

- **GET `/api/FeatureServer/0`** - Service metadata
- **GET/POST `/api/FeatureServer/0/query`** - Query features
- **POST `/api/FeatureServer/0/addFeatures`** - Create features
- **POST `/api/FeatureServer/0/updateFeatures`** - Update features
- **POST `/api/FeatureServer/0/deleteFeatures`** - Delete features
- **POST `/api/FeatureServer/0/applyEdits`** - Batch operations

## Local Development

### Prerequisites

- Python 3.11+
- Azure Functions Core Tools v4
- Azure Cosmos DB Emulator or account

### Setup

1. **Install dependencies**:

    ```bash
    cd functions
    pip install -r requirements.txt
    ```

2. **Configure local settings**:

    Edit `local.settings.json`:

    ```json
    {
      "Values": {
        "COSMOS_ENDPOINT": "https://your-account.documents.azure.com:443/",
        "COSMOS_KEY": "your-key-here",
        "FEATURE_SERVICE_CONFIG": "config/feature_service.yml"
      }
    }
    ```

3. **Update feature service configuration**:

    Edit `config/feature_service.yml` with your service definition.

### Run Locally

```bash
cd functions
func start
```

The API will be available at `http://localhost:7071/api`.

### Test Endpoints

```bash
# Get service metadata
curl http://localhost:7071/api/FeatureServer/0

# Query features
curl "http://localhost:7071/api/FeatureServer/0/query?where=1=1&returnGeometry=true"

# Add features
curl -X POST http://localhost:7071/api/FeatureServer/0/addFeatures \
  -H "Content-Type: application/json" \
  -d '{
    "features": [{
      "geometry": {"type": "Point", "coordinates": [-122.33, 47.61]},
      "attributes": {"name": "Seattle", "layer_id": "cities"}
    }]
  }'
```

## Testing

Run unit tests:

```bash
cd functions
pytest tests/ -v
```

Run with coverage:

```bash
pytest tests/ --cov=shared --cov=function_app --cov-report=html
```

## Deployment

### Using Azure CLI

```bash
# From project root
./scripts/deploy_feature_service.sh \
  --name my-feature-service \
  --resource-group my-rg \
  --config config/my_service.yml
```

### Manual Deployment

1. **Create Function App**:

    ```bash
    az functionapp create \
      --name my-feature-service \
      --resource-group my-rg \
      --consumption-plan-location eastus \
      --runtime python \
      --runtime-version 3.11 \
      --functions-version 4 \
      --os-type Linux \
      --storage-account mystorageaccount
    ```

2. **Set configuration**:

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
    func azure functionapp publish my-feature-service
    ```

## Architecture

### Python v2 Programming Model

This implementation uses Azure Functions Python v2 programming model:

- ✅ Single `function_app.py` file with decorator-based routing
- ✅ No `function.json` files required
- ✅ Cleaner, more Pythonic code
- ✅ Better IDE support and type hints

### Singleton Pattern

The `shared/service_manager.py` module implements a singleton pattern for the `FeatureService` instance:

- Reuses Cosmos DB client connections across function invocations
- Reduces initialization overhead
- Improves performance and reduces latency

### Request Processing Flow

```
HTTP Request
    ↓
Function Endpoint (function_app.py)
    ↓
Request Parser (shared/request_parser.py)
    ↓
FeatureService (core library)
    ↓
Azure Cosmos DB
    ↓
Response Formatter (shared/request_parser.py)
    ↓
HTTP Response
```

## Configuration

### Environment Variables

- `COSMOS_ENDPOINT` - Cosmos DB endpoint URL (**required**)
- `COSMOS_KEY` - Cosmos DB primary key (**required**)
- `FEATURE_SERVICE_CONFIG` - Path to feature service config (default: `config/feature_service.yml`)
- `APPLICATIONINSIGHTS_CONNECTION_STRING` - Application Insights connection string (optional)

### Feature Service Configuration

See `config/feature_service.yml` for a complete example configuration defining:

- Service metadata
- Cosmos DB settings
- Geometry configuration
- Field definitions
- Capabilities (CRUD operations)

## Monitoring

### Application Insights

The function app automatically integrates with Application Insights when deployed:

- Request telemetry
- Dependency tracking (Cosmos DB calls)
- Exception tracking
- Custom metrics

### Logs

View logs in real-time:

```bash
func azure functionapp logstream my-feature-service
```

Or in Azure Portal:
- Navigate to Function App → Monitor → Logs
- Use Application Insights → Live Metrics

## Security

### Authentication

Functions use **Function-level authentication** by default:

- Requires `code` parameter in URL or `x-functions-key` header
- Keys managed in Azure Portal → Function App → App Keys

### Custom Authentication

Extend `shared/auth.py` for custom authentication:

- Azure AD integration
- API Management integration
- Custom bearer tokens

### Best Practices

- ✅ Never commit `local.settings.json` with real credentials
- ✅ Use Azure Key Vault for production secrets
- ✅ Enable managed identity for Cosmos DB access
- ✅ Implement proper CORS configuration
- ✅ Use HTTPS-only in production

## Performance Tuning

### Cosmos DB

- Use appropriate partition keys
- Enable hierarchical partition keys for better distribution
- Configure RU/s based on workload
- Use query metrics to optimize

### Azure Functions

- Use Flex Consumption plan (FC1) for production
- Configure `maxConcurrentRequests` in host.json
- Enable Application Insights sampling
- Monitor cold start times

## Troubleshooting

### Common Issues

**"FeatureService singleton initialization failed"**
- Check `COSMOS_ENDPOINT` and `COSMOS_KEY` environment variables
- Verify `config/feature_service.yml` exists and is valid

**"Invalid geometry JSON"**
- Ensure geometry parameter is valid GeoJSON
- Check coordinate order (longitude, latitude)

**"Permission denied" errors**
- Verify capabilities in `feature_service.yml` (create, update, delete)
- Check service configuration allows the operation

### Debug Mode

Enable detailed logging in `local.settings.json`:

```json
{
  "logging": {
    "logLevel": {
      "default": "Debug",
      "Function": "Debug"
    }
  }
}
```

## Contributing

When adding new endpoints:

1. Add route handler in `function_app.py`
2. Add request parsing logic if needed in `shared/request_parser.py`
3. Add unit tests in `tests/test_endpoints.py`
4. Update this README

## Resources

- [Azure Functions Python Developer Guide](https://learn.microsoft.com/azure/azure-functions/functions-reference-python)
- [GeoServices REST Specification](https://geoservices.github.io/)
- [Azure Cosmos DB Python SDK](https://learn.microsoft.com/azure/cosmos-db/nosql/sdk-python)
- [Project Documentation](../docsrc/mkdocs/)
