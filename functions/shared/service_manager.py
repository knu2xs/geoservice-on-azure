"""
Feature service singleton manager.

This module manages a single FeatureService instance across all function
invocations to optimize Cosmos DB connection reuse and performance.
"""

import os
import logging
from pathlib import Path
from typing import Optional

from geoservice_on_azure import FeatureService

logger = logging.getLogger(__name__)

# Singleton instance
_feature_service: Optional[FeatureService] = None


def get_feature_service() -> FeatureService:
    """
    Get or initialize the feature service singleton.

    This function ensures only one FeatureService instance is created across
    all function invocations, enabling connection pooling and reducing
    initialization overhead.

    The configuration file path is determined by:
        1. FEATURE_SERVICE_CONFIG environment variable
        2. Default: config/feature_service.yml

    Cosmos DB credentials are loaded from:
        1. Environment variables (COSMOS_ENDPOINT, COSMOS_KEY)
        2. Configuration file secrets section

    Returns:
        FeatureService: Initialized feature service instance.

    Raises:
        FileNotFoundError: If configuration file not found.
        ValueError: If required configuration is missing.
    """
    global _feature_service
    
    if _feature_service is None:
        logger.info("Initializing FeatureService singleton")
        
        # Determine config file path
        config_path_str = os.environ.get(
            "FEATURE_SERVICE_CONFIG",
            "config/feature_service.yml"
        )
        
        # Make path absolute if relative
        config_path = Path(config_path_str)
        if not config_path.is_absolute():
            # Relative to function app root
            func_root = Path(__file__).parent.parent
            config_path = func_root / config_path
        
        if not config_path.exists():
            raise FileNotFoundError(
                f"Feature service configuration not found: {config_path}"
            )
        
        logger.info(f"Loading configuration from: {config_path}")
        
        # Initialize service from config file
        # Cosmos credentials will be loaded from environment variables if available
        _feature_service = FeatureService.from_config_file(str(config_path))
        
        logger.info("FeatureService singleton initialized successfully")
    
    return _feature_service


def reset_feature_service() -> None:
    """
    Reset the feature service singleton.

    This is primarily useful for testing. In production, the singleton
    should persist across function invocations.
    """
    global _feature_service
    _feature_service = None
    logger.info("FeatureService singleton reset")
