# AGENTS.md

## AI Code Assistant Guidelines for This Project

This project is a data science codebase. Please follow these standards and conventions when generating or editing code:

### 1. Coding Standards
- **PEP8**: All Python code must comply with [PEP8](https://peps.python.org/pep-0008/) style guidelines.
- **Type Hints**: All functions and class methods must include explicit type hints for arguments and return values.
- **Docstrings**: Use the [Google Python Style Guide](https://google.github.io/styleguide/pyguide.html) for docstrings. Each function/class should have a docstring with an `Args:` section for parameters. When applicable, include `Returns:` and `Raises:` sections. When iconic notes are needed, use the following format for admonitions:
    - Use `!!! tip` for useful tips.
    - Use `!!! note` for general notes.
    - Use `!!! warning` for warnings.
    - All admonitions can be prefixed with three question marks `???` instead of exclamation points `!!!` to make collapsable in the generated documentation.
When including code examples in docstrings avoid using Example: and instead format them as follows:
    - Use triple backticks for code examples within docstrings.

### 2. Markdown Formatting for Documentation

**Bulleted Lists**: When creating bulleted lists in Markdown documentation (MkDocs), always include a blank line before the list to ensure proper rendering.

**Correct format**:
```markdown
This is an introductory paragraph:

- First bullet point
- Second bullet point
- Third bullet point
```

**Incorrect format** (will not render properly):
```markdown
This is an introductory paragraph:
- First bullet point
- Second bullet point
```

**Nested Lists and Indentation**: When creating nested bulleted or ordered lists, use four spaces for each level of indentation, not two.

**Correct nested list format**:
```markdown
- First level item
    - Second level item (4 spaces)
    - Another second level item
        - Third level item (8 spaces)
- Another first level item
```

**Incorrect nested list format**:
```markdown
- First level item
  - Second level item (2 spaces - INCORRECT)
  - Another second level item
```

**Admonition Blocks**: Content inside MkDocs admonition blocks (tip, warning, note) requires 4-space indentation:

**Correct admonition format**:
```markdown
!!! tip "Helpful Tip"
    - Bullet point inside admonition (4 spaces)
    - Another bullet point
    - Third bullet point
```

This applies to all Markdown files in the `docsrc/mkdocs/` directory.

### 3. Docstring Example
```python
CONSTANT_NAME: dict = {
    "key01": "property",
    "key02": 2
}
"""Constant explanation"""


def example_function(param1: int, param2: str) -> bool:
    """
    Brief description of what the function does.

    !!! tip
        Useful tip.

    !!! note
        Additional notes about the function.

    !!! note "Note Name"
        Note with a specific name.

    !!! warning
        Warnings about the function usage.

    ??? note "Collapsable Admonition"
        Useful note, which will be collapsable in the documentation. This pattern applies to all admonitions.

    ``` python
    result = example_function(10, "test")
    print(result)
    ```
    
    Args:
        param1: Description of param1.
        param2: Description of param2.

    Returns:
        bool: Description of the return value.
    """

variable_name: str = "Useful string"
"""Docstring description of variable"""
    ...
```

### 4. Project Structure
- Main source code is in `src/geoservice-on-azure/`
- Configuration files are in `config/`
- Any credentials or sensitive information should be stored in `config/secrets.yml` (not committed to version control)
- Scripts supporting specific tasks are in `scripts/`
- Data files are in the `data/` directory
- Notebooks are in `notebooks/`
- Tests are in `testing/`

### 5. Additional Guidelines
- Prefer clear, descriptive variable and function names.
- Use list comprehensions and generator expressions where appropriate.
- When using arcpy to update fields, prefer to use `arcpy.da.UpdateCursor` for better performance, and, if possible, use a generator to feed values into the cursor.
- If performing multiple processing steps using arcpy, use 'memory' workspace for intermediate outputs to enhance performance if the dataset is small enough to reasonably fit into RAM. Otherwise, use `tempfile` to create a temporary directory, put a temporary file geodatabase in it, and use this for temporary datasets. Use a try / except/ else structure to ensure the temporary data is cleaned up regardless.
- Avoid global variables.
- Write modular, reusable code.
- Add comments for complex logic.
- For data science tasks, prefer pandas, numpy, and scikit-learn when possible.

### 6. AI Assistant Usage
- When generating code, always check for existing functions/classes before creating new ones.
- When editing, preserve existing logic unless explicitly instructed to refactor.
- When adding new files, update relevant documentation and tests.

### 7. References

#### ArcGIS Feature Services
- **Feature Service Overview**: [ArcGIS Feature Service Documentation](https://developers.arcgis.com/documentation/mapping-apis-and-services/data-hosting/services/feature-service/)
- **REST API Reference**: [Feature Service REST API](https://developers.arcgis.com/rest/services-reference/enterprise/feature-service.htm)
- **Working with Feature Services**: [Feature Layer (Feature Service)](https://developers.arcgis.com/python/guide/working-with-feature-layers-and-features/)
- **ArcGIS Python API**: [arcgis.features module](https://developers.arcgis.com/python/api-reference/arcgis.features.toc.html)

#### GeoServices Specification
- **GeoServices REST Specification**: [geoservices.github.io](https://geoservices.github.io/) - Open REST API specification for structured geospatial data
- **Query Operations**: [GeoServices Query Documentation](https://geoservices.github.io/query.html)
- **View Operations**: [GeoServices View Documentation](https://geoservices.github.io/view.html)
- **Create Operations**: [GeoServices Create Documentation](https://geoservices.github.io/create.html)

#### GeoParquet Specification
- **GeoParquet Homepage**: [geoparquet.org](https://geoparquet.org/) - OGC standard for storing geospatial vector data in Apache Parquet
- **Stable Specification**: [GeoParquet v1.1.0](https://geoparquet.org/releases/v1.1.0/) - Current stable release
- **JSON Schema**: [Metadata Schema](https://geoparquet.org/releases/v1.1.0/schema.json)
- **GitHub Repository**: [opengeospatial/geoparquet](https://github.com/opengeospatial/geoparquet)
- **Tools and Libraries**: [GeoParquet Implementations](https://geoparquet.org/#implementations)

---

For questions or clarifications, refer to the project README or contact the maintainers.
