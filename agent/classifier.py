"""Stage 1: POI classification and search query construction."""

import json
import re
import logging
from pathlib import Path
from typing import Dict, Any, Union

from utils.llm_client import LLMClient

logger = logging.getLogger("urban-recon-agent")


def extract_json_from_text(text: str) -> str:
    """
    Extract JSON object from text, handling markdown code blocks and extra content.
    
    Args:
        text: Text that may contain JSON
    
    Returns:
        Extracted JSON string
    """
    if not isinstance(text, str):
        raise TypeError(f"Expected str, got {type(text)}")
    
    text = text.strip()
    
    # Remove markdown code blocks
    if text.startswith("```"):
        lines = text.split("\n")
        if len(lines) > 1:
            # Remove first line (```json or ```)
            if lines[-1].strip() == "```":
                # Remove last line (```)
                text = "\n".join(lines[1:-1])
            else:
                text = "\n".join(lines[1:])
    
    # Find JSON object boundaries
    start_idx = text.find('{')
    if start_idx == -1:
        return text
    
    # Count braces to find matching closing brace
    brace_count = 0
    end_idx = start_idx
    
    for i in range(start_idx, len(text)):
        if text[i] == '{':
            brace_count += 1
        elif text[i] == '}':
            brace_count -= 1
            if brace_count == 0:
                end_idx = i + 1
                break
    
    if brace_count != 0:
        # Unmatched braces - try to find reasonable end
        # Look backwards for complete lines
        lines = text.split('\n')
        for i in range(len(lines) - 1, -1, -1):
            line = lines[i].strip()
            if line.endswith('}') or line.endswith('],') or line.endswith(']'):
                # Calculate end position
                end_idx = sum(len(l) + 1 for l in lines[:i+1])
                # Add missing closing braces
                text = text[:end_idx] + '}' * brace_count
                break
    
    return text[start_idx:end_idx] if brace_count == 0 else text[start_idx:]


def fix_duplicate_keys_in_classification(json_str: str) -> str:
    """
    Fix duplicate keys in classification object by keeping first occurrence.
    
    Args:
        json_str: JSON string that may contain duplicate keys
    
    Returns:
        Fixed JSON string
    """
    if not isinstance(json_str, str):
        return json_str
    
    lines = json_str.split('\n')
    fixed_lines = []
    seen_keys_in_classification = set()
    in_classification = False
    
    for line in lines:
        stripped = line.strip()
        
        # Detect classification object start
        if '"classification"' in stripped and '{' in stripped:
            in_classification = True
            fixed_lines.append(line)
            continue
        
        # Detect classification object end
        if in_classification and stripped.startswith('}'):
            in_classification = False
            fixed_lines.append(line)
            continue
        
        if in_classification:
            # Check for key-value pairs like "商业": [...]
            key_match = re.match(r'^(\s*)"([^"]+)":\s*(.+)$', line)
            if key_match:
                key = key_match.group(2)
                if key in seen_keys_in_classification:
                    # Skip duplicate key
                    continue
                else:
                    seen_keys_in_classification.add(key)
                    fixed_lines.append(line)
            else:
                fixed_lines.append(line)
        else:
            fixed_lines.append(line)
    
    return '\n'.join(fixed_lines)


def parse_json_safely(content: Union[str, list, Any]) -> Dict[str, Any]:
    """
    Safely parse JSON from content, handling various formats and errors.
    
    Args:
        content: Content that should contain JSON (str, list, or other)
    
    Returns:
        Parsed JSON dictionary
    
    Raises:
        ValueError: If JSON cannot be parsed after all attempts
        TypeError: If content type is invalid
    """
    # Step 1: Ensure content is a string
    if isinstance(content, list):
        if len(content) == 0:
            raise ValueError("Content is an empty list")
        # Take first element if it's a string, otherwise convert
        content = content[0] if isinstance(content[0], str) else str(content[0])
    elif not isinstance(content, str):
        content = str(content)
    
    # Step 2: Extract JSON from text
    json_str = extract_json_from_text(content)
    
    # Step 3: Try direct parsing
    try:
        return json.loads(json_str)
    except json.JSONDecodeError as e1:
        logger.warning(f"Direct JSON parse failed: {e1}. Attempting fixes...")
        
        # Step 4: Fix duplicate keys
        try:
            fixed_json = fix_duplicate_keys_in_classification(json_str)
            return json.loads(fixed_json)
        except json.JSONDecodeError as e2:
            logger.warning(f"Fixed JSON parse failed: {e2}. Trying regex extraction...")
            
            # Step 5: Try regex extraction as last resort
            try:
                json_match = re.search(r'\{.*\}', json_str, re.DOTALL)
                if json_match:
                    extracted = json_match.group(0)
                    return json.loads(extracted)
                else:
                    raise e2
            except Exception as e3:
                logger.error(f"All parsing attempts failed. Content type: {type(content)}")
                logger.error(f"Content preview (first 1000 chars): {content[:1000]}")
                logger.error(f"Errors: direct={e1}, fixed={e2}, regex={e3}")
                raise ValueError(
                    f"Failed to parse JSON after all attempts. "
                    f"Original error: {e1}. "
                    f"Content preview: {content[:500]}"
                )


async def classify_and_generate_queries(
    pois: list[str],
    llm_client: LLMClient,
    system_prompt_path: Path,
) -> Dict[str, Any]:
    """
    Classify POIs and generate search queries using LLM.
    
    Args:
        pois: List of POI names
        llm_client: LLM client instance
        system_prompt_path: Path to classification prompt file
    
    Returns:
        Classification result dictionary with:
        - geo_anchor_pois: List of anchor POI names
        - classification: Dict mapping category to POI lists
        - search_queries: List of query dictionaries
        - usage: Token usage information
    """
    # Load system prompt
    with open(system_prompt_path, "r", encoding="utf-8") as f:
        system_prompt = f.read()
    
    # Prepare user input
    user_input = json.dumps({"pois": pois}, ensure_ascii=False)
    
    # Call LLM
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_input}
    ]
    
    # Increase max_tokens for large POI lists to ensure complete response
    # Estimate: ~100 tokens per POI for classification + queries
    estimated_tokens = len(pois) * 100
    max_tokens = min(max(4000, estimated_tokens), 8000)  # Between 4000-8000 tokens
    
    response = await llm_client.chat_completion(messages, temperature=0.7, max_tokens=max_tokens)
    
    # Extract usage
    usage = llm_client.extract_usage(response)
    
    # Validate response structure
    if "choices" not in response or len(response["choices"]) == 0:
        raise ValueError(f"Invalid response format: missing 'choices' field. Response keys: {list(response.keys())}")
    
    message = response["choices"][0].get("message", {})
    if not message:
        raise ValueError(f"Invalid response format: missing 'message' field. Response: {response}")
    
    content = message.get("content", "")
    if not content:
        raise ValueError(f"Invalid response format: empty 'content' field. Message: {message}")
    
    # Parse JSON safely
    classification_result = parse_json_safely(content)
    
    # Validate and provide defaults for required fields
    if "geo_anchor_pois" not in classification_result:
        logger.warning("Classification result missing 'geo_anchor_pois' field, using empty list")
        classification_result["geo_anchor_pois"] = []
    
    if "classification" not in classification_result:
        logger.warning("Classification result missing 'classification' field, using empty dict")
        classification_result["classification"] = {}
    
    if "search_queries" not in classification_result:
        logger.warning("Classification result missing 'search_queries' field, using empty list")
        logger.warning(f"Available fields: {list(classification_result.keys())}")
        # Log the actual content to help debug
        try:
            content_preview = json.dumps(classification_result, ensure_ascii=False, indent=2)[:2000]
            logger.debug(f"Classification result content: {content_preview}")
        except:
            pass
        classification_result["search_queries"] = []
    
    # Validate field types
    if not isinstance(classification_result.get("geo_anchor_pois", []), list):
        logger.warning("geo_anchor_pois is not a list, converting...")
        classification_result["geo_anchor_pois"] = []
    
    if not isinstance(classification_result.get("classification", {}), dict):
        logger.warning("classification is not a dict, converting...")
        classification_result["classification"] = {}
    
    if not isinstance(classification_result.get("search_queries", []), list):
        logger.warning("search_queries is not a list, converting...")
        classification_result["search_queries"] = []
    
    # Add usage to result
    classification_result["usage"] = usage
    
    return classification_result
