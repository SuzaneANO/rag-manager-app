# Vector Database Structure

## Overview

Your RAG system uses **separate vector databases** for different types of content. They are **NOT all in the same `chroma_db` directory** - each has its own dedicated directory.

## Vector Database Locations

### 1. **Summaries Vector Database**
- **Path**: `chroma_db` (default)
- **Content**: Class/education summaries, document summaries
- **Collection**: `summaries_collection`
- **Source Table**: `summaries` table in SQL database
- **Used For**: Querying educational content, class knowledge, coursework

### 2. **Experiences Vector Database**
- **Path**: `chroma_db_experiences` (default)
- **Content**: Professional and academic experiences
- **Collection**: `experiences_collection` or `rag_collection_experiences`
- **Source Table**: `experiences` table in SQL database
- **Used For**: Querying work experience, projects, internships

### 3. **Job Offers Vector Database**
- **Path**: `chroma_db_job_offers` (default)
- **Content**: Job offers and descriptions
- **Collection**: `job_offers_collection`
- **Source Table**: `offers` table in SQL database
- **Used For**: Querying similar job descriptions, requirements

## Configuration

All paths are configured in `database_config.yaml`:

```yaml
database:
  sql_db_path: "rag_summaries.db"
  summaries_vector_db_path: "chroma_db"
  experiences_vector_db_path: "chroma_db_experiences"
  offers_vector_db_path: "chroma_db_job_offers"
  vector_db_path: "chroma_db"  # Legacy/fallback path
```

## Why Separate Databases?

1. **Different Content Types**: Each database contains semantically different content
2. **Better Organization**: Easier to manage and update independently
3. **Performance**: Smaller, focused vector spaces can be faster to query
4. **Flexibility**: Can regenerate one without affecting others

## Current Status

Based on your system:
- ✅ **Summaries**: `chroma_db` exists (59 summaries)
- ✅ **Offers**: `chroma_db_job_offers` exists (many job offers)
- ⚠️ **Experiences**: `chroma_db_experiences` may need to be created

## Using the GUI

The RAG Manager GUI now shows all three vector databases:
- Displays status for each (exists/not found)
- Allows regeneration of each independently
- Shows correct paths from your YAML config

## Regenerating Vector Databases

You can regenerate each vector database separately:
1. **Summaries**: Reads from `summaries` table → `chroma_db`
2. **Experiences**: Reads from `experiences` table → `chroma_db_experiences`
3. **Offers**: Reads from `offers` table → `chroma_db_job_offers`

All regeneration uses the SQL database path from your YAML config.

## Notes

- The `vector_db_path` field is kept for backward compatibility with older scripts
- Each vector database is completely independent
- You can have different embedding models for each (though currently all use `nomic-embed-text`)
- The GUI will show which databases exist and which need to be created

