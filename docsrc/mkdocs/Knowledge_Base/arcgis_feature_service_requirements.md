# ArcGIS Online Feature Service Registration Requirements

## Overview

For ArcGIS Online to recognize and register a GeoService endpoint as a native **Feature Service Item**, the service must implement specific capabilities beyond the basic GeoServices specification. This document details these requirements and explains why ArcGIS Online needs each capability and how it uses them.

!!! note "Registration Process"
    When you add a URL as a Feature Service in ArcGIS Online, it performs a series of validation checks to determine if the endpoint is a valid Feature Service and what capabilities it supports. If the service doesn't meet the minimum requirements, ArcGIS Online will reject it or register it as a generic "Web Service" instead.

## Core Requirements

### 1. Service Metadata Endpoint

**Endpoint**: `{serviceUrl}?f=json`

**Required Response Fields**:
```json
{
  "currentVersion": 10.91,
  "serviceDescription": "...",
  "hasVersionedData": false,
  "supportsDisconnectedEditing": false,
  "hasStaticData": false,
  "maxRecordCount": 2000,
  "supportedQueryFormats": "JSON, geoJSON",
  "capabilities": "Query,Extract",
  "description": "...",
  "copyrightText": "...",
  "spatialReference": {...},
  "initialExtent": {...},
  "fullExtent": {...},
  "units": "esriDecimalDegrees",
  "layers": [...],
  "tables": [...]
}
```

#### Why ArcGIS Online Needs This

**Service Discovery**: ArcGIS Online uses this endpoint to understand what the service offers before allowing users to interact with it. This is the first validation step.

**Capability Detection**: The `capabilities` field tells ArcGIS Online which operations are supported (Query, Create, Update, Delete, Sync, Extract). This determines what functionality will be available in ArcGIS Online apps.

**Performance Planning**: The `maxRecordCount` field helps ArcGIS Online implement proper pagination and prevents overwhelming the service with requests for too many records at once.

**Spatial Context**: The `spatialReference`, `initialExtent`, and `fullExtent` fields allow ArcGIS Online to:
- Position the layer correctly on the map
- Set appropriate zoom levels
- Determine if coordinate system transformations are needed
- Validate spatial queries against valid extents

**Version Compatibility**: The `currentVersion` field ensures compatibility between ArcGIS Online and the service implementation, as older versions may not support certain features.

#### How ArcGIS Online Uses This

1. **Initial Validation**: Checks if the endpoint returns valid JSON with required fields
2. **Capability Registration**: Stores capabilities to enable/disable UI features (edit buttons, export tools, etc.)
3. **Layer List Population**: Uses the `layers` and `tables` arrays to build the layer tree
4. **Default View Setup**: Uses extent information to set the initial map view
5. **Performance Configuration**: Uses `maxRecordCount` to implement client-side pagination

---

### 2. Layer/Table Metadata Endpoint

**Endpoint**: `{serviceUrl}/{layerId}?f=json`

**Required Response Fields**:
```json
{
  "currentVersion": 10.91,
  "id": 0,
  "name": "LayerName",
  "type": "Feature Layer",
  "description": "...",
  "geometryType": "esriGeometryPoint",
  "copyrightText": "...",
  "parentLayer": null,
  "subLayers": null,
  "minScale": 0,
  "maxScale": 0,
  "drawingInfo": {...},
  "hasAttachments": false,
  "htmlPopupType": "esriServerHTMLPopupTypeAsHTMLText",
  "displayField": "name",
  "typeIdField": null,
  "fields": [
    {
      "name": "OBJECTID",
      "type": "esriFieldTypeOID",
      "alias": "Object ID",
      "domain": null
    },
    {
      "name": "name",
      "type": "esriFieldTypeString",
      "alias": "Name",
      "length": 255,
      "domain": null
    }
  ],
  "indexes": [...],
  "relationships": [],
  "capabilities": "Query,Extract"
}
```

#### Why ArcGIS Online Needs This

**Schema Understanding**: ArcGIS Online must know the field structure to:
- Build attribute tables
- Generate forms for editing
- Create filter widgets
- Enable field-based styling
- Validate user input

**Geometry Type Detection**: The `geometryType` field determines:
- What editing tools to show (point, line, polygon drawing)
- What symbology options are appropriate
- How to render features on the map
- Which spatial operations are valid

**Field Metadata**: Each field's type, length, and domain information enables:
- **Type validation**: Ensures users enter correct data types (numbers, text, dates)
- **Domain enforcement**: Restricts values to predefined lists (coded value domains)
- **Length validation**: Prevents string overflow errors
- **Null handling**: Determines if fields are required

**Attachment Support**: The `hasAttachments` flag tells ArcGIS Online whether to show attachment functionality in pop-ups and editing forms.

**Display Configuration**: The `displayField` specifies which field to use as the primary label for features in lists, pop-ups, and map labels.

#### How ArcGIS Online Uses This

1. **Attribute Table Generation**: Creates column definitions based on field metadata
2. **Pop-up Configuration**: Builds default pop-up templates using field aliases and display field
3. **Editing Form Creation**: Generates input controls appropriate for each field type
4. **Smart Mapping**: Uses field types to suggest appropriate visualization methods
5. **Query Builder**: Populates field dropdowns in filter widgets
6. **Validation Engine**: Validates edits against field constraints before submission

---

### 3. Query Endpoint

**Endpoint**: `{serviceUrl}/{layerId}/query`

**Required Parameters Support**:
- `where`: SQL WHERE clause for attribute filtering
- `geometry`: Spatial filter geometry
- `geometryType`: Type of geometry used for spatial filter
- `spatialRel`: Spatial relationship (intersects, contains, etc.)
- `outFields`: Comma-separated list of fields to return (or "*" for all)
- `returnGeometry`: Boolean to include/exclude geometry
- `returnIdsOnly`: Boolean to return only Object IDs
- `returnCountOnly`: Boolean to return only count
- `orderByFields`: Fields to sort by
- `resultOffset`: Pagination offset
- `resultRecordCount`: Maximum records to return
- `f`: Output format (json, geojson, etc.)

**Required Response Format**:
```json
{
  "objectIdFieldName": "OBJECTID",
  "globalIdFieldName": "GlobalID",
  "geometryType": "esriGeometryPoint",
  "spatialReference": {"wkid": 4326},
  "fields": [...],
  "features": [
    {
      "attributes": {
        "OBJECTID": 1,
        "name": "Feature 1"
      },
      "geometry": {
        "x": -122.4194,
        "y": 37.7749
      }
    }
  ]
}
```

#### Why ArcGIS Online Needs This

**Data Visualization**: Query is the fundamental operation for displaying features on the map. Without it, ArcGIS Online cannot show any data.

**Attribute Filtering**: The `where` parameter enables:
- Definition queries on layers
- Filter widgets in Web Maps and Web Apps
- Search functionality
- Dynamic layer visibility based on attributes

**Spatial Filtering**: The geometry and spatial relationship parameters enable:
- Map extent-based queries (only query visible features)
- Selection by location
- Spatial analysis operations
- Progressive loading as users pan/zoom

**Pagination Support**: `resultOffset` and `resultRecordCount` are critical because:
- Feature Services often contain millions of features
- Browser memory constraints require chunked loading
- Network bandwidth optimization
- Improved user experience (progressive display)

**Field Selection**: The `outFields` parameter optimizes performance by:
- Reducing payload size (only request needed fields)
- Improving query speed on the server
- Enabling custom attribute displays

**Flexible Responses**: Support for `returnIdsOnly` and `returnCountOnly` enables:
- Fast counting without transferring data
- Two-phase queries (get IDs first, then fetch details)
- Statistics and aggregation

#### How ArcGIS Online Uses This

1. **Initial Layer Load**: Queries features within the map extent when layer is first added
2. **Pan/Zoom Updates**: Re-queries based on new extent as users navigate
3. **Attribute Table Population**: Queries all records (paginated) when users open the table
4. **Feature Selection**: Uses `where` clause to highlight specific features
5. **Pop-up Display**: Queries individual features by OBJECTID for pop-up content
6. **Export Operations**: Queries all features (respecting filters) for export
7. **Smart Mapping**: Queries field statistics to determine rendering breaks
8. **Filter Widgets**: Continuously re-queries based on user filter selections

---

### 4. Object ID Field Requirement

**Critical Requirement**: Every layer must have a unique integer field designated as the Object ID field.

**Field Characteristics**:
- Type must be `esriFieldTypeOID`
- Values must be unique across all features
- Values must be stable (not change over time)
- Values typically start at 1 and increment

#### Why ArcGIS Online Needs This

**Feature Identity**: The Object ID is the primary key that uniquely identifies each feature. Without it:
- ArcGIS Online cannot track which features have been edited
- Selection operations would be ambiguous
- Related records couldn't be linked
- Undo/redo operations would be impossible

**Edit Tracking**: When users edit features, ArcGIS Online must know which specific feature was modified. The Object ID provides this link between the client and server.

**Relationship Management**: Related tables and feature attachments are linked via Object IDs. Without stable Object IDs:
- Relationships would break when features are edited
- Attachments couldn't be associated with features
- One-to-many relationships couldn't be maintained

**Query Performance**: Object IDs enable efficient feature retrieval:
- Direct lookup by ID is much faster than spatial queries
- Minimizes data transfer (query by ID, then fetch geometry if needed)
- Enables incremental sync and change tracking

#### How ArcGIS Online Uses This

1. **Feature Selection**: Stores selected feature IDs in the client
2. **Edit Operations**: References features by ID in update/delete requests
3. **Pop-up Navigation**: Navigates between features using their IDs
4. **Attachment Management**: Links attachments to features via Object ID
5. **Change Detection**: Compares Object ID lists to detect additions/deletions
6. **Bookmark Links**: Creates shareable URLs with feature IDs for direct navigation

---

### 5. Spatial Reference Information

**Required in Multiple Places**:
- Service-level metadata (default spatial reference)
- Layer-level metadata (layer spatial reference)
- Query responses (feature spatial reference)
- Extent definitions (extent spatial reference)

**Standard Format**:
```json
{
  "wkid": 4326,
  "latestWkid": 4326
}
```

or for custom projections:
```json
{
  "wkt": "PROJCS[...]"
}
```

#### Why ArcGIS Online Needs This

**Coordinate System Compatibility**: ArcGIS Online's map viewer uses Web Mercator (wkid: 3857) by default. To display features correctly, it must know:
- The coordinate system of incoming feature geometries
- Whether transformation is needed
- Which transformation parameters to use

**Spatial Query Accuracy**: When users draw a spatial filter or query by extent:
- ArcGIS Online must transform the query geometry to match the layer's coordinate system
- Incorrect spatial reference leads to incorrect results or no results
- Some spatial relationships (distance, area) require accurate projections

**Multi-Layer Alignment**: In a web map with layers from different sources:
- Each layer may use a different coordinate system
- ArcGIS Online must transform all layers to a common display coordinate system
- Misalignment occurs if spatial references are incorrect or missing

**Measurement Tools**: When users measure distance or area:
- Calculations depend on knowing the coordinate system
- Geographic coordinates (lat/lon) require different math than projected coordinates
- Accuracy depends on appropriate projection selection

#### How ArcGIS Online Uses This

1. **Geometry Transformation**: Converts feature geometries from layer coordinate system to Web Mercator for display
2. **Query Transformation**: Converts user-drawn query geometries to layer coordinate system before sending to service
3. **Extent Calculation**: Transforms layer extents to map coordinate system for proper zoom levels
4. **Measurement Conversion**: Applies appropriate calculations based on coordinate system type
5. **Projection Validation**: Warns users if coordinate systems are incompatible or require datum transformations

---

## Editing Capabilities (Optional but Recommended)

If your service declares `"Create,Update,Delete"` in capabilities, additional endpoints are required:

### 6. Add Features Endpoint (for Create Capability)

**Endpoint**: `{serviceUrl}/{layerId}/addFeatures`

**Required Parameters**:
- `features`: JSON array of features to add
- `f`: Output format

**Response Format**:
```json
{
  "addResults": [
    {
      "objectId": 123,
      "globalId": "{GUID}",
      "success": true
    }
  ]
}
```

#### Why ArcGIS Online Needs This

**User-Generated Content**: ArcGIS Online is a collaborative platform. Users need to add features:
- Crowdsourcing applications
- Field data collection
- Citizen science projects
- Incident reporting

**Transaction Feedback**: The response must indicate:
- Whether the add was successful
- The new Object ID assigned to the feature (for immediate selection/editing)
- Any errors that occurred (validation failures, constraint violations)

**Global ID Support**: For offline editing and sync, Global IDs provide a stable identifier across replicas and devices.

#### How ArcGIS Online Uses This

1. **Feature Creation**: Sends new features drawn by users in editing mode
2. **Import Operations**: Bulk adds features from uploaded files (CSV, Shapefile, GeoJSON)
3. **Geometry Editing**: Creates new vertices or parts when splitting features
4. **Copy/Paste**: Adds duplicate features when users copy and paste
5. **Success Confirmation**: Shows confirmation messages and selects newly added features

---

### 7. Update Features Endpoint (for Update Capability)

**Endpoint**: `{serviceUrl}/{layerId}/updateFeatures`

**Required Parameters**:
- `features`: JSON array of features to update (must include Object IDs)
- `f`: Output format

**Response Format**:
```json
{
  "updateResults": [
    {
      "objectId": 123,
      "globalId": "{GUID}",
      "success": true
    }
  ]
}
```

#### Why ArcGIS Online Needs This

**Data Maintenance**: Features need updates throughout their lifecycle:
- Correcting errors
- Updating attributes as conditions change
- Modifying geometry (moving, reshaping)
- Maintaining temporal accuracy

**Collaborative Editing**: Multiple users may edit the same layer:
- Updates must be atomic and isolated
- Conflicts must be detected and reported
- Version tracking requires update timestamps

**Attribute Calculation**: Updates enable:
- Calculated fields that depend on other attributes
- Workflow status changes
- User/timestamp tracking (who edited when)

#### How ArcGIS Online Uses This

1. **Attribute Editing**: Sends modified attributes from attribute table or pop-up forms
2. **Geometry Editing**: Sends new geometry when users move, reshape, or rotate features
3. **Bulk Updates**: Applies changes to multiple selected features simultaneously
4. **Field Calculator**: Updates computed values across many features
5. **Undo/Redo**: Reverts or reapplies edits using stored Object IDs and values

---

### 8. Delete Features Endpoint (for Delete Capability)

**Endpoint**: `{serviceUrl}/{layerId}/deleteFeatures`

**Required Parameters**:
- `objectIds`: Comma-separated list of Object IDs to delete
- `where`: Optional WHERE clause for bulk deletes
- `f`: Output format

**Response Format**:
```json
{
  "deleteResults": [
    {
      "objectId": 123,
      "globalId": "{GUID}",
      "success": true
    }
  ]
}
```

#### Why ArcGIS Online Needs This

**Data Lifecycle Management**: Features need to be removed when:
- Entities cease to exist (closed businesses, demolished buildings)
- Errors need to be corrected by removal
- Duplicate features need to be eliminated
- Data is deprecated or superseded

**Cascading Operations**: Deletes must handle:
- Related records (should they be deleted too?)
- Attachments (remove associated files)
- Relationship integrity (prevent orphaned records)

**Bulk Operations**: The `where` parameter enables:
- Deleting features matching criteria (all features older than date X)
- Cleanup operations
- Workflow transitions (archive completed tasks)

#### How ArcGIS Online Uses This

1. **Feature Deletion**: Removes features selected by user in editing mode
2. **Bulk Cleanup**: Deletes multiple features matching filter criteria
3. **Import Replacement**: Deletes existing features before importing new data
4. **Relationship Cascade**: Deletes related records when parent feature is deleted
5. **Attachment Cleanup**: Removes attachment records when features are deleted

---

## Advanced Capabilities (Highly Recommended)

### 9. Attachment Support

If `hasAttachments: true`, the following endpoints must be implemented:

**Endpoints**:
- `{layerId}/{featureId}/attachments` - List attachments
- `{layerId}/{featureId}/addAttachment` - Add attachment
- `{layerId}/{featureId}/updateAttachment` - Update attachment
- `{layerId}/{featureId}/deleteAttachments` - Delete attachments

#### Why ArcGIS Online Needs This

**Rich Data Collection**: Attachments enable users to add:
- Photos (site inspections, damage assessment)
- Documents (permits, reports, plans)
- Videos (field observations)
- Audio recordings (interviews, notes)

**Mobile Workflows**: Field data collection apps heavily rely on attachments:
- Take photo of asset
- Attach invoice or receipt
- Record voice notes
- Scan QR codes or documents

**Evidence and Documentation**: For compliance and auditing:
- Before/after photos prove work completion
- Signed documents verify permissions
- Timestamped photos establish timeline

#### How ArcGIS Online Uses This

1. **Pop-up Display**: Shows attachment thumbnails in feature pop-ups
2. **Editing Forms**: Provides file upload controls for adding attachments
3. **Gallery Views**: Creates photo galleries from multiple attachments
4. **Download Operations**: Allows users to download attached files
5. **Sync Operations**: Syncs attachments to/from offline mobile devices

---

### 10. Relationship Support

**Required in Layer Metadata** (if relationships exist):
```json
{
  "relationships": [
    {
      "id": 0,
      "name": "InspectionToAsset",
      "relatedTableId": 1,
      "cardinality": "esriRelCardinalityOneToMany",
      "role": "esriRelRoleOrigin",
      "keyField": "AssetID",
      "composite": false
    }
  ]
}
```

**Query Related Records Endpoint**:
`{serviceUrl}/{layerId}/queryRelatedRecords`

#### Why ArcGIS Online Needs This

**Complex Data Models**: Real-world data often requires relationships:
- Assets → Inspection history (one-to-many)
- Parcels → Owners (many-to-many)
- Utility poles → Equipment (one-to-many)

**Data Normalization**: Relationships prevent data duplication:
- Store owner information once, link to many parcels
- Store inspection templates once, reuse for many inspections
- Maintain referential integrity

**Query Efficiency**: Related record queries:
- Fetch only relevant related records for a feature
- Avoid expensive JOIN operations in WHERE clauses
- Enable server-side relationship navigation

#### How ArcGIS Online Uses This

1. **Pop-up Related Records**: Shows related table data in pop-up's related records section
2. **Attribute Table Navigation**: Provides "Show Related Records" buttons
3. **Smart Forms**: Populates dropdowns with valid related record values
4. **Relationship Visualization**: Draws relationship graphs
5. **Cascade Operations**: Honors relationship rules during edits/deletes

---

### 11. Statistics and Aggregation

**Required Query Parameters**:
- `outStatistics`: JSON array of statistic definitions
- `groupByFieldsForStatistics`: Fields to group by

**Example Request**:
```json
{
  "where": "1=1",
  "outStatistics": [
    {
      "statisticType": "sum",
      "onStatisticField": "population",
      "outStatisticFieldName": "total_population"
    },
    {
      "statisticType": "avg",
      "onStatisticField": "income",
      "outStatisticFieldName": "avg_income"
    }
  ],
  "groupByFieldsForStatistics": "state"
}
```

#### Why ArcGIS Online Needs This

**Dashboard Visualizations**: Web dashboards display real-time statistics:
- Total count of incidents
- Average response time
- Sum of sales by region
- Min/max temperature readings

**Smart Mapping**: Automatic symbolization requires statistics:
- Calculate natural breaks for classification
- Determine histogram ranges
- Identify outliers

**Performance**: Server-side aggregation is much faster than:
- Downloading all features to client
- Computing statistics in JavaScript
- Transferring large datasets over network

#### How ArcGIS Online Uses This

1. **Indicator Widgets**: Display summary statistics in dashboards
2. **Chart Widgets**: Create bar charts, pie charts, line graphs
3. **Renderer Calculation**: Determines class breaks for symbology
4. **Filter Validation**: Shows count of features matching filter
5. **Extent Statistics**: Calculates summary stats for map extent

---

## Validation Checklist

When ArcGIS Online attempts to register a Feature Service, it validates:

- [ ] Service metadata endpoint returns valid JSON
- [ ] `currentVersion` field is present and >= 10.0
- [ ] `spatialReference` is defined at service level
- [ ] `layers` array is present (can be empty)
- [ ] At least one layer has valid metadata
- [ ] Layer has `geometryType` field
- [ ] Layer has `fields` array with at least one field
- [ ] One field has `type: "esriFieldTypeOID"`
- [ ] Layer query endpoint is accessible
- [ ] Query endpoint returns valid GeoJSON or JSON
- [ ] Query response includes `objectIdFieldName`
- [ ] Query response includes `spatialReference`
- [ ] If capabilities include "Create", `addFeatures` endpoint works
- [ ] If capabilities include "Update", `updateFeatures` endpoint works
- [ ] If capabilities include "Delete", `deleteFeatures` endpoint works
- [ ] If `hasAttachments: true`, attachment endpoints are accessible

!!! warning "Common Registration Failures"
    - **Missing Object ID Field**: Service returns data but no field is designated as OID
    - **Invalid Spatial Reference**: WKID not recognized or WKT malformed
    - **Inconsistent Capabilities**: Service declares capability but endpoint doesn't exist
    - **CORS Issues**: Browser blocks requests due to missing CORS headers
    - **Authentication Problems**: Token authentication fails or isn't supported
    - **Timeout**: Service takes too long to respond (>30 seconds)

---

## Testing Your Implementation

### Manual Testing Steps

1. **Validate Service Metadata**:
   ```bash
   curl "{serviceUrl}?f=json" | jq
   ```

2. **Validate Layer Metadata**:
   ```bash
   curl "{serviceUrl}/0?f=json" | jq
   ```

3. **Test Basic Query**:
   ```bash
   curl "{serviceUrl}/0/query?where=1=1&outFields=*&f=json" | jq
   ```

4. **Test Spatial Query**:
   ```bash
   curl -X POST "{serviceUrl}/0/query" \
     -d "where=1=1" \
     -d "geometry={xmin:-180,ymin:-90,xmax:180,ymax:90}" \
     -d "geometryType=esriGeometryEnvelope" \
     -d "spatialRel=esriSpatialRelIntersects" \
     -d "outFields=*" \
     -d "f=json"
   ```

5. **Test Pagination**:
   ```bash
   curl "{serviceUrl}/0/query?where=1=1&resultOffset=0&resultRecordCount=10&f=json"
   ```

### Automated Testing

Consider implementing automated tests using ArcGIS Python API:

```python
from arcgis.gis import GIS
from arcgis.features import FeatureLayer

# Connect to ArcGIS Online
gis = GIS("https://www.arcgis.com", "username", "password")

# Test adding the service
try:
    # Attempt to add as feature service
    item = gis.content.add({
        "type": "Feature Service",
        "url": "https://your-service-url.com/arcgis/rest/services/YourService/FeatureServer",
        "title": "Test Service",
        "tags": "test"
    })
    
    print(f"✓ Service registered successfully: {item.id}")
    
    # Test querying
    layer = item.layers[0]
    features = layer.query(where="1=1", out_fields="*", return_geometry=True)
    print(f"✓ Query returned {len(features)} features")
    
    # Test capabilities
    if "Create" in layer.properties.capabilities:
        print("✓ Create capability detected")
    
    if "Update" in layer.properties.capabilities:
        print("✓ Update capability detected")
        
    if "Delete" in layer.properties.capabilities:
        print("✓ Delete capability detected")
    
    # Cleanup
    item.delete()
    
except Exception as e:
    print(f"✗ Registration failed: {str(e)}")
```

---

## Implementation Best Practices

!!! tip "Start Minimal, Then Extend"
    1. Implement service metadata and query first
    2. Ensure basic registration works in ArcGIS Online
    3. Add editing capabilities (Create, Update, Delete)
    4. Implement attachments if needed
    5. Add relationships for complex data models
    6. Optimize with statistics and advanced query options

!!! warning "Performance Considerations"
    - Implement spatial indexing for geometry queries
    - Cache service and layer metadata
    - Use database connection pooling
    - Implement query result caching for static data
    - Monitor and log slow queries
    - Set reasonable `maxRecordCount` limits (typically 1000-2000)

!!! note "Error Handling"
    Always return proper error responses:
    ```json
    {
      "error": {
        "code": 400,
        "message": "Invalid query parameters",
        "details": ["where clause syntax error"]
      }
    }
    ```

---

## Conclusion

Building a GeoService that ArcGIS Online recognizes as a native Feature Service requires careful implementation of multiple endpoints and capabilities. Each requirement exists because ArcGIS Online needs specific functionality to provide a rich, interactive experience for users creating web maps, dashboards, and applications.

By understanding not just *what* to implement but *why* ArcGIS Online needs each capability, you can build services that integrate seamlessly with the ArcGIS platform and provide excellent user experiences.

## Related Documentation

- [GeoServices Specification Overview](geoservices_specification.md)
- [ArcGIS REST API Reference](https://developers.arcgis.com/rest/services-reference/enterprise/feature-service.htm)
- [ArcGIS Feature Layer Guide](https://developers.arcgis.com/documentation/mapping-apis-and-services/data-hosting/services/feature-service/)
