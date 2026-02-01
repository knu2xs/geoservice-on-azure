# Local Azure Testing Setup

This project is configured to use local Azure service emulators for testing.

## Quick Start

### 1. Start Azure Cosmos DB Emulator (Docker)

```bash
docker run -p 8081:8081 -p 10251:10251 -p 10252:10252 -p 10253:10253 -p 10254:10254 \
  --name cosmos-emulator \
  --env AZURE_COSMOS_EMULATOR_PARTITION_COUNT=10 \
  --env AZURE_COSMOS_EMULATOR_ENABLE_DATA_PERSISTENCE=true \
  --memory 3g \
  mcr.microsoft.com/cosmosdb/linux/azure-cosmos-emulator
```

### 2. Trust the Emulator Certificate (macOS/Linux)

```bash
# Download the certificate
curl -k https://localhost:8081/_explorer/emulator.pem > ~/emulatorcert.crt

# Trust it (macOS)
sudo security add-trusted-cert -d -r trustRoot -k /Library/Keychains/System.keychain ~/emulatorcert.crt

# Trust it (Linux)
sudo cp ~/emulatorcert.crt /usr/local/share/ca-certificates/
sudo update-ca-certificates
```

### 3. Run Your Scripts

VSCode is configured to automatically load `.env.local` with the emulator connection strings:

**Option A - Using Debug Configuration:**
- Press `F5` or go to Run & Debug
- Select "Python: Create Test POI Data" 
- Click the green play button

**Option B - Using Terminal:**
```bash
# Source the environment file
export $(cat .env.local | xargs)

# Run the script
python scripts/create_test_poi_data.py
```

## Configuration Files

- `.env.local` - Local environment variables (not committed to Git)
- `.vscode/settings.json` - VSCode Python interpreter and testing configuration
- `.vscode/launch.json` - Debug configurations for local Azure services

## Switching Between Local and Cloud

To use Azure cloud services instead of emulators:

1. Create `.env.production` with your Azure connection strings
2. Update `.vscode/settings.json`:
   ```json
   "python.envFile": "${workspaceFolder}/.env.production"
   ```

## Azure Service Emulators

### Cosmos DB Emulator
- **Endpoint:** https://localhost:8081
- **Web UI:** https://localhost:8081/_explorer/index.html
- **Connection String:** See `.env.local`

### Azurite (Storage Emulator)
```bash
npm install -g azurite
azurite --silent --location /tmp/azurite
```
- **Blob Endpoint:** http://127.0.0.1:10000
- **Queue Endpoint:** http://127.0.0.1:10001
- **Table Endpoint:** http://127.0.0.1:10002

## VSCode Extensions

Recommended extensions for working with Azure locally:
- **Azure Cosmos DB** (`ms-azuretools.vscode-cosmosdb`)
- **Azure Storage** (`ms-azuretools.vscode-azurestorage`)

## Troubleshooting

### Certificate Issues
If you get SSL certificate errors, make sure you've trusted the emulator certificate (see step 2 above).

### Port Already in Use
```bash
# Check what's using port 8081
lsof -i :8081

# Stop existing emulator
docker stop cosmos-emulator
docker rm cosmos-emulator
```

### Memory Issues
The Cosmos DB emulator requires at least 3GB of RAM. Increase Docker Desktop memory allocation if needed.
