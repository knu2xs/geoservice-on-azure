#!/bin/bash

###############################################################################
# Azure Feature Service Deployment Script (Updated for Python v2 Model)
#
# This script automates the deployment of a feature service to Azure Functions.
# It uses the new Python v2 programming model with functions/ directory.
#
# Prerequisites:
#   - Azure CLI installed and logged in (az login)
#   - Azure Functions Core Tools v4 installed
#   - Python 3.11+ installed
#   - Feature service configuration file
#
# Usage:
#   ./scripts/deploy_functions.sh [options]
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
#   -h, --help                Show this help message
#
# Examples:
#   # Deploy with Flex Consumption plan (recommended)
#   ./scripts/deploy_functions.sh \
#       --name myfeatureservice \
#       --resource-group my-rg \
#       --config config/my_service.yml
#
#   # Deploy with environment variables for secrets
#   export COSMOS_ENDPOINT="https://account.documents.azure.com:443/"
#   export COSMOS_KEY="your-key"
#   ./scripts/deploy_functions.sh \
#       --name myfeatureservice \
#       --config config/my_service.yml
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
PLAN_TYPE="flexconsumption"
PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
FUNCTIONS_DIR="$PROJECT_ROOT/functions"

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
Azure Feature Service Deployment Script (Python v2 Model)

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
  --plan-type TYPE          Plan type: flexconsumption, consumption, premium
  -h, --help                Show this help message

Examples:
  $0 --name myfeatureservice --config config/my_service.yml
  $0 -n myapp -g my-rg -l westus2 -c config/service.yml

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
        --plan-type)
            PLAN_TYPE="$2"
            shift 2
            ;;
        -h|--help)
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

# Make config file path absolute
if [[ ! "$CONFIG_FILE" = /* ]]; then
    CONFIG_FILE="$PROJECT_ROOT/$CONFIG_FILE"
fi

if [[ ! -f "$CONFIG_FILE" ]]; then
    print_error "Configuration file not found: $CONFIG_FILE"
    exit 1
fi

# Get Cosmos DB credentials from environment if not provided
COSMOS_ENDPOINT="${COSMOS_ENDPOINT:-${COSMOS_ENDPOINT}}"
COSMOS_KEY="${COSMOS_KEY:-${COSMOS_KEY}}"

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
print_info "Plan Type: $PLAN_TYPE"
print_info "Configuration: $(basename $CONFIG_FILE)"
print_info "Python Runtime: $RUNTIME_VERSION"
print_info "Functions Directory: $FUNCTIONS_DIR"
echo ""

# Check prerequisites
print_header "Checking Prerequisites"

# Check if Azure CLI is installed
if ! command -v az &> /dev/null; then
    print_error "Azure CLI is not installed. Please install it first."
    echo "Visit: https://docs.microsoft.com/cli/azure/install-azure-cli"
    exit 1
fi
print_success "Azure CLI installed"

# Check if Azure Functions Core Tools is installed
if ! command -v func &> /dev/null; then
    print_error "Azure Functions Core Tools is not installed."
    echo "Install with: brew install azure-functions-core-tools@4"
    exit 1
fi
print_success "Azure Functions Core Tools installed"

# Check if functions directory exists
if [[ ! -d "$FUNCTIONS_DIR" ]]; then
    print_error "Functions directory not found: $FUNCTIONS_DIR"
    exit 1
fi
print_success "Functions directory found"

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

    # Create function app based on plan type
    print_info "Creating function app ($PLAN_TYPE plan)..."
    
    case "$PLAN_TYPE" in
        flexconsumption)
            # Flex Consumption plan (recommended)
            if az functionapp create \
                --resource-group "$RESOURCE_GROUP" \
                --name "$FUNCTION_APP_NAME" \
                --storage-account "$STORAGE_ACCOUNT_NAME" \
                --runtime python \
                --runtime-version "$RUNTIME_VERSION" \
                --functions-version 4 \
                --os-type Linux \
                --flexconsumption-location "$LOCATION" \
                --output none 2>/dev/null; then
                print_success "Function app created (Flex Consumption): $FUNCTION_APP_NAME"
            else
                print_warning "Flex Consumption not available, falling back to standard consumption"
                PLAN_TYPE="consumption"
            fi
            ;;
        consumption)
            # Standard Consumption plan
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
                print_success "Function app created (Consumption): $FUNCTION_APP_NAME"
            else
                print_error "Failed to create function app"
                exit 1
            fi
            ;;
        premium)
            # Premium plan (EP1)
            PLAN_NAME="${FUNCTION_APP_NAME}-plan"
            print_info "Creating Premium plan: $PLAN_NAME"
            az functionapp plan create \
                --resource-group "$RESOURCE_GROUP" \
                --name "$PLAN_NAME" \
                --location "$LOCATION" \
                --sku EP1 \
                --is-linux \
                --output none
            
            if az functionapp create \
                --resource-group "$RESOURCE_GROUP" \
                --plan "$PLAN_NAME" \
                --runtime python \
                --runtime-version "$RUNTIME_VERSION" \
                --functions-version 4 \
                --name "$FUNCTION_APP_NAME" \
                --storage-account "$STORAGE_ACCOUNT_NAME" \
                --os-type Linux \
                --output none; then
                print_success "Function app created (Premium): $FUNCTION_APP_NAME"
            else
                print_error "Failed to create function app"
                exit 1
            fi
            ;;
        *)
            print_error "Invalid plan type: $PLAN_TYPE"
            exit 1
            ;;
    esac
    
    # Enable Application Insights
    print_info "Enabling Application Insights..."
    az monitor app-insights component create \
        --app "${FUNCTION_APP_NAME}-insights" \
        --location "$LOCATION" \
        --resource-group "$RESOURCE_GROUP" \
        --application-type web \
        --output none 2>/dev/null || print_warning "Application Insights may already exist"
    
    # Link to function app
    APPINSIGHTS_KEY=$(az monitor app-insights component show \
        --app "${FUNCTION_APP_NAME}-insights" \
        --resource-group "$RESOURCE_GROUP" \
        --query connectionString -o tsv)
    
    if [[ -n "$APPINSIGHTS_KEY" ]]; then
        az functionapp config appsettings set \
            --name "$FUNCTION_APP_NAME" \
            --resource-group "$RESOURCE_GROUP" \
            --settings APPLICATIONINSIGHTS_CONNECTION_STRING="$APPINSIGHTS_KEY" \
            --output none
        print_success "Application Insights enabled"
    fi
else
    print_info "Skipping resource creation (--skip-resources)"
fi

# Copy config file to functions directory
print_header "Preparing Deployment"
print_info "Copying configuration file..."
mkdir -p "$FUNCTIONS_DIR/config"
cp "$CONFIG_FILE" "$FUNCTIONS_DIR/config/feature_service.yml"
print_success "Configuration copied"

# Configure application settings
print_header "Configuring Application Settings"
print_info "Setting environment variables..."

if az functionapp config appsettings set \
    --name "$FUNCTION_APP_NAME" \
    --resource-group "$RESOURCE_GROUP" \
    --settings \
        COSMOS_ENDPOINT="$COSMOS_ENDPOINT" \
        COSMOS_KEY="$COSMOS_KEY" \
        FEATURE_SERVICE_CONFIG="config/feature_service.yml" \
        PYTHON_ENABLE_WORKER_EXTENSIONS="1" \
    --output none; then
    print_success "Application settings configured"
else
    print_error "Failed to configure application settings"
    exit 1
fi

# Deploy function app
print_header "Deploying Function App"
print_info "Deploying from: $FUNCTIONS_DIR"

cd "$FUNCTIONS_DIR"

# Check if virtual environment setup is needed
if [[ ! -f "requirements.txt" ]]; then
    print_error "requirements.txt not found in functions directory"
    exit 1
fi

print_info "Publishing function app..."
if func azure functionapp publish "$FUNCTION_APP_NAME" --python; then
    print_success "Function app deployed successfully"
else
    print_error "Deployment failed"
    exit 1
fi

# Get function app URL
print_header "Deployment Complete"
FUNCTION_URL=$(az functionapp show \
    --name "$FUNCTION_APP_NAME" \
    --resource-group "$RESOURCE_GROUP" \
    --query defaultHostName -o tsv)

FUNCTION_KEY=$(az functionapp keys list \
    --name "$FUNCTION_APP_NAME" \
    --resource-group "$RESOURCE_GROUP" \
    --query functionKeys.default -o tsv 2>/dev/null || echo "")

print_success "Function app deployed successfully!"
echo ""
print_info "Function App URL: https://$FUNCTION_URL"
if [[ -n "$FUNCTION_KEY" ]]; then
    print_info "Function Key: $FUNCTION_KEY"
    echo ""
    print_info "Test the service:"
    echo "  curl \"https://$FUNCTION_URL/api/FeatureServer/0?code=$FUNCTION_KEY\""
else
    echo ""
    print_info "Get function keys with:"
    echo "  az functionapp keys list --name $FUNCTION_APP_NAME --resource-group $RESOURCE_GROUP"
fi
echo ""
print_success "Deployment completed successfully!"
