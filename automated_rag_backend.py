"""
Automated Backend RAG System for CV Generation

This script automates the entire backend RAG workflow:
1. Picks a random offer from the offers table
2. Summarizes the offer description as bullet points
3. For each CV section, queries summaries/experiences matching the bullet points
4. Gets top matching experiences/summaries with full descriptions
5. Gets full documents related to those experiences
6. Fills the JSON CV config with data matching the offer description
"""

import os
import sys
import json
import random
import sqlite3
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

# Import langchain components
from langchain_ollama import OllamaEmbeddings, ChatOllama
from langchain_chroma import Chroma
from langchain_core.documents import Document

# Import Gemini client
try:
    from gemini_client import get_gemini_client
    GEMINI_AVAILABLE = True
except ImportError:
    GEMINI_AVAILABLE = False
    print("[WARNING] Gemini client not available, will use Ollama")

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

# Import RAG functions (optional - may not exist)
try:
    from rag_job_offers_cv_generator import (
        get_relevant_summaries_for_offer,
        get_relevant_experiences_for_offer,
        EXAMPLE_CV_PATH,
    )
    # Override SQL_DB_PATH from imported module with YAML config
    SQL_DB_PATH = get_sql_db_path()
except ImportError:
    print("[WARNING] Could not import RAG functions from rag_job_offers_cv_generator. Some features may be unavailable.")
    EXAMPLE_CV_PATH = None

# Configuration
CV_GENERATION_CONFIG_PATH = "cv_generation_config.json"
OUTPUT_DIR = "generated_cvs"
os.makedirs(OUTPUT_DIR, exist_ok=True)

# Use EXAMPLE_CV_PATH from imported module, or fallback
if 'EXAMPLE_CV_PATH' not in globals():
    EXAMPLE_CV_PATH = os.path.join(os.path.dirname(__file__), "ai_ml_engineer_cv copy.json")

# Setup logging
LOG_DIR = "logs"
os.makedirs(LOG_DIR, exist_ok=True)
LOG_FILE = os.path.join(LOG_DIR, f"automated_rag_backend_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log")

def setup_logger(log_file: str) -> logging.Logger:
    """Setup logger for RAG results"""
    logger = logging.getLogger('automated_rag')
    logger.setLevel(logging.DEBUG)
    
    # Remove existing handlers
    logger.handlers = []
    
    # File handler for detailed logging
    file_handler = logging.FileHandler(log_file, mode='w', encoding='utf-8')
    file_handler.setLevel(logging.DEBUG)
    
    # Console handler for important messages
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.INFO)
    
    # Formatter
    formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s', datefmt='%Y-%m-%d %H:%M:%S')
    file_handler.setFormatter(formatter)
    console_handler.setFormatter(formatter)
    
    logger.addHandler(file_handler)
    logger.addHandler(console_handler)
    
    return logger


def get_random_offer(sql_db: SummaryDatabase, logger: logging.Logger) -> Optional[Dict[str, Any]]:
    """Pick a random offer from the offers table"""
    offers = sql_db.get_offers()
    if not offers:
        logger.error("No offers found in database")
        return None
    
    offer = random.choice(offers)
    logger.info("=" * 80)
    logger.info("SELECTED RANDOM OFFER")
    logger.info("=" * 80)
    logger.info(f"Offer ID: {offer.get('offer_id')}")
    logger.info(f"Filename: {offer.get('filename')}")
    requirement = offer.get('requirement') or ''
    description = offer.get('description') or ''
    analysis = offer.get('analysis') or ''
    logger.info(f"Requirement: {requirement[:200] if requirement else '(empty)'}...")
    logger.info(f"Description: {description[:200] if description else '(empty)'}...")
    logger.info(f"Analysis length: {len(analysis)} characters")
    logger.info("=" * 80)
    return offer


def summarize_offer_as_bullet_points(offer: Dict[str, Any], llm_model, logger: logging.Logger) -> List[str]:
    """Summarize the offer description as bullet points using LLM"""
    description = offer.get('description', '')
    requirement = offer.get('requirement', '')
    analysis = offer.get('analysis', '')
    
    # Combine all offer text
    offer_text = ""
    if requirement:
        offer_text += f"Requirements: {requirement}\n\n"
    if description:
        offer_text += f"Description: {description}\n\n"
    if analysis:
        offer_text += f"Full Analysis: {analysis}\n\n"
    
    if not offer_text.strip():
        logger.warning("No offer text found, returning empty bullet points")
        return []
    
    prompt = f"""Analyze this job offer and extract the key requirements and responsibilities as bullet points.

JOB OFFER:
{offer_text}

TASK: Extract the most important requirements, responsibilities, skills, and qualifications as a list of bullet points. Each bullet point should be concise and specific.

Return ONLY a list of bullet points, one per line, starting with "- ". Do not include any other text, explanations, or formatting."""

    try:
        if hasattr(llm_model, 'generate_text'):
            # Gemini client
            response = llm_model.generate_text(prompt, temperature=0.3)
        elif hasattr(llm_model, 'invoke'):
            # LangChain ChatModel
            response = llm_model.invoke(prompt).content
        else:
            # Fallback: try direct call
            response = str(llm_model(prompt))
        
        # Parse bullet points from response
        bullet_points = []
        for line in response.split('\n'):
            line = line.strip()
            if line.startswith('- ') or line.startswith('• ') or line.startswith('* '):
                bullet_points.append(line.lstrip('- •* ').strip())
            elif line and not line.startswith('#') and len(line) > 10:
                # Also accept lines that look like bullet points without prefix
                bullet_points.append(line)
        
        logger.info("=" * 80)
        logger.info("EXTRACTED BULLET POINTS FROM OFFER")
        logger.info("=" * 80)
        logger.info(f"Total bullet points extracted: {len(bullet_points)}")
        for i, bp in enumerate(bullet_points, 1):
            logger.info(f"[{i}] {bp}")
        logger.info("=" * 80)
        
        return bullet_points[:20]  # Limit to top 20 bullet points
        
    except Exception as e:
        logger.error(f"Failed to generate bullet points: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return []


def query_summaries_for_bullet_points(
    bullet_points: List[str],
    sql_db: SummaryDatabase,
    summaries_vectorstore,
    logger: logging.Logger,
    top_k: int = 5
) -> List[Dict[str, Any]]:
    """Query summaries matching the bullet points"""
    if not bullet_points:
        return []
    
    # Combine bullet points into a query
    query_text = " ".join(bullet_points[:5])  # Use top 5 bullet points for query
    
    logger.info("Querying summaries for bullet points...")
    logger.debug(f"Query: {query_text[:100]}...")
    
    # Use semantic search if vectorstore available
    all_summaries = []
    if summaries_vectorstore:
        try:
            retriever = summaries_vectorstore.as_retriever(search_kwargs={"k": top_k * 2})
            retrieved_docs = retriever.invoke(query_text)
            
            # Extract vector IDs
            vector_ids = []
            for doc in retrieved_docs:
                vector_id = (
                    doc.metadata.get("vector_id") or 
                    doc.metadata.get("id") or
                    (hasattr(doc, 'id') and doc.id) or
                    None
                )
                if vector_id:
                    vector_ids.append(str(vector_id))
            
            if vector_ids:
                summaries = sql_db.get_summaries_by_vector_ids(vector_ids)
                all_summaries.extend(summaries)
        except Exception as e:
            logger.warning(f"Semantic search failed: {e}, using text search")
    
    # Fallback to text search
    if not all_summaries:
        summaries = sql_db.search_summaries(query_text=query_text.strip(), limit=top_k)
        all_summaries.extend(summaries)
        logger.debug(f"Using text-based search (found {len(summaries)} summaries)")
    
    # Filter to text summaries only
    relevant_summaries = []
    for summary in all_summaries:
        # Try both 'summary_text' and 'description' column names
        summary_text = summary.get('summary_text') or summary.get('description') or ''
        if summary.get('content_type') == 'text' and summary_text:
            summary_text_lower = summary_text.lower()
            if not any(indicator in summary_text_lower for indicator in ['no valid summaries', 'processing may have failed']):
                # Ensure summary_text key exists for compatibility
                if 'summary_text' not in summary:
                    summary['summary_text'] = summary_text
                relevant_summaries.append(summary)
    
    # Apply YAML config filters
    from database_config_loader import apply_summaries_filter
    relevant_summaries = apply_summaries_filter(relevant_summaries)
    
    logger.info("=" * 80)
    logger.info("SUMMARIES QUERY RESULTS")
    logger.info("=" * 80)
    logger.info(f"Found {len(relevant_summaries)} relevant summaries (after filtering)")
    for i, summary in enumerate(relevant_summaries, 1):
        logger.info(f"[{i}] Summary ID: {summary.get('summary_id')}")
        logger.info(f"    Filename: {summary.get('filename', 'unknown')}")
        logger.info(f"    Page: {summary.get('page_number', 'N/A')}")
        logger.info(f"    Content Type: {summary.get('content_type', 'N/A')}")
        summary_text = summary.get('summary_text') or summary.get('description') or ''
        logger.info(f"    Preview: {summary_text[:300]}...")
    logger.info("=" * 80)
    return relevant_summaries[:top_k]


def query_experiences_for_bullet_points(
    bullet_points: List[str],
    sql_db: SummaryDatabase,
    logger: logging.Logger,
    top_k: int = 5
) -> List[Dict[str, Any]]:
    """Query experiences matching the bullet points"""
    if not bullet_points:
        return []
    
    # Combine bullet points into search terms
    query_text = " ".join(bullet_points[:5])
    search_terms = query_text.lower().split()
    
    logger.info("Querying experiences for bullet points...")
    logger.debug(f"Search query: {query_text[:100]}...")
    
    cursor = sql_db.conn.cursor()
    
    # Build keyword search query
    conditions = []
    params = []
    for term in search_terms:
        if len(term) > 2:
            conditions.append("""
                (LOWER(description) LIKE ? OR 
                 LOWER(title) LIKE ? OR 
                 LOWER(organization) LIKE ? OR
                 LOWER(skills) LIKE ? OR
                 LOWER(technologies) LIKE ?)
            """)
            term_pattern = f"%{term}%"
            params.extend([term_pattern] * 5)
    
    if not conditions:
        return []
    
    where_clause = " OR ".join(conditions)
    query = f"""
        SELECT experience_id, experience_type, title, organization, location,
               start_date, end_date, description, skills, technologies, metadata
        FROM experiences
        WHERE {where_clause}
        ORDER BY 
            CASE experience_type 
                WHEN 'professional' THEN 1
                WHEN 'academic_project' THEN 2
                WHEN 'education' THEN 3
                ELSE 4
            END,
            start_date DESC NULLS LAST
        LIMIT ?
    """
    params.append(top_k)
    
    cursor.execute(query, params)
    rows = cursor.fetchall()
    
    experiences = []
    for row in rows:
        exp = {
            'experience_id': row[0],
            'experience_type': row[1],
            'title': row[2],
            'organization': row[3],
            'location': row[4],
            'start_date': row[5],
            'end_date': row[6],
            'description': row[7],
            'skills': row[8],
            'technologies': row[9],
            'metadata': row[10]
        }
        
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
    
    # Apply YAML config filters
    from database_config_loader import apply_experiences_filter
    experiences = apply_experiences_filter(experiences)
    
    logger.info("=" * 80)
    logger.info("EXPERIENCES QUERY RESULTS")
    logger.info("=" * 80)
    logger.info(f"Found {len(experiences)} relevant experiences (after filtering)")
    for i, exp in enumerate(experiences, 1):
        logger.info(f"[{i}] Experience ID: {exp.get('experience_id')}")
        logger.info(f"    Title: {exp.get('title', 'N/A')}")
        logger.info(f"    Organization: {exp.get('organization', 'N/A')}")
        logger.info(f"    Type: {exp.get('experience_type', 'N/A')}")
        logger.info(f"    Location: {exp.get('location', 'N/A')}")
        logger.info(f"    Dates: {exp.get('start_date', 'N/A')} - {exp.get('end_date', 'N/A')}")
        logger.info(f"    Description: {exp.get('description', '')[:300]}...")
        if exp.get('skills'):
            skills_str = ', '.join(exp['skills']) if isinstance(exp['skills'], list) else str(exp['skills'])
            logger.info(f"    Skills: {skills_str[:200]}")
        if exp.get('technologies'):
            tech_str = ', '.join(exp['technologies']) if isinstance(exp['technologies'], list) else str(exp['technologies'])
            logger.info(f"    Technologies: {tech_str[:200]}")
    logger.info("=" * 80)
    return experiences


def get_full_documents_for_summaries(
    summaries: List[Dict[str, Any]],
    sql_db: SummaryDatabase,
    logger: logging.Logger
) -> Dict[str, List[Dict[str, Any]]]:
    """Get full document content for summaries"""
    doc_summaries = {}
    
    for summary in summaries:
        doc_id = summary.get('doc_id')
        if not doc_id:
            continue
        
        if doc_id not in doc_summaries:
            doc_summaries[doc_id] = []
        
        # Get all summaries for this document
        doc_summaries_list = sql_db.get_summaries_by_document(doc_id)
        doc_summaries[doc_id].extend(doc_summaries_list)
    
    logger.info("=" * 80)
    logger.info("FULL DOCUMENTS FOR SUMMARIES")
    logger.info("=" * 80)
    logger.info(f"Retrieved full documents for {len(doc_summaries)} document(s)")
    for doc_id, doc_summaries_list in doc_summaries.items():
        logger.info(f"Document {doc_id}: {len(doc_summaries_list)} summaries")
        # Get document info
        doc_info = sql_db.get_document_by_id(doc_id)
        if doc_info:
            logger.info(f"  Filename: {doc_info.get('filename', 'unknown')}")
            logger.info(f"  Filepath: {doc_info.get('filepath', 'unknown')}")
    logger.info("=" * 80)
    return doc_summaries


def get_full_documents_for_experiences(
    experiences: List[Dict[str, Any]],
    sql_db: SummaryDatabase,
    logger: logging.Logger
) -> Dict[str, Any]:
    """Get full document content related to experiences"""
    # Experiences might have metadata linking to documents
    experience_docs = {}
    
    for exp in experiences:
        exp_id = exp.get('experience_id')
        metadata = exp.get('metadata', {})
        
        # Check if experience has linked document IDs
        if isinstance(metadata, dict):
            doc_ids = metadata.get('doc_ids', [])
            if doc_ids:
                for doc_id in doc_ids:
                    if doc_id not in experience_docs:
                        summaries = sql_db.get_summaries_by_document(doc_id)
                        experience_docs[doc_id] = summaries
    
    logger.info("=" * 80)
    logger.info("FULL DOCUMENTS FOR EXPERIENCES")
    logger.info("=" * 80)
    logger.info(f"Retrieved documents for {len(experience_docs)} experience-related document(s)")
    for doc_id, summaries_list in experience_docs.items():
        logger.info(f"Document {doc_id}: {len(summaries_list)} summaries")
        doc_info = sql_db.get_document_by_id(doc_id)
        if doc_info:
            logger.info(f"  Filename: {doc_info.get('filename', 'unknown')}")
    logger.info("=" * 80)
    return experience_docs


def fill_cv_section_with_data(
    section_name: str,
    section_config: Dict[str, Any],
    offer: Dict[str, Any],
    bullet_points: List[str],
    summaries: List[Dict[str, Any]],
    experiences: List[Dict[str, Any]],
    full_docs_summaries: Dict[str, List[Dict[str, Any]]],
    full_docs_experiences: Dict[str, Any],
    example_cv: Dict[str, Any],
    llm_model,
    logger: logging.Logger
) -> Any:
    """Fill a CV section using the config prompt and gathered data"""
    
    if not section_config.get('enabled', True):
        logger.info(f"Section {section_name} is disabled, skipping")
        return None
    
    # Check if section should be copied exactly
    if section_config.get('copy_exact'):
        example_section = example_cv.get(section_name)
        if example_section:
            logger.info(f"Copying section {section_name} exactly from example")
            return example_section
    
    # Get prompt template
    prompt_template = section_config.get('prompt_template', '')
    if not prompt_template:
        logger.warning(f"No prompt template for section {section_name}")
        return None
    
    # Prepare context data
    context_data = {
        'offer_id': offer.get('offer_id'),
        'offer_filename': offer.get('filename'),
        'company_name': offer.get('filename', '').split('_')[0] if offer.get('filename') else 'Company',
        'job_category': offer.get('requirement', '')[:100] if offer.get('requirement') else '',
        'job_title': offer.get('requirement', '').split('.')[0][:50] if offer.get('requirement') else '',
        'context': f"{offer.get('requirement', '')}\n\n{offer.get('description', '')}\n\n{offer.get('analysis', '')[:2000]}",
        'bullet_points': '\n'.join([f"- {bp}" for bp in bullet_points]),
    }
    
    # Prepare summaries context
    summaries_context = ""
    if summaries:
        summaries_context = "RELEVANT SUMMARIES:\n"
        for i, summary in enumerate(summaries[:3], 1):
            summary_text = summary.get('summary_text') or summary.get('description') or ''
            summaries_context += f"\n[{i}] {summary.get('filename', 'unknown')} (page {summary.get('page_number', 'N/A')}):\n"
            summaries_context += f"{summary_text[:500]}\n"
    
    # Add full document content for summaries
    if full_docs_summaries:
        summaries_context += "\n\nFULL DOCUMENT CONTENT FOR SUMMARIES:\n"
        for doc_id, doc_summaries_list in list(full_docs_summaries.items())[:2]:
            summaries_context += f"\nDocument {doc_id}:\n"
            for doc_summary in doc_summaries_list[:5]:  # Limit to 5 summaries per doc
                doc_summary_text = doc_summary.get('summary_text') or doc_summary.get('description') or ''
                summaries_context += f"  Page {doc_summary.get('page_number', 'N/A')}: {doc_summary_text[:300]}\n"
    
    # Prepare experiences context
    experiences_context = ""
    if experiences:
        experiences_context = "RELEVANT EXPERIENCES:\n"
        for i, exp in enumerate(experiences[:3], 1):
            experiences_context += f"\n[{i}] {exp.get('title', 'N/A')} at {exp.get('organization', 'N/A')}:\n"
            experiences_context += f"Description: {exp.get('description', '')[:500]}\n"
            if exp.get('skills'):
                skills_str = ', '.join(exp['skills']) if isinstance(exp['skills'], list) else str(exp['skills'])
                experiences_context += f"Skills: {skills_str[:200]}\n"
            if exp.get('technologies'):
                tech_str = ', '.join(exp['technologies']) if isinstance(exp['technologies'], list) else str(exp['technologies'])
                experiences_context += f"Technologies: {tech_str[:200]}\n"
    
    # Add full document content for experiences
    if full_docs_experiences:
        experiences_context += "\n\nFULL DOCUMENT CONTENT FOR EXPERIENCES:\n"
        for doc_id, doc_summaries_list in list(full_docs_experiences.items())[:2]:
            experiences_context += f"\nDocument {doc_id}:\n"
            for doc_summary in doc_summaries_list[:5]:  # Limit to 5 summaries per doc
                doc_summary_text = doc_summary.get('summary_text') or doc_summary.get('description') or ''
                experiences_context += f"  Page {doc_summary.get('page_number', 'N/A')}: {doc_summary_text[:300]}\n"
    
    # Prepare example JSON
    example_section = example_cv.get(section_name, {})
    example_json = json.dumps(example_section, indent=2, ensure_ascii=False)
    
    # Add emphasis about matching the offer
    matching_instruction = f"""
CRITICAL INSTRUCTION: 
Given this JSON config, fill it considering the data gathered which constitute my experience and make it match the offer description so that I can get the job.

JOB OFFER BULLET POINTS (Key Requirements):
{context_data['bullet_points']}

Your task is to:
1. Use the gathered summaries and experiences to fill the JSON structure
2. Adapt the content to match the offer requirements and bullet points above
3. Emphasize skills, experiences, and knowledge that align with the job offer
4. Make the CV compelling and relevant to get this specific job
5. Use terminology and keywords from the offer description

"""
    
    # Fill prompt template variables
    prompt = matching_instruction + prompt_template.format(
        example_header_json=json.dumps(example_cv.get('header', {}), indent=2, ensure_ascii=False),
        example_profile_json=json.dumps(example_cv.get('profile_summary', {}), indent=2, ensure_ascii=False),
        example_competencies_json=json.dumps(example_cv.get('core_competencies', {}), indent=2, ensure_ascii=False),
        example_experiences_json=json.dumps(example_cv.get('professional_experience', []), indent=2, ensure_ascii=False),
        example_projects_json=json.dumps(example_cv.get('projects', []), indent=2, ensure_ascii=False),
        example_education_json=json.dumps(example_cv.get('education', {}), indent=2, ensure_ascii=False),
        example_references_json=json.dumps(example_cv.get('references', {}), indent=2, ensure_ascii=False),
        example_availability=json.dumps(example_cv.get('availability', ''), ensure_ascii=False),
        **context_data,
        summaries_context=summaries_context,
        experiences_context=experiences_context,
        tools_list=', '.join(bullet_points[:5]),
        skills_list=', '.join(bullet_points[5:10]) if len(bullet_points) > 5 else '',
        tasks_list='\n   - '.join(bullet_points[:10]),
        languages_json=json.dumps(example_cv.get('core_competencies', {}).get('languages', []), ensure_ascii=False),
    )
    
    logger.info(f"Generating section: {section_name}")
    logger.debug(f"Section prompt length: {len(prompt)} characters")
    
    try:
        # Generate section using LLM
        if hasattr(llm_model, 'generate_text'):
            response = llm_model.generate_text(prompt, temperature=0.1)
        elif hasattr(llm_model, 'invoke'):
            response = llm_model.invoke(prompt).content
        else:
            response = str(llm_model(prompt))
        
        # Try to extract JSON from response
        response = response.strip()
        
        # Remove markdown code blocks if present
        if response.startswith('```'):
            lines = response.split('\n')
            response = '\n'.join(lines[1:-1]) if len(lines) > 2 else response
        
        # Parse JSON
        try:
            section_data = json.loads(response)
            logger.info(f"Successfully generated section: {section_name}")
            logger.debug(f"Section data keys: {list(section_data.keys()) if isinstance(section_data, dict) else 'array'}")
            return section_data
        except json.JSONDecodeError:
            # Try to find JSON in response
            import re
            json_match = re.search(r'\{.*\}', response, re.DOTALL)
            if json_match:
                section_data = json.loads(json_match.group())
                logger.info(f"Generated section {section_name} (extracted JSON from response)")
                return section_data
            else:
                logger.warning(f"Could not parse JSON for section {section_name}, using example")
                logger.debug(f"Response preview: {response[:500]}...")
                return example_section
                
    except Exception as e:
        logger.error(f"Failed to generate section {section_name}: {e}")
        import traceback
        logger.error(traceback.format_exc())
        # Fallback to example
        return example_section


def generate_cv_from_config(
    offer: Dict[str, Any],
    bullet_points: List[str],
    summaries: List[Dict[str, Any]],
    experiences: List[Dict[str, Any]],
    full_docs_summaries: Dict[str, List[Dict[str, Any]]],
    full_docs_experiences: Dict[str, Any],
    config: Dict[str, Any],
    example_cv: Dict[str, Any],
    llm_model,
    logger: logging.Logger
) -> Dict[str, Any]:
    """Generate CV by filling each section according to the config"""
    
    generated_cv = {}
    
    sections = config.get('sections', {})
    
    logger.info("=" * 80)
    logger.info("CV GENERATION PROCESS")
    logger.info("=" * 80)
    
    # Process each section in order
    for section_name, section_config in sections.items():
        section_data = fill_cv_section_with_data(
            section_name,
            section_config,
            offer,
            bullet_points,
            summaries,
            experiences,
            full_docs_summaries,
            full_docs_experiences,
            example_cv,
            llm_model,
            logger
        )
        
        if section_data is not None:
            generated_cv[section_name] = section_data
            logger.info(f"Added section '{section_name}' to CV")
    
    logger.info(f"CV generation complete. Generated {len(generated_cv)} sections")
    logger.info("=" * 80)
    
    return generated_cv


def main():
    """Main execution function"""
    # Setup logger first
    logger = setup_logger(LOG_FILE)
    logger.info("=" * 80)
    logger.info("AUTOMATED BACKEND RAG SYSTEM")
    logger.info(f"Log file: {LOG_FILE}")
    logger.info("=" * 80)
    
    # Step 1: Load database
    logger.info("\n[Step 1] Loading database...")
    logger.info(f"Using database from config: {SQL_DB_PATH}")
    sql_db = SummaryDatabase(SQL_DB_PATH)
    logger.info("[OK] Database loaded")
    
    # Step 2: Pick random offer
    logger.info("\n[Step 2] Picking random offer...")
    offer = get_random_offer(sql_db, logger)
    if not offer:
        logger.error("Could not get offer")
        sql_db.close()
        return
    
    # Step 3: Initialize LLM
    logger.info("\n[Step 3] Initializing LLM...")
    llm_model = None
    if GEMINI_AVAILABLE:
        try:
            llm_model = get_gemini_client()
            logger.info("[OK] Gemini client initialized")
        except Exception as e:
            logger.warning(f"Gemini failed: {e}, using Ollama")
    
    if not llm_model:
        try:
            llm_model = ChatOllama(
                model="llama3.2:3b",
                temperature=0.1,
                num_ctx=8192,
            )
            logger.info("[OK] Ollama LLM initialized")
        except Exception as e:
            logger.error(f"Could not initialize LLM: {e}")
            sql_db.close()
            return
    
    # Step 4: Initialize vector stores
    logger.info("\n[Step 4] Initializing vector stores...")
    embeddings = OllamaEmbeddings(model="nomic-embed-text")
    
    summaries_vectorstore = None
    if os.path.exists(SUMMARIES_VECTOR_DB_PATH):
        try:
            summaries_vectorstore = Chroma(
                collection_name="summaries_collection",
                embedding_function=embeddings,
                persist_directory=SUMMARIES_VECTOR_DB_PATH
            )
            logger.info("[OK] Summaries vectorstore loaded")
        except Exception as e:
            logger.warning(f"Could not load summaries vectorstore: {e}")
    
    # Step 5: Summarize offer as bullet points
    logger.info("\n[Step 5] Summarizing offer as bullet points...")
    bullet_points = summarize_offer_as_bullet_points(offer, llm_model, logger)
    if not bullet_points:
        logger.warning("No bullet points generated")
    
    # Save bullet points to a separate file
    bullet_points_output = {
        "offer_id": offer.get('offer_id'),
        "offer_filename": offer.get('filename'),
        "timestamp": datetime.now().isoformat(),
        "bullet_points": bullet_points,
        "offer_description": offer.get('description', ''),
        "offer_requirement": offer.get('requirement', ''),
        "offer_analysis_preview": offer.get('analysis', '')[:1000] if offer.get('analysis') else ''
    }
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    offer_filename = offer.get('filename', 'offer').replace('.txt', '').replace('.pdf', '').replace('.csv', '')
    bullet_points_file = os.path.join(OUTPUT_DIR, f"bullet_points_{offer_filename}_{timestamp}.json")
    
    with open(bullet_points_file, 'w', encoding='utf-8') as f:
        json.dump(bullet_points_output, f, indent=2, ensure_ascii=False)
    
    logger.info(f"[OK] Bullet points saved to: {bullet_points_file}")
    
    # Final Summary
    logger.info("\n" + "=" * 80)
    logger.info("BULLET POINTS GENERATION COMPLETE!")
    logger.info("=" * 80)
    logger.info(f"Offer: {offer.get('filename')}")
    logger.info(f"Offer ID: {offer.get('offer_id')}")
    logger.info(f"Bullet points extracted: {len(bullet_points)}")
    logger.info(f"Bullet points file: {bullet_points_file}")
    logger.info(f"Log file: {LOG_FILE}")
    logger.info("=" * 80)
    logger.info("\nStopping here as requested. Bullet points have been generated and saved.")
    
    sql_db.close()


if __name__ == "__main__":
    main()

