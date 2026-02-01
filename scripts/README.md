# Scripts

This directory contains utility scripts for data generation, processing, and deployment tasks.

## Available Scripts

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
