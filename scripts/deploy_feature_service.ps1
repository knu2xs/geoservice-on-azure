<#
.SYNOPSIS
    Azure Feature Service Deployment Script for Windows

.DESCRIPTION
    This script automates the deployment of a feature service to Azure Functions.
    It creates necessary Azure resources and deploys the function app with
    proper configuration.

.PARAMETER Name
    Function app name (required)

.PARAMETER ResourceGroup
    Resource group name (default: feature-service-rg)

.PARAMETER Location
    Azure region (default: eastus)

.PARAMETER Config
    Path to feature service config file (required)

.PARAMETER CosmosEndpoint
    Cosmos DB endpoint URL

.PARAMETER CosmosKey
    Cosmos DB primary key

.PARAMETER RuntimeVersion
    Python runtime version (default: 3.11)

.PARAMETER SkipResources
    Skip resource creation if already exists

.PARAMETER EnableApim
    Enable Azure API Management integration

.PARAMETER ApimSku
    API Management SKU (default: Consumption)

.PARAMETER ApimPublisherEmail
    API Management publisher email (required if EnableApim)

.PARAMETER ApimPublisherName
    API Management publisher name (required if EnableApim)

.PARAMETER ApimRateLimit
    API Management rate limit calls per minute (default: 10000, 0 to disable)

.EXAMPLE
    .\scripts\deploy_feature_service.ps1 -Name myfeatureservice -Config config\my_service.ini

.EXAMPLE
    $env:COSMOS_ENDPOINT = "https://account.documents.azure.com:443/"
    $env:COSMOS_KEY = "your-key"
    .\scripts\deploy_feature_service.ps1 -Name myfeatureservice -Config config\my_service.ini

.EXAMPLE
    .\scripts\deploy_feature_service.ps1 `
        -Name myfeatureservice `
        -ResourceGroup my-rg `
        -Location westus2 `
        -Config config\my_service.ini `
        -CosmosEndpoint "https://account.documents.azure.com:443/" `
        -CosmosKey "your-key"

.EXAMPLE
    .\scripts\deploy_feature_service.ps1 `
        -Name myfeatureservice `
        -Config config\my_service.ini `
        -EnableApim `
        -ApimPublisherEmail "admin@example.com" `
        -ApimPublisherName "My Company"

.NOTES
    Prerequisites:
    - Azure CLI installed and logged in (az login)
    - Azure Functions Core Tools installed
    - Python 3.9+ installed
    - Feature service configuration file
#>

[CmdletBinding()]
param(
    [Parameter(Mandatory=$true, HelpMessage="Function app name")]
    [Alias("n")]
    [string]$Name,

    [Parameter(Mandatory=$false)]
    [Alias("g")]
    [string]$ResourceGroup = "feature-service-rg",

    [Parameter(Mandatory=$false)]
    [Alias("l")]
    [string]$Location = "eastus",

    [Parameter(Mandatory=$true, HelpMessage="Path to feature service config file")]
    [Alias("c")]
    [string]$Config,

    [Parameter(Mandatory=$false)]
    [Alias("e")]
    [string]$CosmosEndpoint,

    [Parameter(Mandatory=$false)]
    [Alias("k")]
    [string]$CosmosKey,

    [Parameter(Mandatory=$false)]
    [string]$RuntimeVersion = "3.11",

    [Parameter(Mandatory=$false)]
    [switch]$SkipResources,

    [Parameter(Mandatory=$false)]
    [switch]$EnableApim,

    [Parameter(Mandatory=$false)]
    [string]$ApimSku = "Consumption",

    [Parameter(Mandatory=$false)]
    [string]$ApimPublisherEmail,

    [Parameter(Mandatory=$false)]
    [string]$ApimPublisherName,

    [Parameter(Mandatory=$false)]
    [int]$ApimRateLimit = 10000,

    [Parameter(Mandatory=$false)]
    [Alias("h")]
    [switch]$Help
)

# Stop on errors
$ErrorActionPreference = "Stop"

# Function to print colored messages
function Write-Info {
    param([string]$Message)
    Write-Host "ℹ $Message" -ForegroundColor Blue
}

function Write-Success {
    param([string]$Message)
    Write-Host "✓ $Message" -ForegroundColor Green
}

function Write-Error-Message {
    param([string]$Message)
    Write-Host "✗ $Message" -ForegroundColor Red
}

function Write-Warning-Message {
    param([string]$Message)
    Write-Host "⚠ $Message" -ForegroundColor Yellow
}

function Write-Header {
    param([string]$Message)
    Write-Host ""
    Write-Host "═══════════════════════════════════════════════════════════" -ForegroundColor Blue
    Write-Host " $Message" -ForegroundColor Blue
    Write-Host "═══════════════════════════════════════════════════════════" -ForegroundColor Blue
    Write-Host ""
}

# Show help if requested
if ($Help) {
    Get-Help $MyInvocation.MyCommand.Path -Detailed
    exit 0
}

# Validate required parameters
if (-not $Name) {
    Write-Error-Message "Function app name is required (-Name)"
    Get-Help $MyInvocation.MyCommand.Path -Parameter Name
    exit 1
}

if (-not $Config) {
    Write-Error-Message "Configuration file is required (-Config)"
    Get-Help $MyInvocation.MyCommand.Path -Parameter Config
    exit 1
}

if (-not (Test-Path $Config)) {
    Write-Error-Message "Configuration file not found: $Config"
    exit 1
}

# Get Cosmos DB credentials from environment if not provided
if (-not $CosmosEndpoint) {
    $CosmosEndpoint = $env:COSMOS_ENDPOINT
}
if (-not $CosmosKey) {
    $CosmosKey = $env:COSMOS_KEY
}

if (-not $CosmosEndpoint -or -not $CosmosKey) {
    Write-Error-Message "Cosmos DB credentials required. Provide via:"
    Write-Host "  - Command line: -CosmosEndpoint and -CosmosKey"
    Write-Host "  - Environment: `$env:COSMOS_ENDPOINT and `$env:COSMOS_KEY"
    exit 1
}

# Derived names
$FunctionAppName = $Name
$StorageAccountName = "$($FunctionAppName)storage"
# Remove hyphens and ensure lowercase for storage account name
$StorageAccountName = $StorageAccountName.Replace("-", "").ToLower()
# Truncate to 24 characters (Azure limit)
if ($StorageAccountName.Length -gt 24) {
    $StorageAccountName = $StorageAccountName.Substring(0, 24)
}

Write-Header "Azure Feature Service Deployment"
Write-Info "Function App Name: $FunctionAppName"
Write-Info "Resource Group: $ResourceGroup"
Write-Info "Location: $Location"
Write-Info "Storage Account: $StorageAccountName"
Write-Info "Configuration: $Config"
Write-Info "Python Runtime: $RuntimeVersion"
Write-Host ""

# Check if Azure CLI is installed
try {
    $null = Get-Command az -ErrorAction Stop
} catch {
    Write-Error-Message "Azure CLI is not installed. Please install it first."
    Write-Host "Visit: https://docs.microsoft.com/cli/azure/install-azure-cli"
    exit 1
}

# Check if Azure Functions Core Tools is installed
try {
    $null = Get-Command func -ErrorAction Stop
} catch {
    Write-Error-Message "Azure Functions Core Tools is not installed."
    Write-Host "Install with: npm install -g azure-functions-core-tools@4"
    exit 1
}

# Check if logged in to Azure
Write-Info "Checking Azure login status..."
try {
    $null = az account show 2>$null
    Write-Success "Azure CLI authenticated"
} catch {
    Write-Error-Message "Not logged in to Azure. Please run: az login"
    exit 1
}

# Get subscription ID
$SubscriptionId = az account show --query id -o tsv
Write-Info "Using subscription: $SubscriptionId"

if (-not $SkipResources) {
    # Create resource group
    Write-Header "Creating Azure Resources"
    Write-Info "Creating resource group..."
    try {
        az group create `
            --name $ResourceGroup `
            --location $Location `
            --output none 2>$null
        Write-Success "Resource group created: $ResourceGroup"
    } catch {
        Write-Warning-Message "Resource group may already exist (continuing)"
    }

    # Create storage account
    Write-Info "Creating storage account..."
    try {
        az storage account create `
            --name $StorageAccountName `
            --resource-group $ResourceGroup `
            --location $Location `
            --sku Standard_LRS `
            --output none 2>$null
        Write-Success "Storage account created: $StorageAccountName"
    } catch {
        Write-Warning-Message "Storage account may already exist (continuing)"
    }

    # Create function app
    Write-Info "Creating function app..."
    try {
        az functionapp create `
            --resource-group $ResourceGroup `
            --consumption-plan-location $Location `
            --runtime python `
            --runtime-version $RuntimeVersion `
            --functions-version 4 `
            --name $FunctionAppName `
            --storage-account $StorageAccountName `
            --os-type Linux `
            --output none
        Write-Success "Function app created: $FunctionAppName"
    } catch {
        Write-Error-Message "Failed to create function app"
        Write-Host $_.Exception.Message
        exit 1
    }
} else {
    Write-Info "Skipping resource creation (-SkipResources)"
}

# Configure application settings
Write-Header "Configuring Application Settings"
Write-Info "Setting environment variables..."

try {
    az functionapp config appsettings set `
        --name $FunctionAppName `
        --resource-group $ResourceGroup `
        --settings `
            COSMOS_ENDPOINT="$CosmosEndpoint" `
            COSMOS_KEY="$CosmosKey" `
            FEATURE_SERVICE_CONFIG="/home/site/wwwroot/config/service.ini" `
            PYTHON_ENABLE_WORKER_EXTENSIONS=1 `
        --output none
    Write-Success "Application settings configured"
} catch {
    Write-Error-Message "Failed to configure application settings"
    Write-Host $_.Exception.Message
    exit 1
}

# Create temporary deployment directory
Write-Header "Preparing Deployment"
$TempDir = New-Item -ItemType Directory -Path (Join-Path $env:TEMP ([System.Guid]::NewGuid().ToString()))
Write-Info "Created temporary directory: $TempDir"

try {
    # Create function app structure
    Write-Info "Creating function app structure..."
    Push-Location $TempDir

    # Initialize function app
    func init . --python --worker-runtime python | Out-Null

    # Create functions
    Write-Info "Creating function endpoints..."

    # Root endpoint - ServiceMetadata
    New-Item -ItemType Directory -Path "ServiceMetadata" -Force | Out-Null
    
    @'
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
'@ | Out-File -FilePath "ServiceMetadata\function.json" -Encoding UTF8

    @'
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
'@ | Out-File -FilePath "ServiceMetadata\__init__.py" -Encoding UTF8

    # Query endpoint
    New-Item -ItemType Directory -Path "QueryFeatures" -Force | Out-Null
    
    @'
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
'@ | Out-File -FilePath "QueryFeatures\function.json" -Encoding UTF8

    @'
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
'@ | Out-File -FilePath "QueryFeatures\__init__.py" -Encoding UTF8

    # Add Features endpoint
    New-Item -ItemType Directory -Path "AddFeatures" -Force | Out-Null
    
    @'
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
'@ | Out-File -FilePath "AddFeatures\function.json" -Encoding UTF8

    @'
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
'@ | Out-File -FilePath "AddFeatures\__init__.py" -Encoding UTF8

    # Create requirements.txt
    @'
azure-functions>=1.18.0
azure-cosmos>=4.5.0
'@ | Out-File -FilePath "requirements.txt" -Encoding UTF8

    # Copy configuration file
    New-Item -ItemType Directory -Path "config" -Force | Out-Null
    Copy-Item -Path (Resolve-Path $Config) -Destination "config\service.ini"
    Write-Success "Configuration file copied"

    # Copy package source
    Write-Info "Copying package source..."
    $SourcePath = Join-Path $PSScriptRoot "..\src\geoservice_on_azure"
    if (Test-Path $SourcePath) {
        Copy-Item -Path $SourcePath -Destination "." -Recurse -Force
        Write-Success "Package source copied"
    } else {
        Write-Error-Message "Package source not found: $SourcePath"
        throw "Package source not found"
    }

    # Deploy to Azure
    Write-Header "Deploying to Azure"
    Write-Info "Publishing function app..."

    try {
        func azure functionapp publish $FunctionAppName --python
        Write-Success "Deployment successful!"
    } catch {
        Write-Error-Message "Deployment failed"
        Write-Host $_.Exception.Message
        throw
    }

} catch {
    Write-Error-Message "Deployment process failed: $($_.Exception.Message)"
    Pop-Location
    Remove-Item -Path $TempDir -Recurse -Force -ErrorAction SilentlyContinue
    exit 1
} finally {
    # Clean up
    Pop-Location
    Remove-Item -Path $TempDir -Recurse -Force -ErrorAction SilentlyContinue
    Write-Success "Cleaned up temporary files"
}

# Get function app URL
$FunctionUrl = az functionapp show `
    --name $FunctionAppName `
    --resource-group $ResourceGroup `
    --query defaultHostName -o tsv

# Configure Azure API Management if enabled
if ($EnableApim) {
    Write-Header "Configuring Azure API Management"
    
    # Validate APIM publisher details
    if (-not $ApimPublisherEmail) {
        Write-Error-Message "Publisher email is required for API Management (-ApimPublisherEmail)"
        Write-Warning-Message "Skipping API Management configuration"
    } elseif (-not $ApimPublisherName) {
        Write-Error-Message "Publisher name is required for API Management (-ApimPublisherName)"
        Write-Warning-Message "Skipping API Management configuration"
    } else {
        $ApimName = "$FunctionAppName-apim"
        
        Write-Info "Creating API Management instance: $ApimName"
        Write-Info "SKU: $ApimSku"
        
        if ($ApimSku -eq "Consumption") {
            Write-Warning-Message "Consumption SKU may take 1-2 minutes to provision"
        } else {
            Write-Warning-Message "Standard/Premium SKU may take 30-45 minutes to provision"
        }
        
        # Create APIM instance
        try {
            az apim create `
                --name $ApimName `
                --resource-group $ResourceGroup `
                --location $Location `
                --publisher-email $ApimPublisherEmail `
                --publisher-name $ApimPublisherName `
                --sku-name $ApimSku `
                --output none 2>&1 | Out-Null
            Write-Success "API Management instance created"
        } catch {
            Write-Warning-Message "APIM creation may have failed or already exists (continuing)"
        }
        
        # Import Function App as API
        Write-Info "Importing Function App as API..."
        
        # Get function app key
        $FunctionKey = ""
        try {
            $FunctionKey = az functionapp keys list `
                --name $FunctionAppName `
                --resource-group $ResourceGroup `
                --query "functionKeys.default" -o tsv 2>$null
        } catch {}
        
        if (-not $FunctionKey) {
            try {
                $FunctionKey = az functionapp function keys list `
                    --name $FunctionAppName `
                    --resource-group $ResourceGroup `
                    --function-name QueryFeatures `
                    --query "default" -o tsv 2>$null
            } catch {}
        }
        
        # Create API
        $ApiId = "feature-service-api"
        Write-Info "Creating API: $ApiId"
        
        try {
            az apim api create `
                --resource-group $ResourceGroup `
                --service-name $ApimName `
                --api-id $ApiId `
                --path "featureservice" `
                --display-name "Feature Service API" `
                --service-url "https://$FunctionUrl/api" `
                --protocols "https" `
                --output none 2>$null
        } catch {
            Write-Warning-Message "API may already exist"
        }
        
        # Add operations
        Write-Info "Adding API operations..."
        
        # Service metadata operation
        try {
            az apim api operation create `
                --resource-group $ResourceGroup `
                --service-name $ApimName `
                --api-id $ApiId `
                --url-template "/FeatureServer/0" `
                --method "GET" `
                --display-name "Get Service Metadata" `
                --description "Returns feature service metadata" `
                --output none 2>$null
        } catch {}
        
        # Query operations
        try {
            az apim api operation create `
                --resource-group $ResourceGroup `
                --service-name $ApimName `
                --api-id $ApiId `
                --url-template "/FeatureServer/0/query" `
                --method "GET" `
                --display-name "Query Features" `
                --description "Query features with WHERE clause and other parameters" `
                --output none 2>$null
        } catch {}
        
        try {
            az apim api operation create `
                --resource-group $ResourceGroup `
                --service-name $ApimName `
                --api-id $ApiId `
                --url-template "/FeatureServer/0/query" `
                --method "POST" `
                --display-name "Query Features (POST)" `
                --description "Query features with POST body" `
                --output none 2>$null
        } catch {}
        
        # Add features operation
        try {
            az apim api operation create `
                --resource-group $ResourceGroup `
                --service-name $ApimName `
                --api-id $ApiId `
                --url-template "/FeatureServer/0/addFeatures" `
                --method "POST" `
                --display-name "Add Features" `
                --description "Create new features" `
                --output none 2>$null
        } catch {}
        
        Write-Success "API operations created"
        
        # Set backend authentication
        if ($FunctionKey) {
            Write-Info "Configuring backend authentication..."
            
            # Create named value for function key
            try {
                az apim nv create `
                    --resource-group $ResourceGroup `
                    --service-name $ApimName `
                    --named-value-id "function-key" `
                    --display-name "FunctionKey" `
                    --value $FunctionKey `
                    --secret true `
                    --output none 2>$null
            } catch {
                Write-Warning-Message "Named value may already exist"
            }
            
            # Apply policy to add function key
            if ($ApimRateLimit -gt 0) {
                $RateLimitPolicy = "<rate-limit calls=`"$ApimRateLimit`" renewal-period=`"60`" />"
            } else {
                $RateLimitPolicy = "<!-- Rate limiting disabled -->"
            }
            
            $PolicyXml = @"
<policies>
    <inbound>
        <base />
        <set-query-parameter name="code" exists-action="override">
            <value>{{function-key}}</value>
        </set-query-parameter>
        $RateLimitPolicy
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
</policies>
'@
            
            $TempPolicyFile = [System.IO.Path]::GetTempFileName()
            $PolicyXml | Out-File -FilePath $TempPolicyFile -Encoding UTF8
            
            try {
                az apim api policy create `
                    --resource-group $ResourceGroup `
                    --service-name $ApimName `
                    --api-id $ApiId `
                    --xml-file $TempPolicyFile `
                    --output none 2>$null
            } catch {
                Write-Warning-Message "Policy may already exist"
            }
            
            Remove-Item -Path $TempPolicyFile -Force -ErrorAction SilentlyContinue
            Write-Success "Backend authentication configured"
        }
        
        # Create product
        Write-Info "Creating API product..."
        $ProductId = "feature-service-product"
        
        try {
            az apim product create `
                --resource-group $ResourceGroup `
                --service-name $ApimName `
                --product-id $ProductId `
                --product-name "Feature Service" `
                --description "GeoServices-compliant feature service" `
                --subscription-required true `
                --approval-required false `
                --state "published" `
                --output none 2>$null
        } catch {
            Write-Warning-Message "Product may already exist"
        }
        
        # Add API to product
        try {
            az apim product api add `
                --resource-group $ResourceGroup `
                --service-name $ApimName `
                --product-id $ProductId `
                --api-id $ApiId `
                --output none 2>$null
        } catch {}
        
        Write-Success "API product created and published"
        
        # Get APIM gateway URL
        $ApimGateway = az apim show `
            --name $ApimName `
            --resource-group $ResourceGroup `
            --query "gatewayUrl" -o tsv
        
        Write-Success "API Management configuration complete"
    }
}

Write-Header "Deployment Complete!"
Write-Success "Function app deployed successfully"
Write-Host ""
Write-Info "Function App URL: https://$FunctionUrl"
Write-Info "Service Metadata: https://$FunctionUrl/api/FeatureServer/0"
Write-Info "Query Endpoint: https://$FunctionUrl/api/FeatureServer/0/query"
Write-Info "Add Features: https://$FunctionUrl/api/FeatureServer/0/addFeatures"
Write-Host ""

# Display APIM information if configured
if ($EnableApim -and $ApimGateway) {
    Write-Header "API Management Details"
    Write-Info "APIM Gateway URL: $ApimGateway"
    Write-Info "API Base Path: $ApimGateway/featureservice"
    Write-Info "Service Metadata: $ApimGateway/featureservice/FeatureServer/0"
    Write-Info "Query Endpoint: $ApimGateway/featureservice/FeatureServer/0/query"
    Write-Host ""
    Write-Info "To create a subscription (for API access):"
    Write-Host "  az apim product subscription create \"
    Write-Host "    --resource-group $ResourceGroup \"
    Write-Host "    --service-name $ApimName \"
    Write-Host "    --product-id feature-service-product \"
    Write-Host "    --name my-subscription"
    Write-Host ""
    Write-Info "To list subscriptions:"
    Write-Host "  az apim product subscription list \"
    Write-Host "    --resource-group $ResourceGroup \"
    Write-Host "    --service-name $ApimName \"
    Write-Host "    --product-id feature-service-product"
    Write-Host ""
    Write-Info "To test via APIM (requires subscription key):"
    Write-Host "  curl '$ApimGateway/featureservice/FeatureServer/0' \"
    Write-Host "    -H 'Ocp-Apim-Subscription-Key: YOUR_SUBSCRIPTION_KEY'"
    Write-Host ""
}

Write-Info "To get the function key (for direct Function App authentication):"
Write-Host "  az functionapp keys list --name $FunctionAppName --resource-group $ResourceGroup"
Write-Host ""
Write-Info "To test the service directly:"
Write-Host "  curl 'https://$FunctionUrl/api/FeatureServer/0?code=YOUR_FUNCTION_KEY'"
Write-Host ""
Write-Success "Deployment completed successfully! 🎉"
