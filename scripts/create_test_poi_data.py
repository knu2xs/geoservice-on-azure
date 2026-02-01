"""
Create test points-of-interest (POI) data in Azure Cosmos DB.

This script generates sample POI data for Washington state with various data types
and GeoJSON geometry in WGS84 (EPSG:4326) spatial reference.
"""

import json
import logging
import os
import random
from datetime import datetime, timedelta
from typing import Dict, List, Any

from azure.cosmos import CosmosClient, PartitionKey, exceptions


# Configure logging with timestamps
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
logger = logging.getLogger('create_test_poi_data')
"""Module logger for POI test data creation script"""


# Washington state bounding box (approximate)
WA_BBOX: Dict[str, float] = {
    "min_lon": -124.8,
    "max_lon": -116.9,
    "min_lat": 45.5,
    "max_lat": 49.0
}
"""Washington state geographic bounds for generating coordinates"""


# Sample POI categories and names
POI_CATEGORIES: List[str] = [
    "restaurant",
    "park",
    "museum",
    "library",
    "school",
    "hospital",
    "shopping_center",
    "coffee_shop",
    "gas_station",
    "hotel"
]
"""Categories for points of interest"""

POI_NAMES: Dict[str, List[str]] = {
    "restaurant": ["Pike Place Grill", "Seattle Seafood", "Tacoma Diner", "Spokane Bistro"],
    "park": ["Discovery Park", "Green Lake Park", "Riverfront Park", "Olympic Sculpture Park"],
    "museum": ["Museum of Flight", "Burke Museum", "Northwest Museum", "Cascadia Art Museum"],
    "library": ["Seattle Central Library", "Spokane Public Library", "Tacoma Library", "Bellevue Library"],
    "school": ["Washington Elementary", "Lincoln High School", "Jefferson Middle School", "Adams Academy"],
    "hospital": ["Harborview Medical Center", "Swedish Medical", "Providence Hospital", "Virginia Mason"],
    "shopping_center": ["Westlake Center", "Bellevue Square", "Spokane Mall", "Tacoma Mall"],
    "coffee_shop": ["Pike Place Coffee", "Capitol Hill Café", "Fremont Espresso", "Ballard Brew"],
    "gas_station": ["Shell Station", "Chevron", "76 Gas", "Arco"],
    "hotel": ["Grand Hyatt", "Fairmont Olympic", "Hotel Monaco", "Silver Cloud Inn"]
}
"""Sample names for each POI category"""


def get_cosmos_client() -> CosmosClient:
    """
    Create and return a Cosmos DB client instance.
    
    Reads connection string from environment variable COSMOS_CONNECTION_STRING.
    Reuses client instance for better performance per SDK best practices.
    
    Returns:
        CosmosClient: Configured Cosmos DB client instance.
        
    Raises:
        ValueError: If COSMOS_CONNECTION_STRING environment variable is not set.
    """
    connection_string = os.environ.get("COSMOS_CONNECTION_STRING")
    
    if not connection_string:
        raise ValueError(
            "COSMOS_CONNECTION_STRING environment variable is not set. "
            "Please set it to your Azure Cosmos DB connection string."
        )
    
    return CosmosClient.from_connection_string(connection_string)


def create_database_and_container(
    client: CosmosClient,
    database_name: str = "poi_database",
    container_name: str = "poi_container"
) -> tuple:
    """
    Create or retrieve Cosmos DB database and container.
    
    !!! note
        Uses 'category' as partition key for high cardinality and even distribution.
    
    Args:
        client: Cosmos DB client instance.
        database_name: Name of the database to create or retrieve.
        container_name: Name of the container to create or retrieve.
        
    Returns:
        tuple: (database, container) instances.
    """
    logger = logging.getLogger(__name__)
    
    # Create database if it doesn't exist
    database = client.create_database_if_not_exists(id=database_name)
    logger.info(f"Database '{database_name}' ready")
    
    # Create container with partition key on 'category' for good distribution
    container = database.create_container_if_not_exists(
        id=container_name,
        partition_key=PartitionKey(path="/category"),
        offer_throughput=400  # Minimum RU/s for development
    )
    logger.info(f"Container '{container_name}' ready")
    
    return database, container


def generate_random_point_in_wa() -> Dict[str, Any]:
    """
    Generate a random GeoJSON Point geometry within Washington state bounds.
    
    Uses WGS84 (EPSG:4326) spatial reference with longitude, latitude order
    per GeoJSON specification.
    
    Returns:
        dict: GeoJSON Point geometry object.
    """
    longitude = random.uniform(WA_BBOX["min_lon"], WA_BBOX["max_lon"])
    latitude = random.uniform(WA_BBOX["min_lat"], WA_BBOX["max_lat"])
    
    return {
        "type": "Point",
        "coordinates": [longitude, latitude]
    }


def generate_poi_item(poi_id: int, category: str) -> Dict[str, Any]:
    """
    Generate a single POI item with diverse field types.
    
    Creates a document with various data types including strings, integers,
    floats, booleans, dates, arrays, and GeoJSON geometry.
    
    !!! note
        All geometry uses GeoJSON format with WGS84 (EPSG:4326) coordinates.
    
    Args:
        poi_id: Unique identifier for the POI.
        category: POI category (used as partition key).
        
    Returns:
        dict: Complete POI document ready for Cosmos DB insertion.
    """
    name = random.choice(POI_NAMES[category])
    
    # Generate random dates for created and updated timestamps
    created_date = datetime.now() - timedelta(days=random.randint(1, 365))
    updated_date = created_date + timedelta(days=random.randint(0, 30))
    
    item = {
        "id": f"poi_{poi_id:04d}",
        "name": f"{name} #{random.randint(1, 99)}",
        "category": category,
        
        # Geometry in GeoJSON format (WGS84/EPSG:4326)
        "geometry": generate_random_point_in_wa(),
        
        # String fields
        "description": f"A {category} located in Washington state",
        "address": f"{random.randint(100, 9999)} {random.choice(['Main', 'First', 'Second', 'Oak', 'Pine'])} St",
        "city": random.choice(["Seattle", "Spokane", "Tacoma", "Vancouver", "Bellevue", "Everett"]),
        "state": "WA",
        "zip_code": f"{random.randint(98001, 99403)}",
        
        # Numeric fields
        "rating": round(random.uniform(3.0, 5.0), 1),
        "review_count": random.randint(5, 500),
        "price_level": random.randint(1, 4),
        "capacity": random.randint(10, 500),
        
        # Boolean fields
        "is_open": random.choice([True, False]),
        "is_verified": random.choice([True, True, True, False]),  # 75% verified
        "wheelchair_accessible": random.choice([True, False]),
        "parking_available": random.choice([True, False]),
        
        # Date/timestamp fields
        "created_at": created_date.isoformat(),
        "updated_at": updated_date.isoformat(),
        
        # Array fields
        "tags": random.sample(
            ["popular", "family-friendly", "pet-friendly", "outdoor", "indoor", "historic", "modern"],
            k=random.randint(2, 4)
        ),
        "amenities": random.sample(
            ["wifi", "parking", "restrooms", "food", "drinks", "seating", "air-conditioning"],
            k=random.randint(1, 3)
        ),
        
        # Nested object
        "contact": {
            "phone": f"+1-{random.randint(200, 999)}-{random.randint(200, 999)}-{random.randint(1000, 9999)}",
            "email": f"{name.lower().replace(' ', '')}@example.com",
            "website": f"https://www.{name.lower().replace(' ', '')}.com"
        },
        
        # Hours of operation
        "hours": {
            "monday": "9:00 AM - 5:00 PM" if random.choice([True, False]) else "Closed",
            "tuesday": "9:00 AM - 5:00 PM",
            "wednesday": "9:00 AM - 5:00 PM",
            "thursday": "9:00 AM - 5:00 PM",
            "friday": "9:00 AM - 6:00 PM",
            "saturday": "10:00 AM - 4:00 PM" if random.choice([True, False]) else "Closed",
            "sunday": "Closed" if random.choice([True, False]) else "10:00 AM - 3:00 PM"
        }
    }
    
    return item


def create_test_data(
    container,
    num_items: int = 50
) -> None:
    """
    Generate and insert test POI data into Cosmos DB container.
    
    Creates diverse POI documents distributed across multiple categories
    for realistic testing scenarios.
    
    !!! warning
        This will insert data into your Cosmos DB account and may incur charges.
    
    Args:
        container: Cosmos DB container instance.
        num_items: Total number of POI items to create.
    """
    logger = logging.getLogger(__name__)
    logger.info(f"Generating {num_items} POI items...")
    
    created_count = 0
    failed_count = 0
    
    for i in range(num_items):
        # Distribute items across categories
        category = POI_CATEGORIES[i % len(POI_CATEGORIES)]
        item = generate_poi_item(i + 1, category)
        
        try:
            container.create_item(body=item)
            created_count += 1
            
            if (i + 1) % 10 == 0:
                logger.info(f"Created {created_count} items...")
                
        except exceptions.CosmosHttpResponseError as e:
            logger.error(f"Error creating item {item['id']}: {e.message}")
            failed_count += 1
    
    logger.info(f"Successfully created {created_count} POI items")
    if failed_count > 0:
        logger.warning(f"Failed to create {failed_count} items")


def query_sample_data(container) -> None:
    """
    Run sample queries to verify the inserted data.
    
    Demonstrates querying by category (partition key) and spatial attributes.
    
    Args:
        container: Cosmos DB container instance.
    """
    logger = logging.getLogger(__name__)
    logger.info("="*60)
    logger.info("Sample Queries")
    logger.info("="*60)
    
    # Query 1: Count items by category
    logger.info("1. Count of POIs by category:")
    query = "SELECT c.category, COUNT(1) as count FROM c GROUP BY c.category"
    items = list(container.query_items(query=query, enable_cross_partition_query=True))
    for item in items:
        logger.info(f"   {item['category']}: {item['count']}")
    
    # Query 2: Get restaurants with high ratings
    logger.info("2. Top-rated restaurants (rating >= 4.5):")
    query = """
        SELECT c.id, c.name, c.rating, c.city 
        FROM c 
        WHERE c.category = 'restaurant' AND c.rating >= 4.5
        ORDER BY c.rating DESC
    """
    items = list(container.query_items(
        query=query,
        partition_key="restaurant",
        max_item_count=5
    ))
    for item in items:
        logger.info(f"   {item['name']} - {item['rating']} stars ({item['city']})")
    
    # Query 3: Get open POIs in Seattle
    logger.info("3. Currently open POIs in Seattle:")
    query = """
        SELECT c.id, c.name, c.category, c.city
        FROM c 
        WHERE c.city = 'Seattle' AND c.is_open = true
    """
    items = list(container.query_items(
        query=query,
        enable_cross_partition_query=True,
        max_item_count=5
    ))
    for item in items:
        logger.info(f"   {item['name']} ({item['category']}) - {item['city']}")
    
    # Query 4: Show geometry sample
    logger.info("4. Sample POI with GeoJSON geometry:")
    query = "SELECT TOP 1 c.id, c.name, c.geometry FROM c"
    items = list(container.query_items(
        query=query,
        enable_cross_partition_query=True
    ))
    if items:
        item = items[0]
        logger.info(f"   ID: {item['id']}")
        logger.info(f"   Name: {item['name']}")
        logger.info(f"   Geometry: {json.dumps(item['geometry'], indent=6)}")


def main() -> None:
    """
    Main execution function.
    
    Creates Cosmos DB client, sets up database/container, generates test data,
    and runs sample queries.
    
    ??? note "Environment Variables"
        Requires COSMOS_CONNECTION_STRING environment variable to be set.
        
        For local development, use the Cosmos DB Emulator:
        ```
        export COSMOS_CONNECTION_STRING="AccountEndpoint=https://localhost:8081/;AccountKey=C2y6yDjf5/R+ob0N8A7Cgv..."
        ```
        
        For Azure Cosmos DB:
        ```
        export COSMOS_CONNECTION_STRING="AccountEndpoint=https://your-account.documents.azure.com:443/;AccountKey=..."
        ```
    
    !!! tip
        Use the Azure Cosmos DB VS Code extension to view and query the created data.
    """
    logger.info("="*60)
    logger.info("Azure Cosmos DB - POI Test Data Generator")
    logger.info("="*60)
    
    try:
        # Initialize client
        client = get_cosmos_client()
        logger.info("Connected to Cosmos DB")
        
        # Setup database and container
        database, container = create_database_and_container(client)
        
        # Generate test data
        create_test_data(container, num_items=50)
        
        # Run sample queries
        query_sample_data(container)
        
        logger.info("="*60)
        logger.info("Test data creation completed successfully!")
        logger.info("="*60)
        logger.info("Next steps:")
        logger.info("1. Use Azure Cosmos DB VS Code extension to explore the data")
        logger.info("2. Query the data using Azure Portal Data Explorer")
        logger.info("3. Connect your application to this test dataset")
        
    except ValueError as e:
        logger.error(f"Configuration Error: {e}")
        logger.info("Please set the COSMOS_CONNECTION_STRING environment variable:")
        logger.info("  export COSMOS_CONNECTION_STRING='<your-connection-string>'")
        
    except exceptions.CosmosHttpResponseError as e:
        logger.error(f"Cosmos DB Error: {e.message}")
        logger.error(f"Status Code: {e.status_code}")
        
    except Exception as e:
        logger.error(f"Unexpected Error: {e}")
        raise


if __name__ == "__main__":
    main()
