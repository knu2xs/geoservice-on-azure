"""
Generate an OpenAPI specification from the feature_service.yml config.

This script reads the YAML configuration for the feature service (service metadata, fields, geometry, and capabilities)
and outputs an OpenAPI 3.0 specification (openapi.yaml) suitable for import into Azure API Management or other tools.

Usage:
    python scripts/generate_openapi_from_config.py

??? tip "Quick Start"
    - Ensure your environment includes `pyyaml` (see environment.yml)
    - Run `make openapi` or `python scripts/generate_openapi_from_config.py`
    - The OpenAPI spec will be written to `functions/config/openapi.yaml`
"""
import yaml
import sys
from pathlib import Path
from typing import Any, Dict

CONFIG_PATH = Path(__file__).parent.parent / "functions" / "config" / "feature_service.yml"
OPENAPI_PATH = Path(__file__).parent.parent / "functions" / "config" / "openapi.yaml"

FIELD_TYPE_MAP = {
    "esriFieldTypeOID": ("integer", "int64"),
    "esriFieldTypeGlobalID": ("string", None),
    "esriFieldTypeString": ("string", None),
    # Add more mappings as needed
}


def load_config(path: Path) -> Dict[str, Any]:
    """
    Load the YAML configuration file for the feature service.

    Args:
        path: Path to the YAML config file.

    Returns:
        dict: Parsed configuration as a dictionary.
    """
    with open(path, "r") as f:
        return yaml.safe_load(f)


def field_to_openapi(field: Dict[str, Any]) -> Dict[str, Any]:
    """
    Convert a field definition from the config to an OpenAPI schema property.

    Args:
        field: Field definition from the config.

    Returns:
        dict: OpenAPI schema property for the field.
    """
    t, fmt = FIELD_TYPE_MAP.get(field["type"], ("string", None))
    schema = {"type": t}
    if fmt:
        schema["format"] = fmt
    if not field.get("nullable", True):
        schema["nullable"] = False
    if "alias" in field:
        schema["description"] = field["alias"]
    return schema


def build_openapi(config: Dict[str, Any]) -> Dict[str, Any]:
    """
    Build an OpenAPI 3.0 specification dictionary from the feature service config.

    Args:
        config: Parsed feature service configuration.

    Returns:
        dict: OpenAPI specification as a dictionary.

    ??? note
        - The generated spec includes a /features endpoint with GET, POST, PUT, DELETE as supported by the config.
        - The Feature schema is built from the field definitions and geometry config.
    """
    service = config["service"]
    fields = [config["fields"]["object_id_field"],
              config["fields"]["global_id_field"]] + config["fields"].get("additional_fields", [])
    capabilities = config.get("capabilities", {})
    geometry = config.get("geometry", {})

    # Build OpenAPI spec
    openapi = {
        "openapi": "3.0.3",
        "info": {
            "title": service["name"],
            "description": service.get("description", ""),
            "version": "1.0.0",
            "contact": {},
            "license": {"name": service.get("copyright_text", "")}
        },
        "paths": {},
        "components": {"schemas": {}}
    }

    # Define Feature schema
    properties = {}
    required = []
    for field in fields:
        properties[field["name"]] = field_to_openapi(field)
        if not field.get("nullable", True):
            required.append(field["name"])
    # Geometry field
    if geometry:
        properties[geometry["geometry_field"]] = {"type": "object", "description": "Geometry"}
        required.append(geometry["geometry_field"])
    openapi["components"]["schemas"]["Feature"] = {
        "type": "object",
        "properties": properties,
        "required": required
    }

    # /features endpoint
    openapi["paths"]["/features"] = {}
    if capabilities.get("query"):
        openapi["paths"]["/features"]["get"] = {
            "summary": "Query features",
            "responses": {
                "200": {
                    "description": "A list of features",
                    "content": {
                        "application/json": {
                            "schema": {
                                "type": "object",
                                "properties": {
                                    "features": {
                                        "type": "array",
                                        "items": {"$ref": "#/components/schemas/Feature"}
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
    if capabilities.get("create"):
        openapi["paths"]["/features"]["post"] = {
            "summary": "Create a feature",
            "requestBody": {
                "required": True,
                "content": {
                    "application/json": {
                        "schema": {"$ref": "#/components/schemas/Feature"}
                    }
                }
            },
            "responses": {"201": {"description": "Feature created"}}
        }
    if capabilities.get("update"):
        openapi["paths"]["/features"]["put"] = {
            "summary": "Update a feature",
            "requestBody": {
                "required": True,
                "content": {
                    "application/json": {
                        "schema": {"$ref": "#/components/schemas/Feature"}
                    }
                }
            },
            "responses": {"200": {"description": "Feature updated"}}
        }
    if capabilities.get("delete"):
        openapi["paths"]["/features"]["delete"] = {
            "summary": "Delete a feature",
            "parameters": [
                {
                    "name": "OBJECTID",
                    "in": "query",
                    "required": True,
                    "schema": {"type": "integer"}
                }
            ],
            "responses": {"204": {"description": "Feature deleted"}}
        }
    return openapi


def main():
    """
    Main entry point for the script.

    Loads the config, builds the OpenAPI spec, and writes it to disk.
    Handles errors gracefully and prints user-friendly messages.
    """
    try:
        if not CONFIG_PATH.exists():
            print(f"ERROR: Config file not found: {CONFIG_PATH}", file=sys.stderr)
            sys.exit(1)
        config = load_config(CONFIG_PATH)
    except yaml.YAMLError as e:
        print(f"ERROR: Failed to parse YAML config: {e}", file=sys.stderr)
        sys.exit(2)
    except Exception as e:
        print(f"ERROR: Unexpected error loading config: {e}", file=sys.stderr)
        sys.exit(3)

    try:
        openapi = build_openapi(config)
    except KeyError as e:
        print(f"ERROR: Missing expected key in config: {e}", file=sys.stderr)
        sys.exit(4)
    except Exception as e:
        print(f"ERROR: Failed to build OpenAPI spec: {e}", file=sys.stderr)
        sys.exit(5)

    try:
        with open(OPENAPI_PATH, "w") as f:
            yaml.dump(openapi, f, sort_keys=False)
        print(f"OpenAPI spec written to {OPENAPI_PATH}")
    except Exception as e:
        print(f"ERROR: Failed to write OpenAPI spec: {e}", file=sys.stderr)
        sys.exit(6)


if __name__ == "__main__":
    main()
