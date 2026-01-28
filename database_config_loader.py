"""
Database Configuration Loader

This module provides utilities to load database configuration from a YAML file.
All CV generation scripts should use this module to get database paths and filters.
"""

import os
import yaml
import fnmatch
from pathlib import Path
from typing import Dict, Any, Optional, List

# Default configuration file path
DEFAULT_CONFIG_FILE = "database_config.yaml"

# Default database paths (fallback if config file doesn't exist)
DEFAULT_SQL_DB_PATH = "rag_summaries.db"
DEFAULT_VECTOR_DB_PATH = "chroma_db"
DEFAULT_SUMMARIES_VECTOR_DB_PATH = "chroma_db"


def load_database_config(config_file: Optional[str] = None) -> Dict[str, Any]:
    """
    Load database configuration from YAML file.
    
    Args:
        config_file: Path to the YAML config file. If None, uses DEFAULT_CONFIG_FILE.
        
    Returns:
        Dictionary containing database configuration:
        - sql_db_path: Path to SQLite database
        - vector_db_path: Path to vector database (optional)
        - summaries_vector_db_path: Path to summaries vector database (optional)
        - filters: Dictionary of filter configurations for each table
    """
    if config_file is None:
        config_file = DEFAULT_CONFIG_FILE
    
    config_path = Path(config_file)
    
    # If config file doesn't exist, return defaults
    if not config_path.exists():
        print(f"[WARNING] Database config file '{config_file}' not found. Using defaults.")
        return {
            "sql_db_path": DEFAULT_SQL_DB_PATH,
            "vector_db_path": DEFAULT_VECTOR_DB_PATH,
            "summaries_vector_db_path": DEFAULT_SUMMARIES_VECTOR_DB_PATH,
            "filters": {}
        }
    
    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            config = yaml.safe_load(f)
        
        # Extract database configuration
        db_config = config.get("database", {})
        
        # Extract filters
        filters = db_config.get("filters", {})
        
        return {
            "sql_db_path": db_config.get("sql_db_path", DEFAULT_SQL_DB_PATH),
            "vector_db_path": db_config.get("vector_db_path", DEFAULT_VECTOR_DB_PATH),
            "summaries_vector_db_path": db_config.get("summaries_vector_db_path", DEFAULT_SUMMARIES_VECTOR_DB_PATH),
            "experiences_vector_db_path": db_config.get("experiences_vector_db_path", "chroma_db_experiences"),
            "offers_vector_db_path": db_config.get("offers_vector_db_path", "chroma_db_job_offers"),
            "filters": filters
        }
    except Exception as e:
        print(f"[ERROR] Failed to load database config from '{config_file}': {e}")
        print(f"[INFO] Using default database paths.")
        return {
            "sql_db_path": DEFAULT_SQL_DB_PATH,
            "vector_db_path": DEFAULT_VECTOR_DB_PATH,
            "summaries_vector_db_path": DEFAULT_SUMMARIES_VECTOR_DB_PATH,
            "filters": {}
        }


def get_sql_db_path(config_file: Optional[str] = None) -> str:
    """
    Get the SQL database path from configuration.
    
    Args:
        config_file: Path to the YAML config file. If None, uses DEFAULT_CONFIG_FILE.
        
    Returns:
        Path to the SQLite database file.
    """
    config = load_database_config(config_file)
    return config["sql_db_path"]


def get_vector_db_path(config_file: Optional[str] = None) -> str:
    """
    Get the vector database path from configuration.
    
    Args:
        config_file: Path to the YAML config file. If None, uses DEFAULT_CONFIG_FILE.
        
    Returns:
        Path to the vector database directory.
    """
    config = load_database_config(config_file)
    return config["vector_db_path"]


def get_summaries_vector_db_path(config_file: Optional[str] = None) -> str:
    """
    Get the summaries vector database path from configuration.
    
    Args:
        config_file: Path to the YAML config file. If None, uses DEFAULT_CONFIG_FILE.
        
    Returns:
        Path to the summaries vector database directory.
    """
    config = load_database_config(config_file)
    return config["summaries_vector_db_path"]


def get_experiences_vector_db_path(config_file: Optional[str] = None) -> str:
    """
    Get the experiences vector database path from configuration.
    
    Args:
        config_file: Path to the YAML config file. If None, uses DEFAULT_CONFIG_FILE.
        
    Returns:
        Path to the experiences vector database directory.
    """
    config = load_database_config(config_file)
    return config.get("experiences_vector_db_path", "chroma_db_experiences")


def get_offers_vector_db_path(config_file: Optional[str] = None) -> str:
    """
    Get the offers vector database path from configuration.
    
    Args:
        config_file: Path to the YAML config file. If None, uses DEFAULT_CONFIG_FILE.
        
    Returns:
        Path to the offers vector database directory.
    """
    config = load_database_config(config_file)
    return config.get("offers_vector_db_path", "chroma_db_job_offers")


def get_database_filters(config_file: Optional[str] = None) -> Dict[str, Any]:
    """
    Get database filters from configuration.
    
    Args:
        config_file: Path to the YAML config file. If None, uses DEFAULT_CONFIG_FILE.
        
    Returns:
        Dictionary containing filter configurations for each table.
    """
    config = load_database_config(config_file)
    return config.get("filters", {})


def apply_summaries_filter(
    summaries: List[Dict[str, Any]],
    filters: Optional[Dict[str, Any]] = None,
    config_file: Optional[str] = None
) -> List[Dict[str, Any]]:
    """
    Apply filters to a list of summaries.
    
    Args:
        summaries: List of summary dictionaries
        filters: Optional filter dictionary (if None, loads from config)
        config_file: Path to config file (if filters is None)
        
    Returns:
        Filtered list of summaries
    """
    if filters is None:
        all_filters = get_database_filters(config_file)
        filters = all_filters.get("summaries", {})
    
    if not filters:
        return summaries
    
    filtered = []
    
    for summary in summaries:
        # Filter by summary_ids (highest priority - if specified, only these are included)
        summary_ids = filters.get("summary_ids")
        if summary_ids is not None and len(summary_ids) > 0:
            if summary.get("summary_id") not in summary_ids:
                continue
        
        # Filter by exclude_summary_ids
        exclude_summary_ids = filters.get("exclude_summary_ids")
        if exclude_summary_ids is not None and len(exclude_summary_ids) > 0:
            if summary.get("summary_id") in exclude_summary_ids:
                continue
        
        # Filter by doc_ids
        doc_ids = filters.get("doc_ids")
        if doc_ids is not None and len(doc_ids) > 0:
            if summary.get("doc_id") not in doc_ids:
                continue
        
        # Filter by exclude_doc_ids
        exclude_doc_ids = filters.get("exclude_doc_ids")
        if exclude_doc_ids is not None and len(exclude_doc_ids) > 0:
            if summary.get("doc_id") in exclude_doc_ids:
                continue
        
        # Filter by filename patterns
        filename_patterns = filters.get("filename_patterns")
        if filename_patterns is not None and len(filename_patterns) > 0:
            filename = summary.get("filename", "")
            if not any(fnmatch.fnmatch(filename, pattern) for pattern in filename_patterns):
                continue
        
        # Filter by content_types
        content_types = filters.get("content_types")
        if content_types is not None and len(content_types) > 0:
            if summary.get("content_type") not in content_types:
                continue
        
        # Filter by page_numbers
        page_numbers = filters.get("page_numbers")
        if page_numbers is not None and len(page_numbers) > 0:
            page_num = summary.get("page_number")
            if page_num is None:
                continue
            # Check if page_num matches any in the list or is in any range
            matches = False
            for item in page_numbers:
                if isinstance(item, dict):
                    # Range: {"min": 1, "max": 10}
                    min_page = item.get("min", 0)
                    max_page = item.get("max", float('inf'))
                    if min_page <= page_num <= max_page:
                        matches = True
                        break
                elif isinstance(item, (int, float)):
                    # Single page number
                    if page_num == item:
                        matches = True
                        break
            if not matches:
                continue
        
        filtered.append(summary)
    
    return filtered


def apply_experiences_filter(
    experiences: List[Dict[str, Any]],
    filters: Optional[Dict[str, Any]] = None,
    config_file: Optional[str] = None
) -> List[Dict[str, Any]]:
    """
    Apply filters to a list of experiences.
    
    Args:
        experiences: List of experience dictionaries
        filters: Optional filter dictionary (if None, loads from config)
        config_file: Path to config file (if filters is None)
        
    Returns:
        Filtered list of experiences
    """
    if filters is None:
        all_filters = get_database_filters(config_file)
        filters = all_filters.get("experiences", {})
    
    if not filters:
        return experiences
    
    filtered = []
    
    for exp in experiences:
        # Filter by experience_ids (highest priority - if specified, only these are included)
        experience_ids = filters.get("experience_ids")
        if experience_ids is not None and len(experience_ids) > 0:
            if exp.get("experience_id") not in experience_ids:
                continue
        
        # Filter by exclude_experience_ids
        exclude_ids = filters.get("exclude_experience_ids")
        if exclude_ids is not None and len(exclude_ids) > 0:
            if exp.get("experience_id") in exclude_ids:
                continue
        
        # Filter by experience_types
        experience_types = filters.get("experience_types")
        if experience_types is not None and len(experience_types) > 0:
            if exp.get("experience_type") not in experience_types:
                continue
        
        # Filter by organizations
        organizations = filters.get("organizations")
        if organizations is not None and len(organizations) > 0:
            if exp.get("organization") not in organizations:
                continue
        
        # Filter by organization_patterns
        org_patterns = filters.get("organization_patterns")
        if org_patterns is not None and len(org_patterns) > 0:
            org = exp.get("organization", "")
            if not any(fnmatch.fnmatch(org, pattern) for pattern in org_patterns):
                continue
        
        # Filter by date ranges
        start_date = exp.get("start_date")
        end_date = exp.get("end_date")
        
        start_date_min = filters.get("start_date_min")
        start_date_max = filters.get("start_date_max")
        end_date_min = filters.get("end_date_min")
        end_date_max = filters.get("end_date_max")
        
        # Check if experience overlaps with date range
        if start_date_min or start_date_max or end_date_min or end_date_max:
            # Simple date comparison (assuming YYYY-MM-DD format)
            if start_date:
                if start_date_min and start_date < start_date_min:
                    continue
                if start_date_max and start_date > start_date_max:
                    continue
            if end_date:
                if end_date_min and end_date < end_date_min:
                    continue
                if end_date_max and end_date > end_date_max:
                    continue
        
        filtered.append(exp)
    
    return filtered


def apply_offers_filter(
    offers: List[Dict[str, Any]],
    filters: Optional[Dict[str, Any]] = None,
    config_file: Optional[str] = None
) -> List[Dict[str, Any]]:
    """
    Apply filters to a list of offers.
    
    Args:
        offers: List of offer dictionaries
        filters: Optional filter dictionary (if None, loads from config)
        config_file: Path to config file (if filters is None)
        
    Returns:
        Filtered list of offers
    """
    if filters is None:
        all_filters = get_database_filters(config_file)
        filters = all_filters.get("offers", {})
    
    if not filters:
        return offers
    
    filtered = []
    
    for offer in offers:
        # Filter by offer_ids (highest priority - if specified, only these are included)
        offer_ids = filters.get("offer_ids")
        if offer_ids is not None and len(offer_ids) > 0:
            if offer.get("offer_id") not in offer_ids:
                continue
        
        # Filter by exclude_offer_ids
        exclude_ids = filters.get("exclude_offer_ids")
        if exclude_ids is not None and len(exclude_ids) > 0:
            if offer.get("offer_id") in exclude_ids:
                continue
        
        # Filter by filename_patterns
        filename_patterns = filters.get("filename_patterns")
        if filename_patterns is not None and len(filename_patterns) > 0:
            filename = offer.get("filename", "")
            if not any(fnmatch.fnmatch(filename, pattern) for pattern in filename_patterns):
                continue
        
        # Filter by date ranges
        created_at = offer.get("created_at")
        if created_at:
            created_after = filters.get("created_after")
            created_before = filters.get("created_before")
            
            if created_after and created_at < created_after:
                continue
            if created_before and created_at > created_before:
                continue
        
        filtered.append(offer)
    
    return filtered


# Convenience variables for backward compatibility
# These will be set when the module is imported
_config = load_database_config()
SQL_DB_PATH = _config["sql_db_path"]
VECTOR_DB_PATH = _config["vector_db_path"]
SUMMARIES_VECTOR_DB_PATH = _config["summaries_vector_db_path"]

