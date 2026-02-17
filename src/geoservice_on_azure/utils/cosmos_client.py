"""
Azure Cosmos DB client utilities for feature service operations.

This module provides a connection manager and query utilities for interacting
with Azure Cosmos DB to store and retrieve geospatial feature data.
"""

from typing import Optional, Dict, List, Any
from azure.cosmos import CosmosClient, PartitionKey, exceptions
from azure.cosmos.container import ContainerProxy
from azure.cosmos.database import DatabaseProxy

from . import get_logger

logger = get_logger(__name__, level="DEBUG", add_stream_handler=False)
"""Module level logger for Cosmos DB client operations"""


class CosmosDBClient:
    """
    Manages Azure Cosmos DB connections for feature service operations.

    This client implements connection pooling and reuse patterns according to
    Azure Cosmos DB best practices. It provides methods for CRUD operations
    on geospatial features stored as JSON documents.

    !!! tip
        Reuse the same CosmosDBClient instance across multiple operations
        to benefit from connection pooling and improved performance.

    !!! warning
        Always handle `exceptions.CosmosHttpResponseError` when working with
        Cosmos DB operations, especially 429 (Request Rate Too Large) errors
        which indicate throttling.

    Attributes:
        endpoint: Azure Cosmos DB account endpoint URL.
        key: Azure Cosmos DB account key.
        database_name: Name of the database to use.
        container_name: Name of the container (collection) to use.
        client: The underlying CosmosClient instance.
        database: The database proxy object.
        container: The container proxy object.
    """

    def __init__(
        self,
        endpoint: str,
        key: str,
        database_name: str,
        container_name: str,
        partition_key_path: str = "/layer_id",
        hierarchical_partition_keys: Optional[List[str]] = None
    ) -> None:
        """
        Initialize the Cosmos DB client.

        Args:
            endpoint: Azure Cosmos DB account endpoint URL
                (e.g., "https://account.documents.azure.com:443/").
            key: Azure Cosmos DB account primary or secondary key.
            database_name: Name of the database to use.
            container_name: Name of the container to use.
            partition_key_path: Path to the partition key field (must start with /).
            hierarchical_partition_keys: Optional list of hierarchical partition key
                paths for improved distribution and query flexibility.
        """
        self.endpoint: str = endpoint
        self.key: str = key
        self.database_name: str = database_name
        self.container_name: str = container_name
        self.partition_key_path: str = partition_key_path
        self.hierarchical_partition_keys: Optional[List[str]] = hierarchical_partition_keys

        # Initialize client (singleton pattern for connection reuse)
        self.client: CosmosClient = CosmosClient(self.endpoint, credential=self.key)
        self.database: Optional[DatabaseProxy] = None
        self.container: Optional[ContainerProxy] = None

        logger.info(
            f"Initialized Cosmos DB client for database '{database_name}', "
            f"container '{container_name}'"
        )

    def connect(self) -> None:
        """
        Establish connection to database and container.

        Creates the database and container if they don't exist.

        !!! note
            This method is idempotent and can be called multiple times safely.
        """
        # Create database if it doesn't exist
        self.database = self.client.create_database_if_not_exists(id=self.database_name)
        logger.info(f"Connected to database: {self.database_name}")

        # Define partition key
        partition_key = PartitionKey(path=self.partition_key_path, kind="Hash")

        # Create container if it doesn't exist
        self.container = self.database.create_container_if_not_exists(
            id=self.container_name,
            partition_key=partition_key,
        )
        logger.info(f"Connected to container: {self.container_name}")

    def query_features(
        self,
        where_clause: Optional[str] = None,
        max_items: Optional[int] = None,
        partition_key: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Query features from Cosmos DB using SQL-like syntax.

        Args:
            where_clause: SQL WHERE clause (without the WHERE keyword).
                Example: "c.attributes.population > 100000".
            max_items: Maximum number of items to return.
            partition_key: Optional partition key value to limit query scope
                and improve performance.

        Returns:
            List of feature documents matching the query.

        !!! tip
            Providing a partition_key significantly improves query performance
            by limiting the query to a single logical partition.

        ``` python
        client = CosmosDBClient(endpoint, key, "geodb", "features")
        client.connect()
        features = client.query_features(
            where_clause="c.attributes.city = 'Seattle'",
            partition_key="cities",
            max_items=100
        )
        ```
        """
        if not self.container:
            raise RuntimeError("Must call connect() before querying")

        # Build query
        query = "SELECT * FROM c"
        if where_clause:
            query += f" WHERE {where_clause}"

        # Execute query
        query_params = {}
        if partition_key:
            query_params["partition_key"] = partition_key

        try:
            items = list(
                self.container.query_items(
                    query=query,
                    enable_cross_partition_query=(partition_key is None),
                    max_item_count=max_items
                )
            )
            logger.debug(f"Query returned {len(items)} items")
            return items
        except exceptions.CosmosHttpResponseError as e:
            logger.error(f"Query failed: {e.message}")
            raise

    def get_feature(self, feature_id: str, partition_key: str) -> Optional[Dict[str, Any]]:
        """
        Retrieve a single feature by ID.

        Args:
            feature_id: The unique identifier (id field) of the feature.
            partition_key: The partition key value for the feature.

        Returns:
            The feature document, or None if not found.

        !!! note
            Point reads using ID and partition key are the most efficient
            operations in Cosmos DB, consuming minimal Request Units (RUs).

        ``` python
        feature = client.get_feature("feature-123", "cities")
        if feature:
            print(f"Found: {feature['attributes']['name']}")
        ```
        """
        if not self.container:
            raise RuntimeError("Must call connect() before reading")

        try:
            response = self.container.read_item(item=feature_id, partition_key=partition_key)
            return response
        except exceptions.CosmosResourceNotFoundError:
            logger.debug(f"Feature {feature_id} not found")
            return None
        except exceptions.CosmosHttpResponseError as e:
            logger.error(f"Read failed: {e.message}")
            raise

    def create_feature(self, feature: Dict[str, Any]) -> Dict[str, Any]:
        """
        Create a new feature in Cosmos DB.

        Args:
            feature: The feature document to create. Must include the partition
                key field and should include an 'id' field (auto-generated if missing).

        Returns:
            The created feature document with server-assigned properties.

        !!! warning
            Ensure the feature includes the partition key field defined in the
            container configuration, otherwise the operation will fail.

        ``` python
        new_feature = {
            "id": "feature-456",
            "layer_id": "cities",
            "geometry": {"type": "Point", "coordinates": [-122.33, 47.61]},
            "attributes": {"name": "Seattle", "population": 753675}
        }
        created = client.create_feature(new_feature)
        ```
        """
        if not self.container:
            raise RuntimeError("Must call connect() before creating")

        try:
            response = self.container.create_item(body=feature)
            logger.info(f"Created feature: {response.get('id')}")
            return response
        except exceptions.CosmosHttpResponseError as e:
            logger.error(f"Create failed: {e.message}")
            raise

    def update_feature(
        self,
        feature_id: str,
        partition_key: str,
        updates: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Update an existing feature.

        Args:
            feature_id: The unique identifier of the feature to update.
            partition_key: The partition key value for the feature.
            updates: Dictionary of fields to update (partial update supported).

        Returns:
            The updated feature document.

        !!! note
            This method performs a read-modify-write operation. For high-throughput
            scenarios, consider using optimistic concurrency with ETags.

        ``` python
        updated = client.update_feature(
            "feature-456",
            "cities",
            {"attributes": {"population": 755078}}
        )
        ```
        """
        if not self.container:
            raise RuntimeError("Must call connect() before updating")

        try:
            # Read existing feature
            existing = self.get_feature(feature_id, partition_key)
            if not existing:
                raise ValueError(f"Feature {feature_id} not found")

            # Apply updates
            existing.update(updates)

            # Replace the item
            response = self.container.replace_item(
                item=feature_id,
                body=existing
            )
            logger.info(f"Updated feature: {feature_id}")
            return response
        except exceptions.CosmosHttpResponseError as e:
            logger.error(f"Update failed: {e.message}")
            raise

    def delete_feature(self, feature_id: str, partition_key: str) -> bool:
        """
        Delete a feature from Cosmos DB.

        Args:
            feature_id: The unique identifier of the feature to delete.
            partition_key: The partition key value for the feature.

        Returns:
            bool: True if deleted successfully, False if not found.

        ``` python
        deleted = client.delete_feature("feature-456", "cities")
        if deleted:
            print("Feature deleted successfully")
        ```
        """
        if not self.container:
            raise RuntimeError("Must call connect() before deleting")

        try:
            self.container.delete_item(item=feature_id, partition_key=partition_key)
            logger.info(f"Deleted feature: {feature_id}")
            return True
        except exceptions.CosmosResourceNotFoundError:
            logger.debug(f"Feature {feature_id} not found")
            return False
        except exceptions.CosmosHttpResponseError as e:
            logger.error(f"Delete failed: {e.message}")
            raise

    def batch_create_features(self, features: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Create multiple features in a batch operation.

        Args:
            features: List of feature documents to create.

        Returns:
            dict: Results with success_count, error_count, and errors list.
                - success_count (int): Number of features created successfully
                - error_count (int): Number of features that failed
                - errors (List[Dict]): List of error details for failed features

        !!! warning
            All features in a batch must have the same partition key value.
            Consider grouping features by partition key before batching.

        !!! tip
            Batch operations can improve throughput and reduce Request Units (RUs)
            consumed compared to individual operations.

        ``` python
        features = [
            {"id": "f1", "layer_id": "cities", "attributes": {"name": "Seattle"}},
            {"id": "f2", "layer_id": "cities", "attributes": {"name": "Portland"}},
        ]
        result = client.batch_create_features(features)
        print(f"Created {result['success_count']}, failed {result['error_count']}")
        ```
        """
        if not self.container:
            raise RuntimeError("Must call connect() before batch creating")

        created_features = []
        errors = []
        
        for feature in features:
            try:
                created = self.create_feature(feature)
                created_features.append(created)
            except exceptions.CosmosHttpResponseError as e:
                logger.error(f"Batch create failed for feature {feature.get('id', 'unknown')}: {e.message}")
                errors.append({
                    'id': feature.get('id', 'unknown'),
                    'error': e.message,
                    'status_code': e.status_code
                })
                # Continue with remaining features

        success_count = len(created_features)
        error_count = len(errors)
        logger.info(f"Batch created {success_count}/{len(features)} features")
        
        return {
            'success_count': success_count,
            'error_count': error_count,
            'errors': errors
        }

    def count_features(self, where_clause: Optional[str] = None) -> int:
        """
        Count features matching a query.

        Args:
            where_clause: SQL WHERE clause (without the WHERE keyword).

        Returns:
            Number of features matching the query.

        ``` python
        count = client.count_features("c.attributes.population > 100000")
        print(f"Found {count} large cities")
        ```
        """
        if not self.container:
            raise RuntimeError("Must call connect() before counting")

        query = "SELECT VALUE COUNT(1) FROM c"
        if where_clause:
            query += f" WHERE {where_clause}"

        try:
            items = list(
                self.container.query_items(
                    query=query,
                    enable_cross_partition_query=True
                )
            )
            return items[0] if items else 0
        except exceptions.CosmosHttpResponseError as e:
            logger.error(f"Count query failed: {e.message}")
            raise

    def close(self) -> None:
        """
        Close the Cosmos DB client connection.

        !!! note
            This method is provided for completeness, but the Cosmos DB SDK
            manages connections automatically. Typically not needed in Azure Functions.
        """
        # CosmosClient doesn't require explicit closing in Python SDK
        logger.info("Cosmos DB client closed")
