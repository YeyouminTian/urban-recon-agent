"""Configuration loader for YAML and CLI arguments."""

import argparse
import os
from pathlib import Path
from typing import Any, Dict, Optional

import yaml


def load_config(config_path: Optional[Path] = None) -> Dict[str, Any]:
    """
    Load configuration from YAML file and CLI arguments.
    
    CLI arguments override YAML configuration.
    
    Args:
        config_path: Path to config YAML file. If None, looks for config.yaml in current directory.
    
    Returns:
        Merged configuration dictionary
    """
    # Parse CLI arguments first to get config path
    pre_parser = argparse.ArgumentParser(add_help=False)
    pre_parser.add_argument("--config", type=str, help="Path to config YAML file", default="config.yaml")
    pre_args, _ = pre_parser.parse_known_args()
    
    # Use provided config_path or from CLI
    if config_path is None:
        config_path = Path(pre_args.config)
    
    # Load YAML config if exists
    config: Dict[str, Any] = {}
    if config_path.exists():
        with open(config_path, "r", encoding="utf-8") as f:
            config = yaml.safe_load(f) or {}
    
    # Parse CLI arguments
    parser = argparse.ArgumentParser(
        description="Urban Recon Agent - POI classification and search agent"
    )
    
    # LLM configuration
    parser.add_argument("--llm-api-key", type=str, help="LLM API Key")
    parser.add_argument("--llm-base-url", type=str, help="LLM API Base URL")
    parser.add_argument(
        "--llm-classification-model",
        type=str,
        help="LLM model for classification (Stage 1)"
    )
    parser.add_argument(
        "--llm-synthesis-model",
        type=str,
        help="LLM model for synthesis (Stage 3)"
    )
    
    # Search API configuration
    parser.add_argument("--search-api-key", type=str, help="Baidu Qianfan API Key")
    parser.add_argument("--search-api-url", type=str, help="Search API URL")
    parser.add_argument("--search-recency-filter", type=str, help="Search recency filter")
    parser.add_argument("--search-top-k", type=int, help="Search top K results")
    
    # Agent configuration
    parser.add_argument(
        "--max-search-count",
        type=int,
        help="Maximum number of search queries to execute"
    )
    parser.add_argument("--concurrency", type=int, help="Search concurrency limit")
    parser.add_argument("--input-file-path", type=str, help="Input POI file path")
    parser.add_argument("--block-id", type=str, help="Block ID to process (for CSV files)")
    parser.add_argument("--output-file-path", type=str, help="Output report file path")
    parser.add_argument(
        "--intermediate-dir",
        type=str,
        help="Directory for intermediate results"
    )
    parser.add_argument(
        "--auto-resume",
        action="store_true",
        help="Auto-resume from checkpoint without asking"
    )
    parser.add_argument(
        "--config",
        type=str,
        help="Path to config YAML file",
        default="config.yaml"
    )
    
    args = parser.parse_args()
    
    # Override config with CLI arguments
    if args.llm_api_key:
        _set_nested(config, ["llm", "api_key"], args.llm_api_key)
    if args.llm_base_url:
        _set_nested(config, ["llm", "base_url"], args.llm_base_url)
    if args.llm_classification_model:
        _set_nested(config, ["llm", "classification_model"], args.llm_classification_model)
    if args.llm_synthesis_model:
        _set_nested(config, ["llm", "synthesis_model"], args.llm_synthesis_model)
    
    if args.search_api_key:
        _set_nested(config, ["search", "api_key"], args.search_api_key)
    if args.search_api_url:
        _set_nested(config, ["search", "api_url"], args.search_api_url)
    if args.search_recency_filter:
        _set_nested(config, ["search", "recency_filter"], args.search_recency_filter)
    if args.search_top_k:
        _set_nested(config, ["search", "top_k"], args.search_top_k)
    
    if args.max_search_count:
        _set_nested(config, ["agent", "max_search_count"], args.max_search_count)
    if args.concurrency:
        _set_nested(config, ["agent", "concurrency"], args.concurrency)
    if args.input_file_path:
        _set_nested(config, ["agent", "input_file_path"], args.input_file_path)
    if args.block_id:
        _set_nested(config, ["agent", "block_id"], args.block_id)
    if args.output_file_path:
        _set_nested(config, ["agent", "output_file_path"], args.output_file_path)
    if args.intermediate_dir:
        _set_nested(config, ["agent", "intermediate_dir"], args.intermediate_dir)
    if args.auto_resume:
        _set_nested(config, ["agent", "auto_resume"], True)
    
    # Validate required parameters
    _validate_config(config)
    
    return config


def _set_nested(config: Dict[str, Any], path: list, value: Any) -> None:
    """Set nested dictionary value."""
    for key in path[:-1]:
        if key not in config:
            config[key] = {}
        config = config[key]
    config[path[-1]] = value


def _validate_config(config: Dict[str, Any]) -> None:
    """Validate that required configuration parameters are present."""
    required_paths = [
        ["llm", "api_key"],
        ["llm", "base_url"],
        ["llm", "classification_model"],
        ["llm", "synthesis_model"],
        ["search", "api_key"],
        ["agent", "input_file_path"],
        ["agent", "output_file_path"],
    ]
    
    missing = []
    for path in required_paths:
        value = config
        for key in path:
            if not isinstance(value, dict) or key not in value:
                missing.append(".".join(path))
                break
            value = value[key]
    
    if missing:
        raise ValueError(
            f"Missing required configuration parameters: {', '.join(missing)}"
        )
