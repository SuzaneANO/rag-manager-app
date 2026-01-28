# Database-Based RAG System Guide

## Overview

This system implements a **dual-database RAG architecture**:

1. **SQL Database** (`rag_summaries.db`) - Stores summaries with document/page references and metadata
2. **Vector Database** (`chroma_db/`) - Stores embeddings for semantic search (persistent)

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    PDF Processing                            │
│  Extract → Summarize → Store in SQL → Create Embeddings    │
└─────────────────────────────────────────────────────────────┘
                            │
            ┌───────────────┴───────────────┐
            │                               │
            ▼                               ▼
    ┌──────────────┐              ┌──────────────┐
    │  SQL Database│              │Vector Database│
    │              │              │              │
    │ - Summaries │              │ - Embeddings │
    │ - Metadata  │              │ - Vector IDs │
    │ - Page #s   │              │              │
    │ - References│              └──────────────┘
    └──────────────┘                      │
            │                             │
            └─────────────┬───────────────┘
                          │
                          ▼
                  ┌──────────────┐
                  │ RAG Query    │
                  │ System       │
                  └──────────────┘
```

## Database Schema

### SQL Database Tables

#### `documents`
- `doc_id` (PK) - Unique document identifier
- `filename` - Document filename
- `filepath` - Full path to document
- `document_type` - Type (e.g., "pdf")
- `total_pages` - Number of pages
- `created_at`, `updated_at` - Timestamps

#### `summaries`
- `summary_id` (PK) - Unique summary identifier
- `doc_id` (FK) - Reference to document
- `content_type` - "text", "table", or "image"
- `page_number` - Page where content appears
- `chunk_index` - Position within document
- `summary_text` - The summary content
- `original_content_hash` - Hash for deduplication
- `metadata` - JSON for additional info
- `created_at` - Timestamp

#### `vector_references`
- `summary_id` (PK, FK) - Links to summary
- `vector_id` - ID in vector database
- `embedding_model` - Model used (e.g., "llama3.2:3b")
- `created_at` - Timestamp

### Vector Database

- **Format**: ChromaDB (persistent on disk)
- **Location**: `chroma_db/` directory
- **Collection**: `rag_collection`
- **Content**: Embeddings of summaries with metadata

## Setup Instructions

### Step 1: Store Documents in Databases

Run the storage script to process your PDF and populate both databases:

```powershell
python store_to_databases.py
```

This will:
1. Extract content from your PDF
2. Create summaries using Ollama
3. Store summaries in SQL database with metadata
4. Create embeddings and store in vector database
5. Link both databases via vector references

**Output:**
- `rag_summaries.db` - SQLite database
- `chroma_db/` - ChromaDB vector database (directory)

### Step 2: Query the RAG System

Run the query interface:

```powershell
python query_rag_databases.py
```

## Usage Examples

### Interactive Query Interface

```python
# Start the interface
python query_rag_databases.py

# Ask questions
📝 Your input: What is the main topic of this document?
📝 Your input: Summarize the key findings from page 5
📝 Your input: What tables are included?

# View statistics
📝 Your input: stats

# List documents
📝 Your input: docs

# Search summaries
📝 Your input: search technology
```

### Programmatic Usage

```python
from database_schema import SummaryDatabase
from langchain_chroma import Chroma
from langchain_ollama import OllamaEmbeddings

# Load databases
sql_db = SummaryDatabase("rag_summaries.db")
embeddings = OllamaEmbeddings(model="llama3.2:3b")
vectorstore = Chroma(
    collection_name="rag_collection",
    embedding_function=embeddings,
    persist_directory="chroma_db"
)

# Query
retriever = vectorstore.as_retriever(search_kwargs={"k": 5})
docs = retriever.invoke("your question")

# Get full metadata
vector_ids = [doc.metadata.get("vector_id") for doc in docs]
summaries = sql_db.get_summaries_by_vector_ids(vector_ids)
```

## Database Queries

### SQL Database Queries

```python
from database_schema import SummaryDatabase

db = SummaryDatabase("rag_summaries.db")

# Get all documents
docs = db.get_all_documents()

# Get summaries for a document
summaries = db.get_summaries_by_document(doc_id)

# Search summaries
results = db.search_summaries(
    query_text="technology",
    content_type="text",
    page_number=5
)

# Get statistics
stats = db.get_statistics()
```

## Advantages of This Architecture

1. **Persistent Storage**: Vector database is saved to disk, no need to recreate
2. **Rich Metadata**: SQL database stores document/page references
3. **Traceability**: Every answer includes source document and page number
4. **Scalability**: Can add multiple documents to same databases
5. **Flexible Queries**: Search by text, page, content type, etc.

## File Structure

```
class_analysis/
├── database_schema.py           # SQL database schema and operations
├── store_to_databases.py        # Script to populate databases
├── query_rag_databases.py       # RAG query interface
├── rag_summaries.db            # SQLite database (created)
├── chroma_db/                  # ChromaDB directory (created)
└── DATABASE_RAG_GUIDE.md       # This file
```

## Adding Multiple Documents

To add more documents:

1. Update `file_path` in `store_to_databases.py`
2. Run the script again
3. The new document will be added with a new `doc_id`
4. All summaries will be searchable together

## Troubleshooting

**"Database not found"**
- Run `store_to_databases.py` first to create databases

**"Ollama not running"**
- Start Ollama: `ollama serve` or use `.\restart_ollama_cpu.ps1`

**"Memory errors"**
- The system runs in CPU mode to avoid GPU issues
- Close other applications if needed

**"No results found"**
- Check that summaries were created successfully
- Verify vector database has embeddings

## Next Steps

- Add multiple documents to the same databases
- Implement filtering by document, page range, content type
- Add document versioning
- Implement update/delete operations
- Add user authentication for multi-user scenarios

