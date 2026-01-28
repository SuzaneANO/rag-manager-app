# Database Configuration Guide

This guide explains how to configure which database the CV generation scripts will use via a YAML configuration file.

## Overview

All CV generation scripts now support database selection through a YAML configuration file (`database_config.yaml`). This allows you to easily switch between different databases (e.g., production, test, development) without modifying the code.

## Configuration File

The configuration file `database_config.yaml` should be placed in the root directory of the project. Here's the structure:

```yaml
# Database Configuration for CV Generation Scripts
database:
  # Path to the SQLite database file
  sql_db_path: "rag_summaries.db"
  
  # Vector Database Paths (optional, used by some scripts)
  vector_db_path: "chroma_db"
  summaries_vector_db_path: "chroma_db"
  
  # Row Filtering Configuration
  # Use these filters to control which rows are included in queries
  filters:
    summaries:
      doc_ids: null  # Include only specific document IDs
      filename_patterns: null  # Include only matching filenames
      content_types: null  # Include only specific content types
      page_numbers: null  # Include only specific pages
      exclude_doc_ids: null  # Exclude specific document IDs
    
    experiences:
      experience_types: null  # Include only specific experience types
      organizations: null  # Include only specific organizations
      organization_patterns: null  # Include only matching organization names
      start_date_min: null  # Minimum start date
      start_date_max: null  # Maximum start date
      exclude_experience_ids: null  # Exclude specific experience IDs
    
    offers:
      filename_patterns: null  # Include only matching filenames
      exclude_offer_ids: null  # Exclude specific offer IDs
      created_after: null  # Include only offers created after this date
      created_before: null  # Include only offers created before this date
```

## Usage

### Basic Usage

1. **Create or edit `database_config.yaml`** in the project root directory.

2. **Set the database path** you want to use:
   ```yaml
   database:
     sql_db_path: "rag_summaries.db"  # Change this to your desired database
   ```

3. **Run your CV generation script** as usual. The script will automatically load the database path from the YAML file.

### Examples

#### Using a Production Database
```yaml
database:
  sql_db_path: "production_rag_summaries.db"
  vector_db_path: "chroma_db_production"
  summaries_vector_db_path: "chroma_db_production"
```

#### Using a Test Database
```yaml
database:
  sql_db_path: "test_rag_summaries.db"
  vector_db_path: "chroma_db_test"
  summaries_vector_db_path: "chroma_db_test"
```

#### Using a Custom Database Path
```yaml
database:
  sql_db_path: "/path/to/my/custom_database.db"
  vector_db_path: "/path/to/my/vector_db"
  summaries_vector_db_path: "/path/to/my/summaries_vector_db"
```

#### Filtering Rows from Database

You can control which rows are used from each table:

**Example: Only use specific summaries by ID**
```yaml
database:
  sql_db_path: "rag_summaries.db"
  filters:
    summaries:
      summary_ids: ["summary1", "summary2", "summary3"]  # Only use these specific summaries
```

**Example: Only use text summaries from specific documents**
```yaml
database:
  sql_db_path: "rag_summaries.db"
  filters:
    summaries:
      doc_ids: ["doc1", "doc2"]  # Only use these documents
      content_types: ["text"]  # Only text summaries
      exclude_doc_ids: ["doc_to_exclude"]  # Exclude this document
```

**Example: Only use specific experiences by ID**
```yaml
database:
  sql_db_path: "rag_summaries.db"
  filters:
    experiences:
      experience_ids: ["exp1", "exp2", "exp3"]  # Only use these specific experiences
```

**Example: Only use professional experiences from specific companies**
```yaml
database:
  sql_db_path: "rag_summaries.db"
  filters:
    experiences:
      experience_types: ["professional"]  # Only professional experiences
      organizations: ["Company A", "Company B"]  # Only these companies
      start_date_min: "2020-01-01"  # Only experiences starting after this date
```

**Example: Use filename patterns to filter**
```yaml
database:
  sql_db_path: "rag_summaries.db"
  filters:
    summaries:
      filename_patterns: ["*class*.pdf", "project_*.pdf"]  # Only files matching these patterns
    offers:
      filename_patterns: ["*Indeed*"]  # Only Indeed job offers
```

**Example: Filter by page numbers**
```yaml
database:
  sql_db_path: "rag_summaries.db"
  filters:
    summaries:
      page_numbers: [1, 2, 3]  # Only pages 1, 2, and 3
      # Or use ranges:
      # page_numbers: [{"min": 1, "max": 10}]  # Pages 1-10
```

## Default Behavior

If `database_config.yaml` doesn't exist, the scripts will use default paths:
- **SQL Database**: `rag_summaries.db`
- **Vector Database**: `chroma_db`
- **Summaries Vector Database**: `chroma_db`

A warning message will be displayed when defaults are used.

## Affected Scripts

The following scripts now use the YAML configuration:

1. **`batch_generate_cvs_for_all_offers.py`** - Batch CV generation script
2. **`automated_rag_backend.py`** - Automated RAG backend system
3. **`query_bullet_points_with_rag.py`** - RAG query script

All scripts will log which database they're using when they start.

## Programmatic Usage

If you need to load the database configuration programmatically in your own scripts:

```python
from database_config_loader import (
    get_sql_db_path,
    get_vector_db_path,
    get_summaries_vector_db_path,
    load_database_config
)

# Get individual paths
sql_db_path = get_sql_db_path()
vector_db_path = get_vector_db_path()
summaries_vector_db_path = get_summaries_vector_db_path()

# Or get all config at once
config = load_database_config()
sql_db_path = config["sql_db_path"]
```

You can also specify a custom config file:

```python
config = load_database_config("custom_config.yaml")
```

## Troubleshooting

### Config File Not Found
If you see a warning that the config file is not found, the scripts will use default paths. To fix this:
1. Create `database_config.yaml` in the project root
2. Add the database configuration as shown above

### Database Path Not Working
- Ensure the database file exists at the specified path
- Use absolute paths if relative paths don't work
- Check file permissions

### Import Errors
If you see import errors related to `database_config_loader`, ensure:
- `PyYAML` is installed: `pip install PyYAML>=6.0`
- The `database_config_loader.py` file is in your Python path

## Filtering Options

### Summaries Filters

- **`summary_ids`**: List of summary IDs to include (e.g., `["summary1", "summary2"]`) - **Highest priority filter**
- **`doc_ids`**: List of document IDs to include (e.g., `["doc1", "doc2"]`)
- **`filename_patterns`**: List of filename patterns using wildcards (e.g., `["*class*.pdf"]`)
- **`content_types`**: List of content types to include: `["text", "table", "image"]`
- **`page_numbers`**: List of page numbers or ranges:
  - Single pages: `[1, 2, 3]`
  - Ranges: `[{"min": 1, "max": 10}]`
- **`exclude_summary_ids`**: List of summary IDs to exclude
- **`exclude_doc_ids`**: List of document IDs to exclude

### Experiences Filters

- **`experience_ids`**: List of experience IDs to include (e.g., `["exp1", "exp2"]`) - **Highest priority filter**
- **`experience_types`**: List of types to include: `["professional", "academic_project", "education"]`
- **`organizations`**: List of exact organization names to include
- **`organization_patterns`**: List of organization name patterns (wildcards supported)
- **`start_date_min`**: Minimum start date (format: "YYYY-MM-DD")
- **`start_date_max`**: Maximum start date (format: "YYYY-MM-DD")
- **`end_date_min`**: Minimum end date (format: "YYYY-MM-DD")
- **`end_date_max`**: Maximum end date (format: "YYYY-MM-DD")
- **`exclude_experience_ids`**: List of experience IDs to exclude

### Offers Filters

- **`offer_ids`**: List of offer IDs to include (e.g., `["offer1", "offer2"]`) - **Highest priority filter**
- **`filename_patterns`**: List of filename patterns using wildcards
- **`exclude_offer_ids`**: List of offer IDs to exclude
- **`created_after`**: Include only offers created after this date (format: "YYYY-MM-DD")
- **`created_before`**: Include only offers created before this date (format: "YYYY-MM-DD")

**Note**: Set any filter to `null` or omit it to include all rows for that filter type.

## Requirements

- **PyYAML**: Required for parsing YAML files. Install with:
  ```bash
  pip install PyYAML>=6.0
  ```

This is already included in `requirements.txt`.

