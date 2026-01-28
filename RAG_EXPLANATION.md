# How RAG Data Storage Works

## Overview
This RAG (Retrieval-Augmented Generation) system stores your PDF data in **two layers**:

### 1. **Vector Store (ChromaDB)** - For Fast Search
- **What**: Stores **summaries** of your content as **embeddings** (vectors)
- **Purpose**: Fast semantic search - finds relevant content based on meaning, not just keywords
- **Location**: In-memory (loaded when script runs)
- **Collection Name**: `multi_modal_rag`

**How it works:**
```
PDF Content → Summarized by LLM → Converted to Embeddings (vectors) → Stored in ChromaDB
```

### 2. **Document Store (InMemoryStore)** - For Full Content
- **What**: Stores the **original full documents** (texts, tables, images)
- **Purpose**: Retrieve complete content when summaries match your query
- **Location**: In-memory (loaded when script runs)
- **Link**: Connected to vector store via document IDs (`doc_id`)

## Storage Flow

```
┌─────────────────────────────────────────────────────────────┐
│                     PDF Processing                          │
└─────────────────────────────────────────────────────────────┘
                         │
                         ▼
        ┌────────────────────────────────┐
        │  Extract: Texts, Tables, Images│
        └────────────────────────────────┘
                         │
        ┌────────────────┴────────────────┐
        │                                 │
        ▼                                 ▼
┌──────────────┐                ┌──────────────┐
│ Summarize    │                │ Original     │
│ with LLM     │                │ Documents    │
└──────────────┘                └──────────────┘
        │                                 │
        ▼                                 ▼
┌──────────────┐                ┌──────────────┐
│ Convert to   │                │ Store by ID  │
│ Embeddings   │                │ (InMemoryStore│
└──────────────┘                └──────────────┘
        │                                 │
        └─────────┬───────────────────────┘
                  │
                  ▼
         ┌─────────────────┐
         │ MultiVector     │
         │ Retriever       │
         │ (Links both)    │
         └─────────────────┘
```

## Query Process

When you ask a question:

1. **Question → Embedding**: Your question is converted to a vector
2. **Search Vector Store**: Find similar summaries (semantic search)
3. **Retrieve Full Documents**: Get the original full content using document IDs
4. **Build Context**: Combine retrieved texts/tables/images
5. **Generate Answer**: LLM answers using the retrieved context

```
Question → Embedding → Search Vector Store → Get IDs → Retrieve Full Docs → Answer
```

## Files Created

After running `langchain_multimodal_ollama.py`:

- **`step4_text_summaries.pkl`** - Text summaries
- **`step5_table_summaries.pkl`** - Table summaries  
- **`step7_image_summaries.pkl`** - Image summaries
- **`step9_vectorstore_state.pkl`** - Full state (summaries + original docs)

⚠️ **Important**: The ChromaDB vector store is **in-memory only** and not persisted. You need to reload it each time you run queries.

## How to Query

### Option 1: Use the Built-in Example (in `langchain_multimodal_ollama.py`)
```python
if text_chain is not None:
    question = "What does the picture show?"
    response = text_chain.invoke(question)
    print(response)
```

### Option 2: Use the Query Script (`query_rag.py`)
Run: `python query_rag.py`

This script:
- Loads the saved vector store state
- Recreates the ChromaDB embeddings
- Recreates the retriever
- Allows interactive queries

## Limitations

1. **Memory**: Vector store is recreated each time (embeddings are regenerated)
2. **CPU Mode**: Currently forced to CPU mode to avoid GPU memory errors
3. **Temporary**: Data is only stored while the script is running

## Tips

- **Re-run setup**: If you add new PDFs, you need to re-run the full pipeline
- **Check memory**: If embeddings fail, summaries are still saved in pickle files
- **CPU mode**: Slower but more reliable than GPU mode on Windows with AMD GPUs

