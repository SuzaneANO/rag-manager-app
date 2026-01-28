# RAG Manager (SQLite + ChromaDB)

This is a local-first RAG app that lets you point at **your own SQLite DB** (or build one) and run retrieval against persistent **ChromaDB** vector stores.

## Quick start

1. Install dependencies:
   - `pip install -r requirements.txt`
2. Make sure Ollama is running and models exist:
   - `ollama pull llama3.2:3b`
   - `ollama pull nomic-embed-text`
3. Start the GUI:
   - `python rag_manager_gui.py`

## Plug in your own data (your DB / your CSV)

- Set paths in `database_config.yaml`:
  - `database.sql_db_path`: your SQLite database file
  - `database.summaries_vector_db_path`, `database.experiences_vector_db_path`, `database.offers_vector_db_path`: where ChromaDB persists on disk

Then in the GUI choose **Update/regenerate vector database** to rebuild vectors from the SQL tables.

## Useful scripts

- **Ingest PDFs into SQL + vectors**: `python store_to_databases.py`
- **Query the dual-db RAG** (CLI): `python query_rag_databases.py`
- **Automated CV generation workflow**: `python automated_rag_backend.py`

