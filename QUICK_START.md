# Quick Start Guide - Querying Your RAG Database

## Step 1: Set Up Your RAG Database (One Time)

Run the main script to extract and process your PDF:

```powershell
.\run_ollama_rag.ps1
```

Or directly:
```powershell
python langchain_multimodal_ollama.py
```

This will:
- Extract content from your PDF
- Summarize texts, tables, and images
- Create embeddings and store them in ChromaDB
- Save everything to pickle files

**Output files:**
- `step4_text_summaries.pkl` - Text summaries
- `step5_table_summaries.pkl` - Table summaries
- `step7_image_summaries.pkl` - Image summaries
- `step9_vectorstore_state.pkl` - Complete state (includes everything)

## Step 2: Query Your Database

### Option A: Interactive Query Script (Recommended)

```powershell
python query_rag.py
```

This will:
1. Load your saved vector store state
2. Recreate the embeddings
3. Start an interactive prompt

**Example queries:**
```
📝 Your question: What is the main topic of this document?
📝 Your question: Summarize the key findings
📝 Your question: What tables are included?
📝 Your question: quit
```

### Option B: Programmatic Queries

Create your own script:

```python
import pickle
import os
os.environ['OLLAMA_GPU_LAYERS'] = '0'

# Load state
with open('step9_vectorstore_state.pkl', 'rb') as f:
    state = pickle.load(f)

# (Recreate vector store and retriever - see query_rag.py for full code)

# Ask questions
question = "What is the main topic?"
response = text_chain.invoke(question)
print(response)
```

### Option C: Use the Built-in Example

In `langchain_multimodal_ollama.py`, after running the setup, it includes an example query at the end:

```python
if text_chain is not None:
    question = "What does the picture show?"
    response = text_chain.invoke(question)
    print(response)
```

## How It Works

1. **Your Question** → Converted to embedding (vector)
2. **Search** → Finds similar summaries in vector store
3. **Retrieve** → Gets full documents using IDs
4. **Context** → Combines retrieved texts/tables/images
5. **Answer** → LLM generates answer from context

## Important Notes

⚠️ **The vector store is recreated each time** - embeddings are regenerated when you run `query_rag.py`. This is because ChromaDB isn't persisted to disk in the current setup.

✅ **Summaries are saved** - Even if embeddings fail, your summaries are always saved in pickle files.

💡 **CPU Mode** - Currently runs in CPU mode to avoid GPU memory issues.

## Troubleshooting

**"State file not found"**
- Run `langchain_multimodal_ollama.py` first to create the state

**"Ollama not running"**
- Check: `ollama list`
- Start: `ollama serve` (or use `.\restart_ollama_cpu.ps1`)

**"Memory errors"**
- Close other applications
- The summaries are still saved even if embeddings fail

**"No models found"**
- Download models: `ollama pull llama3.2:3b`
- For images: `ollama pull llava:7b`

