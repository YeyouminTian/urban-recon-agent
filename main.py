"""Main entry point for Urban Recon Agent."""

import asyncio
import csv
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Any, List

try:
    from tqdm.asyncio import tqdm as async_tqdm
    from tqdm import tqdm
    USE_TQDM = True
except ImportError:
    USE_TQDM = False

from agent.classifier import classify_and_generate_queries
from agent.poi_reader import read_poi_file, read_all_csv_blocks
from agent.priority import process_queries
from agent.searcher.baidu_qianfan import BaiduQianfanSearcher
from agent.synthesizer import synthesize_report
from utils.config_loader import load_config
from utils.llm_client import LLMClient
from utils.logger_setup import setup_logger
from utils.rate_limiter import RateLimiter


async def process_single_block(
    block_data: Dict[str, Any],
    config: Dict[str, Any],
    intermediate_dir: Path,
    block_index: int,
    total_blocks: int,
    overall_pbar: Any = None
) -> Dict[str, Any]:
    """
    Process a single block through all stages.
    
    Args:
        block_data: Dictionary with 'block_id' and 'pois' keys
        config: Configuration dictionary
        intermediate_dir: Directory for intermediate results
        block_index: Current block index (0-based)
        total_blocks: Total number of blocks
        overall_pbar: Overall progress bar (optional)
    
    Returns:
        Final report dictionary for this block
    """
    logger = setup_logger()
    block_id = block_data["block_id"]
    pois = block_data["pois"]
    
    # Setup block-specific paths
    block_classification_path = intermediate_dir / f"block_{block_id}_classification.json"
    block_search_results_path = intermediate_dir / f"block_{block_id}_search_results.json"
    block_output_path = intermediate_dir / f"block_{block_id}_final_report.json"
    
    logger.info(f"[Block {block_id}] Processing {len(pois)} POIs ({block_index + 1}/{total_blocks})")
    
    # ========== Stage 1: Classification ==========
    auto_resume = config["agent"].get("auto_resume", False)
    classification_result = None
    
    if block_classification_path.exists():
        if auto_resume:
            logger.info(f"[Block {block_id}] Auto-resume: Loading existing classification")
            with open(block_classification_path, "r", encoding="utf-8") as f:
                classification_result = json.load(f)
        else:
            # For batch processing, auto-resume by default
            with open(block_classification_path, "r", encoding="utf-8") as f:
                classification_result = json.load(f)
        
        # Validate loaded classification result and add missing fields
        if "search_queries" not in classification_result:
            logger.warning(f"[Block {block_id}] Loaded classification missing 'search_queries', adding empty list")
            classification_result["search_queries"] = []
        if "geo_anchor_pois" not in classification_result:
            logger.warning(f"[Block {block_id}] Loaded classification missing 'geo_anchor_pois', adding empty list")
            classification_result["geo_anchor_pois"] = []
        if "classification" not in classification_result:
            logger.warning(f"[Block {block_id}] Loaded classification missing 'classification', adding empty dict")
            classification_result["classification"] = {}
    
    if classification_result is None:
        llm_config = config["llm"]
        classification_client = LLMClient(
            api_key=llm_config["api_key"],
            base_url=llm_config["base_url"],
            model=llm_config["classification_model"]
        )
        
        prompt_path = Path("prompts/classification_prompt.txt")
        
        classification_result = await classify_and_generate_queries(
            pois=pois,
            llm_client=classification_client,
            system_prompt_path=prompt_path
        )
        
        with open(block_classification_path, "w", encoding="utf-8") as f:
            json.dump(classification_result, f, ensure_ascii=False, indent=2)
    
    # ========== Process Queries ==========
    # Get search queries (should be provided by classifier, but handle missing case)
    all_queries = classification_result.get("search_queries", [])
    if not isinstance(all_queries, list):
        logger.warning(f"[Block {block_id}] search_queries is not a list, converting...")
        all_queries = []
    
    # Process queries
    processed_queries = process_queries(
        queries=all_queries,
        max_count=config["agent"]["max_search_count"]
    )
    
    if len(processed_queries) == 0:
        logger.warning(f"[Block {block_id}] No search queries to execute. Skipping search stage.")
    
    # ========== Stage 2: Search Execution ==========
    existing_results = {}
    completed_query_set = set()
    
    if block_search_results_path.exists():
        try:
            with open(block_search_results_path, "r", encoding="utf-8") as f:
                existing_results_list = json.load(f)
                for result in existing_results_list:
                    query = result.get("query_info", {}).get("query", "")
                    if query:
                        existing_results[query] = result
                        completed_query_set.add(query)
            search_results = list(existing_results.values())
        except Exception as e:
            logger.warning(f"[Block {block_id}] Failed to load existing results: {e}")
            search_results = []
            completed_query_set = set()
    else:
        search_results = []
        completed_query_set = set()
    
    remaining_queries = [
        q for q in processed_queries
        if q.get("query", "") not in completed_query_set
    ]
    
    if remaining_queries:
        search_config = config["search"]
        searcher = BaiduQianfanSearcher(
            api_key=search_config["api_key"],
            api_url=search_config["api_url"],
            recency_filter=search_config.get("recency_filter", "year"),
            top_k=search_config.get("top_k", 10)
        )
        
        concurrency = min(config["agent"].get("concurrency", 3), 3)
        semaphore = asyncio.Semaphore(concurrency)
        rate_limiter = RateLimiter(qps=3.0)
        
        async def execute_search(query_item: Dict[str, Any]) -> Dict[str, Any]:
            async with semaphore:
                await rate_limiter.acquire()
                try:
                    result = await searcher.search(query_item["query"])
                    return {
                        "query_info": query_item,
                        "response": result,
                        "status": "success",
                        "timestamp": datetime.now(timezone.utc).isoformat()
                    }
                except Exception as e:
                    logger.warning(f"[Block {block_id}] Search failed for query '{query_item['query']}': {e}")
                    return {
                        "query_info": query_item,
                        "response": None,
                        "status": "failed",
                        "error": str(e),
                        "timestamp": datetime.now(timezone.utc).isoformat()
                    }
        
        tasks = [execute_search(q) for q in remaining_queries]
        
        for coro in asyncio.as_completed(tasks):
            result = await coro
            search_results.append(result)
        
        # Save search results
        with open(block_search_results_path, "w", encoding="utf-8") as f:
            json.dump(search_results, f, ensure_ascii=False, indent=2)
    
    succeeded = sum(1 for r in search_results if r.get("status") == "success")
    failed = sum(1 for r in search_results if r.get("status") == "failed")
    
    # ========== Stage 3: Synthesis ==========
    llm_config = config["llm"]
    synthesis_client = LLMClient(
        api_key=llm_config["api_key"],
        base_url=llm_config["base_url"],
        model=llm_config["synthesis_model"]
    )
    
    prompt_path = Path("prompts/synthesis_prompt.txt")
    
    report = await synthesize_report(
        classification_result=classification_result,
        search_results=search_results,
        llm_client=synthesis_client,
        system_prompt_path=prompt_path
    )
    
    synthesis_usage = report.get("usage", {})
    synthesis_tokens = synthesis_usage.get("total_tokens", 0)
    
    # ========== Generate Final Report ==========
    final_report = {
        "block_id": block_id,
        "block_profile": report["block_profile"],
        "dynamic_insights": report["dynamic_insights"],
        "search_results": search_results,
        "metadata": {
            "total_pois": len(pois),
            "total_searches_executed": len(processed_queries),
            "total_searches_succeeded": succeeded,
            "total_searches_failed": failed,
            "total_search_tokens_used": 0,  # New web_search API doesn't return usage
            "synthesis_tokens_used": synthesis_tokens,
            "generation_timestamp": datetime.now(timezone.utc).isoformat()
        }
    }
    
    # Save block-specific report
    with open(block_output_path, "w", encoding="utf-8") as f:
        json.dump(final_report, f, ensure_ascii=False, indent=2)
    
    logger.info(f"[Block {block_id}] Completed: {succeeded} searches succeeded, {failed} failed")
    
    if overall_pbar:
        overall_pbar.update(1)
    
    return final_report


async def run_agent(config: Dict[str, Any]) -> None:
    """Run the agent pipeline for all blocks."""
    logger = setup_logger()
    
    # Read all blocks from CSV
    input_path = config["agent"]["input_file_path"]
    block_id_filter = config["agent"].get("block_id")  # Optional filter
    
    logger.info(f"Reading POI file: {input_path}")
    
    # Check if it's a CSV file
    input_file = Path(input_path)
    if input_file.suffix.lower() == '.csv':
        if block_id_filter is not None:
            # Process single block
            block_data = read_poi_file(input_path, block_id=block_id_filter)
            all_blocks = [block_data]
        else:
            # Process all blocks
            all_blocks = read_all_csv_blocks(input_path)
    else:
        # JSON file - single block
        block_data = read_poi_file(input_path, block_id=block_id_filter)
        all_blocks = [block_data]
    
    total_blocks = len(all_blocks)
    logger.info(f"Found {total_blocks} block(s) to process")
    
    # Setup paths
    intermediate_dir = Path(config["agent"]["intermediate_dir"])
    intermediate_dir.mkdir(parents=True, exist_ok=True)
    output_path = Path(config["agent"]["output_file_path"])
    output_path.parent.mkdir(parents=True, exist_ok=True)
    
    # Check for existing reports (resume support)
    auto_resume = config["agent"].get("auto_resume", False)
    existing_reports = {}
    completed_block_ids = set()
    
    for block_data in all_blocks:
        block_id = block_data["block_id"]
        block_output_path = intermediate_dir / f"block_{block_id}_final_report.json"
        
        if block_output_path.exists():
            try:
                with open(block_output_path, "r", encoding="utf-8") as f:
                    existing_report = json.load(f)
                    existing_reports[block_id] = existing_report
                    completed_block_ids.add(block_id)
            except Exception as e:
                logger.warning(f"[Block {block_id}] Failed to load existing report: {e}")
    
    if existing_reports:
        if auto_resume:
            logger.info(f"Auto-resume: Found {len(existing_reports)} completed blocks")
        else:
            response = input(f"Found {len(existing_reports)} completed blocks. "
                            f"Resume from checkpoint? (y/n, default=y): ").strip().lower()
            if response != "" and response != "y":
                logger.info("Starting from scratch (ignoring existing reports)")
                existing_reports = {}
                completed_block_ids = set()
    
    # Filter out already completed blocks
    remaining_blocks = [
        block_data for block_data in all_blocks
        if block_data["block_id"] not in completed_block_ids
    ]
    
    # Process remaining blocks with overall progress bar
    all_reports = list(existing_reports.values())  # Start with existing reports
    new_reports = []
    
    if remaining_blocks:
        total_remaining = len(remaining_blocks)
        total_all = len(all_blocks)
        completed_count = len(completed_block_ids)
        
        if USE_TQDM:
            overall_pbar = tqdm(
                total=total_all,
                initial=completed_count,
                desc="Overall Progress",
                unit="block",
                ncols=100,
                bar_format="{l_bar}{bar}| {n_fmt}/{total_fmt} blocks [{elapsed}<{remaining}, {rate_fmt}]"
            )
        else:
            overall_pbar = None
        
        try:
            for i, block_data in enumerate(remaining_blocks):
                block_id = block_data["block_id"]
                report = await process_single_block(
                    block_data=block_data,
                    config=config,
                    intermediate_dir=intermediate_dir,
                    block_index=completed_count + i,
                    total_blocks=total_all,
                    overall_pbar=overall_pbar
                )
                new_reports.append(report)
                all_reports.append(report)
        finally:
            if overall_pbar:
                overall_pbar.close()
        
        logger.info(f"Processed {len(new_reports)} new blocks, {len(existing_reports)} already completed")
    else:
        logger.info(f"All {len(all_blocks)} blocks already completed, skipping processing")
    
    # ========== Generate Summary CSV ==========
    logger.info("=" * 60)
    logger.info("Generating Summary CSV")
    logger.info("=" * 60)
    
    summary_csv_path = output_path.parent / f"{output_path.stem}_summary.csv"
    
    # Sort reports by block_id for consistent CSV ordering
    def get_block_id_key(report):
        block_id = report.get("block_id", "")
        # Try to convert to int for numeric sorting, fallback to string
        try:
            return (0, int(block_id))
        except (ValueError, TypeError):
            return (1, str(block_id))
    
    sorted_reports = sorted(all_reports, key=get_block_id_key)
    
    with open(summary_csv_path, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        
        # Write header
        writer.writerow([
            "Block_ID",
            "Total_POIs",
            "Total_Searches",
            "Searches_Succeeded",
            "Searches_Failed",
            "Synthesis_Tokens",
            "Report_Path",
            "Generation_Timestamp",
            "Summary_JSON"
        ])
        
        # Write data rows
        for report in sorted_reports:
            metadata = report.get("metadata", {})
            
            # Build summary JSON object with block_profile and dynamic_insights
            summary_json = {
                "block_profile": report.get("block_profile", ""),
                "dynamic_insights": report.get("dynamic_insights", "")
            }
            summary_json_str = json.dumps(summary_json, ensure_ascii=False)
            
            writer.writerow([
                report.get("block_id", ""),
                metadata.get("total_pois", 0),
                metadata.get("total_searches_executed", 0),
                metadata.get("total_searches_succeeded", 0),
                metadata.get("total_searches_failed", 0),
                metadata.get("synthesis_tokens_used", 0),
                str(intermediate_dir / f"block_{report.get('block_id', '')}_final_report.json"),
                metadata.get("generation_timestamp", ""),
                summary_json_str
            ])
    
    logger.info(f"Summary CSV saved to: {summary_csv_path}")
    
    # ========== Generate Combined JSON Report ==========
    combined_report = {
        "total_blocks": total_blocks,
        "blocks": all_reports,
        "summary": {
            "total_pois": sum(r.get("metadata", {}).get("total_pois", 0) for r in all_reports),
            "total_searches": sum(r.get("metadata", {}).get("total_searches_executed", 0) for r in all_reports),
            "total_succeeded": sum(r.get("metadata", {}).get("total_searches_succeeded", 0) for r in all_reports),
            "total_failed": sum(r.get("metadata", {}).get("total_searches_failed", 0) for r in all_reports),
            "total_synthesis_tokens": sum(r.get("metadata", {}).get("synthesis_tokens_used", 0) for r in all_reports),
            "generation_timestamp": datetime.now(timezone.utc).isoformat()
        }
    }
    
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(combined_report, f, ensure_ascii=False, indent=2)
    
    logger.info("=" * 60)
    logger.info(f"Combined report saved to: {output_path}")
    logger.info(f"Summary CSV saved to: {summary_csv_path}")
    logger.info("=" * 60)


def main():
    """Main entry point."""
    try:
        config = load_config()
        asyncio.run(run_agent(config))
    except KeyboardInterrupt:
        print("\n\nInterrupted by user. Progress has been saved. You can resume by running again.")
    except Exception as e:
        print(f"Error: {e}")
        raise


if __name__ == "__main__":
    main()
