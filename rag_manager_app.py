"""
RAG Manager Application

Interactive application to:
1. Choose/configure YAML config file
2. Choose database
3. Run RAG queries
4. Update/regenerate vector database
"""

import os
import sys
import json
import yaml
from pathlib import Path
from typing import Optional, Dict, Any, List
from datetime import datetime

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
    print("[WARNING] RAG functions not available. Some features may be limited.")


class Colors:
    """ANSI color codes for terminal output"""
    HEADER = '\033[95m'
    OKBLUE = '\033[94m'
    OKCYAN = '\033[96m'
    OKGREEN = '\033[92m'
    WARNING = '\033[93m'
    FAIL = '\033[91m'
    ENDC = '\033[0m'
    BOLD = '\033[1m'
    UNDERLINE = '\033[4m'


def print_header(text: str):
    """Print a formatted header"""
    print(f"\n{Colors.HEADER}{Colors.BOLD}{'=' * 80}{Colors.ENDC}")
    print(f"{Colors.HEADER}{Colors.BOLD}{text.center(80)}{Colors.ENDC}")
    print(f"{Colors.HEADER}{Colors.BOLD}{'=' * 80}{Colors.ENDC}\n")


def print_success(text: str):
    """Print success message"""
    print(f"{Colors.OKGREEN}✓ {text}{Colors.ENDC}")


def print_error(text: str):
    """Print error message"""
    print(f"{Colors.FAIL}✗ {text}{Colors.ENDC}")


def print_warning(text: str):
    """Print warning message"""
    print(f"{Colors.WARNING}⚠ {text}{Colors.ENDC}")


def print_info(text: str):
    """Print info message"""
    print(f"{Colors.OKCYAN}ℹ {text}{Colors.ENDC}")


def get_user_input(prompt: str, default: Optional[str] = None, required: bool = True) -> str:
    """Get user input with optional default"""
    if default:
        full_prompt = f"{prompt} [{default}]: "
    else:
        full_prompt = f"{prompt}: "
    
    while True:
        value = input(full_prompt).strip()
        if value:
            return value
        elif default:
            return default
        elif not required:
            return ""
        else:
            print_error("This field is required. Please enter a value.")


def list_yaml_files() -> List[str]:
    """List all YAML files in current directory"""
    yaml_files = []
    for file in Path('.').glob('*.yaml'):
        yaml_files.append(str(file))
    for file in Path('.').glob('*.yml'):
        yaml_files.append(str(file))
    return sorted(yaml_files)


def select_yaml_config() -> str:
    """Let user select or create YAML config file"""
    print_header("YAML Configuration Selection")
    
    yaml_files = list_yaml_files()
    
    if yaml_files:
        print("Available YAML files:")
        for i, file in enumerate(yaml_files, 1):
            print(f"  {i}. {file}")
        print(f"  {len(yaml_files) + 1}. Create new config file")
        print(f"  {len(yaml_files) + 2}. Use default (database_config.yaml)")
        
        choice = get_user_input(f"\nSelect option [1-{len(yaml_files) + 2}]", default="1")
        
        try:
            choice_num = int(choice)
            if 1 <= choice_num <= len(yaml_files):
                return yaml_files[choice_num - 1]
            elif choice_num == len(yaml_files) + 1:
                return create_yaml_config()
            elif choice_num == len(yaml_files) + 2:
                return "database_config.yaml"
        except ValueError:
            print_error("Invalid choice. Using default.")
            return "database_config.yaml"
    else:
        print_info("No YAML files found.")
        create_new = get_user_input("Create new config file? (y/n)", default="y")
        if create_new.lower() == 'y':
            return create_yaml_config()
    
    return "database_config.yaml"


def create_yaml_config() -> str:
    """Create a new YAML config file"""
    print_header("Create New YAML Configuration")
    
    filename = get_user_input("Config filename", default="database_config.yaml")
    if not filename.endswith(('.yaml', '.yml')):
        filename += '.yaml'
    
    sql_db_path = get_user_input("SQL database path", default="rag_summaries.db")
    vector_db_path = get_user_input("Vector database path", default="chroma_db")
    summaries_vector_db_path = get_user_input("Summaries vector database path", default="chroma_db")
    
    config = {
        'database': {
            'sql_db_path': sql_db_path,
            'vector_db_path': vector_db_path,
            'summaries_vector_db_path': summaries_vector_db_path,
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
    
    with open(filename, 'w', encoding='utf-8') as f:
        yaml.dump(config, f, default_flow_style=False, sort_keys=False)
    
    print_success(f"Created config file: {filename}")
    return filename


def show_current_config(config_file: str):
    """Display current configuration"""
    print_header("Current Configuration")
    
    try:
        config = load_database_config(config_file)
        print(f"Config file: {config_file}")
        print(f"SQL Database: {config['sql_db_path']}")
        print(f"Vector Database: {config['vector_db_path']}")
        print(f"Summaries Vector DB: {config['summaries_vector_db_path']}")
        
        # Check if databases exist
        print("\nDatabase Status:")
        if os.path.exists(config['sql_db_path']):
            print_success(f"SQL database exists: {config['sql_db_path']}")
            try:
                db = SummaryDatabase(config['sql_db_path'])
                stats = db.get_statistics()
                print(f"  - Documents: {stats['total_documents']}")
                print(f"  - Summaries: {stats['total_summaries']}")
                db.close()
            except Exception as e:
                print_error(f"Error reading database: {e}")
        else:
            print_error(f"SQL database not found: {config['sql_db_path']}")
        
        if os.path.exists(config['summaries_vector_db_path']):
            print_success(f"Summaries vector DB exists: {config['summaries_vector_db_path']}")
        else:
            print_warning(f"Summaries vector DB not found: {config['summaries_vector_db_path']}")
        
        if os.path.exists(config['vector_db_path']):
            print_success(f"Vector DB exists: {config['vector_db_path']}")
        else:
            print_warning(f"Vector DB not found: {config['vector_db_path']}")
        
    except Exception as e:
        print_error(f"Error loading config: {e}")


def run_rag_query(config_file: str):
    """Run a RAG query"""
    print_header("RAG Query")
    
    if not RAG_AVAILABLE:
        print_error("RAG functions are not available!")
        print_info("Please ensure IBM_RAG_Webinar-main/webinar_app/backend/rag_core.py is accessible")
        return
    
    config = load_database_config(config_file)
    sql_db_path = config['sql_db_path']
    
    query = get_user_input("Enter your query", required=True)
    top_k = int(get_user_input("Number of results (top_k)", default="5"))
    
    print_info(f"Querying database: {sql_db_path}")
    print_info(f"Query: {query}")
    print_info(f"Top K: {top_k}\n")
    
    # Query summaries
    print("Querying summaries...")
    try:
        summaries_vector_db_path = config['summaries_vector_db_path']
        results = retrieve_documents(
            query=query,
            collection_name=None,
            top_k=top_k,
            persist_directory=summaries_vector_db_path
        )
        print_success(f"Found {len(results)} summary results")
        for i, (doc, score) in enumerate(results[:3], 1):
            print(f"\n  [{i}] Score: {score:.4f}")
            print(f"      Content: {doc.page_content[:200]}...")
    except Exception as e:
        print_error(f"Error querying summaries: {e}")
    
    # Query experiences
    print("\nQuerying experiences...")
    try:
        results = query_database_table_with_rag(
            db_path=sql_db_path,
            table_name="experiences",
            query=query,
            top_k=top_k
        )
        print_success(f"Found {len(results)} experience results")
        for i, (doc, score) in enumerate(results[:3], 1):
            print(f"\n  [{i}] Score: {score:.4f}")
            print(f"      Content: {doc.page_content[:200]}...")
    except Exception as e:
        print_error(f"Error querying experiences: {e}")
    
    # Query offers
    print("\nQuerying offers...")
    try:
        results = query_database_table_with_rag(
            db_path=sql_db_path,
            table_name="offers",
            query=query,
            top_k=top_k
        )
        print_success(f"Found {len(results)} offer results")
        for i, (doc, score) in enumerate(results[:3], 1):
            print(f"\n  [{i}] Score: {score:.4f}")
            print(f"      Content: {doc.page_content[:200]}...")
    except Exception as e:
        print_error(f"Error querying offers: {e}")


def update_vector_database(config_file: str):
    """Update/regenerate vector database"""
    print_header("Update Vector Database")
    
    config = load_database_config(config_file)
    sql_db_path = config['sql_db_path']
    summaries_vector_db_path = config['summaries_vector_db_path']
    vector_db_path = config['vector_db_path']
    
    print("Options:")
    print("  1. Regenerate summaries vector database")
    print("  2. Regenerate experiences vector database")
    print("  3. Regenerate offers vector database")
    print("  4. Regenerate all vector databases")
    
    choice = get_user_input("Select option [1-4]", default="1")
    
    if choice == "1" or choice == "4":
        regenerate_summaries_vectorstore(sql_db_path, summaries_vector_db_path)
    
    if choice == "2" or choice == "4":
        regenerate_experiences_vectorstore(sql_db_path, vector_db_path)
    
    if choice == "3" or choice == "4":
        regenerate_offers_vectorstore(sql_db_path, vector_db_path)


def regenerate_summaries_vectorstore(sql_db_path: str, vector_db_path: str):
    """Regenerate summaries vectorstore"""
    print_info("Regenerating summaries vector database...")
    
    try:
        from langchain_ollama import OllamaEmbeddings
        from langchain_chroma import Chroma
        from langchain_core.documents import Document
        
        # Load database
        db = SummaryDatabase(sql_db_path)
        summaries = db.search_summaries(limit=10000)  # Get all summaries
        db.close()
        
        if not summaries:
            print_error("No summaries found in database!")
            return
        
        print_info(f"Found {len(summaries)} summaries")
        
        # Create documents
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
        
        # Initialize embeddings
        os.environ.setdefault("OLLAMA_GPU_LAYERS", "0")
        embeddings = OllamaEmbeddings(model="nomic-embed-text")
        
        # Remove old vectorstore if exists
        if os.path.exists(vector_db_path):
            import shutil
            shutil.rmtree(vector_db_path)
        os.makedirs(vector_db_path, exist_ok=True)
        
        # Create new vectorstore
        vectorstore = Chroma(
            collection_name="summaries_collection",
            embedding_function=embeddings,
            persist_directory=vector_db_path
        )
        
        # Add documents
        print_info("Adding documents to vectorstore...")
        vectorstore.add_documents(documents)
        
        print_success(f"Regenerated summaries vector database with {len(documents)} documents")
        print_info(f"Location: {vector_db_path}")
        
    except Exception as e:
        print_error(f"Error regenerating summaries vectorstore: {e}")
        import traceback
        traceback.print_exc()


def get_experiences_from_database(db_path: str) -> List[Dict[str, Any]]:
    """Get all experiences from database"""
    import sqlite3
    conn = sqlite3.connect(db_path)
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
            # Parse JSON fields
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
        # Table doesn't exist
        experiences = []
    finally:
        conn.close()
    
    return experiences


def regenerate_experiences_vectorstore(sql_db_path: str, vector_db_path: str):
    """Regenerate experiences vectorstore"""
    print_info("Regenerating experiences vector database...")
    
    try:
        # Check if index script exists
        index_script = os.path.join(ibm_webinar_backend, "index_experiences_to_vectorstore.py")
        if os.path.exists(index_script):
            print_info("Using index_experiences_to_vectorstore.py...")
            import subprocess
            result = subprocess.run(
                [sys.executable, index_script, sql_db_path, vector_db_path],
                capture_output=True,
                text=True
            )
            if result.returncode == 0:
                print_success("Experiences vector database regenerated")
                if result.stdout:
                    print(result.stdout)
            else:
                print_error(f"Error: {result.stderr}")
                if result.stdout:
                    print(result.stdout)
        else:
            print_warning("index_experiences_to_vectorstore.py not found")
            print_info("Attempting direct regeneration...")
            
            # Try direct regeneration
            from langchain_ollama import OllamaEmbeddings
            from langchain_chroma import Chroma
            from langchain_core.documents import Document
            
            experiences = get_experiences_from_database(sql_db_path)
            
            if not experiences:
                print_error("No experiences found in database!")
                print_info("The 'experiences' table may not exist. Skipping experiences vectorstore.")
                return
            
            print_info(f"Found {len(experiences)} experiences")
            
            # Create documents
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
            
            # Initialize embeddings
            os.environ.setdefault("OLLAMA_GPU_LAYERS", "0")
            embeddings = OllamaEmbeddings(model="nomic-embed-text")
            
            # Create vectorstore path for experiences
            exp_vector_path = os.path.join(vector_db_path, "experiences")
            if os.path.exists(exp_vector_path):
                import shutil
                shutil.rmtree(exp_vector_path)
            os.makedirs(exp_vector_path, exist_ok=True)
            
            # Create new vectorstore
            vectorstore = Chroma(
                collection_name="experiences_collection",
                embedding_function=embeddings,
                persist_directory=exp_vector_path
            )
            
            # Add documents
            print_info("Adding documents to vectorstore...")
            vectorstore.add_documents(documents)
            
            print_success(f"Regenerated experiences vector database with {len(documents)} documents")
            print_info(f"Location: {exp_vector_path}")
            
    except Exception as e:
        print_error(f"Error regenerating experiences vectorstore: {e}")
        import traceback
        traceback.print_exc()


def get_offers_from_database(db_path: str) -> List[Dict[str, Any]]:
    """Get all offers from database"""
    import sqlite3
    conn = sqlite3.connect(db_path)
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
        # Table doesn't exist
        offers = []
    finally:
        conn.close()
    
    return offers


def regenerate_offers_vectorstore(sql_db_path: str, vector_db_path: str):
    """Regenerate offers vectorstore"""
    print_info("Regenerating offers vector database...")
    
    try:
        from langchain_ollama import OllamaEmbeddings
        from langchain_chroma import Chroma
        from langchain_core.documents import Document
        
        # Load database
        offers = get_offers_from_database(sql_db_path)
        
        if not offers:
            print_error("No offers found in database!")
            print_info("The 'offers' table may not exist. Skipping offers vectorstore.")
            return
        
        print_info(f"Found {len(offers)} offers")
        
        # Create documents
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
        
        # Initialize embeddings
        os.environ.setdefault("OLLAMA_GPU_LAYERS", "0")
        embeddings = OllamaEmbeddings(model="nomic-embed-text")
        
        # Create vectorstore path for offers
        offers_vector_path = os.path.join(vector_db_path, "job_offers")
        if os.path.exists(offers_vector_path):
            import shutil
            shutil.rmtree(offers_vector_path)
        os.makedirs(offers_vector_path, exist_ok=True)
        
        # Create new vectorstore
        vectorstore = Chroma(
            collection_name="job_offers_collection",
            embedding_function=embeddings,
            persist_directory=offers_vector_path
        )
        
        # Add documents
        print_info("Adding documents to vectorstore...")
        vectorstore.add_documents(documents)
        
        print_success(f"Regenerated offers vector database with {len(documents)} documents")
        print_info(f"Location: {offers_vector_path}")
        
    except Exception as e:
        print_error(f"Error regenerating offers vectorstore: {e}")
        import traceback
        traceback.print_exc()


def main_menu(config_file: str):
    """Main application menu"""
    while True:
        print_header("RAG Manager - Main Menu")
        print(f"Current config: {config_file}")
        print()
        print("1. Show current configuration")
        print("2. Change YAML config file")
        print("3. Run RAG query")
        print("4. Update/regenerate vector database")
        print("5. Exit")
        print()
        
        choice = get_user_input("Select option [1-5]", default="1")
        
        if choice == "1":
            show_current_config(config_file)
            input("\nPress Enter to continue...")
        
        elif choice == "2":
            config_file = select_yaml_config()
            input("\nPress Enter to continue...")
        
        elif choice == "3":
            run_rag_query(config_file)
            input("\nPress Enter to continue...")
        
        elif choice == "4":
            update_vector_database(config_file)
            input("\nPress Enter to continue...")
        
        elif choice == "5":
            print_success("Goodbye!")
            break
        
        else:
            print_error("Invalid option. Please try again.")


def main():
    """Main entry point"""
    print_header("RAG Manager Application")
    print("Welcome to the RAG Manager!")
    print("This application helps you manage your RAG system configuration and queries.")
    print()
    
    # Select initial config file
    config_file = select_yaml_config()
    
    # Show initial config
    show_current_config(config_file)
    
    # Start main menu
    main_menu(config_file)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n")
        print_success("Application interrupted by user. Goodbye!")
        sys.exit(0)
    except Exception as e:
        print_error(f"Unexpected error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

