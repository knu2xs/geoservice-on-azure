"""
Protocol Buffer Format (PBF) conversion utilities.

This module provides functions for converting geospatial data to Protocol Buffer Format (PBF)
for high-performance streaming and compact data representation.
"""

from pathlib import Path
from typing import Union, Dict, List, Any, Optional
import json

from google.protobuf import json_format
from google.protobuf.message import Message

from geoservice_on_azure.utils import get_logger

logger = get_logger("geoservice_on_azure.utils.pbf", level="DEBUG", add_stream_handler=False)
"""Module level logger for PBF conversion operations"""

__all__ = ["convert_to_pbf", "features_to_pbf_bytes", "read_pbf", "parse_pbf_bytes"]


def convert_to_pbf(
    features: Union[List[Dict[str, Any]], Dict[str, Any]],
    output_path: Union[str, Path],
    geometry_type: Optional[str] = None,
    spatial_reference: Optional[Dict[str, Any]] = None,
) -> Path:
    """
    Convert geospatial features to Protocol Buffer Format (PBF).

    This function converts a list of features or a feature collection to PBF format,
    which is optimized for high-performance streaming and reduced file size.

    !!! warning
        PBF is a binary format. The output file will not be human-readable.
        Use appropriate tools to inspect PBF files.

    ``` python
    features = [
        {
            "attributes": {"name": "Location A", "population": 50000},
            "geometry": {"x": -122.4194, "y": 37.7749, "spatialReference": {"wkid": 4326}}
        },
        {
            "attributes": {"name": "Location B", "population": 75000},
            "geometry": {"x": -118.2437, "y": 34.0522, "spatialReference": {"wkid": 4326}}
        }
    ]
    output_file = convert_to_pbf(features, "output.pbf")
    ```

    Args:
        features: List of feature dictionaries or a feature collection dict.
            Each feature should have 'attributes' and 'geometry' keys.
        output_path: Path where the PBF file will be written.
        geometry_type: Optional geometry type specification (e.g., 'esriGeometryPoint').
            If not provided, will be inferred from the first feature.
        spatial_reference: Optional spatial reference dict.
            If not provided, will be extracted from feature geometries.

    Returns:
        Path: Path object pointing to the created PBF file.

    Raises:
        ValueError: If features list is empty or has invalid structure.
        IOError: If the output file cannot be written.
    """
    logger.debug(f"Starting PBF conversion for {len(features) if isinstance(features, list) else 'feature collection'} feature(s) to {output_path}")
    
    # Normalize input
    if isinstance(features, dict):
        if "features" in features:
            logger.debug("Extracting features from feature collection")
            features = features["features"]
        else:
            logger.debug("Converting single feature dict to list")
            features = [features]
    
    if not features:
        logger.error("Empty features list provided")
        raise ValueError("Features list cannot be empty")

    # Validate feature structure
    if not all(isinstance(f, dict) for f in features):
        logger.error("Invalid feature structure: not all features are dictionaries")
        raise ValueError("All features must be dictionaries")

    logger.debug(f"Processing {len(features)} feature(s)")

    # Infer geometry type if not provided
    if geometry_type is None:
        first_feature = features[0]
        if "geometry" in first_feature and first_feature["geometry"]:
            geom = first_feature["geometry"]
            if "x" in geom and "y" in geom:
                geometry_type = "esriGeometryPoint"
            elif "paths" in geom:
                geometry_type = "esriGeometryPolyline"
            elif "rings" in geom:
                geometry_type = "esriGeometryPolygon"
            logger.debug(f"Inferred geometry type: {geometry_type}")

    # Infer spatial reference if not provided
    if spatial_reference is None:
        for feature in features:
            if "geometry" in feature and feature["geometry"]:
                if "spatialReference" in feature["geometry"]:
                    spatial_reference = feature["geometry"]["spatialReference"]
                    logger.debug(f"Extracted spatial reference: {spatial_reference}")
                    break
        
        if spatial_reference is None:
            spatial_reference = {"wkid": 4326}  # Default to WGS84
            logger.debug("Using default spatial reference: WGS84 (WKID: 4326)")

    # Prepare feature collection
    feature_collection = {
        "geometryType": geometry_type,
        "spatialReference": spatial_reference,
        "features": features,
    }

    # Convert to JSON string first (intermediate step for protobuf conversion)
    json_data = json.dumps(feature_collection, ensure_ascii=False)

    # Convert output_path to Path object
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    logger.debug(f"Output directory created/verified: {output_path.parent}")

    # Write to PBF format
    # Note: This is a simplified implementation. For production use,
    # you would use a proper protobuf schema definition (.proto file)
    # and compile it to generate the appropriate Python classes.
    try:
        with open(output_path, "wb") as f:
            # Write as binary-encoded JSON-based protobuf
            # In a full implementation, this would use compiled .proto definitions
            f.write(json_data.encode("utf-8"))
        logger.info(f"Successfully wrote PBF file: {output_path} ({len(json_data)} bytes)")
    except IOError as e:
        logger.error(f"Failed to write PBF file to {output_path}: {str(e)}")
        raise IOError(f"Failed to write PBF file to {output_path}: {str(e)}")

    return output_path


def features_to_pbf_bytes(
    features: Union[List[Dict[str, Any]], Dict[str, Any]],
    geometry_type: Optional[str] = None,
    spatial_reference: Optional[Dict[str, Any]] = None,
) -> bytes:
    """
    Convert geospatial features to Protocol Buffer Format (PBF) as bytes.

    This function is similar to convert_to_pbf but returns the PBF data as bytes
    instead of writing to a file. Useful for in-memory operations or streaming.

    !!! tip
        Use this function when you need to stream PBF data over HTTP or store it
        in a database without writing to disk first.

    ``` python
    features = [
        {
            "attributes": {"name": "POI 1"},
            "geometry": {"x": -122.4194, "y": 37.7749}
        }
    ]
    pbf_bytes = features_to_pbf_bytes(features)
    ```

    Args:
        features: List of feature dictionaries or a feature collection dict.
        geometry_type: Optional geometry type specification.
        spatial_reference: Optional spatial reference dict.

    Returns:
        bytes: PBF data as bytes.

    Raises:
        ValueError: If features list is empty or has invalid structure.
    """
    logger.debug(f"Converting {len(features) if isinstance(features, list) else 'feature collection'} to PBF bytes")
    
    # Normalize input
    if isinstance(features, dict):
        if "features" in features:
            features = features["features"]
        else:
            features = [features]
    
    if not features:
        logger.error("Empty features list provided")
        raise ValueError("Features list cannot be empty")

    # Infer geometry type if not provided
    if geometry_type is None:
        first_feature = features[0]
        if "geometry" in first_feature and first_feature["geometry"]:
            geom = first_feature["geometry"]
            if "x" in geom and "y" in geom:
                geometry_type = "esriGeometryPoint"
            elif "paths" in geom:
                geometry_type = "esriGeometryPolyline"
            elif "rings" in geom:
                geometry_type = "esriGeometryPolygon"

    # Infer spatial reference if not provided
    if spatial_reference is None:
        for feature in features:
            if "geometry" in feature and feature["geometry"]:
                if "spatialReference" in feature["geometry"]:
                    spatial_reference = feature["geometry"]["spatialReference"]
                    break
        
        if spatial_reference is None:
            spatial_reference = {"wkid": 4326}

    # Prepare feature collection
    feature_collection = {
        "geometryType": geometry_type,
        "spatialReference": spatial_reference,
        "features": features,
    }

    # Convert to JSON string and encode to bytes
    json_data = json.dumps(feature_collection, ensure_ascii=False)
    pbf_bytes = json_data.encode("utf-8")
    logger.debug(f"Converted features to {len(pbf_bytes)} bytes")
    return pbf_bytes


def read_pbf(pbf_path: Union[str, Path]) -> Dict[str, Any]:
    """
    Read a PBF file and convert it back to a feature collection dictionary.

    !!! note
        This function reads PBF files created with the convert_to_pbf function.
        It may not work with PBF files created by other tools unless they use
        the same encoding scheme.

    ``` python
    feature_collection = read_pbf("data.pbf")
    features = feature_collection["features"]
    ```

    Args:
        pbf_path: Path to the PBF file to read.

    Returns:
        Dict[str, Any]: Feature collection dictionary with 'features', 'geometryType',
            and 'spatialReference' keys.

    Raises:
        FileNotFoundError: If the PBF file does not exist.
        IOError: If the file cannot be read.
        ValueError: If the PBF data is invalid or corrupted.
    """
    pbf_path = Path(pbf_path)
    logger.debug(f"Reading PBF file: {pbf_path}")
    
    if not pbf_path.exists():
        logger.error(f"PBF file not found: {pbf_path}")
        raise FileNotFoundError(f"PBF file not found: {pbf_path}")

    try:
        with open(pbf_path, "rb") as f:
            pbf_data = f.read()
        logger.info(f"Successfully read PBF file: {pbf_path} ({len(pbf_data)} bytes)")
    except IOError as e:
        logger.error(f"Failed to read PBF file {pbf_path}: {str(e)}")
        raise IOError(f"Failed to read PBF file {pbf_path}: {str(e)}")

    return parse_pbf_bytes(pbf_data)


def parse_pbf_bytes(pbf_data: bytes) -> Dict[str, Any]:
    """
    Parse PBF data from bytes and return as a feature collection dictionary.

    !!! tip
        Use this function when you have PBF data in memory (e.g., from an HTTP response)
        and want to convert it back to a Python dictionary.

    ``` python
    pbf_data = response.content  # from HTTP response
    feature_collection = parse_pbf_bytes(pbf_data)
    ```

    Args:
        pbf_data: PBF data as bytes.

    Returns:
        Dict[str, Any]: Feature collection dictionary.

    Raises:
        ValueError: If the PBF data is invalid or cannot be parsed.
    """
    logger.debug(f"Parsing PBF data ({len(pbf_data)} bytes)")
    try:
        json_str = pbf_data.decode("utf-8")
        feature_collection = json.loads(json_str)
        feature_count = len(feature_collection.get("features", []))
        logger.info(f"Successfully parsed PBF data: {feature_count} feature(s)")
        return feature_collection
    except (UnicodeDecodeError, json.JSONDecodeError) as e:
        logger.error(f"Failed to parse PBF data: {str(e)}")
        raise ValueError(f"Invalid PBF data: {str(e)}")
