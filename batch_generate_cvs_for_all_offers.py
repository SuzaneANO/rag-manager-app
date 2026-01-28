"""
Batch Generate CVs for All Offers (Newest to Oldest)

This script processes all offers from the database:
1. Gets all offers ordered by created_at DESC (newest first)
2. For each offer:
   - Generates bullet points from description
   - Queries RAG results for each bullet point
   - Generates CV from RAG results
   - Saves the CV
"""

import os
import sys
import json
import logging
from pathlib import Path
from typing import List, Dict, Any, Optional
from datetime import datetime

# Configure UTF-8 encoding for Windows console
if sys.platform == 'win32':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stderr.reconfigure(encoding='utf-8')
    except:
        pass

# Import database
from database_schema import SummaryDatabase

# Load database configuration from YAML
from database_config_loader import get_sql_db_path, get_vector_db_path, get_summaries_vector_db_path

# Database paths (loaded from YAML config)
SQL_DB_PATH = get_sql_db_path()

# Import LLM clients
try:
    from gemini_client import get_gemini_client
    GEMINI_AVAILABLE = True
except ImportError:
    GEMINI_AVAILABLE = False
    print("[WARNING] Gemini client not available, will use Ollama")

from langchain_ollama import ChatOllama

# Import RAG query functions
ibm_webinar_backend = os.path.join(os.path.dirname(__file__), "IBM_RAG_Webinar-main", "webinar_app", "backend")
if os.path.exists(ibm_webinar_backend):
    sys.path.insert(0, ibm_webinar_backend)

# Get vector database paths from YAML config
SUMMARIES_VECTOR_DB_PATH = get_summaries_vector_db_path()
VECTOR_DB_PATH = get_vector_db_path()

try:
    from rag_core import (
        retrieve_documents,
        query_database_table_with_rag,
    )
    RAG_AVAILABLE = True
    # Use SQL_DB_PATH from YAML config (already loaded above)
    RAG_SQL_DB_PATH = SQL_DB_PATH
except ImportError as e:
    print(f"[WARNING] Could not import IBM RAG functions: {e}")
    RAG_AVAILABLE = False

# Import CV generation functions
from generate_cv_from_rag_results import (
    setup_logger,
    aggregate_rag_results,
    build_context_string,
    build_bullet_points_string,
    fill_cv_section
)

# Import query functions
from query_bullet_points_with_rag import query_all_tables_for_bullet_point

# Configuration
CV_GENERATION_CONFIG_PATH = "cv_generation_config.json"
EXAMPLE_CV_PATH = "ai_ml_engineer_cv copy.json"
OUTPUT_DIR = "generated_cvs"
LOG_DIR = "logs"
PROCESSED_OFFERS_LOG = os.path.join(LOG_DIR, "processed_offers.json")
os.makedirs(OUTPUT_DIR, exist_ok=True)
os.makedirs(LOG_DIR, exist_ok=True)

def load_processed_offers() -> Dict[str, Dict[str, Any]]:
    """Load the set of processed offer IDs from the log file"""
    if os.path.exists(PROCESSED_OFFERS_LOG):
        try:
            with open(PROCESSED_OFFERS_LOG, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            print(f"[WARNING] Failed to load processed offers log: {e}")
            return {}
    return {}

def get_top_rag_score(all_results: Dict[str, Dict[str, List[Dict[str, Any]]]]) -> float:
    """Find the highest RAG score across all bullet points and all tables"""
    max_score = float('-inf')
    
    for bullet_point, tables_results in all_results.items():
        for table_name, results_list in tables_results.items():
            if results_list:
                # Get the highest score from this table's results
                table_max = max(result.get('score', float('-inf')) for result in results_list)
                max_score = max(max_score, table_max)
    
    return max_score if max_score != float('-inf') else 0.0

def save_processed_offer(offer_id: str, offer_filename: str, output_file: Optional[str], logger: logging.Logger, skipped: bool = False, skip_reason: Optional[str] = None):
    """Save a processed offer ID to the log file"""
    processed_offers = load_processed_offers()
    
    processed_offers[offer_id] = {
        "offer_id": offer_id,
        "offer_filename": offer_filename,
        "output_file": output_file,
        "processed_at": datetime.now().isoformat(),
        "processed_date": datetime.now().strftime('%Y-%m-%d'),
        "skipped": skipped,
        "skip_reason": skip_reason
    }
    
    try:
        with open(PROCESSED_OFFERS_LOG, 'w', encoding='utf-8') as f:
            json.dump(processed_offers, f, indent=2, ensure_ascii=False)
        logger.debug(f"Saved processed offer {offer_id} to log")
    except Exception as e:
        logger.error(f"Failed to save processed offer to log: {e}")

def summarize_offer_as_bullet_points(offer: Dict[str, Any], llm_model, logger: logging.Logger) -> List[str]:
    """Extract bullet points from offer description"""
    description = offer.get('description') or offer.get('analysis') or ''
    if not description:
        logger.warning(f"Offer {offer.get('offer_id', 'unknown')} has no description")
        return []
    
    prompt = f"""Extract the key requirements and responsibilities from this job offer description as bullet points.
Return ONLY a JSON array of strings, no other text. Each string should be a concise bullet point.

Job Offer Description:
{description[:2000]}

Return format: ["bullet point 1", "bullet point 2", ...]"""
    
    try:
        if hasattr(llm_model, 'generate_text'):
            response = llm_model.generate_text(prompt, temperature=0.3)
        elif hasattr(llm_model, 'invoke'):
            response = llm_model.invoke(prompt).content
        else:
            response = str(llm_model(prompt))
        
        # Clean response
        response = response.strip()
        if response.startswith('```'):
            lines = response.split('\n')
            response = '\n'.join(lines[1:-1]) if len(lines) > 2 else response
            if response.startswith('json'):
                response = response[4:].strip()
        
        # Parse JSON
        bullet_points = json.loads(response)
        if isinstance(bullet_points, list):
            return [str(bp).strip() for bp in bullet_points if bp]
        return []
    except Exception as e:
        logger.error(f"Failed to extract bullet points: {e}")
        # Fallback: split description into sentences
        import re
        sentences = re.split(r'[.!?]\s+', description)
        return [s.strip() for s in sentences[:10] if len(s.strip()) > 20]

def process_offer(
    offer: Dict[str, Any],
    sql_db: SummaryDatabase,
    llm_model,
    config: Dict[str, Any],
    example_cv: Dict[str, Any],
    logger: logging.Logger
) -> Optional[str]:
    """Process a single offer: generate bullet points, query RAG, generate CV"""
    
    offer_id = offer.get('offer_id', 'unknown')
    offer_filename = offer.get('filename', 'unknown')
    
    logger.info("=" * 80)
    logger.info(f"PROCESSING OFFER: {offer_filename}")
    logger.info(f"Offer ID: {offer_id}")
    logger.info("=" * 80)
    
    # Step 1: Generate bullet points
    logger.info("\n[Step 1] Generating bullet points from offer description...")
    bullet_points = summarize_offer_as_bullet_points(offer, llm_model, logger)
    if not bullet_points:
        logger.warning(f"No bullet points generated for offer {offer_id}, skipping")
        return None
    
    logger.info(f"[OK] Generated {len(bullet_points)} bullet points")
    
    # Step 2: Query RAG for each bullet point
    logger.info("\n[Step 2] Querying RAG for each bullet point...")
    all_results = {}
    for i, bullet_point in enumerate(bullet_points, 1):
        logger.info(f"  [{i}/{len(bullet_points)}] Querying: {bullet_point[:60]}...")
        results = query_all_tables_for_bullet_point(
            bullet_point=bullet_point,
            sql_db=sql_db,
            logger=logger,
            top_k=5
        )
        all_results[bullet_point] = results
    
    logger.info(f"[OK] RAG queries complete for {len(bullet_points)} bullet points")
    
    # Step 2.5: Check top RAG score
    top_score = get_top_rag_score(all_results)
    logger.info(f"\n[Step 2.5] Checking top RAG score...")
    logger.info(f"Top RAG score: {top_score:.4f}")
    
    if top_score <= 0:
        logger.warning(f"Top RAG score ({top_score:.4f}) is <= 0. Skipping CV generation but marking as processed.")
        # Mark as processed even though we're skipping CV generation
        save_processed_offer(offer_id, offer_filename, None, logger, skipped=True, skip_reason=f"Top RAG score <= 0: {top_score:.4f}")
        return None
    
    # Step 3: Prepare RAG data structure
    rag_data = {
        "bullet_points_file": f"bullet_points_{offer_id}.json",
        "offer_id": offer_id,
        "offer_filename": offer_filename,
        "timestamp": datetime.now().isoformat(),
        "total_bullet_points": len(bullet_points),
        "rag_engine": "IBM Webinar RAG (rag_core.py)",
        "results": all_results
    }
    
    # Step 4: Generate CV from RAG results
    logger.info("\n[Step 3] Generating CV from RAG results...")
    
    # Aggregate RAG results
    aggregated_results = aggregate_rag_results(rag_data, logger)
    
    # Build context strings
    contexts = build_context_string(aggregated_results, logger)
    
    # Build bullet points string
    bullet_points_str = build_bullet_points_string(rag_data)
    
    # Get offer info
    offer_info = {
        "offer_id": offer_id,
        "offer_filename": offer_filename
    }
    
    # Generate CV sections
    generated_cv = {}
    sections = config.get("sections", {})
    
    for section_name, section_config in sections.items():
        section_data = fill_cv_section(
            section_name,
            section_config,
            example_cv,
            contexts,
            bullet_points_str,
            offer_info,
            llm_model,
            logger
        )
        
        if section_data is not None:
            generated_cv[section_name] = section_data
    
    # Step 5: Save CV
    logger.info("\n[Step 4] Saving generated CV...")
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    output_file = os.path.join(OUTPUT_DIR, f"generated_cv_{offer_id[:8]}_{timestamp}.json")
    
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(generated_cv, f, indent=2, ensure_ascii=False)
    
    logger.info(f"[OK] Generated CV saved to: {output_file}")
    
    # Save to processed offers log
    save_processed_offer(offer_id, offer_filename, output_file, logger, skipped=False)
    
    logger.info("=" * 80)
    
    return output_file

def main():
    """Main execution function"""
    log_file = os.path.join(LOG_DIR, f"batch_cv_generation_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log")
    logger = setup_logger(log_file)
    
    logger.info("=" * 80)
    logger.info("BATCH CV GENERATION FOR ALL OFFERS (NEWEST TO OLDEST)")
    logger.info("=" * 80)
    
    # Step 1: Load database
    logger.info("\n[Step 1] Loading database...")
    logger.info(f"Using database from config: {SQL_DB_PATH}")
    sql_db = SummaryDatabase(SQL_DB_PATH)
    logger.info("[OK] Database loaded")
    
    # Step 2: Load processed offers log
    logger.info("\n[Step 2] Loading processed offers log...")
    processed_offers = load_processed_offers()
    logger.info(f"[OK] Found {len(processed_offers)} already processed offers in log")
    
    # Step 3: Get all offers (newest first - already sorted by created_at DESC)
    logger.info("\n[Step 3] Getting all offers from database...")
    all_offers = sql_db.get_offers()  # Already sorted by created_at DESC
    
    # Apply YAML config filters
    from database_config_loader import apply_offers_filter
    all_offers = apply_offers_filter(all_offers)
    
    logger.info(f"[OK] Found {len(all_offers)} offers in database (after filtering)")
    
    if len(all_offers) == 0:
        logger.error("No offers found in database!")
        sql_db.close()
        return
    
    # Filter out already processed offers
    unprocessed_offers = []
    for offer in all_offers:
        offer_id = offer.get('offer_id')
        if offer_id and offer_id not in processed_offers:
            unprocessed_offers.append(offer)
        else:
            logger.debug(f"Skipping already processed offer: {offer.get('filename', 'unknown')} (ID: {offer_id[:8] if offer_id else 'N/A'}...)")
    
    logger.info(f"[OK] Found {len(unprocessed_offers)} unprocessed offers (skipping {len(all_offers) - len(unprocessed_offers)} already processed)")
    
    if len(unprocessed_offers) == 0:
        logger.info("All offers have already been processed!")
        sql_db.close()
        return
    
    # Show first few unprocessed offers
    logger.info("\nFirst 5 unprocessed offers (newest first):")
    for i, offer in enumerate(unprocessed_offers[:5], 1):
        logger.info(f"  {i}. {offer.get('filename', 'unknown')} (ID: {offer.get('offer_id', 'N/A')[:8]}...)")
    
    # Step 4: Load CV generation config
    logger.info("\n[Step 4] Loading CV generation config...")
    with open(CV_GENERATION_CONFIG_PATH, 'r', encoding='utf-8') as f:
        config = json.load(f)
    logger.info("[OK] Config loaded")
    
    # Step 5: Load example CV
    logger.info("\n[Step 5] Loading example CV...")
    with open(EXAMPLE_CV_PATH, 'r', encoding='utf-8') as f:
        example_cv = json.load(f)
    logger.info("[OK] Example CV loaded")
    
    # Step 6: Initialize LLM
    logger.info("\n[Step 6] Initializing LLM...")
    llm_model = None
    if GEMINI_AVAILABLE:
        try:
            llm_model = get_gemini_client()
            logger.info("[OK] Using Gemini")
        except Exception as e:
            logger.warning(f"Failed to initialize Gemini: {e}")
    
    if not llm_model:
        try:
            llm_model = ChatOllama(model="llama3.2:3b", temperature=0.1)
            logger.info("[OK] Using Ollama (llama3.2:3b)")
        except Exception as e:
            logger.error(f"Failed to initialize Ollama: {e}")
            logger.error("Cannot proceed without LLM")
            sql_db.close()
            return
    
    # Step 7: Process each unprocessed offer
    logger.info("\n" + "=" * 80)
    logger.info(f"PROCESSING {len(unprocessed_offers)} UNPROCESSED OFFERS (newest to oldest)")
    logger.info("=" * 80)
    
    successful = 0
    failed = 0
    skipped = 0
    
    for i, offer in enumerate(unprocessed_offers, 1):
        offer_id = offer.get('offer_id', 'unknown')
        offer_filename = offer.get('filename', 'unknown')
        
        logger.info(f"\n\n{'#' * 80}")
        logger.info(f"PROCESSING OFFER {i}/{len(unprocessed_offers)}")
        logger.info(f"{'#' * 80}")
        
        try:
            output_file = process_offer(
                offer,
                sql_db,
                llm_model,
                config,
                example_cv,
                logger
            )
            
            if output_file:
                successful += 1
                logger.info(f"✓ Successfully generated CV for offer {i}/{len(unprocessed_offers)}")
            else:
                skipped += 1
                logger.warning(f"⚠ Skipped offer {i}/{len(unprocessed_offers)} (already marked as processed)")
                
        except Exception as e:
            failed += 1
            logger.error(f"✗ Failed to process offer {i}/{len(unprocessed_offers)}: {e}")
            import traceback
            logger.error(traceback.format_exc())
            continue
    
    # Final summary
    logger.info("\n" + "=" * 80)
    logger.info("BATCH CV GENERATION COMPLETE!")
    logger.info("=" * 80)
    logger.info(f"Total offers in database: {len(all_offers)}")
    logger.info(f"Already processed: {len(all_offers) - len(unprocessed_offers)}")
    logger.info(f"Unprocessed offers: {len(unprocessed_offers)}")
    logger.info(f"Successfully generated: {successful}")
    logger.info(f"Skipped: {skipped}")
    logger.info(f"Failed: {failed}")
    logger.info(f"Processed offers log: {PROCESSED_OFFERS_LOG}")
    logger.info(f"Log file: {log_file}")
    logger.info("=" * 80)
    
    sql_db.close()

if __name__ == "__main__":
    main()
