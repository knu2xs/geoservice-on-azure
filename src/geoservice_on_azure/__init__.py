__title__ = "geoservice-on-azure"
"""
geoservice-on-azure package.

A Python package for creating GeoServices REST API-compliant feature services
backed by Azure Cosmos DB and deployed via Azure Functions.
"""

from ._main import FeatureService
from .utils import (
    CosmosDBClient,
    validate_feature_service_config,
    validate_secrets_config,
    validate_config_file,
    print_validation_report,
    ConfigValidationError
)
from .data_loaders import (
    GeoParquetLoader,
    GeoJSONLoader,
    FeatureClassLoader,
    DataLoaderError
)

__version__ = "0.0.0"
__author__ = "Joel McCune (https://github.com/knu2xs)"
__license__ = "Apache 2.0"
__copyright__ = "Copyright 2023 by Joel McCune (https://github.com/knu2xs)"

# add specific imports below if you want to organize your code into modules
from . import utils

__all__ = [
    "FeatureService",
    "CosmosDBClient",
    "validate_feature_service_config",
    "validate_secrets_config",
    "validate_config_file",
    "print_validation_report",
    "ConfigValidationError",
    "GeoParquetLoader",
    "GeoJSONLoader",
    "FeatureClassLoader",
    "DataLoaderError",
    "utils"
]

# configure package-level logging
logger = utils.get_logger("geoservice_on_azure", level="DEBUG", add_stream_handler=False)
