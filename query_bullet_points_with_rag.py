"""
Query each bullet point against all tables using IBM Webinar RAG Engine

This script uses functions from rag_core.py to:
1. Load bullet points from the generated JSON file
2. For each bullet point, query all tables (summaries, experiences, offers) using RAG
3. Use retrieve_documents() and query_database_table_with_rag() from rag_core.py
4. Log all results
"""

import os
import sys
import json
import logging
import time
from pathlib import Path
from typing import List, Dict, Any
from datetime import datetime

# Configure UTF-8 encoding for Windows console
if sys.platform == 'win32':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stderr.reconfigure(encoding='utf-8')
    except:
        pass

# Add IBM Webinar backend to path
ibm_webinar_backend = os.path.join(os.path.dirname(__file__), "IBM_RAG_Webinar-main", "webinar_app", "backend")
if os.path.exists(ibm_webinar_backend):
    sys.path.insert(0, ibm_webinar_backend)

# Load database configuration from YAML
from database_config_loader import (
    get_sql_db_path,
    get_vector_db_path,
    get_summaries_vector_db_path
)

# Database paths (loaded from YAML config)
SQL_DB_PATH = get_sql_db_path()
VECTOR_DB_PATH = get_vector_db_path()
SUMMARIES_VECTOR_DB_PATH = get_summaries_vector_db_path()

# Import IBM Webinar RAG functions from rag_core.py
try:
    from rag_core import (
        retrieve_documents,
        get_summaries_from_database,
        query_database_table_with_rag,
    )
    RAG_AVAILABLE = True
    # Override SQL_DB_PATH from rag_core with our YAML config
    # Note: rag_core may have its own SQL_DB_PATH, but we use the one from YAML config
except ImportError as e:
    print(f"[WARNING] Could not import IBM RAG functions: {e}")
    RAG_AVAILABLE = False

# Import database
from database_schema import SummaryDatabase

# Configuration
BULLET_POINTS_FILE = "generated_cvs/bullet_points_Indeed_Job_101_20251229_175629.json"
LOG_DIR = "logs"
os.makedirs(LOG_DIR, exist_ok=True)

# Available tables to query
TABLES_TO_QUERY = ["summaries", "experiences", "offers"]

# Setup logging
LOG_FILE = os.path.join(LOG_DIR, f"bullet_points_rag_query_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log")

def setup_logger(log_file: str) -> logging.Logger:
    """Setup logger for RAG query results"""
    logger = logging.getLogger('bullet_points_rag')
    logger.setLevel(logging.DEBUG)
    
    # Remove existing handlers
    logger.handlers = []
    
    # File handler for detailed logging
    file_handler = logging.FileHandler(log_file, mode='w', encoding='utf-8')
    file_handler.setLevel(logging.DEBUG)
    
    # Console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.INFO)
    
    # Formatter
    formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s', datefmt='%Y-%m-%d %H:%M:%S')
    file_handler.setFormatter(formatter)
    console_handler.setFormatter(formatter)
    
    logger.addHandler(file_handler)
    logger.addHandler(console_handler)
    
    return logger


def load_bullet_points(file_path: str) -> Dict[str, Any]:
    """Load bullet points from JSON file"""
    with open(file_path, 'r', encoding='utf-8') as f:
        return json.load(f)


def query_summaries_with_rag(
    query: str,
    logger: logging.Logger,
    top_k: int = 5,
    max_retries: int = 3,
    base_delay: float = 2.0,
    summaries_vector_db_path: str = None
) -> List[Dict[str, Any]]:
    """Query summaries using retrieve_documents from rag_core.py with retry logic"""
    # Use YAML config path if not provided
    if summaries_vector_db_path is None:
        summaries_vector_db_path = SUMMARIES_VECTOR_DB_PATH
    
    last_exception = None
    
    for attempt in range(max_retries):
        try:
            logger.debug(f"Querying summaries with RAG (attempt {attempt+1}/{max_retries}): {query[:100]}...")
            logger.debug(f"Using summaries vector database: {summaries_vector_db_path}")
            
            # Use retrieve_documents for summaries (uses summaries vectorstore)
            results = retrieve_documents(
                query=query,
                collection_name=None,  # None = use summaries collection
                top_k=top_k,
                persist_directory=summaries_vector_db_path  # Use YAML config path
            )
            
            formatted_results = []
            for doc, score in results:
                result_dict = {
                    'score': float(score),
                    'content': doc.page_content[:500] if doc.page_content else '',
                    'metadata': doc.metadata if doc.metadata else {}
                }
                formatted_results.append(result_dict)
            
            logger.info(f"  Found {len(formatted_results)} summaries via RAG")
            return formatted_results
            
        except Exception as e:
            last_exception = e
            error_str = str(e).lower()
            error_msg = str(e)
            
            # Check if it's a connection error that we should retry
            is_connection_error = any(keyword in error_str for keyword in [
                'connection', 'aborted', 'timeout', 'readerror', '10053', '10054', '10060'
            ])
            
            if is_connection_error and attempt < max_retries - 1:
                delay = base_delay * (2 ** attempt)  # Exponential backoff
                logger.warning(f"  Connection error (attempt {attempt+1}/{max_retries}), waiting {delay}s before retry...")
                logger.warning(f"  Error: {error_msg[:200]}")
                time.sleep(delay)
                continue
            else:
                # Not a retryable error or max retries reached
                logger.error(f"Error querying summaries with RAG: {e}")
                import traceback
                logger.error(traceback.format_exc())
                if attempt < max_retries - 1:
                    delay = base_delay * (2 ** attempt)
                    logger.warning(f"  Retrying in {delay}s...")
                    time.sleep(delay)
                    continue
                return []
    
    # If we get here, all retries failed
    logger.error(f"Failed to query summaries after {max_retries} attempts: {last_exception}")
    return []


def query_table_with_rag(
    table_name: str,
    query: str,
    db_path: str,
    logger: logging.Logger,
    top_k: int = 5,
    max_retries: int = 3,
    base_delay: float = 2.0
) -> List[Dict[str, Any]]:
    """Query a table using query_database_table_with_rag from rag_core.py (RAG only, no SQL fallback) with retry logic"""
    last_exception = None
    
    for attempt in range(max_retries):
        try:
            logger.debug(f"Querying table '{table_name}' with RAG (attempt {attempt+1}/{max_retries}): {query[:100]}...")
            
            # Use query_database_table_with_rag function
            results = query_database_table_with_rag(
                db_path=db_path,
                table_name=table_name,
                query=query,
                top_k=top_k
            )
            
            formatted_results = []
            for doc, score in results:
                result_dict = {
                    'score': float(score),
                    'content': doc.page_content[:500] if doc.page_content else '',
                    'metadata': doc.metadata if doc.metadata else {}
                }
                formatted_results.append(result_dict)
            
            logger.info(f"  Found {len(formatted_results)} results in table '{table_name}' via RAG")
            return formatted_results
            
        except Exception as e:
            last_exception = e
            error_str = str(e).lower()
            error_msg = str(e)
            
            # Check if it's a connection error that we should retry
            is_connection_error = any(keyword in error_str for keyword in [
                'connection', 'aborted', 'timeout', 'readerror', '10053', '10054', '10060'
            ])
            
            if is_connection_error and attempt < max_retries - 1:
                delay = base_delay * (2 ** attempt)  # Exponential backoff
                logger.warning(f"  Connection error (attempt {attempt+1}/{max_retries}), waiting {delay}s before retry...")
                logger.warning(f"  Error: {error_msg[:200]}")
                time.sleep(delay)
                continue
            else:
                # Not a retryable error or max retries reached
                logger.error(f"RAG query failed for table '{table_name}': {e}")
                import traceback
                logger.error(traceback.format_exc())
                if attempt < max_retries - 1:
                    delay = base_delay * (2 ** attempt)
                    logger.warning(f"  Retrying in {delay}s...")
                    time.sleep(delay)
                    continue
                return []
    
    # If we get here, all retries failed
    logger.error(f"Failed to query table '{table_name}' after {max_retries} attempts: {last_exception}")
    return []


def query_all_tables_for_bullet_point(
    bullet_point: str,
    sql_db: SummaryDatabase,
    logger: logging.Logger,
    top_k: int = 5
) -> Dict[str, List[Dict[str, Any]]]:
    """Query all tables for a single bullet point using RAG functions from rag_core.py"""
    results = {}
    
    logger.info("=" * 80)
    logger.info(f"QUERYING BULLET POINT: {bullet_point}")
    logger.info("=" * 80)
    
    if not RAG_AVAILABLE:
        logger.error("RAG functions not available. Cannot query tables.")
        return results
    
    # Query summaries using retrieve_documents
    logger.info("\n[1] Querying summaries table with RAG...")
    logger.info(f"Using summaries vector database from config: {SUMMARIES_VECTOR_DB_PATH}")
    results['summaries'] = query_summaries_with_rag(
        bullet_point, 
        logger, 
        top_k,
        summaries_vector_db_path=SUMMARIES_VECTOR_DB_PATH
    )
    
    # Query experiences table with RAG
    logger.info("\n[2] Querying experiences table with RAG...")
    logger.info(f"Using SQL database from config: {SQL_DB_PATH}")
    results['experiences'] = query_table_with_rag(
        table_name="experiences",
        query=bullet_point,
        db_path=SQL_DB_PATH,
        logger=logger,
        top_k=top_k
    )
    
    # Query offers table with RAG
    logger.info("\n[3] Querying offers table with RAG...")
    logger.info(f"Using SQL database from config: {SQL_DB_PATH}")
    results['offers'] = query_table_with_rag(
        table_name="offers",
        query=bullet_point,
        db_path=SQL_DB_PATH,
        logger=logger,
        top_k=top_k
    )
    
    # Apply YAML config filters
    from database_config_loader import (
        apply_summaries_filter,
        apply_experiences_filter,
        apply_offers_filter
    )
    
    # Convert RAG results to filterable format and apply filters
    if 'summaries' in results and results['summaries']:
        # Convert RAG format to summary dict format
        summary_dicts = []
        for rag_result in results['summaries']:
            metadata = rag_result.get('metadata', {})
            summary_dict = {
                'summary_id': metadata.get('summary_id'),
                'doc_id': metadata.get('doc_id'),
                'filename': metadata.get('filename'),
                'page_number': metadata.get('page_number'),
                'content_type': metadata.get('content_type'),
                'summary_text': rag_result.get('content', '')
            }
            summary_dicts.append(summary_dict)
        filtered_summaries = apply_summaries_filter(summary_dicts)
        # Convert back to RAG format (keep only filtered ones)
        filtered_summary_ids = {s['summary_id'] for s in filtered_summaries}
        results['summaries'] = [r for r in results['summaries'] 
                                if r.get('metadata', {}).get('summary_id') in filtered_summary_ids]
    
    if 'experiences' in results and results['experiences']:
        # Convert RAG format to experience dict format
        exp_dicts = []
        for rag_result in results['experiences']:
            metadata = rag_result.get('metadata', {})
            exp_dict = {
                'experience_id': metadata.get('experience_id'),
                'experience_type': metadata.get('experience_type'),
                'organization': metadata.get('organization'),
                'start_date': metadata.get('start_date'),
                'end_date': metadata.get('end_date')
            }
            exp_dicts.append(exp_dict)
        filtered_experiences = apply_experiences_filter(exp_dicts)
        # Convert back to RAG format
        filtered_exp_ids = {e['experience_id'] for e in filtered_experiences}
        results['experiences'] = [r for r in results['experiences']
                                  if r.get('metadata', {}).get('experience_id') in filtered_exp_ids]
    
    if 'offers' in results and results['offers']:
        # Convert RAG format to offer dict format
        offer_dicts = []
        for rag_result in results['offers']:
            metadata = rag_result.get('metadata', {})
            offer_dict = {
                'offer_id': metadata.get('offer_id'),
                'filename': metadata.get('filename'),
                'created_at': metadata.get('created_at')
            }
            offer_dicts.append(offer_dict)
        filtered_offers = apply_offers_filter(offer_dicts)
        # Convert back to RAG format
        filtered_offer_ids = {o['offer_id'] for o in filtered_offers}
        results['offers'] = [r for r in results['offers']
                             if r.get('metadata', {}).get('offer_id') in filtered_offer_ids]
    
    # Summary
    total_results = sum(len(r) for r in results.values())
    logger.info(f"\n[SUMMARY] Total results found: {total_results} (after filtering)")
    for table, table_results in results.items():
        logger.info(f"  {table}: {len(table_results)} results")
        # Log top result for each table
        if table_results:
            top_result = table_results[0]
            logger.info(f"    Top result score: {top_result['score']:.4f}")
            logger.info(f"    Top result preview: {top_result['content'][:150]}...")
    logger.info("=" * 80)
    
    return results


def main():
    """Main execution function"""
    logger = setup_logger(LOG_FILE)
    
    logger.info("=" * 80)
    logger.info("BULLET POINTS RAG QUERY SYSTEM")
    logger.info("Using IBM Webinar RAG Engine (rag_core.py)")
    logger.info(f"Log file: {LOG_FILE}")
    logger.info("=" * 80)
    
    if not RAG_AVAILABLE:
        logger.error("RAG functions from rag_core.py are not available!")
        logger.error("Please ensure IBM_RAG_Webinar-main/webinar_app/backend/rag_core.py is accessible")
        return
    
    # Load bullet points
    logger.info("\n[Step 1] Loading bullet points...")
    if not os.path.exists(BULLET_POINTS_FILE):
        logger.error(f"Bullet points file not found: {BULLET_POINTS_FILE}")
        return
    
    bullet_points_data = load_bullet_points(BULLET_POINTS_FILE)
    bullet_points = bullet_points_data.get('bullet_points', [])
    
    logger.info(f"[OK] Loaded {len(bullet_points)} bullet points")
    logger.info(f"Offer: {bullet_points_data.get('offer_filename')}")
    logger.info(f"Offer ID: {bullet_points_data.get('offer_id')}")
    
    # Load database
    logger.info("\n[Step 2] Loading database...")
    logger.info(f"Using database from config: {SQL_DB_PATH}")
    sql_db = SummaryDatabase(SQL_DB_PATH)
    logger.info("[OK] Database loaded")
    
    # Query each bullet point against all tables
    logger.info("\n[Step 3] Querying each bullet point against all tables using RAG...")
    all_results = {}
    
    for i, bullet_point in enumerate(bullet_points, 1):
        logger.info(f"\n{'=' * 80}")
        logger.info(f"PROCESSING BULLET POINT {i}/{len(bullet_points)}")
        logger.info(f"{'=' * 80}")
        
        results = query_all_tables_for_bullet_point(
            bullet_point=bullet_point,
            sql_db=sql_db,
            logger=logger,
            top_k=5
        )
        
        all_results[bullet_point] = results
    
    # Save results to JSON
    logger.info("\n[Step 4] Saving results...")
    output_file = os.path.join("generated_cvs", f"rag_query_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json")
    
    output_data = {
        "bullet_points_file": BULLET_POINTS_FILE,
        "offer_id": bullet_points_data.get('offer_id'),
        "offer_filename": bullet_points_data.get('offer_filename'),
        "timestamp": datetime.now().isoformat(),
        "total_bullet_points": len(bullet_points),
        "rag_engine": "IBM Webinar RAG (rag_core.py)",
        "results": all_results
    }
    
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(output_data, f, indent=2, ensure_ascii=False)
    
    logger.info(f"[OK] Results saved to: {output_file}")
    
    # Final summary
    logger.info("\n" + "=" * 80)
    logger.info("QUERY COMPLETE!")
    logger.info("=" * 80)
    logger.info(f"Total bullet points processed: {len(bullet_points)}")
    
    # Count total results per table
    total_by_table = {}
    for bullet_point, results in all_results.items():
        for table, table_results in results.items():
            if table not in total_by_table:
                total_by_table[table] = 0
            total_by_table[table] += len(table_results)
    
    logger.info("\nTotal results by table:")
    for table, count in total_by_table.items():
        logger.info(f"  {table}: {count} results")
    
    logger.info(f"\nResults file: {output_file}")
    logger.info(f"Log file: {LOG_FILE}")
    logger.info("=" * 80)
    
    sql_db.close()


if __name__ == "__main__":
    main()

