"""POI file reader module."""

import csv
import json
from pathlib import Path
from typing import Dict, List, Union


def read_poi_file(file_path: str, block_id: Union[str, int, None] = None) -> Dict[str, any]:
    """
    Read and validate POI file (CSV or JSON).
    
    For CSV files: reads Block_ID and POI_Unique columns.
    For JSON files: reads block_id and pois fields.
    
    Args:
        file_path: Path to POI file (CSV or JSON)
        block_id: Optional block ID to filter (for CSV files). If None, reads first block.
    
    Returns:
        Dictionary with 'block_id' and 'pois' keys
    
    Raises:
        FileNotFoundError: If file doesn't exist
        ValueError: If file structure is invalid
    """
    path = Path(file_path)
    
    if not path.exists():
        raise FileNotFoundError(f"POI file not found: {file_path}")
    
    # Check file extension
    if path.suffix.lower() == '.csv':
        return _read_csv_file(path, block_id)
    else:
        return _read_json_file(path)


def _read_csv_file(file_path: Path, block_id: Union[str, int, None] = None) -> Dict[str, any]:
    """Read POI data from CSV file."""
    # Try UTF-8 with BOM first, then UTF-8
    encodings = ["utf-8-sig", "utf-8"]
    reader = None
    fieldnames = None
    
    for encoding in encodings:
        try:
            with open(file_path, "r", encoding=encoding) as f:
                reader = csv.DictReader(f)
                fieldnames = reader.fieldnames
                if fieldnames:
                    # Normalize column names (strip whitespace and handle BOM)
                    normalized_fieldnames = [col.strip() for col in fieldnames]
                    # Create a mapping from normalized to original
                    fieldname_map = {norm: orig for norm, orig in zip(normalized_fieldnames, fieldnames)}
                    break
        except Exception:
            continue
    
    if not fieldnames:
        raise ValueError("CSV file is empty or has no header row")
    
    # Normalize required column names for comparison
    required_columns = ["Block_ID", "POI_Unique"]
    
    # Check if required columns exist (using normalized names)
    missing_columns = []
    column_mapping = {}  # Map required column name to original column name in file
    
    # Normalize all fieldnames for comparison
    normalized_fieldnames_map = {col.strip(): col for col in fieldnames}
    
    for req_col in required_columns:
        req_col_normalized = req_col.strip()
        if req_col_normalized in normalized_fieldnames_map:
            # Map the required column name to the actual column name in the file
            column_mapping[req_col] = normalized_fieldnames_map[req_col_normalized]
        else:
            missing_columns.append(req_col)
    
    if missing_columns:
        raise ValueError(f"CSV file missing required columns: {', '.join(missing_columns)}. "
                       f"Available columns: {', '.join(fieldnames)}")
    
    # Get column name mappings (use original required column names as keys)
    block_id_col = column_mapping.get("Block_ID", "Block_ID")
    poi_unique_col = column_mapping.get("POI_Unique", "POI_Unique")
    
    # Re-read file with proper encoding to get data
    for encoding in encodings:
        try:
            with open(file_path, "r", encoding=encoding) as f:
                reader = csv.DictReader(f)
                
                # Find target block
                target_row = None
                rows_checked = 0
                all_block_ids = []
                
                for row in reader:
                    rows_checked += 1
                    current_block_id = row.get(block_id_col, "")
                    if current_block_id is not None:
                        current_block_id = str(current_block_id).strip()
                    else:
                        current_block_id = ""
                    
                    all_block_ids.append(current_block_id)
                    
                    if block_id is None:
                        # Use first row (always accept the first data row, even if Block_ID is "0" or empty)
                        if rows_checked == 1:
                            target_row = row
                            break
                    else:
                        # Match specific block ID
                        if str(current_block_id) == str(block_id):
                            target_row = row
                            break
                
                if target_row is None:
                    if block_id is None:
                        if rows_checked == 0:
                            raise ValueError("CSV file has no data rows")
                        raise ValueError(f"No valid block found in CSV file (checked {rows_checked} rows, "
                                       f"found block IDs: {all_block_ids[:5]})")
                    else:
                        raise ValueError(f"Block ID '{block_id}' not found in CSV file (checked {rows_checked} rows, "
                                       f"available block IDs: {all_block_ids[:10]})")
                
                # Extract block_id and POI_Unique (use mapped column names)
                block_id_value = target_row.get(block_id_col, "").strip()
                poi_unique_str = target_row.get(poi_unique_col, "").strip()
                
                if not block_id_value:
                    raise ValueError("Block_ID is empty in CSV file")
                
                if not poi_unique_str:
                    raise ValueError("POI_Unique is empty in CSV file")
                
                # Parse POI_Unique (comma-separated)
                pois = [poi.strip() for poi in poi_unique_str.split("、") if poi.strip()]
                
                # Also try comma separator if no results
                if not pois:
                    pois = [poi.strip() for poi in poi_unique_str.split(",") if poi.strip()]
                
                return {
                    "block_id": block_id_value,
                    "pois": pois
                }
        except Exception as e:
            if "ValueError" in str(type(e).__name__):
                raise
            continue
    
    raise ValueError("Failed to read CSV file with any encoding")


def read_all_csv_blocks(file_path: str) -> List[Dict[str, any]]:
    """
    Read all blocks from CSV file.
    
    Args:
        file_path: Path to CSV file
    
    Returns:
        List of dictionaries, each with 'block_id' and 'pois' keys
    
    Raises:
        FileNotFoundError: If file doesn't exist
        ValueError: If file structure is invalid
    """
    path = Path(file_path)
    
    if not path.exists():
        raise FileNotFoundError(f"POI file not found: {file_path}")
    
    if path.suffix.lower() != '.csv':
        raise ValueError("read_all_csv_blocks only supports CSV files")
    
    return _read_all_csv_blocks(path)


def _read_all_csv_blocks(file_path: Path) -> List[Dict[str, any]]:
    """Read all blocks from CSV file."""
    encodings = ["utf-8-sig", "utf-8"]
    fieldnames = None
    
    for encoding in encodings:
        try:
            with open(file_path, "r", encoding=encoding) as f:
                reader = csv.DictReader(f)
                fieldnames = reader.fieldnames
                if fieldnames:
                    break
        except Exception:
            continue
    
    if not fieldnames:
        raise ValueError("CSV file is empty or has no header row")
    
    # Normalize required column names for comparison
    required_columns = ["Block_ID", "POI_Unique"]
    missing_columns = []
    column_mapping = {}
    
    normalized_fieldnames_map = {col.strip(): col for col in fieldnames}
    
    for req_col in required_columns:
        req_col_normalized = req_col.strip()
        if req_col_normalized in normalized_fieldnames_map:
            column_mapping[req_col] = normalized_fieldnames_map[req_col_normalized]
        else:
            missing_columns.append(req_col)
    
    if missing_columns:
        raise ValueError(f"CSV file missing required columns: {', '.join(missing_columns)}. "
                       f"Available columns: {', '.join(fieldnames)}")
    
    block_id_col = column_mapping.get("Block_ID", "Block_ID")
    poi_unique_col = column_mapping.get("POI_Unique", "POI_Unique")
    
    all_blocks = []
    
    for encoding in encodings:
        try:
            with open(file_path, "r", encoding=encoding) as f:
                reader = csv.DictReader(f)
                
                for row in reader:
                    block_id_value = row.get(block_id_col, "").strip()
                    poi_unique_str = row.get(poi_unique_col, "").strip()
                    
                    if not block_id_value or not poi_unique_str:
                        continue  # Skip empty rows
                    
                    # Parse POI_Unique
                    pois = [poi.strip() for poi in poi_unique_str.split("、") if poi.strip()]
                    if not pois:
                        pois = [poi.strip() for poi in poi_unique_str.split(",") if poi.strip()]
                    
                    if pois:  # Only add if there are POIs
                        all_blocks.append({
                            "block_id": block_id_value,
                            "pois": pois
                        })
            
            return all_blocks
        except Exception as e:
            if "ValueError" in str(type(e).__name__):
                raise
            continue
    
    raise ValueError("Failed to read CSV file with any encoding")


def _read_json_file(file_path: Path) -> Dict[str, any]:
    """Read POI data from JSON file."""
    with open(file_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    
    # Validate structure
    if not isinstance(data, dict):
        raise ValueError("POI file must contain a JSON object")
    
    if "block_id" not in data:
        raise ValueError("POI file must contain 'block_id' field")
    
    if "pois" not in data:
        raise ValueError("POI file must contain 'pois' field")
    
    if not isinstance(data["pois"], list):
        raise ValueError("'pois' field must be a list")
    
    if not all(isinstance(poi, str) for poi in data["pois"]):
        raise ValueError("All POI items must be strings")
    
    return data
