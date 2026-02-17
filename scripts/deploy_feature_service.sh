#!/bin/bash

###############################################################################
# Azure Feature Service Deployment Script (Unified)
#
# This script automates the deployment of a feature service to Azure Functions.
# It supports all options from previous deploy_functions.sh and deploy_feature_service.ps1.
#
# Prerequisites:
#   - Azure CLI installed and logged in (az login)
#   - Azure Functions Core Tools v4 installed
#   - Python 3.11+ installed
#   - Feature service configuration file
#
# Usage:
#   ./scripts/deploy_feature_service.sh [options]
#
# Options:
#   -n, --name NAME           Function app name (required)
#   -g, --resource-group RG   Resource group name (default: feature-service-rg)
#   -l, --location LOCATION   Azure region (default: eastus)
#   -c, --config CONFIG       Path to feature service config file (required)
#   -e, --cosmos-endpoint URL Cosmos DB endpoint URL
#   -k, --cosmos-key KEY      Cosmos DB primary key
#   --runtime-version VERSION Python runtime version (default: 3.11)
#   --skip-resources          Skip resource creation if already exists
#   --plan-type TYPE          Plan type: flexconsumption, consumption, premium (default: flexconsumption)
#   --enable-apim             Enable Azure API Management configuration
#   --apim-sku SKU            API Management SKU (default: Consumption)
#   --apim-publisher-email    Publisher email for APIM
#   --apim-publisher-name     Publisher name for APIM
#   --apim-rate-limit NUM     Rate limit calls/min (default: 10000, 0=disabled)
#   -h, --help                Show this help message
#
# Examples:
#   # Deploy with Flex Consumption plan (recommended)
#   ./scripts/deploy_feature_service.sh \
#       --name myfeatureservice \
#       --resource-group my-rg \
#       --config config/my_service.yml
#
#   # Deploy with environment variables for secrets
#   export COSMOS_ENDPOINT="https://account.documents.azure.com:443/"
#   export COSMOS_KEY="your-key"
#   ./scripts/deploy_feature_service.sh \
#       --name myfeatureservice \
#       --config config/my_service.yml
###############################################################################
#
###############################################################################

set -e  # Exit on error

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Default values
RESOURCE_GROUP="feature-service-rg"
LOCATION="eastus"
RUNTIME_VERSION="3.11"
SKIP_RESOURCES=false
ENABLE_APIM=false
APIM_SKU="Consumption"
APIM_PUBLISHER_EMAIL=""
APIM_PUBLISHER_NAME=""
APIM_RATE_LIMIT=10000

# Function to print colored messages
print_info() {
    echo -e "${BLUE}ℹ${NC} $1"
}

print_success() {
    echo -e "${GREEN}✓${NC} $1"
}

print_error() {
    echo -e "${RED}✗${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}⚠${NC} $1"
}

print_header() {
    echo ""
    echo -e "${BLUE}═══════════════════════════════════════════════════════════${NC}"
    echo -e "${BLUE} $1${NC}"
    echo -e "${BLUE}═══════════════════════════════════════════════════════════${NC}"
    echo ""
}

# Function to show usage
show_usage() {
    cat << EOF
Azure Feature Service Deployment Script

Usage: $0 [options]

Options:
  -n, --name NAME           Function app name (required)
  -g, --resource-group RG   Resource group name (default: feature-service-rg)
  -l, --location LOCATION   Azure region (default: eastus)
  -c, --config CONFIG       Path to feature service config file (required)
  -e, --cosmos-endpoint URL Cosmos DB endpoint URL
  -k, --cosmos-key KEY      Cosmos DB primary key
  --runtime-version VERSION Python runtime version (default: 3.11)
  --skip-resources          Skip resource creation if already exists
  --enable-apim             Enable Azure API Management configuration
  --apim-sku SKU            API Management SKU (default: Consumption)
  --apim-publisher-email    Publisher email for APIM
  --apim-publisher-name     Publisher name for APIM
  --apim-rate-limit NUM     Rate limit calls/min (default: 10000, 0=disabled)
  -h, --help                Show this help message

Examples:
  $0 --name myfeatureservice --config config/my_service.ini
  $0 -n myapp -g my-rg -l westus2 -c config/service.ini

EOF
}

# Parse command line arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        -n|--name)
            FUNCTION_APP_NAME="$2"
            shift 2
            ;;
        -g|--resource-group)
            RESOURCE_GROUP="$2"
            shift 2
            ;;
        -l|--location)
            LOCATION="$2"
            shift 2
            ;;
        -c|--config)
            CONFIG_FILE="$2"
            shift 2
            ;;
        -e|--cosmos-endpoint)
            COSMOS_ENDPOINT="$2"
            shift 2
            ;;
        -k|--cosmos-key)
            COSMOS_KEY="$2"
            shift 2
            ;;
        --runtime-version)
            RUNTIME_VERSION="$2"
            shift 2
            ;;
        --skip-resources)
            SKIP_RESOURCES=true
            shift
            ;;
        --enable-apim)
            ENABLE_APIM=true
            shift
            ;;
        --apim-sku)
            APIM_SKU="$2"
            shift 2
            ;;
        --apim-publisher-email)
            APIM_PUBLISHER_EMAIL="$2"
            shift 2
            ;;
        --apim-publisher-name)
            APIM_PUBLISHER_NAME="$2"
            shift 2
            ;;        --apim-rate-limit)
            APIM_RATE_LIMIT="$2"
            shift 2
            ;;        -h|--help)
            show_usage
            exit 0
            ;;
        *)
            print_error "Unknown option: $1"
            show_usage
            exit 1
            ;;
    esac
done

# Validate required arguments
if [[ -z "$FUNCTION_APP_NAME" ]]; then
    print_error "Function app name is required (--name)"
    show_usage
    exit 1
fi

if [[ -z "$CONFIG_FILE" ]]; then
    print_error "Configuration file is required (--config)"
    show_usage
    exit 1
fi

if [[ ! -f "$CONFIG_FILE" ]]; then
    print_error "Configuration file not found: $CONFIG_FILE"
    exit 1
fi

# Get Cosmos DB credentials from environment if not provided
COSMOS_ENDPOINT="${COSMOS_ENDPOINT:-$COSMOS_ENDPOINT}"
COSMOS_KEY="${COSMOS_KEY:-$COSMOS_KEY}"

if [[ -z "$COSMOS_ENDPOINT" ]] || [[ -z "$COSMOS_KEY" ]]; then
    print_error "Cosmos DB credentials required. Provide via:"
    echo "  - Command line: --cosmos-endpoint and --cosmos-key"
    echo "  - Environment: COSMOS_ENDPOINT and COSMOS_KEY"
    exit 1
fi

# Derived names
STORAGE_ACCOUNT_NAME="${FUNCTION_APP_NAME}storage"
# Remove hyphens and ensure lowercase for storage account name
STORAGE_ACCOUNT_NAME=$(echo "$STORAGE_ACCOUNT_NAME" | tr -d '-' | tr '[:upper:]' '[:lower:]')
# Truncate to 24 characters (Azure limit)
STORAGE_ACCOUNT_NAME="${STORAGE_ACCOUNT_NAME:0:24}"

print_header "Azure Feature Service Deployment"
print_info "Function App Name: $FUNCTION_APP_NAME"
print_info "Resource Group: $RESOURCE_GROUP"
print_info "Location: $LOCATION"
print_info "Storage Account: $STORAGE_ACCOUNT_NAME"
print_info "Configuration: $CONFIG_FILE"
print_info "Python Runtime: $RUNTIME_VERSION"
echo ""

# Check if Azure CLI is installed
if ! command -v az &> /dev/null; then
    print_error "Azure CLI is not installed. Please install it first."
    echo "Visit: https://docs.microsoft.com/cli/azure/install-azure-cli"
    exit 1
fi

# Check if Azure Functions Core Tools is installed
if ! command -v func &> /dev/null; then
    print_error "Azure Functions Core Tools is not installed."
    echo "Install with: brew install azure-functions-core-tools@4"
    exit 1
fi

# Check if logged in to Azure
print_info "Checking Azure login status..."
if ! az account show &> /dev/null; then
    print_error "Not logged in to Azure. Please run: az login"
    exit 1
fi
print_success "Azure CLI authenticated"

# Get subscription ID
SUBSCRIPTION_ID=$(az account show --query id -o tsv)
print_info "Using subscription: $SUBSCRIPTION_ID"

if [[ "$SKIP_RESOURCES" == false ]]; then
    # Create resource group
    print_header "Creating Azure Resources"
    print_info "Creating resource group..."
    if az group create \
        --name "$RESOURCE_GROUP" \
        --location "$LOCATION" \
        --output none; then
        print_success "Resource group created: $RESOURCE_GROUP"
    else
        print_warning "Resource group may already exist (continuing)"
    fi

    # Create storage account
    print_info "Creating storage account..."
    if az storage account create \
        --name "$STORAGE_ACCOUNT_NAME" \
        --resource-group "$RESOURCE_GROUP" \
        --location "$LOCATION" \
        --sku Standard_LRS \
        --output none; then
        print_success "Storage account created: $STORAGE_ACCOUNT_NAME"
    else
        print_warning "Storage account may already exist (continuing)"
    fi

    # Create function app
    print_info "Creating function app..."
    if az functionapp create \
        --resource-group "$RESOURCE_GROUP" \
        --consumption-plan-location "$LOCATION" \
        --runtime python \
        --runtime-version "$RUNTIME_VERSION" \
        --functions-version 4 \
        --name "$FUNCTION_APP_NAME" \
        --storage-account "$STORAGE_ACCOUNT_NAME" \
        --os-type Linux \
        --output none; then
        print_success "Function app created: $FUNCTION_APP_NAME"
    else
        print_error "Failed to create function app"
        exit 1
    fi
else
    print_info "Skipping resource creation (--skip-resources)"
fi

# Configure application settings
print_header "Configuring Application Settings"
print_info "Setting environment variables..."

if az functionapp config appsettings set \
    --name "$FUNCTION_APP_NAME" \
    --resource-group "$RESOURCE_GROUP" \
    --settings \
        COSMOS_ENDPOINT="$COSMOS_ENDPOINT" \
        COSMOS_KEY="$COSMOS_KEY" \
        FEATURE_SERVICE_CONFIG="/home/site/wwwroot/config/service.ini" \
        PYTHON_ENABLE_WORKER_EXTENSIONS=1 \
    --output none; then
    print_success "Application settings configured"
else
    print_error "Failed to configure application settings"
    exit 1
fi

# Create temporary deployment directory
print_header "Preparing Deployment"
TEMP_DIR=$(mktemp -d)
print_info "Created temporary directory: $TEMP_DIR"

# Create function app structure
print_info "Creating function app structure..."
cd "$TEMP_DIR"

# Initialize function app
func init . --python --worker-runtime python

# Create functions
print_info "Creating function endpoints..."

# Root endpoint
mkdir -p ServiceMetadata
cat > ServiceMetadata/function.json << 'EOF'
{
  "scriptFile": "__init__.py",
  "bindings": [
    {
      "authLevel": "function",
      "type": "httpTrigger",
      "direction": "in",
      "name": "req",
      "methods": ["get"],
      "route": "FeatureServer/0"
    },
    {
      "type": "http",
      "direction": "out",
      "name": "$return"
    }
  ]
}
EOF

cat > ServiceMetadata/__init__.py << 'EOF'
import azure.functions as func
import json
import logging
from pathlib import Path
import os
import sys

# Add package to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from geoservice_on_azure import FeatureService

logger = logging.getLogger(__name__)
_service = None

def get_service():
    global _service
    if _service is None:
        config_path = os.environ.get('FEATURE_SERVICE_CONFIG', 'config/service.ini')
        _service = FeatureService.from_config_file(config_path)
    return _service

def main(req: func.HttpRequest) -> func.HttpResponse:
    try:
        service = get_service()
        metadata = service.get_service_metadata()
        return func.HttpResponse(
            body=json.dumps(metadata, indent=2),
            mimetype="application/json",
            status_code=200
        )
    except Exception as e:
        logger.error(f"Error: {e}")
        return func.HttpResponse(
            body=json.dumps({"error": str(e)}),
            mimetype="application/json",
            status_code=500
        )
EOF

# Query endpoint
mkdir -p QueryFeatures
cat > QueryFeatures/function.json << 'EOF'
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
EOF

cat > QueryFeatures/__init__.py << 'EOF'
import azure.functions as func
import json
import logging
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from geoservice_on_azure import FeatureService

logger = logging.getLogger(__name__)
_service = None

def get_service():
    global _service
    if _service is None:
        config_path = os.environ.get('FEATURE_SERVICE_CONFIG', 'config/service.ini')
        _service = FeatureService.from_config_file(config_path)
    return _service

def main(req: func.HttpRequest) -> func.HttpResponse:
    try:
        service = get_service()
        where = req.params.get('where', '1=1')
        out_fields = req.params.get('outFields', '*')
        return_geometry = req.params.get('returnGeometry', 'true').lower() == 'true'
        max_records = int(req.params.get('maxRecordCount', '1000'))
        result_offset = int(req.params.get('resultOffset', '0'))
        return_count_only = req.params.get('returnCountOnly', 'false').lower() == 'true'
        
        results = service.query(
            where=where,
            out_fields=out_fields,
            return_geometry=return_geometry,
            max_records=max_records,
            result_offset=result_offset,
            return_count_only=return_count_only
        )
        
        return func.HttpResponse(
            body=json.dumps(results, indent=2),
            mimetype="application/json",
            status_code=200
        )
    except Exception as e:
        logger.error(f"Query error: {e}")
        return func.HttpResponse(
            body=json.dumps({"error": str(e)}),
            mimetype="application/json",
            status_code=500
        )
EOF

# Add Features endpoint
mkdir -p AddFeatures
cat > AddFeatures/function.json << 'EOF'
{
  "scriptFile": "__init__.py",
  "bindings": [
    {
      "authLevel": "function",
      "type": "httpTrigger",
      "direction": "in",
      "name": "req",
      "methods": ["post"],
      "route": "FeatureServer/0/addFeatures"
    },
    {
      "type": "http",
      "direction": "out",
      "name": "$return"
    }
  ]
}
EOF

cat > AddFeatures/__init__.py << 'EOF'
import azure.functions as func
import json
import logging
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from geoservice_on_azure import FeatureService

logger = logging.getLogger(__name__)
_service = None

def get_service():
    global _service
    if _service is None:
        config_path = os.environ.get('FEATURE_SERVICE_CONFIG', 'config/service.ini')
        _service = FeatureService.from_config_file(config_path)
    return _service

def main(req: func.HttpRequest) -> func.HttpResponse:
    try:
        service = get_service()
        body = req.get_json()
        features = body.get('features', [])
        
        if not features:
            return func.HttpResponse(
                body=json.dumps({"error": "No features provided"}),
                mimetype="application/json",
                status_code=400
            )
        
        results = service.create_features(features)
        return func.HttpResponse(
            body=json.dumps(results, indent=2),
            mimetype="application/json",
            status_code=200
        )
    except PermissionError as e:
        return func.HttpResponse(
            body=json.dumps({"error": str(e)}),
            mimetype="application/json",
            status_code=403
        )
    except Exception as e:
        logger.error(f"Add features error: {e}")
        return func.HttpResponse(
            body=json.dumps({"error": str(e)}),
            mimetype="application/json",
            status_code=500
        )
EOF

# Create requirements.txt
cat > requirements.txt << 'EOF'
azure-functions>=1.18.0
azure-cosmos>=4.5.0
EOF

# Copy configuration file
mkdir -p config
cp "$OLDPWD/$CONFIG_FILE" config/service.ini
print_success "Configuration file copied"

# Copy package source
print_info "Copying package source..."
cp -r "$OLDPWD/src/geoservice_on_azure" .
print_success "Package source copied"

# Deploy to Azure
print_header "Deploying to Azure"
print_info "Publishing function app..."

if func azure functionapp publish "$FUNCTION_APP_NAME" --python; then
    print_success "Deployment successful!"
else
    print_error "Deployment failed"
    cd "$OLDPWD"
    rm -rf "$TEMP_DIR"
    exit 1
fi

# Clean up
cd "$OLDPWD"
rm -rf "$TEMP_DIR"
print_success "Cleaned up temporary files"

# Get function app URL
FUNCTION_URL=$(az functionapp show \
    --name "$FUNCTION_APP_NAME" \
    --resource-group "$RESOURCE_GROUP" \
    --query defaultHostName -o tsv)

# Configure Azure API Management if enabled
if [[ "$ENABLE_APIM" == true ]]; then
    print_header "Configuring Azure API Management"
    
    # Validate APIM publisher details
    if [[ -z "$APIM_PUBLISHER_EMAIL" ]]; then
        print_error "Publisher email is required for API Management (--apim-publisher-email)"
        print_warning "Skipping API Management configuration"
    elif [[ -z "$APIM_PUBLISHER_NAME" ]]; then
        print_error "Publisher name is required for API Management (--apim-publisher-name)"
        print_warning "Skipping API Management configuration"
    else
        APIM_NAME="${FUNCTION_APP_NAME}-apim"
        
        print_info "Creating API Management instance: $APIM_NAME"
        print_info "SKU: $APIM_SKU"
        
        if [[ "$APIM_SKU" == "Consumption" ]]; then
            print_warning "Consumption SKU may take 1-2 minutes to provision"
        else
            print_warning "Standard/Premium SKU may take 30-45 minutes to provision"
        fi
        
        # Create APIM instance
        if az apim create \
            --name "$APIM_NAME" \
            --resource-group "$RESOURCE_GROUP" \
            --location "$LOCATION" \
            --publisher-email "$APIM_PUBLISHER_EMAIL" \
            --publisher-name "$APIM_PUBLISHER_NAME" \
            --sku-name "$APIM_SKU" \
            --output none 2>&1; then
            print_success "API Management instance created"
        else
            print_warning "APIM creation may have failed or already exists (continuing)"
        fi
        
        # Import Function App as API
        print_info "Importing Function App as API..."
        
        # Get function app key
        FUNCTION_KEY=$(az functionapp keys list \
            --name "$FUNCTION_APP_NAME" \
            --resource-group "$RESOURCE_GROUP" \
            --query "functionKeys.default" -o tsv 2>/dev/null || echo "")
        
        if [[ -z "$FUNCTION_KEY" ]]; then
            FUNCTION_KEY=$(az functionapp function keys list \
                --name "$FUNCTION_APP_NAME" \
                --resource-group "$RESOURCE_GROUP" \
                --function-name QueryFeatures \
                --query "default" -o tsv 2>/dev/null || echo "")
        fi
        
        # Create API
        API_ID="feature-service-api"
        print_info "Creating API: $API_ID"
        
        az apim api create \
            --resource-group "$RESOURCE_GROUP" \
            --service-name "$APIM_NAME" \
            --api-id "$API_ID" \
            --path "featureservice" \
            --display-name "Feature Service API" \
            --service-url "https://$FUNCTION_URL/api" \
            --protocols "https" \
            --output none 2>/dev/null || print_warning "API may already exist"
        
        # Add operations
        print_info "Adding API operations..."
        
        # Service metadata operation
        az apim api operation create \
            --resource-group "$RESOURCE_GROUP" \
            --service-name "$APIM_NAME" \
            --api-id "$API_ID" \
            --url-template "/FeatureServer/0" \
            --method "GET" \
            --display-name "Get Service Metadata" \
            --description "Returns feature service metadata" \
            --output none 2>/dev/null || true
        
        # Query operation
        az apim api operation create \
            --resource-group "$RESOURCE_GROUP" \
            --service-name "$APIM_NAME" \
            --api-id "$API_ID" \
            --url-template "/FeatureServer/0/query" \
            --method "GET" \
            --display-name "Query Features" \
            --description "Query features with WHERE clause and other parameters" \
            --output none 2>/dev/null || true
        
        az apim api operation create \
            --resource-group "$RESOURCE_GROUP" \
            --service-name "$APIM_NAME" \
            --api-id "$API_ID" \
            --url-template "/FeatureServer/0/query" \
            --method "POST" \
            --display-name "Query Features (POST)" \
            --description "Query features with POST body" \
            --output none 2>/dev/null || true
        
        # Add features operation
        az apim api operation create \
            --resource-group "$RESOURCE_GROUP" \
            --service-name "$APIM_NAME" \
            --api-id "$API_ID" \
            --url-template "/FeatureServer/0/addFeatures" \
            --method "POST" \
            --display-name "Add Features" \
            --description "Create new features" \
            --output none 2>/dev/null || true
        
        print_success "API operations created"
        
        # Set backend authentication
        if [[ -n "$FUNCTION_KEY" ]]; then
            print_info "Configuring backend authentication..."
            
            # Create named value for function key
            az apim nv create \
                --resource-group "$RESOURCE_GROUP" \
                --service-name "$APIM_NAME" \
                --named-value-id "function-key" \
                --display-name "FunctionKey" \
                --value "$FUNCTION_KEY" \
                --secret true \
                --output none 2>/dev/null || print_warning "Named value may already exist"
            
            # Apply policy to add function key
            if [[ "$APIM_RATE_LIMIT" -gt 0 ]]; then
                RATE_LIMIT_POLICY="<rate-limit calls=\"$APIM_RATE_LIMIT\" renewal-period=\"60\" />"
            else
                RATE_LIMIT_POLICY="<!-- Rate limiting disabled -->"
            fi
            
            POLICY_XML="<policies>
    <inbound>
        <base />
        <set-query-parameter name=\"code\" exists-action=\"override\">
            <value>{{function-key}}</value>
        </set-query-parameter>
        $RATE_LIMIT_POLICY
        <cors>
            <allowed-origins>
                <origin>*</origin>
            </allowed-origins>
            <allowed-methods>
                <method>GET</method>
                <method>POST</method>
                <method>OPTIONS</method>
            </allowed-methods>
            <allowed-headers>
                <header>*</header>
            </allowed-headers>
        </cors>
    </inbound>
    <backend>
        <base />
    </backend>
    <outbound>
        <base />
    </outbound>
    <on-error>
        <base />
    </on-error>
</policies>"
            
            echo "$POLICY_XML" > /tmp/apim-policy.xml
            
            az apim api policy create \
                --resource-group "$RESOURCE_GROUP" \
                --service-name "$APIM_NAME" \
                --api-id "$API_ID" \
                --xml-file /tmp/apim-policy.xml \
                --output none 2>/dev/null || print_warning "Policy may already exist"
            
            rm /tmp/apim-policy.xml
            print_success "Backend authentication configured"
        fi
        
        # Create product
        print_info "Creating API product..."
        PRODUCT_ID="feature-service-product"
        
        az apim product create \
            --resource-group "$RESOURCE_GROUP" \
            --service-name "$APIM_NAME" \
            --product-id "$PRODUCT_ID" \
            --product-name "Feature Service" \
            --description "GeoServices-compliant feature service" \
            --subscription-required true \
            --approval-required false \
            --state "published" \
            --output none 2>/dev/null || print_warning "Product may already exist"
        
        # Add API to product
        az apim product api add \
            --resource-group "$RESOURCE_GROUP" \
            --service-name "$APIM_NAME" \
            --product-id "$PRODUCT_ID" \
            --api-id "$API_ID" \
            --output none 2>/dev/null || true
        
        print_success "API product created and published"
        
        # Get APIM gateway URL
        APIM_GATEWAY=$(az apim show \
            --name "$APIM_NAME" \
            --resource-group "$RESOURCE_GROUP" \
            --query "gatewayUrl" -o tsv)
        
        print_success "API Management configuration complete"
    fi
fi

# Clean up
cd "$OLDPWD"
rm -rf "$TEMP_DIR"
print_success "Cleaned up temporary files"

# Get function app URL
FUNCTION_URL=$(az functionapp show \
    --name "$FUNCTION_APP_NAME" \
    --resource-group "$RESOURCE_GROUP" \
    --query defaultHostName -o tsv)

print_header "Deployment Complete!"
print_success "Function app deployed successfully"
echo ""
print_info "Function App URL: https://$FUNCTION_URL"
print_info "Service Metadata: https://$FUNCTION_URL/api/FeatureServer/0"
print_info "Query Endpoint: https://$FUNCTION_URL/api/FeatureServer/0/query"
print_info "Add Features: https://$FUNCTION_URL/api/FeatureServer/0/addFeatures"
echo ""

# Display APIM information if configured
if [[ "$ENABLE_APIM" == true ]] && [[ -n "${APIM_GATEWAY:-}" ]]; then
    print_header "API Management Details"
    print_info "APIM Gateway URL: $APIM_GATEWAY"
    print_info "API Base Path: $APIM_GATEWAY/featureservice"
    print_info "Service Metadata: $APIM_GATEWAY/featureservice/FeatureServer/0"
    print_info "Query Endpoint: $APIM_GATEWAY/featureservice/FeatureServer/0/query"
    echo ""
    print_info "To create a subscription (for API access):"
    echo "  az apim product subscription create \\"
    echo "    --resource-group $RESOURCE_GROUP \\"
    echo "    --service-name $APIM_NAME \\"
    echo "    --product-id feature-service-product \\"
    echo "    --name my-subscription"
    echo ""
    print_info "To list subscriptions:"
    echo "  az apim product subscription list \\"
    echo "    --resource-group $RESOURCE_GROUP \\"
    echo "    --service-name $APIM_NAME \\"
    echo "    --product-id feature-service-product"
    echo ""
    print_info "To test via APIM (requires subscription key):"
    echo "  curl '$APIM_GATEWAY/featureservice/FeatureServer/0' \\"
    echo "    -H 'Ocp-Apim-Subscription-Key: YOUR_SUBSCRIPTION_KEY'"
    echo ""
fi

print_info "To get the function key (for direct Function App authentication):"
echo "  az functionapp keys list --name $FUNCTION_APP_NAME --resource-group $RESOURCE_GROUP"
echo ""
print_info "To test the service directly:"
echo "  curl 'https://$FUNCTION_URL/api/FeatureServer/0?code=YOUR_FUNCTION_KEY'"
echo ""
print_success "Deployment completed successfully! 🎉"
