"""
Simple example demonstrating feature service usage.

This script shows how to:
1. Create a feature service from configuration
2. Validate the configuration
3. Perform basic CRUD operations
4. Query features with various parameters
"""

from pathlib import Path
from geoservice_on_azure import (
    FeatureService,
    validate_config_file,
    print_validation_report
)
import json


def main():
    """Run feature service example."""
    
    # Step 1: Validate configuration
    print("=" * 60)
    print("Step 1: Validating Configuration")
    print("=" * 60)
    
    config_path = Path("config/feature_service_example.yml")
    is_valid, errors = validate_config_file(config_path)
    print_validation_report(is_valid, errors)
    
    if not is_valid:
        print("\n⚠️  Please fix configuration errors before proceeding.")
        return
    
    print("\n✓ Configuration is valid!\n")
    
    # Step 2: Initialize feature service
    print("=" * 60)
    print("Step 2: Initializing Feature Service")
    print("=" * 60)
    
    try:
        service = FeatureService.from_config_file(config_path)
        print(f"✓ Feature service initialized: {service.service_metadata['name']}")
    except Exception as e:
        print(f"✗ Failed to initialize service: {e}")
        print("\nMake sure COSMOS_ENDPOINT and COSMOS_KEY environment variables are set.")
        return
    
    # Step 3: Get service metadata
    print("\n" + "=" * 60)
    print("Step 3: Service Metadata")
    print("=" * 60)
    
    metadata = service.get_service_metadata()
    print(f"\nService Name: {metadata['name']}")
    print(f"Description: {metadata['description']}")
    print(f"Capabilities: {metadata['capabilities']}")
    print(f"Geometry Type: {metadata['geometryType']}")
    print(f"Max Record Count: {metadata['maxRecordCount']}")
    print(f"\nFields ({len(metadata['fields'])}):")
    for field in metadata['fields']:
        print(f"  - {field['name']} ({field['type']})")
    
    # Step 4: Create sample features
    print("\n" + "=" * 60)
    print("Step 4: Creating Sample Features")
    print("=" * 60)
    
    sample_features = [
        {
            "geometry": {"type": "Point", "coordinates": [-122.3321, 47.6062]},
            "attributes": {
                "layer_id": "cities",
                "name": "Seattle",
                "population": 753675,
                "state": "Washington",
                "established": 1869
            }
        },
        {
            "geometry": {"type": "Point", "coordinates": [-122.6765, 45.5231]},
            "attributes": {
                "layer_id": "cities",
                "name": "Portland",
                "population": 652503,
                "state": "Oregon",
                "established": 1845
            }
        },
        {
            "geometry": {"type": "Point", "coordinates": [-122.4194, 37.7749]},
            "attributes": {
                "layer_id": "cities",
                "name": "San Francisco",
                "population": 873965,
                "state": "California",
                "established": 1776
            }
        }
    ]
    
    try:
        result = service.create_features(sample_features)
        successful = sum(1 for r in result['addResults'] if r['success'])
        print(f"✓ Created {successful}/{len(sample_features)} features")
        
        # Store object IDs for later operations
        object_ids = [r['objectId'] for r in result['addResults'] if r['success']]
    except Exception as e:
        print(f"✗ Failed to create features: {e}")
        object_ids = []
    
    # Step 5: Query features
    print("\n" + "=" * 60)
    print("Step 5: Querying Features")
    print("=" * 60)
    
    # Query 1: Get all features
    print("\nQuery 1: All features")
    try:
        results = service.query(where="1=1", max_records=10)
        print(f"✓ Found {len(results['features'])} features")
    except Exception as e:
        print(f"✗ Query failed: {e}")
    
    # Query 2: Attribute query
    print("\nQuery 2: Cities with population > 700,000")
    try:
        results = service.query(
            where="c.attributes.population > 700000",
            out_fields="name,population,state",
            max_records=10
        )
        print(f"✓ Found {len(results['features'])} features")
        for feature in results['features']:
            attrs = feature['attributes']
            print(f"  - {attrs.get('name')}: {attrs.get('population'):,} ({attrs.get('state')})")
    except Exception as e:
        print(f"✗ Query failed: {e}")
    
    # Query 3: Count only
    print("\nQuery 3: Total feature count")
    try:
        count = service.get_feature_count()
        print(f"✓ Total features: {count}")
    except Exception as e:
        print(f"✗ Count failed: {e}")
    
    # Step 6: Update features
    if object_ids:
        print("\n" + "=" * 60)
        print("Step 6: Updating Features")
        print("=" * 60)
        
        try:
            # Update first feature's population
            update_feature = {
                "attributes": {
                    "OBJECTID": object_ids[0],
                    "layer_id": "cities",
                    "population": 755078  # Updated population
                }
            }
            result = service.update_features([update_feature])
            successful = sum(1 for r in result['updateResults'] if r['success'])
            print(f"✓ Updated {successful} feature(s)")
        except Exception as e:
            print(f"✗ Update failed: {e}")
    
    # Step 7: Pagination example
    print("\n" + "=" * 60)
    print("Step 7: Pagination Example")
    print("=" * 60)
    
    try:
        # First page
        page1 = service.query(where="1=1", max_records=2, result_offset=0)
        print(f"✓ Page 1: {len(page1['features'])} features")
        
        # Second page
        page2 = service.query(where="1=1", max_records=2, result_offset=2)
        print(f"✓ Page 2: {len(page2['features'])} features")
    except Exception as e:
        print(f"✗ Pagination failed: {e}")
    
    # Step 8: Delete features (optional - cleanup)
    print("\n" + "=" * 60)
    print("Step 8: Cleanup (Optional)")
    print("=" * 60)
    
    cleanup = input("\nDelete sample features? (y/n): ").lower().strip()
    if cleanup == 'y' and object_ids:
        try:
            result = service.delete_features(object_ids=object_ids)
            successful = sum(1 for r in result['deleteResults'] if r['success'])
            print(f"✓ Deleted {successful}/{len(object_ids)} features")
        except Exception as e:
            print(f"✗ Delete failed: {e}")
    else:
        print("Skipping cleanup.")
    
    # Summary
    print("\n" + "=" * 60)
    print("Summary")
    print("=" * 60)
    print("\n✓ Feature service example completed successfully!")
    print(f"\nService capabilities:")
    for capability, enabled in service.capabilities.items():
        status = "✓" if enabled else "✗"
        print(f"  {status} {capability.capitalize()}")
    
    print("\nNext steps:")
    print("  1. Deploy as Azure Functions (see feature_service_guide.md)")
    print("  2. Customize configuration for your use case")
    print("  3. Add authentication and authorization")
    print("  4. Monitor performance and optimize queries")


if __name__ == "__main__":
    main()
