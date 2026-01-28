"""
Database Schema for RAG System

This module defines the SQL database schema for storing summaries with
document references and page numbers.
"""

import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict, Any
import json

class SummaryDatabase:
    """SQLite database for storing summaries with document references"""
    
    def __init__(self, db_path: str = "rag_summaries.db"):
        self.db_path = db_path
        self.conn = sqlite3.connect(db_path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row  # Enable column access by name
        self._create_tables()
    
    def _create_tables(self):
        """Create database tables"""
        cursor = self.conn.cursor()
        
        # Documents table - stores document metadata
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS documents (
                doc_id TEXT PRIMARY KEY,
                filename TEXT NOT NULL,
                filepath TEXT NOT NULL,
                document_type TEXT NOT NULL,
                total_pages INTEGER,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # Summaries table - stores summaries with references
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS summaries (
                summary_id TEXT PRIMARY KEY,
                doc_id TEXT NOT NULL,
                content_type TEXT NOT NULL,  -- 'text', 'table', 'image'
                page_number INTEGER,
                chunk_index INTEGER,  -- Index within the document
                summary_text TEXT NOT NULL,
                original_content_hash TEXT,  -- Hash of original content for deduplication
                metadata TEXT,  -- JSON string for additional metadata
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (doc_id) REFERENCES documents(doc_id) ON DELETE CASCADE
            )
        """)
        
        # Vector store references - links summaries to vector store IDs
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS vector_references (
                summary_id TEXT PRIMARY KEY,
                vector_id TEXT NOT NULL,  -- ID in vector database
                embedding_model TEXT NOT NULL,  -- Model used for embedding
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (summary_id) REFERENCES summaries(summary_id) ON DELETE CASCADE
            )
        """)
        
        # Create indices for faster queries
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_summaries_doc_id 
            ON summaries(doc_id)
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_summaries_page 
            ON summaries(page_number)
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_summaries_content_type 
            ON summaries(content_type)
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_vector_refs_vector_id 
            ON vector_references(vector_id)
        """)
        
        self.conn.commit()
        print(f"[OK] Database initialized: {self.db_path}")
    
    def add_document(self, doc_id: str, filename: str, filepath: str, 
                    document_type: str = "pdf", total_pages: Optional[int] = None):
        """Add or update a document record"""
        cursor = self.conn.cursor()
        cursor.execute("""
            INSERT OR REPLACE INTO documents 
            (doc_id, filename, filepath, document_type, total_pages, updated_at)
            VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
        """, (doc_id, filename, filepath, document_type, total_pages))
        self.conn.commit()
    
    def add_summary(self, summary_id: str, doc_id: str, content_type: str,
                   summary_text: str, page_number: Optional[int] = None,
                   chunk_index: Optional[int] = None,
                   original_content_hash: Optional[str] = None,
                   metadata: Optional[Dict[str, Any]] = None):
        """Add a summary record"""
        cursor = self.conn.cursor()
        metadata_json = json.dumps(metadata) if metadata else None
        cursor.execute("""
            INSERT OR REPLACE INTO summaries 
            (summary_id, doc_id, content_type, page_number, chunk_index, 
             summary_text, original_content_hash, metadata, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
        """, (summary_id, doc_id, content_type, page_number, chunk_index,
              summary_text, original_content_hash, metadata_json))
        self.conn.commit()
    
    def link_vector_reference(self, summary_id: str, vector_id: str, 
                             embedding_model: str = "llama3.2:3b"):
        """Link a summary to its vector store ID"""
        cursor = self.conn.cursor()
        cursor.execute("""
            INSERT OR REPLACE INTO vector_references 
            (summary_id, vector_id, embedding_model)
            VALUES (?, ?, ?)
        """, (summary_id, vector_id, embedding_model))
        self.conn.commit()
    
    def get_summary_by_id(self, summary_id: str) -> Optional[Dict[str, Any]]:
        """Get a summary by its ID with document info"""
        cursor = self.conn.cursor()
        cursor.execute("""
            SELECT s.*, d.filename, d.filepath, d.document_type
            FROM summaries s
            JOIN documents d ON s.doc_id = d.doc_id
            WHERE s.summary_id = ?
        """, (summary_id,))
        row = cursor.fetchone()
        if row:
            return dict(row)
        return None
    
    def get_summaries_by_document(self, doc_id: str) -> List[Dict[str, Any]]:
        """Get all summaries for a document"""
        cursor = self.conn.cursor()
        cursor.execute("""
            SELECT s.*, d.filename, d.filepath
            FROM summaries s
            JOIN documents d ON s.doc_id = d.doc_id
            WHERE s.doc_id = ?
            ORDER BY s.page_number, s.chunk_index
        """, (doc_id,))
        return [dict(row) for row in cursor.fetchall()]
    
    def get_summaries_by_vector_ids(self, vector_ids: List[str]) -> List[Dict[str, Any]]:
        """Get summaries by their vector store IDs"""
        if not vector_ids:
            return []
        
        placeholders = ','.join('?' * len(vector_ids))
        cursor = self.conn.cursor()
        cursor.execute(f"""
            SELECT s.*, d.filename, d.filepath, d.document_type, vr.vector_id
            FROM summaries s
            JOIN documents d ON s.doc_id = d.doc_id
            JOIN vector_references vr ON s.summary_id = vr.summary_id
            WHERE vr.vector_id IN ({placeholders})
            ORDER BY s.page_number, s.chunk_index
        """, vector_ids)
        return [dict(row) for row in cursor.fetchall()]
    
    def search_summaries(self, query_text: str = None, doc_id: str = None,
                        content_type: str = None, page_number: Optional[int] = None,
                        limit: int = 100) -> List[Dict[str, Any]]:
        """Search summaries with filters"""
        cursor = self.conn.cursor()
        conditions = []
        params = []
        
        if query_text:
            conditions.append("s.summary_text LIKE ?")
            params.append(f"%{query_text}%")
        if doc_id:
            conditions.append("s.doc_id = ?")
            params.append(doc_id)
        if content_type:
            conditions.append("s.content_type = ?")
            params.append(content_type)
        if page_number is not None:
            conditions.append("s.page_number = ?")
            params.append(page_number)
        
        where_clause = " AND ".join(conditions) if conditions else "1=1"
        params.append(limit)
        
        cursor.execute(f"""
            SELECT s.*, d.filename, d.filepath, d.document_type
            FROM summaries s
            JOIN documents d ON s.doc_id = d.doc_id
            WHERE {where_clause}
            ORDER BY s.page_number, s.chunk_index
            LIMIT ?
        """, params)
        return [dict(row) for row in cursor.fetchall()]
    
    def get_all_documents(self) -> List[Dict[str, Any]]:
        """Get all documents in the database"""
        cursor = self.conn.cursor()
        cursor.execute("""
            SELECT d.*, 
                   COUNT(s.summary_id) as summary_count
            FROM documents d
            LEFT JOIN summaries s ON d.doc_id = s.doc_id
            GROUP BY d.doc_id
            ORDER BY d.created_at DESC
        """)
        return [dict(row) for row in cursor.fetchall()]
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get database statistics"""
        cursor = self.conn.cursor()
        
        stats = {}
        cursor.execute("SELECT COUNT(*) FROM documents")
        stats['total_documents'] = cursor.fetchone()[0]
        
        cursor.execute("SELECT COUNT(*) FROM summaries")
        stats['total_summaries'] = cursor.fetchone()[0]
        
        cursor.execute("""
            SELECT content_type, COUNT(*) as count 
            FROM summaries 
            GROUP BY content_type
        """)
        stats['summaries_by_type'] = {row[0]: row[1] for row in cursor.fetchall()}
        
        cursor.execute("SELECT COUNT(*) FROM vector_references")
        stats['total_vector_references'] = cursor.fetchone()[0]
        
        return stats
    
    def close(self):
        """Close database connection"""
        self.conn.close()
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()

