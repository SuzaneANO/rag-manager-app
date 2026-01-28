# RAG Manager GUI - Visual Guide

## Overview

The RAG Manager GUI provides a user-friendly interface to manage your RAG system.

## Main Window Layout

```
┌─────────────────────────────────────────────────────────────────┐
│                         RAG Manager                              │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  Configuration                                                  │
│  ┌──────────────────────────────────────────────────────────┐ │
│  │ YAML Config File: [database_config.yaml        ] [Browse]│ │
│  │                          [Create New] [Load]              │
│  └──────────────────────────────────────────────────────────┘ │
│                                                                 │
│  Database Information                                          │
│  ┌──────────────────────────────────────────────────────────┐ │
│  │ Configuration File: database_config.yaml                 │ │
│  │ SQL Database: rag_summaries.db                           │ │
│  │ Vector Database: chroma_db                                │ │
│  │ Summaries Vector DB: chroma_db                            │ │
│  │                                                            │ │
│  │ ✓ SQL database exists                                     │ │
│  │   - Documents: 5                                          │ │
│  │   - Summaries: 150                                        │ │
│  │ ✓ Summaries vector DB exists: chroma_db                   │ │
│  │ ✓ Vector DB exists: chroma_db                             │ │
│  └──────────────────────────────────────────────────────────┘ │
│                                                                 │
│  Actions                                                       │
│  ┌──────────────────────────────────────────────────────────┐ │
│  │ [Run RAG Query] [Update Vector Database] [View Filters]  │ │
│  │ [Refresh Info]                                            │ │
│  └──────────────────────────────────────────────────────────┘ │
│                                                                 │
│  Status: Ready                                                 │
└─────────────────────────────────────────────────────────────────┘
```

## Dialog Windows

### 1. RAG Query Dialog

```
┌─────────────────────────────────────────────────────────────┐
│                        RAG Query                             │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  Enter your query:                                          │
│  ┌───────────────────────────────────────────────────────┐ │
│  │ What are the key skills for machine learning?        │ │
│  │                                                       │ │
│  └───────────────────────────────────────────────────────┘ │
│                                                             │
│  Top K: [5]                                                │
│                                                             │
│  Results:                                                   │
│  ┌───────────────────────────────────────────────────────┐ │
│  │ Query: What are the key skills for machine learning? │ │
│  │ Database: rag_summaries.db                            │ │
│  │ ===================================================== │ │
│  │                                                       │ │
│  │ SUMMARIES:                                            │ │
│  │ Found 5 results                                       │ │
│  │                                                       │ │
│  │ [1] Score: 0.8542                                     │ │
│  │ Content: Machine learning involves neural networks... │ │
│  │                                                       │ │
│  │ EXPERIENCES:                                          │ │
│  │ Found 3 results                                       │ │
│  │ ...                                                   │ │
│  └───────────────────────────────────────────────────────┘ │
│                                                             │
│  [Run Query] [Close]                                        │
└─────────────────────────────────────────────────────────────┘
```

### 2. Update Vector Database Dialog

```
┌─────────────────────────────────────────────────────────────┐
│                  Update Vector Database                      │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  Select which vector database to regenerate:                │
│                                                             │
│  ○ Summaries vector database                                │
│  ○ Experiences vector database                              │
│  ○ Offers vector database                                   │
│  ● All vector databases                                     │
│                                                             │
│  Progress:                                                  │
│  ┌───────────────────────────────────────────────────────┐ │
│  │ Starting regeneration...                              │ │
│  │                                                       │ │
│  │ Regenerating summaries vector database...            │ │
│  │ Loading database...                                   │ │
│  │ Found 150 summaries                                  │ │
│  │ Creating documents...                                 │ │
│  │ Initializing embeddings...                            │ │
│  │ Adding 150 documents...                               │ │
│  │ ✓ Successfully regenerated with 150 documents        │ │
│  │                                                       │ │
│  │ Regenerating experiences vector database...           │ │
│  │ ...                                                   │ │
│  └───────────────────────────────────────────────────────┘ │
│                                                             │
│  [Start Regeneration] [Close]                               │
└─────────────────────────────────────────────────────────────┘
```

### 3. View Filters Dialog

```
┌─────────────────────────────────────────────────────────────┐
│                      Database Filters                         │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  ┌───────────────────────────────────────────────────────┐ │
│  │ Current Database Filters:                            │ │
│  │ ===================================================== │ │
│  │                                                       │ │
│  │ SUMMARIES FILTERS:                                   │ │
│  │   summary_ids: None (all included)                  │ │
│  │   doc_ids: None (all included)                       │ │
│  │   content_types: ['text']                            │ │
│  │   page_numbers: None (all included)                  │ │
│  │                                                       │ │
│  │ EXPERIENCES FILTERS:                                 │ │
│  │   experience_ids: None (all included)                 │ │
│  │   experience_types: ['professional']                  │ │
│  │   organizations: None (all included)                  │ │
│  │                                                       │ │
│  │ OFFERS FILTERS:                                      │ │
│  │   offer_ids: None (all included)                     │ │
│  │   filename_patterns: None (all included)             │ │
│  └───────────────────────────────────────────────────────┘ │
│                                                             │
│  [Close]                                                    │
└─────────────────────────────────────────────────────────────┘
```

## How to Use

1. **Launch the GUI**: Run `python rag_manager_gui.py` or `python launch_rag_manager.py`

2. **Load Configuration**: 
   - Click "Browse" to select an existing YAML file
   - Or click "Create New" to create a new config file
   - Click "Load" to refresh the configuration

3. **View Database Status**: The Database Information panel shows:
   - Current config file path
   - Database paths
   - Whether databases exist
   - Database statistics (documents, summaries count)

4. **Run RAG Query**:
   - Click "Run RAG Query"
   - Enter your query in the text box
   - Set Top K (number of results)
   - Click "Run Query"
   - Results appear in the results area

5. **Update Vector Database**:
   - Click "Update Vector Database"
   - Select which database(s) to regenerate
   - Click "Start Regeneration"
   - Watch progress in real-time

6. **View Filters**: Click "View Filters" to see current filter settings

## Features

- **Non-blocking**: Long operations run in background threads
- **Real-time updates**: Progress is shown as operations run
- **Error handling**: Errors are displayed clearly
- **Status bar**: Shows current operation status
- **Responsive**: UI stays interactive during operations

## Requirements

- Python 3.7+ with Tkinter (usually included with Python)
- PyYAML
- Ollama running (for embeddings and queries)

