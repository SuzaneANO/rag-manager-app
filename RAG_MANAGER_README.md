# RAG Manager Application

Interactive application (CLI and GUI versions) to manage your RAG system configuration, queries, and vector database updates.

## Features

- **YAML Configuration Management**: Choose or create YAML config files
- **Database Selection**: Select and verify database paths
- **RAG Querying**: Run queries against summaries, experiences, and offers
- **Vector Database Updates**: Regenerate vector databases from SQL database

## Usage

### GUI Version (Recommended)

Run the graphical interface:

```bash
python rag_manager_gui.py
```

The GUI provides:
- Visual configuration file browser
- Real-time database status display
- Interactive query interface with results display
- Progress tracking for vector database regeneration
- Filter viewing

### CLI Version

Run the command-line interface:

```bash
python rag_manager_app.py
```

The CLI provides:
- Menu-driven interface
- Text-based configuration display
- Interactive prompts for queries
- Console output for operations

## Main Menu Options

1. **Show current configuration** - Display current YAML config and database status
2. **Change YAML config file** - Select or create a different config file
3. **Run RAG query** - Query the RAG system with your own questions
4. **Update/regenerate vector database** - Rebuild vector databases from SQL database
5. **Exit** - Quit the application

## Vector Database Regeneration

You can regenerate:
- **Summaries vector database** - Rebuilds from summaries table
- **Experiences vector database** - Rebuilds from experiences table  
- **Offers vector database** - Rebuilds from offers table
- **All vector databases** - Regenerates everything

The regeneration process:
1. Reads data from the SQL database (using YAML config path)
2. Creates embeddings using Ollama
3. Stores vectors in ChromaDB at the configured path
4. Updates the vector database for future queries

## Requirements

- Python 3.7+
- PyYAML (already in requirements.txt)
- Ollama running (for embeddings)
- Existing SQL database with data

## Notes

- The app uses the database paths from your selected YAML config
- Vector databases are regenerated from scratch (old ones are deleted)
- Make sure Ollama is running before regenerating vector databases
- Large databases may take several minutes to regenerate

