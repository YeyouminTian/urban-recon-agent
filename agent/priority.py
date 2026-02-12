"""Query prioritization, deduplication, and truncation."""

from typing import Dict, List


def deduplicate_queries(queries: List[Dict[str, str]]) -> List[Dict[str, str]]:
    """
    Remove duplicate or highly similar queries.
    
    Args:
        queries: List of query dictionaries with 'query' key
    
    Returns:
        Deduplicated query list
    """
    seen = set()
    unique_queries = []
    
    for query_item in queries:
        query = query_item.get("query", "").strip().lower()
        if query and query not in seen:
            seen.add(query)
            unique_queries.append(query_item)
    
    return unique_queries


def sort_by_priority(queries: List[Dict[str, str]]) -> List[Dict[str, str]]:
    """
    Sort queries by priority (high -> medium -> low).
    
    Args:
        queries: List of query dictionaries with 'priority' key
    
    Returns:
        Sorted query list
    """
    priority_order = {"high": 0, "medium": 1, "low": 2}
    
    def get_priority(query_item: Dict[str, str]) -> int:
        priority = query_item.get("priority", "low").lower()
        return priority_order.get(priority, 2)
    
    return sorted(queries, key=get_priority)


def truncate_queries(queries: List[Dict[str, str]], max_count: int) -> List[Dict[str, str]]:
    """
    Truncate query list to maximum count.
    
    Args:
        queries: List of query dictionaries
        max_count: Maximum number of queries to keep
    
    Returns:
        Truncated query list
    """
    return queries[:max_count]


def process_queries(
    queries: List[Dict[str, str]],
    max_count: int
) -> List[Dict[str, str]]:
    """
    Process queries: deduplicate, sort by priority, and truncate.
    
    Args:
        queries: List of query dictionaries
        max_count: Maximum number of queries to return
    
    Returns:
        Processed query list
    """
    # Step 1: Deduplicate
    queries = deduplicate_queries(queries)
    
    # Step 2: Sort by priority
    queries = sort_by_priority(queries)
    
    # Step 3: Truncate
    queries = truncate_queries(queries, max_count)
    
    return queries
