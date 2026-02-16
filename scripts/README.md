# Scripts

This directory contains utility scripts for data generation, processing, and deployment tasks.

## Available Scripts

### deploy_feature_service.sh / deploy_feature_service.ps1

**NEW** - Automated deployment scripts for Azure Functions feature services (Linux/macOS and Windows versions).

Deploys a complete feature service to Azure with all necessary resources (resource group, storage account, function app) and configuration.

#### Prerequisites
- Azure CLI installed and authenticated (`az login`)
- Azure Functions Core Tools installed
- Valid feature service configuration file
- Azure Cosmos DB credentials

#### Usage

**Linux/macOS (Bash)**:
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

**Windows (PowerShell)**:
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
```

#### Options
- `-n, --name` / `-Name` - Function app name (required)
- `-g, --resource-group` / `-ResourceGroup` - Resource group name (default: feature-service-rg)
- `-l, --location` / `-Location` - Azure region (default: eastus)
- `-c, --config` / `-Config` - Path to feature service config file (required)
- `-e, --cosmos-endpoint` / `-CosmosEndpoint` - Cosmos DB endpoint URL
- `-k, --cosmos-key` / `-CosmosKey` - Cosmos DB primary key
- `--runtime-version` / `-RuntimeVersion` - Python runtime version (default: 3.11)
- `--skip-resources` / `-SkipResources` - Skip resource creation if already exists
- `--enable-apim` / `-EnableApim` - Enable Azure API Management integration
- `--apim-sku` / `-ApimSku` - API Management SKU: Consumption, Developer, Basic, Standard, Premium (default: Consumption)
- `--apim-publisher-email` / `-ApimPublisherEmail` - Publisher email (required when --enable-apim is used)
- `--apim-publisher-name` / `-ApimPublisherName` - Publisher name (required when --enable-apim is used)
- `--apim-rate-limit` / `-ApimRateLimit` - API rate limit in calls per minute (default: 10000, set to 0 to disable)
- `-h, --help` / `-Help` - Show help message

#### Azure API Management Integration

When `--enable-apim` is specified, the deployment script will:

1. Create an Azure API Management instance
2. Import all Function App APIs into APIM
3. Configure API policies including:
   - Configurable rate limiting (default: 10,000 calls/minute)
   - CORS support
   - Backend authentication using function keys
4. Create and publish an API product
5. Provide APIM gateway URL for accessing the service

**Example with APIM**:

**Linux/macOS**:
```bash
./scripts/deploy_feature_service.sh \
    --name myfeatureservice \
    --config config/my_service.ini \
    --enable-apim \
    --apim-publisher-email "admin@example.com" \
    --apim-publisher-name "My Company" \
    --apim-rate-limit 50000
```

**Windows**:
```powershell
.\scripts\deploy_feature_service.ps1 `
    -Name myfeatureservice `
    -Config config\my_service.ini `
    -EnableApim `
    -ApimPublisherEmail "admin@example.com" `
    -ApimPublisherName "My Company" `
    -ApimRateLimit 50000
```

**APIM SKU Options**:
- **Consumption** (default): Pay-per-use, 1-2 minute provisioning, serverless
- **Developer**: For development/testing, not for production, ~5 minutes provisioning
- **Basic**: Production-ready, 30-45 minutes provisioning
- **Standard**: Production with more capacity, 30-45 minutes provisioning
- **Premium**: Production with multi-region support, 30-45 minutes provisioning

**Benefits**:
- Centralized API gateway for all feature service endpoints
- Built-in rate limiting and throttling
- Subscription-based authentication
- API analytics and monitoring
- Developer portal for API documentation
- CORS handling and request/response transformation

**Accessing the Service via APIM**:
```bash
# Create a subscription first
az apim product subscription create \
  --resource-group feature-service-rg \
  --service-name myfeatureservice-apim \
  --product-id feature-service-product \
  --name my-subscription

# Get subscription key
az apim product subscription list \
  --resource-group feature-service-rg \
  --service-name myfeatureservice-apim \
  --product-id feature-service-product

# Access API with subscription key
curl 'https://myfeatureservice-apim.azure-api.net/featureservice/FeatureServer/0' \
  -H 'Ocp-Apim-Subscription-Key: YOUR_SUBSCRIPTION_KEY'
```

---

### create_test_poi_data.py

Generates test points-of-interest (POI) data in Azure Cosmos DB for development and testing.

#### Features

- Creates 50 sample POI documents distributed across 10 categories
- Generates random locations within Washington state bounds
- Uses GeoJSON Point geometry with WGS84 (EPSG:4326) spatial reference
- Includes diverse field types: strings, numbers, booleans, dates, arrays, and nested objects
- Follows Cosmos DB best practices:
  - Uses `category` as partition key for high cardinality
  - Reuses client instance for better performance
  - Includes proper error handling and diagnostics

#### Prerequisites

```bash
# Install dependencies
pip install azure-cosmos

# Or install the project with dependencies
pip install -e .
```

#### Usage

##### With Azure Cosmos DB

1. Get your Cosmos DB connection string from Azure Portal
2. Set the environment variable:

```bash
export COSMOS_CONNECTION_STRING="AccountEndpoint=https://your-account.documents.azure.com:443/;AccountKey=your-key..."
```

3. Run the script:

```bash
python scripts/create_test_poi_data.py
```

##### With Local Cosmos DB Emulator

1. Start the [Azure Cosmos DB Emulator](https://learn.microsoft.com/azure/cosmos-db/emulator)

   ```bash
   # Using Docker
   docker run -p 8081:8081 -p 10250-10255:10250-10255 \
     mcr.microsoft.com/cosmosdb/linux/azure-cosmos-emulator:latest
   ```

2. Set the emulator connection string:

```bash
export COSMOS_CONNECTION_STRING="AccountEndpoint=https://localhost:8081/;AccountKey=C2y6yDjf5/R+ob0N8A7Cgv30VRDJIWEHLM+4QDU5DE2nQ9nDuVTqobD4b8mGGyPMbIZnqyMsEcaGQy67XIw/Jw=="
```

3. Run the script:

```bash
python scripts/create_test_poi_data.py
```

#### Output

The script will:
1. Create a database named `poi_database`
2. Create a container named `poi_container` with `category` as partition key
3. Insert 50 POI documents with realistic test data
4. Run sample queries to verify the data

#### Data Structure

Each POI document contains:

```json
{
  "id": "poi_0001",
  "name": "Pike Place Grill #42",
  "category": "restaurant",
  "geometry": {
    "type": "Point",
    "coordinates": [-122.3321, 47.6062]
  },
  "description": "A restaurant located in Washington state",
  "address": "1234 Main St",
  "city": "Seattle",
  "state": "WA",
  "zip_code": "98101",
  "rating": 4.5,
  "review_count": 234,
  "price_level": 3,
  "capacity": 150,
  "is_open": true,
  "is_verified": true,
  "wheelchair_accessible": true,
  "parking_available": false,
  "created_at": "2025-03-15T10:30:00",
  "updated_at": "2025-04-01T14:20:00",
  "tags": ["popular", "family-friendly", "outdoor"],
  "amenities": ["wifi", "parking", "food"],
  "contact": {
    "phone": "+1-206-555-1234",
    "email": "pikeplacerestaurant@example.com",
    "website": "https://www.pikeplacerestaurant.com"
  },
  "hours": {
    "monday": "9:00 AM - 5:00 PM",
    "tuesday": "9:00 AM - 5:00 PM",
    ...
  }
}
```

#### Viewing the Data

After running the script, view the data using:

1. **Azure Cosmos DB VS Code Extension**: Install `ms-azuretools.vscode-cosmosdb` and connect to your account
2. **Azure Portal**: Navigate to Data Explorer in your Cosmos DB account
3. **Sample Queries**: The script outputs several example queries showing different data patterns

## Other Scripts

### make_data.py

[Add description when available]

### make_pyt_archive.py

[Add description when available]
