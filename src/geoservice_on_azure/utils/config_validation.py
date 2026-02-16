"""
Configuration validation utilities for feature service definitions.

This module provides functions to validate feature service configuration files,
ensuring all required settings are present and correctly formatted before
service initialization.
"""

from typing import Dict, List, Tuple, Optional, Any
import yaml
from pathlib import Path

from . import get_logger

logger = get_logger(__name__, level="DEBUG", add_stream_handler=False)
"""Module level logger for configuration validation operations"""


class ConfigValidationError(Exception):
    """Exception raised when configuration validation fails."""
    pass


def validate_feature_service_config(config: Dict[str, Any]) -> Tuple[bool, List[str]]:
    """
    Validate a feature service configuration.

    Checks that all required sections and options are present and properly
    formatted according to the feature service specification.

    Args:
        config: Dictionary containing the configuration to validate.

    Returns:
        Tuple of (is_valid, error_messages). is_valid is True if configuration
        passes all validation checks, False otherwise. error_messages contains
        a list of validation error descriptions.

    ``` python
    with open("config/my_service.yml", 'r') as f:
        config = yaml.safe_load(f)
    
    is_valid, errors = validate_feature_service_config(config)
    if not is_valid:
        for error in errors:
            print(f"Error: {error}")
    ```
    """
    errors = []
    
    # Validate required sections
    required_sections = ["service", "cosmos", "geometry", "fields", "capabilities"]
    for section in required_sections:
        if section not in config:
            errors.append(f"Missing required section: {section}")
    
    # Validate [service] section
    if "service" in config:
        errors.extend(_validate_service_section(config))
    
    # Validate [cosmos] section
    if "cosmos" in config:
        errors.extend(_validate_cosmos_section(config))
    
    # Validate [geometry] section
    if "geometry" in config:
        errors.extend(_validate_geometry_section(config))
    
    # Validate [fields] section
    if "fields" in config:
        errors.extend(_validate_fields_section(config))
    
    # Validate [capabilities] section
    if "capabilities" in config:
        errors.extend(_validate_capabilities_section(config))
    
    # Validate [advanced] section if present
    if "advanced" in config:
        errors.extend(_validate_advanced_section(config))
    
    is_valid = len(errors) == 0
    return is_valid, errors


def _validate_service_section(config: Dict[str, Any]) -> List[str]:
    """
    Validate the [service] section of configuration.

    Args:
        config: Configuration dictionary.

    Returns:
        List of validation error messages.
    """
    errors = []
    service_config = config.get("service", {})
    
    # Required options
    required_options = ["name", "description"]
    for option in required_options:
        if option not in service_config:
            errors.append(f"Missing required option in [service]: {option}")
    
    # Validate max_record_count if present
    if "max_record_count" in service_config:
        max_records = service_config["max_record_count"]
        if not isinstance(max_records, int):
            errors.append("max_record_count must be a valid integer")
        elif max_records < 1:
            errors.append("max_record_count must be greater than 0")
        elif max_records > 10000:
            errors.append("max_record_count should not exceed 10000 for performance reasons")
    
    # Validate supported_query_formats if present
    if "supported_query_formats" in service_config:
        formats = service_config["supported_query_formats"]
        if isinstance(formats, str):
            formats = [f.strip() for f in formats.split(",")]
        valid_formats = ["JSON", "GeoJSON", "PBF", "GEOJSON", "json", "geojson", "pbf"]
        for fmt in formats:
            fmt_str = fmt.strip() if isinstance(fmt, str) else str(fmt)
            if fmt_str not in valid_formats:
                errors.append(f"Invalid query format: {fmt_str}")
    
    return errors


def _validate_cosmos_section(config: Dict[str, Any]) -> List[str]:
    """
    Validate the [cosmos] section of configuration.

    Args:
        config: Configuration dictionary.

    Returns:
        List of validation error messages.
    """
    errors = []
    cosmos_config = config.get("cosmos", {})
    
    # Required options
    required_options = ["database_name", "container_name"]
    for option in required_options:
        if option not in cosmos_config:
            errors.append(f"Missing required option in [cosmos]: {option}")
    
    # Validate partition_key_path if present
    if "partition_key_path" in cosmos_config:
        path = cosmos_config["partition_key_path"]
        if not path.startswith("/"):
            errors.append("partition_key_path must start with '/'")
    
    # Validate hierarchical_partition_keys if present
    if "hierarchical_partition_keys" in cosmos_config:
        keys = cosmos_config["hierarchical_partition_keys"]
        if isinstance(keys, str):
            keys = [k.strip() for k in keys.split(",")]
        for key in keys:
            if not key.startswith("/"):
                errors.append(f"Hierarchical partition key must start with '/': {key}")
    
    return errors


def _validate_geometry_section(config: Dict[str, Any]) -> List[str]:
    """
    Validate the [geometry] section of configuration.

    Args:
        config: Configuration dictionary.

    Returns:
        List of validation error messages.
    """
    errors = []
    geometry_config = config.get("geometry", {})
    
    # Validate geometry_type if present
    if "geometry_type" in geometry_config:
        geom_type = geometry_config["geometry_type"]
        valid_types = [
            "esriGeometryPoint",
            "esriGeometryMultipoint",
            "esriGeometryPolyline",
            "esriGeometryPolygon",
            "esriGeometryEnvelope"
        ]
        if geom_type not in valid_types:
            errors.append(f"Invalid geometry_type: {geom_type}. Must be one of {valid_types}")
    
    # Validate spatial_reference if present
    if "spatial_reference" in geometry_config:
        wkid = geometry_config["spatial_reference"]
        if not isinstance(wkid, int):
            errors.append("spatial_reference must be a valid integer WKID")
        else:
            # Common spatial references
            common_wkids = [4326, 3857, 102100, 4269, 3395]
            if wkid not in common_wkids:
                logger.warning(
                    f"Uncommon spatial reference WKID: {wkid}. "
                    f"Common WKIDs are {common_wkids}"
                )
    
    return errors


def _validate_fields_section(config: Dict[str, Any]) -> List[str]:
    """
    Validate the [fields] section of configuration.

    Args:
        config: Configuration dictionary.

    Returns:
        List of validation error messages.
    """
    errors = []
    fields_config = config.get("fields", {})
    
    # OBJECTID field is required
    if "object_id_field" not in fields_config:
        errors.append("Missing required option in [fields]: object_id_field")
    else:
        oid_field = fields_config["object_id_field"]
        if not isinstance(oid_field, dict):
            errors.append("object_id_field must be a dictionary with name, type, alias, nullable")
        elif "name" not in oid_field or "type" not in oid_field:
            errors.append("object_id_field must have 'name' and 'type' properties")
    
    # Validate field configurations
    valid_field_types = [
        "esriFieldTypeOID",
        "esriFieldTypeGlobalID",
        "esriFieldTypeString",
        "esriFieldTypeInteger",
        "esriFieldTypeSmallInteger",
        "esriFieldTypeDouble",
        "esriFieldTypeSingle",
        "esriFieldTypeDate",
        "esriFieldTypeGeometry",
        "esriFieldTypeBlob",
        "esriFieldTypeRaster",
        "esriFieldTypeGUID",
        "esriFieldTypeXML"
    ]
    
    # Validate all field definitions
    for field_key in ["object_id_field", "global_id_field"]:
        if field_key in fields_config:
            field_def = fields_config[field_key]
            if isinstance(field_def, dict):
                field_type = field_def.get("type")
                if field_type and field_type not in valid_field_types:
                    errors.append(
                        f"Invalid field type in {field_key}: {field_type}. "
                        f"Must be one of {valid_field_types}"
                    )
                
                # Validate nullable flag if present
                if "nullable" in field_def:
                    nullable = field_def["nullable"]
                    if not isinstance(nullable, bool):
                        errors.append(f"Invalid nullable value in {field_key}: must be boolean")
    
    # Validate additional_fields if present
    if "additional_fields" in fields_config:
        additional_fields = fields_config["additional_fields"]
        if not isinstance(additional_fields, list):
            errors.append("additional_fields must be a list")
        else:
            for idx, field_def in enumerate(additional_fields):
                if not isinstance(field_def, dict):
                    errors.append(f"Field definition at index {idx} must be a dictionary")
                    continue
                
                if "name" not in field_def:
                    errors.append(f"Field at index {idx} missing required 'name' property")
                
                if "type" not in field_def:
                    errors.append(f"Field at index {idx} missing required 'type' property")
                elif field_def["type"] not in valid_field_types:
                    errors.append(
                        f"Invalid field type at index {idx}: {field_def['type']}. "
                        f"Must be one of {valid_field_types}"
                    )
                
                if "nullable" in field_def and not isinstance(field_def["nullable"], bool):
                    errors.append(f"Invalid nullable value at index {idx}: must be boolean")
    
    return errors


def _validate_capabilities_section(config: Dict[str, Any]) -> List[str]:
    """
    Validate the [capabilities] section of configuration.

    Args:
        config: Configuration dictionary.

    Returns:
        List of validation error messages.
    """
    errors = []
    capabilities_config = config.get("capabilities", {})
    
    # Valid capability options (all boolean)
    valid_capabilities = ["query", "create", "update", "delete", "sync", "extract"]
    
    for option, value in capabilities_config.items():
        if option not in valid_capabilities:
            errors.append(f"Unknown capability option: {option}")
        elif not isinstance(value, bool):
            errors.append(f"Capability '{option}' must be a boolean (true/false)")
    
    return errors


def _validate_advanced_section(config: Dict[str, Any]) -> List[str]:
    """
    Validate the [advanced] section of configuration.

    Args:
        config: Configuration dictionary.

    Returns:
        List of validation error messages.
    """
    errors = []
    advanced_config = config.get("advanced", {})
    
    # Validate integer options
    int_options = ["max_batch_size", "default_page_size", "cache_max_age"]
    for option in int_options:
        if option in advanced_config:
            value = advanced_config[option]
            if not isinstance(value, int):
                errors.append(f"{option} must be a valid integer")
            else:
                if option == "max_batch_size" and (value < 1 or value > 1000):
                    errors.append("max_batch_size should be between 1 and 1000")
                if option == "default_page_size" and (value < 1 or value > 10000):
                    errors.append("default_page_size should be between 1 and 10000")
                if option == "cache_max_age" and value < 0:
                    errors.append("cache_max_age must be non-negative")
    
    # Validate boolean options
    bool_options = ["enable_z_values", "enable_m_values", "has_attachments"]
    for option in bool_options:
        if option in advanced_config:
            value = advanced_config[option]
            if not isinstance(value, bool):
                errors.append(f"{option} must be a boolean (true/false)")
    
    return errors


def validate_secrets_config(config: Dict[str, Any]) -> Tuple[bool, List[str]]:
    """
    Validate secrets configuration for Cosmos DB connection.

    Args:
        config: Dictionary containing secrets configuration.

    Returns:
        Tuple of (is_valid, error_messages).

    !!! note
        This validation is optional if credentials are provided via
        environment variables (COSMOS_ENDPOINT, COSMOS_KEY).

    ``` python
    with open("config/secrets.yml", 'r') as f:
        secrets = yaml.safe_load(f)
    
    is_valid, errors = validate_secrets_config(secrets)
    ```
    """
    errors = []
    
    # Check for cosmos or cosmos_db section
    cosmos_config = config.get("cosmos") or config.get("cosmos_db")
    if not cosmos_config:
        errors.append("Missing 'cosmos' or 'cosmos_db' section in secrets configuration")
        return False, errors
    
    # Required options
    required_options = ["endpoint", "key"]
    for option in required_options:
        if option not in cosmos_config:
            errors.append(f"Missing required option in cosmos configuration: {option}")
    
    # Validate endpoint format
    if "endpoint" in cosmos_config:
        endpoint = cosmos_config["endpoint"]
        if not endpoint.startswith("https://"):
            errors.append("Cosmos DB endpoint must start with 'https://'")
        if not endpoint.endswith("/"):
            logger.warning("Cosmos DB endpoint should end with '/'")
    
    is_valid = len(errors) == 0
    return is_valid, errors


def validate_config_file(
    config_path: Path,
    secrets_path: Optional[Path] = None
) -> Tuple[bool, List[str]]:
    """
    Validate configuration file(s) for feature service.

    Args:
        config_path: Path to the main configuration file.
        secrets_path: Optional path to secrets configuration file.

    Returns:
        Tuple of (is_valid, error_messages).

    !!! tip
        Use this function to validate configuration files before deploying
        a feature service to catch configuration errors early.

    ``` python
    from pathlib import Path
    
    config_path = Path("config/my_service.yml")
    secrets_path = Path("config/secrets.yml")
    
    is_valid, errors = validate_config_file(config_path, secrets_path)
    if not is_valid:
        print("Configuration errors:")
        for error in errors:
            print(f"  - {error}")
    else:
        print("Configuration is valid!")
    ```
    """
    errors = []
    
    # Check file exists
    if not config_path.exists():
        errors.append(f"Configuration file not found: {config_path}")
        return False, errors
    
    # Load and validate main config
    try:
        with open(config_path, 'r') as f:
            config = yaml.safe_load(f)
    except Exception as e:
        errors.append(f"Failed to parse configuration file: {e}")
        return False, errors
    
    is_valid, config_errors = validate_feature_service_config(config)
    errors.extend(config_errors)
    
    # Validate secrets if provided
    if secrets_path:
        if not secrets_path.exists():
            errors.append(f"Secrets file not found: {secrets_path}")
        else:
            try:
                with open(secrets_path, 'r') as f:
                    secrets = yaml.safe_load(f)
                secrets_valid, secrets_errors = validate_secrets_config(secrets)
                if not secrets_valid:
                    errors.extend(secrets_errors)
            except Exception as e:
                errors.append(f"Failed to parse secrets file: {e}")
    
    is_valid = len(errors) == 0
    return is_valid, errors


def print_validation_report(is_valid: bool, errors: List[str]) -> None:
    """
    Print a formatted validation report.

    Args:
        is_valid: Whether validation passed.
        errors: List of error messages.

    ``` python
    is_valid, errors = validate_config_file(config_path)
    print_validation_report(is_valid, errors)
    ```
    """
    if is_valid:
        print("✓ Configuration validation passed")
    else:
        print("✗ Configuration validation failed")
        print(f"\nFound {len(errors)} error(s):")
        for i, error in enumerate(errors, 1):
            print(f"  {i}. {error}")
