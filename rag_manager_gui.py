"""
RAG Manager GUI Application

Graphical user interface using Tkinter to:
1. Choose/configure YAML config file
2. Choose database
3. Run RAG queries
4. Update/regenerate vector database
"""

import os
import sys
import json
import yaml
import threading
from pathlib import Path
from typing import Optional, Dict, Any, List
from datetime import datetime
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext

# Configure UTF-8 encoding for Windows console
if sys.platform == 'win32':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stderr.reconfigure(encoding='utf-8')
    except:
        pass

# Import database and config utilities
from database_config_loader import (
    load_database_config,
    get_sql_db_path,
    get_vector_db_path,
    get_summaries_vector_db_path,
    get_experiences_vector_db_path,
    get_offers_vector_db_path,
    get_database_filters
)
from database_schema import SummaryDatabase

# Import RAG functions
ibm_webinar_backend = os.path.join(os.path.dirname(__file__), "IBM_RAG_Webinar-main", "webinar_app", "backend")
if os.path.exists(ibm_webinar_backend):
    sys.path.insert(0, ibm_webinar_backend)

try:
    from rag_core import (
        retrieve_documents,
        query_database_table_with_rag,
    )
    RAG_AVAILABLE = True
except ImportError:
    RAG_AVAILABLE = False


class RAGManagerGUI:
    """Main GUI application for RAG Manager"""
    
    def __init__(self, root):
        self.root = root
        self.root.title("RAG Manager")
        self.root.geometry("900x700")
        
        # Get the base directory (where the script/exe is located)
        if getattr(sys, 'frozen', False):
            # Running as compiled executable
            self.base_dir = os.path.dirname(sys.executable)
        else:
            # Running as script
            self.base_dir = os.path.dirname(os.path.abspath(__file__))
        
        self.config_file = os.path.join(self.base_dir, "database_config.yaml")
        self.current_config = None
        
        self.setup_ui()
        self.load_config()
    
    def setup_ui(self):
        """Setup the user interface"""
        # Main container
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # Configure grid weights
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(1, weight=1)
        main_frame.rowconfigure(2, weight=1)
        
        # Title
        title_label = ttk.Label(main_frame, text="RAG Manager", font=("Arial", 16, "bold"))
        title_label.grid(row=0, column=0, columnspan=2, pady=(0, 20))
        
        # Config file selection
        config_frame = ttk.LabelFrame(main_frame, text="Configuration", padding="10")
        config_frame.grid(row=1, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 10))
        config_frame.columnconfigure(1, weight=1)
        
        ttk.Label(config_frame, text="YAML Config File:").grid(row=0, column=0, sticky=tk.W, padx=(0, 10))
        self.config_path_var = tk.StringVar(value=self.config_file)
        config_entry = ttk.Entry(config_frame, textvariable=self.config_path_var, width=50)
        config_entry.grid(row=0, column=1, sticky=(tk.W, tk.E), padx=(0, 10))
        
        ttk.Button(config_frame, text="Browse", command=self.browse_config_file).grid(row=0, column=2, padx=(0, 10))
        ttk.Button(config_frame, text="Create New", command=self.create_config_file).grid(row=0, column=3, padx=(0, 10))
        ttk.Button(config_frame, text="Load", command=self.load_config).grid(row=0, column=4)
        
        # Database info
        info_frame = ttk.LabelFrame(main_frame, text="Database Information", padding="10")
        info_frame.grid(row=2, column=0, columnspan=2, sticky=(tk.W, tk.E, tk.N, tk.S), pady=(0, 10))
        info_frame.columnconfigure(0, weight=1)
        
        self.info_text = scrolledtext.ScrolledText(info_frame, height=8, wrap=tk.WORD)
        self.info_text.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        info_frame.rowconfigure(0, weight=1)
        
        # Actions frame
        actions_frame = ttk.LabelFrame(main_frame, text="Actions", padding="10")
        actions_frame.grid(row=3, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=(0, 10))
        
        ttk.Button(actions_frame, text="Run RAG Query", command=self.run_rag_query_dialog, width=20).grid(row=0, column=0, padx=5, pady=5)
        ttk.Button(actions_frame, text="Update Vector Database", command=self.update_vector_db_dialog, width=20).grid(row=0, column=1, padx=5, pady=5)
        ttk.Button(actions_frame, text="View Filters", command=self.view_filters_dialog, width=20).grid(row=0, column=2, padx=5, pady=5)
        ttk.Button(actions_frame, text="System Prompts", command=self.view_system_prompts_dialog, width=20).grid(row=0, column=3, padx=5, pady=5)
        ttk.Button(actions_frame, text="Select Database", command=self.select_database_dialog, width=20).grid(row=1, column=0, padx=5, pady=5)
        ttk.Button(actions_frame, text="Refresh Info", command=self.load_config, width=20).grid(row=1, column=1, padx=5, pady=5)
        
        # Status bar
        self.status_var = tk.StringVar(value="Ready")
        status_bar = ttk.Label(main_frame, textvariable=self.status_var, relief=tk.SUNKEN, anchor=tk.W)
        status_bar.grid(row=4, column=0, columnspan=2, sticky=(tk.W, tk.E))
    
    def browse_config_file(self):
        """Browse for YAML config file"""
        filename = filedialog.askopenfilename(
            title="Select YAML Config File",
            filetypes=[("YAML files", "*.yaml *.yml"), ("All files", "*.*")]
        )
        if filename:
            self.config_path_var.set(filename)
            self.config_file = filename
            self.load_config()
    
    def create_config_file(self):
        """Create a new YAML config file"""
        dialog = tk.Toplevel(self.root)
        dialog.title("Create New Config File")
        dialog.geometry("500x400")
        dialog.transient(self.root)
        dialog.grab_set()
        
        frame = ttk.Frame(dialog, padding="20")
        frame.pack(fill=tk.BOTH, expand=True)
        
        ttk.Label(frame, text="Config Filename:").grid(row=0, column=0, sticky=tk.W, pady=5)
        filename_var = tk.StringVar(value="database_config.yaml")
        ttk.Entry(frame, textvariable=filename_var, width=40).grid(row=0, column=1, pady=5, padx=5)
        
        ttk.Label(frame, text="SQL Database Path:").grid(row=1, column=0, sticky=tk.W, pady=5)
        sql_db_var = tk.StringVar(value="rag_summaries.db")
        ttk.Entry(frame, textvariable=sql_db_var, width=40).grid(row=1, column=1, pady=5, padx=5)
        
        ttk.Label(frame, text="Vector Database Path:").grid(row=2, column=0, sticky=tk.W, pady=5)
        vector_db_var = tk.StringVar(value="chroma_db")
        ttk.Entry(frame, textvariable=vector_db_var, width=40).grid(row=2, column=1, pady=5, padx=5)
        
        ttk.Label(frame, text="Summaries Vector DB Path:").grid(row=3, column=0, sticky=tk.W, pady=5)
        summaries_db_var = tk.StringVar(value="chroma_db")
        ttk.Entry(frame, textvariable=summaries_db_var, width=40).grid(row=3, column=1, pady=5, padx=5)
        
        ttk.Label(frame, text="Experiences Vector DB Path:").grid(row=4, column=0, sticky=tk.W, pady=5)
        experiences_db_var = tk.StringVar(value="chroma_db_experiences")
        ttk.Entry(frame, textvariable=experiences_db_var, width=40).grid(row=4, column=1, pady=5, padx=5)
        
        ttk.Label(frame, text="Offers Vector DB Path:").grid(row=5, column=0, sticky=tk.W, pady=5)
        offers_db_var = tk.StringVar(value="chroma_db_job_offers")
        ttk.Entry(frame, textvariable=offers_db_var, width=40).grid(row=5, column=1, pady=5, padx=5)
        
        def create_config():
            config = {
                'database': {
                    'sql_db_path': sql_db_var.get(),
                    'vector_db_path': vector_db_var.get(),
                    'summaries_vector_db_path': summaries_db_var.get(),
                    'experiences_vector_db_path': experiences_db_var.get(),
                    'offers_vector_db_path': offers_db_var.get(),
                    'filters': {
                        'summaries': {
                            'summary_ids': None,
                            'doc_ids': None,
                            'filename_patterns': None,
                            'content_types': None,
                            'page_numbers': None,
                            'exclude_summary_ids': None,
                            'exclude_doc_ids': None
                        },
                        'experiences': {
                            'experience_ids': None,
                            'experience_types': None,
                            'organizations': None,
                            'organization_patterns': None,
                            'start_date_min': None,
                            'start_date_max': None,
                            'end_date_min': None,
                            'end_date_max': None,
                            'exclude_experience_ids': None
                        },
                        'offers': {
                            'offer_ids': None,
                            'filename_patterns': None,
                            'exclude_offer_ids': None,
                            'created_after': None,
                            'created_before': None
                        }
                    }
                }
            }
            
            filename = filename_var.get()
            if not filename.endswith(('.yaml', '.yml')):
                filename += '.yaml'
            
            try:
                with open(filename, 'w', encoding='utf-8') as f:
                    yaml.dump(config, f, default_flow_style=False, sort_keys=False)
                
                self.config_path_var.set(filename)
                self.config_file = filename
                self.load_config()
                messagebox.showinfo("Success", f"Config file created: {filename}")
                dialog.destroy()
            except Exception as e:
                messagebox.showerror("Error", f"Failed to create config file: {e}")
        
        ttk.Button(frame, text="Create", command=create_config).grid(row=4, column=0, columnspan=2, pady=20)
        ttk.Button(frame, text="Cancel", command=dialog.destroy).grid(row=5, column=0, columnspan=2)
    
    def load_config(self):
        """Load and display configuration"""
        self.status_var.set("Loading configuration...")
        self.info_text.delete(1.0, tk.END)
        
        try:
            config_file = self.config_path_var.get()
            # Make path absolute if relative
            if not os.path.isabs(config_file):
                config_file = os.path.join(self.base_dir, config_file)
            
            self.config_file = config_file
            self.current_config = load_database_config(config_file)
            
            info = f"Configuration File: {config_file}\n"
            info += f"Base Directory: {self.base_dir}\n\n"
            
            # Make database paths absolute
            sql_db_path = self.current_config['sql_db_path']
            if not os.path.isabs(sql_db_path):
                sql_db_path = os.path.join(self.base_dir, sql_db_path)
            
            info += f"SQL Database: {sql_db_path}\n\n"
            
            info += "Vector Databases:\n"
            summaries_path = self.current_config.get('summaries_vector_db_path', 'chroma_db')
            if not os.path.isabs(summaries_path):
                summaries_path = os.path.join(self.base_dir, summaries_path)
            info += f"  - Summaries: {summaries_path}\n"
            
            experiences_path = self.current_config.get('experiences_vector_db_path', 'chroma_db_experiences')
            if not os.path.isabs(experiences_path):
                experiences_path = os.path.join(self.base_dir, experiences_path)
            info += f"  - Experiences: {experiences_path}\n"
            
            offers_path = self.current_config.get('offers_vector_db_path', 'chroma_db_job_offers')
            if not os.path.isabs(offers_path):
                offers_path = os.path.join(self.base_dir, offers_path)
            info += f"  - Offers: {offers_path}\n"
            
            legacy_path = self.current_config.get('vector_db_path', 'chroma_db')
            if not os.path.isabs(legacy_path):
                legacy_path = os.path.join(self.base_dir, legacy_path)
            info += f"  - Legacy/Other: {legacy_path}\n\n"
            
            # Check database status
            if os.path.exists(sql_db_path):
                info += "✓ SQL database exists\n"
                try:
                    db = SummaryDatabase(sql_db_path)
                    stats = db.get_statistics()
                    info += f"  - Documents: {stats['total_documents']}\n"
                    info += f"  - Summaries: {stats['total_summaries']}\n"
                    db.close()
                except Exception as e:
                    info += f"  ⚠ Error reading database: {e}\n"
            else:
                info += "✗ SQL database not found\n"
            
            # Check each vector database (using absolute paths)
            if os.path.exists(summaries_path):
                info += f"✓ Summaries vector DB exists: {summaries_path}\n"
            else:
                info += f"⚠ Summaries vector DB not found: {summaries_path}\n"
            
            if os.path.exists(experiences_path):
                info += f"✓ Experiences vector DB exists: {experiences_path}\n"
            else:
                info += f"⚠ Experiences vector DB not found: {experiences_path}\n"
            
            if os.path.exists(offers_path):
                info += f"✓ Offers vector DB exists: {offers_path}\n"
            else:
                info += f"⚠ Offers vector DB not found: {offers_path}\n"
            
            self.info_text.insert(1.0, info)
            self.status_var.set("Configuration loaded successfully")
            
        except Exception as e:
            error_msg = f"Error loading configuration: {e}"
            self.info_text.insert(1.0, error_msg)
            self.status_var.set("Error loading configuration")
            messagebox.showerror("Error", error_msg)
    
    def run_rag_query_dialog(self):
        """Open dialog to run RAG query"""
        if not RAG_AVAILABLE:
            messagebox.showerror("Error", "RAG functions are not available!\n\nPlease ensure IBM_RAG_Webinar-main/webinar_app/backend/rag_core.py is accessible")
            return
        
        dialog = tk.Toplevel(self.root)
        dialog.title("RAG Query")
        dialog.geometry("800x600")
        dialog.transient(self.root)
        
        frame = ttk.Frame(dialog, padding="20")
        frame.pack(fill=tk.BOTH, expand=True)
        
        ttk.Label(frame, text="Enter your query:").pack(anchor=tk.W, pady=(0, 5))
        query_text = scrolledtext.ScrolledText(frame, height=5, wrap=tk.WORD)
        query_text.pack(fill=tk.BOTH, expand=True, pady=(0, 10))
        
        options_frame = ttk.Frame(frame)
        options_frame.pack(fill=tk.X, pady=(0, 10))
        
        ttk.Label(options_frame, text="Top K:").pack(side=tk.LEFT, padx=(0, 5))
        top_k_var = tk.StringVar(value="5")
        ttk.Spinbox(options_frame, from_=1, to=50, textvariable=top_k_var, width=10).pack(side=tk.LEFT)
        
        results_text = scrolledtext.ScrolledText(frame, height=15, wrap=tk.WORD)
        results_text.pack(fill=tk.BOTH, expand=True, pady=(0, 10))
        
        def run_query():
            query = query_text.get(1.0, tk.END).strip()
            if not query:
                messagebox.showwarning("Warning", "Please enter a query")
                return
            
            top_k = int(top_k_var.get())
            results_text.delete(1.0, tk.END)
            results_text.insert(1.0, "Running query... Please wait...\n\n")
            dialog.update()
            
            def query_thread():
                try:
                    config = self.current_config
                    sql_db_path = config['sql_db_path']
                    summaries_vector_db_path = config['summaries_vector_db_path']
                    
                    results = []
                    results.append(f"Query: {query}\n")
                    results.append(f"Database: {sql_db_path}\n")
                    results.append("=" * 80 + "\n\n")
                    
                    # Query summaries
                    results.append("SUMMARIES:\n")
                    try:
                        summary_results = retrieve_documents(
                            query=query,
                            collection_name=None,
                            top_k=top_k,
                            persist_directory=summaries_vector_db_path
                        )
                        results.append(f"Found {len(summary_results)} results\n")
                        for i, (doc, score) in enumerate(summary_results[:top_k], 1):
                            results.append(f"\n[{i}] Score: {score:.4f}\n")
                            results.append(f"Content: {doc.page_content[:300]}...\n")
                    except Exception as e:
                        results.append(f"Error: {e}\n")
                    
                    # Query experiences
                    results.append("\n" + "=" * 80 + "\n")
                    results.append("EXPERIENCES:\n")
                    try:
                        exp_results = query_database_table_with_rag(
                            db_path=sql_db_path,
                            table_name="experiences",
                            query=query,
                            top_k=top_k
                        )
                        results.append(f"Found {len(exp_results)} results\n")
                        for i, (doc, score) in enumerate(exp_results[:top_k], 1):
                            results.append(f"\n[{i}] Score: {score:.4f}\n")
                            results.append(f"Content: {doc.page_content[:300]}...\n")
                    except Exception as e:
                        results.append(f"Error: {e}\n")
                    
                    # Query offers
                    results.append("\n" + "=" * 80 + "\n")
                    results.append("OFFERS:\n")
                    try:
                        offer_results = query_database_table_with_rag(
                            db_path=sql_db_path,
                            table_name="offers",
                            query=query,
                            top_k=top_k
                        )
                        results.append(f"Found {len(offer_results)} results\n")
                        for i, (doc, score) in enumerate(offer_results[:top_k], 1):
                            results.append(f"\n[{i}] Score: {score:.4f}\n")
                            results.append(f"Content: {doc.page_content[:300]}...\n")
                    except Exception as e:
                        results.append(f"Error: {e}\n")
                    
                    results_text.delete(1.0, tk.END)
                    results_text.insert(1.0, ''.join(results))
                    self.status_var.set("Query completed")
                    
                except Exception as e:
                    error_msg = f"Error running query: {e}"
                    results_text.delete(1.0, tk.END)
                    results_text.insert(1.0, error_msg)
                    self.status_var.set("Query failed")
                    import traceback
                    traceback.print_exc()
            
            self.status_var.set("Running query...")
            thread = threading.Thread(target=query_thread, daemon=True)
            thread.start()
        
        button_frame = ttk.Frame(frame)
        button_frame.pack(fill=tk.X)
        
        ttk.Button(button_frame, text="Run Query", command=run_query).pack(side=tk.LEFT, padx=(0, 10))
        ttk.Button(button_frame, text="Close", command=dialog.destroy).pack(side=tk.LEFT)
    
    def update_vector_db_dialog(self):
        """Open dialog to update vector database"""
        dialog = tk.Toplevel(self.root)
        dialog.title("Update Vector Database")
        dialog.geometry("500x300")
        dialog.transient(self.root)
        dialog.grab_set()
        
        frame = ttk.Frame(dialog, padding="20")
        frame.pack(fill=tk.BOTH, expand=True)
        
        ttk.Label(frame, text="Select which vector database to regenerate:", font=("Arial", 10, "bold")).pack(pady=(0, 20))
        
        choice_var = tk.StringVar(value="1")
        
        ttk.Radiobutton(frame, text="Summaries vector database", variable=choice_var, value="1").pack(anchor=tk.W, pady=5)
        ttk.Radiobutton(frame, text="Experiences vector database", variable=choice_var, value="2").pack(anchor=tk.W, pady=5)
        ttk.Radiobutton(frame, text="Offers vector database", variable=choice_var, value="3").pack(anchor=tk.W, pady=5)
        ttk.Radiobutton(frame, text="All vector databases", variable=choice_var, value="4").pack(anchor=tk.W, pady=5)
        
        progress_text = scrolledtext.ScrolledText(frame, height=8, wrap=tk.WORD)
        progress_text.pack(fill=tk.BOTH, expand=True, pady=(20, 10))
        
        def regenerate():
            choice = choice_var.get()
            progress_text.delete(1.0, tk.END)
            progress_text.insert(1.0, "Starting regeneration...\n")
            dialog.update()
            
            def regen_thread():
                try:
                    config = self.current_config
                    sql_db_path = config['sql_db_path']
                    summaries_vector_db_path = config.get('summaries_vector_db_path', 'chroma_db')
                    experiences_vector_db_path = config.get('experiences_vector_db_path', 'chroma_db_experiences')
                    offers_vector_db_path = config.get('offers_vector_db_path', 'chroma_db_job_offers')
                    vector_db_path = config.get('vector_db_path', 'chroma_db')  # Legacy/fallback
                    
                    if choice == "1" or choice == "4":
                        progress_text.insert(tk.END, "\nRegenerating summaries vector database...\n")
                        dialog.update()
                        self.regenerate_summaries_vectorstore(sql_db_path, summaries_vector_db_path, progress_text, dialog)
                    
                    if choice == "2" or choice == "4":
                        progress_text.insert(tk.END, "\nRegenerating experiences vector database...\n")
                        dialog.update()
                        self.regenerate_experiences_vectorstore(sql_db_path, experiences_vector_db_path, progress_text, dialog)
                    
                    if choice == "3" or choice == "4":
                        progress_text.insert(tk.END, "\nRegenerating offers vector database...\n")
                        dialog.update()
                        self.regenerate_offers_vectorstore(sql_db_path, offers_vector_db_path, progress_text, dialog)
                    
                    progress_text.insert(tk.END, "\n\n✓ Regeneration complete!")
                    self.status_var.set("Vector database updated")
                    self.load_config()  # Refresh info
                    
                except Exception as e:
                    error_msg = f"Error: {e}"
                    progress_text.insert(tk.END, f"\n\n✗ {error_msg}")
                    self.status_var.set("Regeneration failed")
                    import traceback
                    traceback.print_exc()
            
            self.status_var.set("Regenerating vector database...")
            thread = threading.Thread(target=regen_thread, daemon=True)
            thread.start()
        
        button_frame = ttk.Frame(frame)
        button_frame.pack(fill=tk.X)
        
        ttk.Button(button_frame, text="Start Regeneration", command=regenerate).pack(side=tk.LEFT, padx=(0, 10))
        ttk.Button(button_frame, text="Close", command=dialog.destroy).pack(side=tk.LEFT)
    
    def regenerate_summaries_vectorstore(self, sql_db_path: str, vector_db_path: str, progress_text, dialog):
        """Regenerate summaries vectorstore"""
        try:
            from langchain_ollama import OllamaEmbeddings
            from langchain_chroma import Chroma
            from langchain_core.documents import Document
            
            progress_text.insert(tk.END, "Loading database...\n")
            dialog.update()
            
            db = SummaryDatabase(sql_db_path)
            summaries = db.search_summaries(limit=10000)
            db.close()
            
            if not summaries:
                progress_text.insert(tk.END, "✗ No summaries found!\n")
                return
            
            progress_text.insert(tk.END, f"Found {len(summaries)} summaries\n")
            dialog.update()
            
            progress_text.insert(tk.END, "Creating documents...\n")
            dialog.update()
            
            documents = []
            for summary in summaries:
                doc = Document(
                    page_content=summary.get('summary_text', ''),
                    metadata={
                        'summary_id': summary.get('summary_id'),
                        'doc_id': summary.get('doc_id'),
                        'filename': summary.get('filename', ''),
                        'page_number': summary.get('page_number'),
                        'content_type': summary.get('content_type', 'text')
                    }
                )
                documents.append(doc)
            
            progress_text.insert(tk.END, "Initializing embeddings...\n")
            dialog.update()
            
            os.environ.setdefault("OLLAMA_GPU_LAYERS", "0")
            embeddings = OllamaEmbeddings(model="nomic-embed-text")
            
            progress_text.insert(tk.END, "Removing old vectorstore...\n")
            dialog.update()
            
            if os.path.exists(vector_db_path):
                import shutil
                shutil.rmtree(vector_db_path)
            os.makedirs(vector_db_path, exist_ok=True)
            
            progress_text.insert(tk.END, "Creating new vectorstore...\n")
            dialog.update()
            
            vectorstore = Chroma(
                collection_name="summaries_collection",
                embedding_function=embeddings,
                persist_directory=vector_db_path
            )
            
            progress_text.insert(tk.END, f"Adding {len(documents)} documents...\n")
            dialog.update()
            
            vectorstore.add_documents(documents)
            
            progress_text.insert(tk.END, f"✓ Successfully regenerated with {len(documents)} documents\n")
            progress_text.insert(tk.END, f"Location: {vector_db_path}\n")
            dialog.update()
            
        except Exception as e:
            progress_text.insert(tk.END, f"✗ Error: {e}\n")
            import traceback
            traceback.print_exc()
    
    def regenerate_experiences_vectorstore(self, sql_db_path: str, experiences_vector_db_path: str, progress_text, dialog):
        """Regenerate experiences vectorstore"""
        try:
            import sqlite3
            
            progress_text.insert(tk.END, "Loading experiences from database...\n")
            dialog.update()
            
            conn = sqlite3.connect(sql_db_path)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            try:
                cursor.execute("""
                    SELECT experience_id, experience_type, title, organization, location,
                           start_date, end_date, description, skills, technologies, metadata
                    FROM experiences
                """)
                rows = cursor.fetchall()
                experiences = []
                for row in rows:
                    exp = dict(row)
                    if exp.get('skills'):
                        try:
                            exp['skills'] = json.loads(exp['skills'])
                        except:
                            exp['skills'] = []
                    if exp.get('technologies'):
                        try:
                            exp['technologies'] = json.loads(exp['technologies'])
                        except:
                            exp['technologies'] = []
                    if exp.get('metadata'):
                        try:
                            exp['metadata'] = json.loads(exp['metadata'])
                        except:
                            exp['metadata'] = {}
                    experiences.append(exp)
            except sqlite3.OperationalError:
                progress_text.insert(tk.END, "✗ Experiences table not found\n")
                return
            finally:
                conn.close()
            
            if not experiences:
                progress_text.insert(tk.END, "✗ No experiences found!\n")
                return
            
            progress_text.insert(tk.END, f"Found {len(experiences)} experiences\n")
            dialog.update()
            
            from langchain_ollama import OllamaEmbeddings
            from langchain_chroma import Chroma
            from langchain_core.documents import Document
            
            documents = []
            for exp in experiences:
                content = f"{exp.get('title', '')} at {exp.get('organization', '')}\n\n{exp.get('description', '')}"
                if exp.get('skills'):
                    skills_str = ', '.join(exp['skills']) if isinstance(exp['skills'], list) else str(exp['skills'])
                    content += f"\n\nSkills: {skills_str}"
                doc = Document(
                    page_content=content,
                    metadata={
                        'experience_id': exp.get('experience_id'),
                        'experience_type': exp.get('experience_type'),
                        'organization': exp.get('organization'),
                        'start_date': exp.get('start_date'),
                        'end_date': exp.get('end_date')
                    }
                )
                documents.append(doc)
            
            os.environ.setdefault("OLLAMA_GPU_LAYERS", "0")
            embeddings = OllamaEmbeddings(model="nomic-embed-text")
            
            # Use the dedicated experiences vector DB path
            if os.path.exists(experiences_vector_db_path):
                import shutil
                shutil.rmtree(experiences_vector_db_path)
            os.makedirs(experiences_vector_db_path, exist_ok=True)
            
            vectorstore = Chroma(
                collection_name="experiences_collection",
                embedding_function=embeddings,
                persist_directory=experiences_vector_db_path
            )
            
            progress_text.insert(tk.END, f"Adding {len(documents)} documents...\n")
            dialog.update()
            
            vectorstore.add_documents(documents)
            
            progress_text.insert(tk.END, f"✓ Successfully regenerated with {len(documents)} documents\n")
            progress_text.insert(tk.END, f"Location: {experiences_vector_db_path}\n")
            dialog.update()
            
        except Exception as e:
            progress_text.insert(tk.END, f"✗ Error: {e}\n")
            import traceback
            traceback.print_exc()
    
    def regenerate_offers_vectorstore(self, sql_db_path: str, offers_vector_db_path: str, progress_text, dialog):
        """Regenerate offers vectorstore"""
        try:
            import sqlite3
            
            progress_text.insert(tk.END, "Loading offers from database...\n")
            dialog.update()
            
            conn = sqlite3.connect(sql_db_path)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            try:
                cursor.execute("""
                    SELECT offer_id, filename, requirement, description, analysis, created_at
                    FROM offers
                    ORDER BY created_at DESC
                """)
                rows = cursor.fetchall()
                offers = [dict(row) for row in rows]
            except sqlite3.OperationalError:
                progress_text.insert(tk.END, "✗ Offers table not found\n")
                return
            finally:
                conn.close()
            
            if not offers:
                progress_text.insert(tk.END, "✗ No offers found!\n")
                return
            
            progress_text.insert(tk.END, f"Found {len(offers)} offers\n")
            dialog.update()
            
            from langchain_ollama import OllamaEmbeddings
            from langchain_chroma import Chroma
            from langchain_core.documents import Document
            
            documents = []
            for offer in offers:
                content = f"{offer.get('requirement', '')}\n\n{offer.get('description', '')}\n\n{offer.get('analysis', '')}"
                doc = Document(
                    page_content=content,
                    metadata={
                        'offer_id': offer.get('offer_id'),
                        'filename': offer.get('filename', ''),
                        'created_at': offer.get('created_at', '')
                    }
                )
                documents.append(doc)
            
            os.environ.setdefault("OLLAMA_GPU_LAYERS", "0")
            embeddings = OllamaEmbeddings(model="nomic-embed-text")
            
            # Use the dedicated offers vector DB path
            if os.path.exists(offers_vector_db_path):
                import shutil
                shutil.rmtree(offers_vector_db_path)
            os.makedirs(offers_vector_db_path, exist_ok=True)
            
            vectorstore = Chroma(
                collection_name="job_offers_collection",
                embedding_function=embeddings,
                persist_directory=offers_vector_db_path
            )
            
            progress_text.insert(tk.END, f"Adding {len(documents)} documents...\n")
            dialog.update()
            
            vectorstore.add_documents(documents)
            
            progress_text.insert(tk.END, f"✓ Successfully regenerated with {len(documents)} documents\n")
            progress_text.insert(tk.END, f"Location: {offers_vector_db_path}\n")
            dialog.update()
            
        except Exception as e:
            progress_text.insert(tk.END, f"✗ Error: {e}\n")
            import traceback
            traceback.print_exc()
    
    def view_filters_dialog(self):
        """View current filters"""
        if not self.current_config:
            messagebox.showwarning("Warning", "Please load a configuration first")
            return
        
        dialog = tk.Toplevel(self.root)
        dialog.title("Database Filters")
        dialog.geometry("700x500")
        dialog.transient(self.root)
        
        frame = ttk.Frame(dialog, padding="20")
        frame.pack(fill=tk.BOTH, expand=True)
        
        filters = self.current_config.get('filters', {})
        
        text = scrolledtext.ScrolledText(frame, wrap=tk.WORD)
        text.pack(fill=tk.BOTH, expand=True)
        
        filter_text = "Current Database Filters:\n"
        filter_text += "=" * 80 + "\n\n"
        
        # Summaries filters
        filter_text += "SUMMARIES FILTERS:\n"
        summaries_filters = filters.get('summaries', {})
        for key, value in summaries_filters.items():
            if value:
                filter_text += f"  {key}: {value}\n"
            else:
                filter_text += f"  {key}: None (all included)\n"
        
        filter_text += "\nEXPERIENCES FILTERS:\n"
        exp_filters = filters.get('experiences', {})
        for key, value in exp_filters.items():
            if value:
                filter_text += f"  {key}: {value}\n"
            else:
                filter_text += f"  {key}: None (all included)\n"
        
        filter_text += "\nOFFERS FILTERS:\n"
        offers_filters = filters.get('offers', {})
        for key, value in offers_filters.items():
            if value:
                filter_text += f"  {key}: {value}\n"
            else:
                filter_text += f"  {key}: None (all included)\n"
        
        text.insert(1.0, filter_text)
        text.config(state=tk.DISABLED)
        
        ttk.Button(frame, text="Close", command=dialog.destroy).pack(pady=(10, 0))
    
    def view_system_prompts_dialog(self):
        """View and edit system prompts"""
        dialog = tk.Toplevel(self.root)
        dialog.title("System Prompts Editor")
        dialog.geometry("1000x700")
        dialog.transient(self.root)
        
        # Create notebook for tabs
        notebook = ttk.Notebook(dialog)
        notebook.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # Load CV generation config (use absolute path)
        config_file = os.path.join(self.base_dir, "cv_generation_config.json")
        config_data = {}
        if os.path.exists(config_file):
            try:
                with open(config_file, 'r', encoding='utf-8') as f:
                    config_data = json.load(f)
            except Exception as e:
                messagebox.showerror("Error", f"Failed to load config: {e}")
                dialog.destroy()
                return
        
        # Create tabs for each section
        sections = config_data.get('sections', {})
        prompt_tabs = {}
        
        for section_name, section_config in sections.items():
            if 'prompt_template' in section_config:
                frame = ttk.Frame(notebook, padding="10")
                notebook.add(frame, text=section_name.title())
                
                # Section info
                info_label = ttk.Label(frame, text=f"Section: {section_name}", font=("Arial", 10, "bold"))
                info_label.pack(anchor=tk.W, pady=(0, 5))
                
                enabled_var = tk.BooleanVar(value=section_config.get('enabled', True))
                enabled_check = ttk.Checkbutton(frame, text="Enabled", variable=enabled_var)
                enabled_check.pack(anchor=tk.W, pady=(0, 10))
                
                # Variables info
                variables = section_config.get('variables', [])
                if variables:
                    vars_label = ttk.Label(frame, text=f"Variables: {', '.join(variables)}", font=("Arial", 9))
                    vars_label.pack(anchor=tk.W, pady=(0, 5))
                
                # RAG Sources info
                rag_sources = section_config.get('rag_sources', [])
                if rag_sources:
                    rag_label = ttk.Label(frame, text=f"RAG Sources: {len(rag_sources)} configured", font=("Arial", 9, "bold"), foreground="blue")
                    rag_label.pack(anchor=tk.W, pady=(0, 5))
                    
                    # Create a frame for RAG testing
                    rag_test_frame = ttk.LabelFrame(frame, text="Test RAG Results", padding="5")
                    rag_test_frame.pack(fill=tk.X, pady=(0, 10))
                    
                    # Test query input
                    test_query_frame = ttk.Frame(rag_test_frame)
                    test_query_frame.pack(fill=tk.X, pady=(0, 5))
                    
                    ttk.Label(test_query_frame, text="Test Query:").pack(side=tk.LEFT, padx=(0, 5))
                    test_query_var = tk.StringVar(value="machine learning, Python, software engineering")
                    test_query_entry = ttk.Entry(test_query_frame, textvariable=test_query_var, width=40)
                    test_query_entry.pack(side=tk.LEFT, padx=(0, 5), fill=tk.X, expand=True)
                    
                    rag_results_text = scrolledtext.ScrolledText(rag_test_frame, wrap=tk.WORD, height=8, font=("Courier", 8))
                    rag_results_text.pack(fill=tk.BOTH, expand=True, pady=(5, 0))
                    rag_results_text.insert(1.0, "Click 'Test RAG Query' to see what results would be included...")
                    
                    def test_rag_query():
                        """Test RAG query and show results"""
                        query = test_query_var.get().strip()
                        if not query:
                            messagebox.showwarning("Warning", "Please enter a test query")
                            return
                        
                        rag_results_text.delete(1.0, tk.END)
                        rag_results_text.insert(1.0, f"Testing RAG query: {query}\n")
                        rag_results_text.insert(tk.END, "=" * 80 + "\n\n")
                        dialog.update()
                        
                        def run_rag_test():
                            try:
                                if not RAG_AVAILABLE:
                                    rag_results_text.insert(tk.END, "ERROR: RAG functions not available!\n")
                                    return
                                
                                config = self.current_config
                                if not config:
                                    rag_results_text.insert(tk.END, "ERROR: No database config loaded!\n")
                                    return
                                
                                sql_db_path = config.get('sql_db_path', 'rag_summaries.db')
                                if not os.path.isabs(sql_db_path):
                                    sql_db_path = os.path.join(self.base_dir, sql_db_path)
                                
                                summaries_vector_db_path = config.get('summaries_vector_db_path', 'chroma_db')
                                if not os.path.isabs(summaries_vector_db_path):
                                    summaries_vector_db_path = os.path.join(self.base_dir, summaries_vector_db_path)
                                
                                all_rag_results = {}
                                
                                for rag_source in rag_sources:
                                    source_type = rag_source.get('type', 'unknown')
                                    table_name = rag_source.get('table', '')
                                    variable_name = rag_source.get('variable_name', '')
                                    top_k = rag_source.get('top_k', 3)
                                    vectorstore_name = rag_source.get('vectorstore')
                                    
                                    rag_results_text.insert(tk.END, f"\nRAG Source: {variable_name}\n")
                                    rag_results_text.insert(tk.END, f"  Type: {source_type}\n")
                                    rag_results_text.insert(tk.END, f"  Table: {table_name}\n")
                                    rag_results_text.insert(tk.END, f"  Top K: {top_k}\n")
                                    rag_results_text.insert(tk.END, f"  Vectorstore: {vectorstore_name or 'SQL only'}\n")
                                    rag_results_text.insert(tk.END, "-" * 80 + "\n")
                                    dialog.update()
                                    
                                    try:
                                        if source_type == 'summaries' and vectorstore_name:
                                            # Use semantic search
                                            results = retrieve_documents(
                                                query=query,
                                                collection_name=None,
                                                top_k=top_k,
                                                persist_directory=summaries_vector_db_path
                                            )
                                            rag_results_text.insert(tk.END, f"Found {len(results)} results via semantic search:\n\n")
                                            for i, (doc, score) in enumerate(results[:top_k], 1):
                                                rag_results_text.insert(tk.END, f"[{i}] Score: {score:.4f}\n")
                                                content_preview = doc.page_content[:200].replace('\n', ' ')
                                                rag_results_text.insert(tk.END, f"    {content_preview}...\n\n")
                                                dialog.update()
                                            all_rag_results[variable_name] = "\n\n".join([f"[{i+1}] {doc.page_content[:300]}" for i, (doc, _) in enumerate(results[:top_k])])
                                        
                                        elif table_name:
                                            # Use SQL query
                                            results = query_database_table_with_rag(
                                                db_path=sql_db_path,
                                                table_name=table_name,
                                                query=query,
                                                top_k=top_k
                                            )
                                            rag_results_text.insert(tk.END, f"Found {len(results)} results via SQL query:\n\n")
                                            for i, (doc, score) in enumerate(results[:top_k], 1):
                                                rag_results_text.insert(tk.END, f"[{i}] Score: {score:.4f}\n")
                                                content_preview = doc.page_content[:200].replace('\n', ' ')
                                                rag_results_text.insert(tk.END, f"    {content_preview}...\n\n")
                                                dialog.update()
                                            all_rag_results[variable_name] = "\n\n".join([f"[{i+1}] {doc.page_content[:300]}" for i, (doc, _) in enumerate(results[:top_k])])
                                        else:
                                            rag_results_text.insert(tk.END, "ERROR: Unknown RAG source type\n")
                                    
                                    except Exception as e:
                                        rag_results_text.insert(tk.END, f"ERROR: {e}\n")
                                        import traceback
                                        traceback.print_exc()
                                
                                # Show preview of prompt with RAG results
                                rag_results_text.insert(tk.END, "\n" + "=" * 80 + "\n")
                                rag_results_text.insert(tk.END, "PREVIEW: Prompt with RAG Context\n")
                                rag_results_text.insert(tk.END, "=" * 80 + "\n\n")
                                
                                prompt_template = section_config.get('prompt_template', '')
                                preview_prompt = prompt_template
                                
                                # Replace RAG variables with actual results
                                for var_name, rag_content in all_rag_results.items():
                                    preview_prompt = preview_prompt.replace(f"{{{var_name}}}", f"\n\n[{var_name}]\n{rag_content}\n\n")
                                
                                # Replace other variables with placeholders
                                for var in variables:
                                    if var not in all_rag_results:
                                        preview_prompt = preview_prompt.replace(f"{{{var}}}", f"[{var}]")
                                
                                rag_results_text.insert(tk.END, preview_prompt[:2000])
                                if len(preview_prompt) > 2000:
                                    rag_results_text.insert(tk.END, "\n\n... (truncated, full preview is longer)")
                                
                            except Exception as e:
                                rag_results_text.insert(tk.END, f"\nERROR: {e}\n")
                                import traceback
                                traceback.print_exc()
                        
                        thread = threading.Thread(target=run_rag_test, daemon=True)
                        thread.start()
                    
                    ttk.Button(test_query_frame, text="Test RAG Query", command=test_rag_query).pack(side=tk.LEFT)
                
                # Prompt text area
                prompt_label = ttk.Label(frame, text="Prompt Template:", font=("Arial", 9, "bold"))
                prompt_label.pack(anchor=tk.W, pady=(5, 0))
                
                prompt_text = scrolledtext.ScrolledText(frame, wrap=tk.WORD, height=15, font=("Courier", 9))
                prompt_text.pack(fill=tk.BOTH, expand=True, pady=(5, 10))
                prompt_text.insert(1.0, section_config.get('prompt_template', ''))
                
                prompt_tabs[section_name] = {
                    'frame': frame,
                    'text_widget': prompt_text,
                    'enabled_var': enabled_var,
                    'section_config': section_config
                }
        
        # Add tab for full JSON view
        json_frame = ttk.Frame(notebook, padding="10")
        notebook.add(json_frame, text="Full JSON Config")
        
        json_label = ttk.Label(json_frame, text="Complete cv_generation_config.json", font=("Arial", 10, "bold"))
        json_label.pack(anchor=tk.W, pady=(0, 10))
        
        json_text = scrolledtext.ScrolledText(json_frame, wrap=tk.NONE, height=25, font=("Courier", 9))
        json_text.pack(fill=tk.BOTH, expand=True, pady=(0, 10))
        
        # Display formatted JSON
        try:
            formatted_json = json.dumps(config_data, indent=2, ensure_ascii=False)
            json_text.insert(1.0, formatted_json)
        except Exception as e:
            json_text.insert(1.0, f"Error formatting JSON: {e}")
        
        def save_json():
            """Save JSON config"""
            try:
                new_json = json_text.get(1.0, tk.END).strip()
                # Validate JSON
                parsed = json.loads(new_json)
                # Save
                with open(config_file, 'w', encoding='utf-8') as f:
                    json.dump(parsed, f, indent=2, ensure_ascii=False)
                messagebox.showinfo("Success", f"Saved JSON config to {os.path.basename(config_file)}")
                self.status_var.set("JSON config saved")
                dialog.destroy()
                # Reload dialog to show updated config
                self.view_system_prompts_dialog()
            except json.JSONDecodeError as e:
                messagebox.showerror("Error", f"Invalid JSON: {e}")
            except Exception as e:
                messagebox.showerror("Error", f"Failed to save: {e}")
        
        json_button_frame = ttk.Frame(json_frame)
        json_button_frame.pack(fill=tk.X)
        ttk.Button(json_button_frame, text="Save JSON", command=save_json).pack(side=tk.LEFT)
        
        # Add tab for prompt template files
        templates_frame = ttk.Frame(notebook, padding="10")
        notebook.add(templates_frame, text="Template Files")
        
        templates_label = ttk.Label(templates_frame, text="Prompt Template Files (cv_prompt_templates/)", font=("Arial", 10, "bold"))
        templates_label.pack(anchor=tk.W, pady=(0, 10))
        
        # List of template files
        templates_listbox = tk.Listbox(templates_frame, height=5)
        templates_listbox.pack(fill=tk.X, pady=(0, 10))
        
        template_files = {}
        templates_dir = os.path.join(self.base_dir, "cv_prompt_templates")
        if os.path.exists(templates_dir):
            for filename in os.listdir(templates_dir):
                if filename.endswith('.txt'):
                    templates_listbox.insert(tk.END, filename)
                    template_files[filename] = os.path.join(templates_dir, filename)
        
        template_text = scrolledtext.ScrolledText(templates_frame, wrap=tk.WORD, height=15, font=("Courier", 9))
        template_text.pack(fill=tk.BOTH, expand=True, pady=(0, 10))
        
        def load_template_file(event=None):
            selection = templates_listbox.curselection()
            if selection:
                filename = templates_listbox.get(selection[0])
                filepath = template_files.get(filename)
                if filepath and os.path.exists(filepath):
                    try:
                        with open(filepath, 'r', encoding='utf-8') as f:
                            content = f.read()
                        template_text.delete(1.0, tk.END)
                        template_text.insert(1.0, content)
                        template_text.filepath = filepath
                        template_text.filename = filename
                    except Exception as e:
                        messagebox.showerror("Error", f"Failed to load template: {e}")
        
        templates_listbox.bind('<<ListboxSelect>>', load_template_file)
        if templates_listbox.size() > 0:
            templates_listbox.selection_set(0)
            load_template_file()
        
        # Save buttons
        button_frame = ttk.Frame(dialog)
        button_frame.pack(fill=tk.X, padx=10, pady=10)
        
        def save_all():
            """Save all changes"""
            try:
                # Save config file changes
                for section_name, tab_data in prompt_tabs.items():
                    new_prompt = tab_data['text_widget'].get(1.0, tk.END).strip()
                    enabled = tab_data['enabled_var'].get()
                    sections[section_name]['prompt_template'] = new_prompt
                    sections[section_name]['enabled'] = enabled
                
                # Save config file
                with open(config_file, 'w', encoding='utf-8') as f:
                    json.dump(config_data, f, indent=2, ensure_ascii=False)
                
                # Save template file if one is loaded
                saved_files = [config_file]
                if hasattr(template_text, 'filepath'):
                    try:
                        with open(template_text.filepath, 'w', encoding='utf-8') as f:
                            f.write(template_text.get(1.0, tk.END))
                        saved_files.append(template_text.filename)
                    except Exception as e:
                        messagebox.showerror("Error", f"Failed to save template file: {e}")
                        return
                
                messagebox.showinfo("Success", f"Saved changes to:\n" + "\n".join(f"- {f}" for f in saved_files))
                self.status_var.set("System prompts saved successfully")
                
            except Exception as e:
                messagebox.showerror("Error", f"Failed to save: {e}")
                import traceback
                traceback.print_exc()
        
        def save_template_only():
            """Save only the template file"""
            if hasattr(template_text, 'filepath'):
                try:
                    with open(template_text.filepath, 'w', encoding='utf-8') as f:
                        f.write(template_text.get(1.0, tk.END))
                    messagebox.showinfo("Success", f"Saved template file: {template_text.filename}")
                    self.status_var.set("Template file saved")
                except Exception as e:
                    messagebox.showerror("Error", f"Failed to save template: {e}")
            else:
                messagebox.showwarning("Warning", "No template file selected")
        
        ttk.Button(button_frame, text="Save All Changes", command=save_all).pack(side=tk.LEFT, padx=(0, 10))
        ttk.Button(button_frame, text="Save Template Only", command=save_template_only).pack(side=tk.LEFT, padx=(0, 10))
        ttk.Button(button_frame, text="Close", command=dialog.destroy).pack(side=tk.RIGHT)
    
    def select_database_dialog(self):
        """Dialog to select database files"""
        dialog = tk.Toplevel(self.root)
        dialog.title("Select Database")
        dialog.geometry("600x500")
        dialog.transient(self.root)
        
        frame = ttk.Frame(dialog, padding="20")
        frame.pack(fill=tk.BOTH, expand=True)
        
        ttk.Label(frame, text="Select Database Files", font=("Arial", 12, "bold")).pack(pady=(0, 20))
        
        # SQL Database selection
        sql_frame = ttk.LabelFrame(frame, text="SQL Database", padding="10")
        sql_frame.pack(fill=tk.X, pady=(0, 10))
        
        sql_path_var = tk.StringVar(value=self.current_config.get('sql_db_path', 'rag_summaries.db') if self.current_config else 'rag_summaries.db')
        ttk.Entry(sql_frame, textvariable=sql_path_var, width=50).pack(side=tk.LEFT, padx=(0, 10), fill=tk.X, expand=True)
        ttk.Button(sql_frame, text="Browse", command=lambda: self.browse_file(sql_path_var, [("Database files", "*.db"), ("All files", "*.*")])).pack(side=tk.LEFT)
        
        # Summaries Vector DB
        summaries_frame = ttk.LabelFrame(frame, text="Summaries Vector Database", padding="10")
        summaries_frame.pack(fill=tk.X, pady=(0, 10))
        
        summaries_path_var = tk.StringVar(value=self.current_config.get('summaries_vector_db_path', 'chroma_db') if self.current_config else 'chroma_db')
        ttk.Entry(summaries_frame, textvariable=summaries_path_var, width=50).pack(side=tk.LEFT, padx=(0, 10), fill=tk.X, expand=True)
        ttk.Button(summaries_frame, text="Browse", command=lambda: self.browse_directory(summaries_path_var)).pack(side=tk.LEFT)
        
        # Experiences Vector DB
        exp_frame = ttk.LabelFrame(frame, text="Experiences Vector Database", padding="10")
        exp_frame.pack(fill=tk.X, pady=(0, 10))
        
        exp_path_var = tk.StringVar(value=self.current_config.get('experiences_vector_db_path', 'chroma_db_experiences') if self.current_config else 'chroma_db_experiences')
        ttk.Entry(exp_frame, textvariable=exp_path_var, width=50).pack(side=tk.LEFT, padx=(0, 10), fill=tk.X, expand=True)
        ttk.Button(exp_frame, text="Browse", command=lambda: self.browse_directory(exp_path_var)).pack(side=tk.LEFT)
        
        # Offers Vector DB
        offers_frame = ttk.LabelFrame(frame, text="Offers Vector Database", padding="10")
        offers_frame.pack(fill=tk.X, pady=(0, 10))
        
        offers_path_var = tk.StringVar(value=self.current_config.get('offers_vector_db_path', 'chroma_db_job_offers') if self.current_config else 'chroma_db_job_offers')
        ttk.Entry(offers_frame, textvariable=offers_path_var, width=50).pack(side=tk.LEFT, padx=(0, 10), fill=tk.X, expand=True)
        ttk.Button(offers_frame, text="Browse", command=lambda: self.browse_directory(offers_path_var)).pack(side=tk.LEFT)
        
        def save_database_paths():
            """Save selected database paths to config"""
            try:
                # Load current config
                config_file = self.config_path_var.get()
                if not os.path.isabs(config_file):
                    config_file = os.path.join(self.base_dir, config_file)
                
                # Load existing config or create new
                if os.path.exists(config_file):
                    with open(config_file, 'r', encoding='utf-8') as f:
                        config = yaml.safe_load(f) or {}
                else:
                    config = {}
                
                if 'database' not in config:
                    config['database'] = {}
                
                # Update paths (make relative to base_dir if possible)
                sql_path = sql_path_var.get()
                summaries_path = summaries_path_var.get()
                exp_path = exp_path_var.get()
                offers_path = offers_path_var.get()
                
                # Make paths relative if they're in base_dir
                def make_relative(path):
                    if os.path.isabs(path):
                        try:
                            rel_path = os.path.relpath(path, self.base_dir)
                            if not rel_path.startswith('..'):
                                return rel_path
                        except:
                            pass
                    return path
                
                config['database']['sql_db_path'] = make_relative(sql_path)
                config['database']['summaries_vector_db_path'] = make_relative(summaries_path)
                config['database']['experiences_vector_db_path'] = make_relative(exp_path)
                config['database']['offers_vector_db_path'] = make_relative(offers_path)
                
                # Save config
                with open(config_file, 'w', encoding='utf-8') as f:
                    yaml.dump(config, f, default_flow_style=False, sort_keys=False)
                
                messagebox.showinfo("Success", f"Database paths saved to {config_file}")
                self.load_config()  # Refresh display
                dialog.destroy()
                
            except Exception as e:
                messagebox.showerror("Error", f"Failed to save database paths: {e}")
                import traceback
                traceback.print_exc()
        
        button_frame = ttk.Frame(frame)
        button_frame.pack(fill=tk.X, pady=(20, 0))
        
        ttk.Button(button_frame, text="Save", command=save_database_paths).pack(side=tk.LEFT, padx=(0, 10))
        ttk.Button(button_frame, text="Cancel", command=dialog.destroy).pack(side=tk.LEFT)
    
    def browse_file(self, var, filetypes):
        """Browse for a file"""
        filename = filedialog.askopenfilename(
            title="Select File",
            filetypes=filetypes,
            initialdir=self.base_dir
        )
        if filename:
            var.set(filename)
    
    def browse_directory(self, var):
        """Browse for a directory"""
        dirname = filedialog.askdirectory(
            title="Select Directory",
            initialdir=self.base_dir
        )
        if dirname:
            var.set(dirname)


def main():
    """Main entry point"""
    root = tk.Tk()
    app = RAGManagerGUI(root)
    root.mainloop()


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        messagebox.showerror("Error", f"Application error: {e}")
        import traceback
        traceback.print_exc()

