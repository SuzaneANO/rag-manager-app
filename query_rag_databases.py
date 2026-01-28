"""
RAG Query System using Both Databases

This script queries your RAG system using:
1. Vector Database - for semantic search
2. SQL Database - for document/page references and metadata

Usage:
    python query_rag_databases.py
"""

import os
import sys
from pathlib import Path

# Force CPU mode
os.environ['OLLAMA_GPU_LAYERS'] = '0'

# Suppress warnings
import warnings
import logging
warnings.filterwarnings('ignore')
logging.getLogger('pdfminer').setLevel(logging.ERROR)

from langchain_ollama import ChatOllama, OllamaEmbeddings
from langchain_chroma import Chroma
from langchain_core.runnables import RunnablePassthrough, RunnableLambda

# Import database
from database_schema import SummaryDatabase

print("=" * 80)
print("RAG Query System (Dual Database)")
print("=" * 80)
print("This system uses:")
print("  1. Vector Database - for semantic search")
print("  2. SQL Database - for document/page references")
print("=" * 80)

# ============================================================================
# Load Databases
# ============================================================================

print("\n[Step 1] Loading databases...")

# Check if databases exist
sql_db_path = "rag_summaries.db"
vector_db_path = "chroma_db"

if not os.path.exists(sql_db_path):
    print(f"❌ SQL database not found: {sql_db_path}")
    print("Please run store_to_databases.py first to create the databases.")
    sys.exit(1)

if not os.path.exists(vector_db_path):
    print(f"❌ Vector database not found: {vector_db_path}")
    print("Please run store_to_databases.py first to create the databases.")
    sys.exit(1)

# Load SQL database
sql_db = SummaryDatabase(sql_db_path)
stats = sql_db.get_statistics()
print(f"[OK] SQL Database loaded:")
print(f"  Documents: {stats['total_documents']}")
print(f"  Summaries: {stats['total_summaries']}")

# Load vector database
embeddings = OllamaEmbeddings(model="llama3.2:3b")
vectorstore = Chroma(
    collection_name="rag_collection",
    embedding_function=embeddings,
    persist_directory=vector_db_path
)

# Get count of vectors
collection = vectorstore._collection
vector_count = collection.count() if hasattr(collection, 'count') else "unknown"
print(f"[OK] Vector Database loaded: {vector_count} embeddings")

# Create retriever
retriever = vectorstore.as_retriever(search_kwargs={"k": 5})  # Get top 5 results
print("[OK] Retriever created")

# ============================================================================
# Setup LLM
# ============================================================================

print("\n[Step 2] Setting up LLM...")

text_model = ChatOllama(
    model="llama3.2:3b",
    temperature=0.5,
    num_gpu_layers=0,  # CPU only
    timeout=300.0,
)

print("[OK] LLM ready")

# ============================================================================
# Build RAG Chain
# ============================================================================

def enrich_with_metadata(docs):
    """Enrich retrieved documents with SQL database metadata"""
    vector_ids = []
    
    # Extract vector IDs from retrieved documents
    # ChromaDB stores IDs in metadata, or we use the document's ID
    for doc in docs:
        # Try multiple ways to get the vector ID
        vector_id = (
            doc.metadata.get("vector_id") or 
            doc.metadata.get("id") or
            (hasattr(doc, 'id') and doc.id) or
            None
        )
        if vector_id:
            vector_ids.append(str(vector_id))
    
    if not vector_ids:
        return docs
    
    # Get full metadata from SQL database
    summaries_with_metadata = sql_db.get_summaries_by_vector_ids(vector_ids)
    
    # Create metadata lookup
    metadata_lookup = {row["vector_id"]: row for row in summaries_with_metadata}
    
    # Enrich documents with metadata
    enriched_docs = []
    for doc in docs:
        vector_id = doc.metadata.get("vector_id") or doc.metadata.get("id")
        if vector_id and vector_id in metadata_lookup:
            meta = metadata_lookup[vector_id]
            # Add SQL database metadata
            doc.metadata.update({
                "filename": meta.get("filename"),
                "page_number": meta.get("page_number"),
                "content_type": meta.get("content_type"),
                "summary_id": meta.get("summary_id"),
                "doc_id": meta.get("doc_id"),
            })
        
        enriched_docs.append(doc)
    
    return enriched_docs

def build_context_with_references(docs):
    """Build context string with document references"""
    context_parts = []
    
    for i, doc in enumerate(docs, 1):
        content = doc.page_content
        metadata = doc.metadata
        
        # Build reference string
        ref_parts = []
        if metadata.get("filename"):
            ref_parts.append(f"Doc: {metadata['filename']}")
        if metadata.get("page_number"):
            ref_parts.append(f"Page {metadata['page_number']}")
        if metadata.get("content_type"):
            ref_parts.append(f"Type: {metadata['content_type']}")
        
        ref_str = " | ".join(ref_parts) if ref_parts else f"Source {i}"
        
        context_parts.append(f"[{ref_str}]\n{content}")
    
    return "\n\n".join(context_parts)

def build_prompt(kwargs):
    """Build prompt with enriched context"""
    docs = kwargs["context"]
    question = kwargs["question"]
    
    # Enrich with SQL database metadata
    enriched_docs = enrich_with_metadata(docs)
    
    # Build context with references
    context = build_context_with_references(enriched_docs)
    
    prompt = f"""Answer the question based only on the following context.
Each context section includes its source document, page number, and content type.

Context:
{context}

Question: {question}

Provide a clear and concise answer. If you reference specific information, note which document and page it came from."""

    return prompt

def execute_chain(prompt):
    """Execute the LLM chain"""
    response = text_model.invoke(prompt)
    return response.content

# Create RAG chain
rag_chain = (
    {
        "context": retriever | RunnableLambda(enrich_with_metadata),
        "question": RunnablePassthrough(),
    }
    | RunnableLambda(lambda x: build_prompt(x))
    | RunnableLambda(execute_chain)
)

print("\n[Step 3] RAG chain created!")

# ============================================================================
# Interactive Query Interface
# ============================================================================

print("\n" + "=" * 80)
print("RAG Query Interface Ready!")
print("=" * 80)
print("\nCommands:")
print("  - Ask questions about your documents")
print("  - Type 'stats' to see database statistics")
print("  - Type 'docs' to list all documents")
print("  - Type 'search <text>' to search summaries")
print("  - Type 'quit' or 'exit' to stop")
print("=" * 80)

while True:
    try:
        user_input = input("\n📝 Your input: ").strip()
        
        if not user_input:
            continue
        
        # Handle commands
        if user_input.lower() in ['quit', 'exit', 'q']:
            print("\n👋 Goodbye!")
            break
        
        elif user_input.lower() == 'stats':
            stats = sql_db.get_statistics()
            print("\n" + "=" * 80)
            print("DATABASE STATISTICS")
            print("=" * 80)
            print(f"Total Documents: {stats['total_documents']}")
            print(f"Total Summaries: {stats['total_summaries']}")
            print(f"Vector References: {stats['total_vector_references']}")
            print("\nSummaries by Type:")
            for content_type, count in stats['summaries_by_type'].items():
                print(f"  {content_type}: {count}")
            print("=" * 80)
            continue
        
        elif user_input.lower() == 'docs':
            docs = sql_db.get_all_documents()
            print("\n" + "=" * 80)
            print("DOCUMENTS IN DATABASE")
            print("=" * 80)
            for doc in docs:
                print(f"\nDocument: {doc['filename']}")
                print(f"  ID: {doc['doc_id']}")
                print(f"  Path: {doc['filepath']}")
                print(f"  Type: {doc['document_type']}")
                print(f"  Summaries: {doc['summary_count']}")
                print(f"  Created: {doc['created_at']}")
            print("=" * 80)
            continue
        
        elif user_input.lower().startswith('search '):
            query_text = user_input[7:]  # Remove 'search '
            results = sql_db.search_summaries(query_text=query_text, limit=10)
            print("\n" + "=" * 80)
            print(f"SEARCH RESULTS FOR: '{query_text}'")
            print("=" * 80)
            for i, result in enumerate(results, 1):
                print(f"\n[{i}] {result['content_type'].upper()} - Page {result['page_number']}")
                print(f"    Doc: {result['filename']}")
                print(f"    Summary: {result['summary_text'][:200]}...")
            print("=" * 80)
            continue
        
        # Regular query
        print("\n🔍 Searching vector database...")
        print("📚 Retrieving document references...")
        print("🤔 Generating answer...")
        print("-" * 80)
        
        try:
            answer = rag_chain.invoke(user_input)
            
            print(f"\n💬 Answer:\n{answer}\n")
            
            # Show sources
            print("📄 Sources used:")
            retrieved_docs = retriever.invoke(user_input)
            enriched_docs = enrich_with_metadata(retrieved_docs)
            for i, doc in enumerate(enriched_docs, 1):
                metadata = doc.metadata
                source_info = []
                if metadata.get("filename"):
                    source_info.append(metadata["filename"])
                elif metadata.get("doc_id"):
                    source_info.append(f"Doc: {metadata['doc_id'][:8]}...")  # Show partial ID if no filename
                if metadata.get("page_number") is not None:
                    source_info.append(f"Page {metadata['page_number']}")
                if metadata.get("content_type"):
                    source_info.append(f"({metadata['content_type']})")
                
                if source_info:
                    print(f"  {i}. {' | '.join(source_info)}")
                else:
                    print(f"  {i}. [Source {i}]")
            
            print("-" * 80)
            
        except Exception as e:
            print(f"\n❌ Error: {e}")
            print("Make sure:")
            print("  1. Ollama is running: ollama list")
            print("  2. Models are downloaded: ollama pull llama3.2:3b")
            print("-" * 80)
    
    except KeyboardInterrupt:
        print("\n\n👋 Goodbye!")
        break
    except Exception as e:
        print(f"\n❌ Unexpected error: {e}")
        import traceback
        traceback.print_exc()
        continue

# Cleanup
sql_db.close()
print("\n✓ Databases closed")

