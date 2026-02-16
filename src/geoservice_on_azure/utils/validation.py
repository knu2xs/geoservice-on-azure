"""
Feature service validation utilities.

This module provides utilities for testing and validating feature service
registration with ArcGIS Online.
"""

from typing import Optional

from arcgis.gis import GIS
from arcgis.features import FeatureLayer

from geoservice_on_azure.utils import get_logger

logger = get_logger("geoservice_on_azure.utils.validation", level="DEBUG", add_stream_handler=False)
"""Module level logger for validation operations"""

__all__ = ["test_feature_service_registration"]


def test_feature_service_registration(
    service_url: str,
    profile: Optional[str] = None,
    gis_url: str = "https://www.arcgis.com",
    title: str = "Test Service",
    tags: str = "test",
    cleanup: bool = True,
) -> bool:
    """
    Test registering a feature service with ArcGIS Online following best practices.

    This function attempts to add a feature service to ArcGIS Online and validates
    that it can be successfully registered, queried, and that its capabilities are
    properly detected. This is useful for validating that a custom GeoServices
    implementation meets ArcGIS Online's requirements.

    !!! tip
        Use this function during development to verify your feature service
        implementation before deploying to production.

    !!! warning
        If cleanup is False, the test service item will remain in your ArcGIS Online
        content and will need to be manually deleted.

    ``` python
    success = test_feature_service_registration(
        service_url="https://your-service-url.com/arcgis/rest/services/YourService/FeatureServer",
        profile="your_profile_name",
        gis_url="https://www.arcgis.com",
        cleanup=True
    )
    if success:
        logger.info("Feature service validation passed")
    ```

    Args:
        service_url: The URL of the feature service to test. Should be the full URL
            to the FeatureServer endpoint.
        profile: The name of the ArcGIS profile to use for authentication. If None,
            will attempt anonymous connection or use the default profile.
        gis_url: The URL of the ArcGIS Online or Portal instance to connect to.
            Defaults to "https://www.arcgis.com".
        title: Title for the test service item in ArcGIS Online.
        tags: Tags to apply to the test service item.
        cleanup: If True, the test service item will be deleted after testing.
            If False, the item will remain in your content.

    Returns:
        bool: True if the service was successfully registered and validated,
            False otherwise.

    Raises:
        Exception: May raise exceptions from arcgis.gis.GIS if connection fails
            or from arcgis.features.FeatureLayer if the service is invalid.
    """
    logger.info(f"Starting feature service registration test for: {service_url}")

    # Connect to ArcGIS Online
    try:
        if profile:
            gis = GIS(gis_url, profile=profile)
            logger.info(f"Connected to {gis_url} using profile: {profile}")
        else:
            gis = GIS(gis_url)
            logger.info(f"Connected to {gis_url} using default credentials")
    except Exception as e:
        logger.error(f"Failed to connect to {gis_url}: {str(e)}")
        return False

    # Test adding the service
    try:
        # Attempt to add as feature service
        item = gis.content.add(
            {
                "type": "Feature Service",
                "url": service_url,
                "title": title,
                "tags": tags,
            }
        )

        logger.info(f"✓ Service registered successfully: {item.id}")

        # Test querying
        layer = item.layers[0]
        features = layer.query(where="1=1", out_fields="*", return_geometry=True)
        logger.info(f"✓ Query returned {len(features)} features")

        # Test capabilities
        if "Create" in layer.properties.capabilities:
            logger.info("✓ Create capability detected")

        if "Update" in layer.properties.capabilities:
            logger.info("✓ Update capability detected")

        if "Delete" in layer.properties.capabilities:
            logger.info("✓ Delete capability detected")

        # Cleanup
        if cleanup:
            item.delete()
            logger.info("✓ Test item cleaned up successfully")
        else:
            logger.info(f"Test item not deleted. Item ID: {item.id}")

        return True

    except Exception as e:
        logger.error(f"✗ Registration failed: {str(e)}")
        return False
