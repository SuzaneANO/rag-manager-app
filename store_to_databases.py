"""
Store Summaries to Databases

This script processes PDF documents, creates summaries, and stores them in:
1. SQL Database - summaries with document/page references
2. Vector Database - embeddings for RAG retrieval

Usage:
    python store_to_databases.py
"""

import os
import sys
import pickle
import uuid
import hashlib
from pathlib import Path
from datetime import datetime

# Force CPU mode
os.environ['OLLAMA_GPU_LAYERS'] = '0'

# Suppress warnings
import warnings
import logging
warnings.filterwarnings('ignore')
logging.getLogger('pdfminer').setLevel(logging.ERROR)
logging.getLogger('PIL').setLevel(logging.ERROR)
logging.getLogger('unstructured').setLevel(logging.ERROR)

from langchain_ollama import ChatOllama, OllamaEmbeddings
from langchain_chroma import Chroma
from langchain_core.documents import Document
from unstructured.partition.pdf import partition_pdf
import io

# Import database schema
from database_schema import SummaryDatabase

print("=" * 80)
print("RAG Database Storage System")
print("=" * 80)
print("This will store summaries in:")
print("  1. SQL Database (rag_summaries.db) - with document/page references")
print("  2. Vector Database (chroma_db/) - for semantic search")
print("=" * 80)

# ============================================================================
# Setup
# ============================================================================

# Set up PATH for Windows
if sys.platform == 'win32':
    user_dir = os.path.expanduser('~')
    poppler_paths = [
        os.path.join(user_dir, "poppler-24.02.0", "Library", "bin"),
        os.path.join(user_dir, "Release-24.02.0-0", "Library", "bin"),
    ]
    
    for ppath in poppler_paths:
        if os.path.exists(os.path.join(ppath, "pdftoppm.exe")):
            current_path = os.environ.get('PATH', '')
            if ppath not in current_path:
                os.environ['PATH'] = ppath + os.pathsep + current_path
            break

# Find PDF file
try:
    script_dir = os.path.dirname(os.path.abspath(__file__))
except NameError:
    script_dir = os.getcwd()

file_path = os.path.join(script_dir, "DT1.pdf")
if not os.path.exists(file_path):
    file_path = r"C:\Users\AdamSbane\Downloads\DT1.pdf"

if not os.path.exists(file_path):
    print(f"❌ PDF file not found at {file_path}")
    print("Please update the 'file_path' variable to point to your PDF.")
    sys.exit(1)

print(f"\n[Step 1] Processing PDF: {file_path}")

# ============================================================================
# Initialize Databases
# ============================================================================

print("\n[Step 2] Initializing databases...")

# SQL Database
sql_db = SummaryDatabase("rag_summaries.db")

# Vector Database (with persistence)
vector_db_path = "chroma_db"
os.makedirs(vector_db_path, exist_ok=True)

embeddings = OllamaEmbeddings(model="llama3.2:3b")
vectorstore = Chroma(
    collection_name="rag_collection",
    embedding_function=embeddings,
    persist_directory=vector_db_path  # Persistent storage
)

print(f"[OK] SQL Database: rag_summaries.db")
print(f"[OK] Vector Database: {vector_db_path}/")

# ============================================================================
# Extract PDF
# ============================================================================

print("\n[Step 3] Extracting PDF content...")

class SuppressStderr:
    def __init__(self):
        self.stderr = sys.stderr
    def __enter__(self):
        sys.stderr = io.StringIO()
        return self
    def __exit__(self, *args):
        sys.stderr = self.stderr

try:
    with SuppressStderr():
        chunks = partition_pdf(
            filename=file_path,
            infer_table_structure=True,
            strategy="hi_res",
            extract_image_block_types=["Image"],
            chunking_strategy="by_title",
            max_characters=10000,
            combine_text_under_n_chars=2000,
            new_after_n_chars=6000,
        )
    print(f"[OK] Extracted {len(chunks)} chunks")
except Exception as e:
    print(f"⚠️  hi_res failed: {str(e)[:100]}")
    print("  Falling back to fast strategy...")
    try:
        with SuppressStderr():
            chunks = partition_pdf(
                filename=file_path,
                infer_table_structure=True,
                strategy="fast",
                chunking_strategy="by_title",
                max_characters=10000,
                combine_text_under_n_chars=2000,
                new_after_n_chars=6000,
            )
        print(f"[OK] Extracted {len(chunks)} chunks (fast)")
    except Exception as e2:
        print(f"❌ Error extracting PDF: {e2}")
        sys.exit(1)

# ============================================================================
# Separate content types
# ============================================================================

print("\n[Step 4] Separating content types...")

tables = []
texts = []
images = []

for chunk in chunks:
    chunk_type = str(type(chunk))
    if "Table" in chunk_type:
        tables.append(chunk)
    elif "CompositeElement" in chunk_type:
        texts.append(chunk)
    elif "Image" in chunk_type or hasattr(chunk, 'metadata') and chunk.metadata.get('image'):
        images.append(chunk)

print(f"[OK] Found: {len(tables)} tables, {len(texts)} texts, {len(images)} images")

# ============================================================================
# Add document to SQL database
# ============================================================================

doc_id = str(uuid.uuid4())
filename = os.path.basename(file_path)
sql_db.add_document(
    doc_id=doc_id,
    filename=filename,
    filepath=file_path,
    document_type="pdf",
    total_pages=len(chunks)  # Approximate
)

print(f"\n[Step 5] Document registered in SQL database:")
print(f"  Document ID: {doc_id}")
print(f"  Filename: {filename}")

# ============================================================================
# Setup LLM for summarization
# ============================================================================

print("\n[Step 6] Setting up LLM for summarization...")

text_model = ChatOllama(
    model="llama3.2:3b",
    temperature=0.5,
    num_gpu_layers=0,
    timeout=300.0,
)

from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser

prompt_text = """You are an assistant tasked with summarizing text and tables.
Give a concise summary. Respond only with the summary, no additional comment.

Content: {element}"""

prompt = ChatPromptTemplate.from_template(prompt_text)
summarize_chain = prompt | text_model | StrOutputParser()

print("[OK] LLM ready")

# ============================================================================
# Helper function to extract page number
# ============================================================================

def get_page_number(element):
    """Extract page number from element metadata"""
    if hasattr(element, 'metadata') and element.metadata:
        return element.metadata.get('page_number')
    return None

def hash_content(content):
    """Create hash of content for deduplication"""
    if isinstance(content, str):
        return hashlib.md5(content.encode()).hexdigest()
    return hashlib.md5(str(content).encode()).hexdigest()

# ============================================================================
# Process and store texts
# ============================================================================

print("\n[Step 7] Processing and storing text summaries...")

text_summaries_data = []

for i, text in enumerate(texts):
    text_content = text.text if hasattr(text, 'text') else str(text)
    page_num = get_page_number(text)
    content_hash = hash_content(text_content)
    
    print(f"  Processing text {i+1}/{len(texts)} (page {page_num or '?'})...", end="\r")
    
    try:
        summary = summarize_chain.invoke({"element": text_content})
        
        # Generate IDs
        summary_id = str(uuid.uuid4())
        vector_id = str(uuid.uuid4())
        
        # Store in SQL database
        sql_db.add_summary(
            summary_id=summary_id,
            doc_id=doc_id,
            content_type="text",
            summary_text=summary,
            page_number=page_num,
            chunk_index=i,
            original_content_hash=content_hash,
            metadata={"original_length": len(text_content)}
        )
        
        # Link to vector store
        sql_db.link_vector_reference(summary_id, vector_id, "llama3.2:3b")
        
        # Create document for vector store (with vector_id in metadata)
        doc = Document(
            page_content=summary,
            metadata={
                "vector_id": vector_id,  # Store vector_id in metadata
                "summary_id": summary_id,
                "doc_id": doc_id,
                "content_type": "text",
                "page_number": page_num,
                "chunk_index": i,
            }
        )
        
        # Add to vector store with explicit ID
        vectorstore.add_documents([doc], ids=[vector_id])
        
        text_summaries_data.append({
            "summary_id": summary_id,
            "summary": summary,
            "page_number": page_num
        })
        
    except Exception as e:
        print(f"\n  ⚠️  Error with text {i+1}: {str(e)[:100]}")
        continue

print(f"\n[OK] Stored {len(text_summaries_data)} text summaries")

# ============================================================================
# Process and store tables
# ============================================================================

print("\n[Step 8] Processing and storing table summaries...")

table_summaries_data = []

for i, table in enumerate(tables):
    table_html = table.metadata.text_as_html if hasattr(table.metadata, 'text_as_html') else str(table)
    page_num = get_page_number(table)
    content_hash = hash_content(table_html)
    
    print(f"  Processing table {i+1}/{len(tables)} (page {page_num or '?'})...", end="\r")
    
    try:
        summary = summarize_chain.invoke({"element": table_html})
        
        # Generate IDs
        summary_id = str(uuid.uuid4())
        vector_id = str(uuid.uuid4())
        
        # Store in SQL database
        sql_db.add_summary(
            summary_id=summary_id,
            doc_id=doc_id,
            content_type="table",
            summary_text=summary,
            page_number=page_num,
            chunk_index=i,
            original_content_hash=content_hash,
            metadata={"format": "html"}
        )
        
        # Link to vector store
        sql_db.link_vector_reference(summary_id, vector_id, "llama3.2:3b")
        
        # Create document for vector store (with vector_id in metadata)
        doc = Document(
            page_content=summary,
            metadata={
                "vector_id": vector_id,  # Store vector_id in metadata
                "summary_id": summary_id,
                "doc_id": doc_id,
                "content_type": "table",
                "page_number": page_num,
                "chunk_index": i,
            }
        )
        
        # Add to vector store with explicit ID
        vectorstore.add_documents([doc], ids=[vector_id])
        
        table_summaries_data.append({
            "summary_id": summary_id,
            "summary": summary,
            "page_number": page_num
        })
        
    except Exception as e:
        print(f"\n  ⚠️  Error with table {i+1}: {str(e)[:100]}")
        continue

print(f"\n[OK] Stored {len(table_summaries_data)} table summaries")

# ============================================================================
# Persist vector database
# ============================================================================

print("\n[Step 9] Persisting vector database...")
vectorstore.persist()
print("[OK] Vector database persisted")

# ============================================================================
# Display statistics
# ============================================================================

print("\n" + "=" * 80)
print("STORAGE COMPLETE")
print("=" * 80)

stats = sql_db.get_statistics()
print(f"\nDatabase Statistics:")
print(f"  Total Documents: {stats['total_documents']}")
print(f"  Total Summaries: {stats['total_summaries']}")
print(f"  Vector References: {stats['total_vector_references']}")
print(f"\nSummaries by Type:")
for content_type, count in stats['summaries_by_type'].items():
    print(f"  {content_type}: {count}")

print(f"\n✓ SQL Database: rag_summaries.db")
print(f"✓ Vector Database: {vector_db_path}/")
print("=" * 80)

# Close database
sql_db.close()

print("\n✅ All data stored successfully!")
print("\nNext steps:")
print("  1. Run: python query_rag_databases.py")
print("  2. Use the query interface to ask questions")

