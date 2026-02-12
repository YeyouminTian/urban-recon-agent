"""Stage 3: Result synthesis and report generation."""

import json
import re
import logging
from pathlib import Path
from typing import Dict, Any, List, Union

from utils.llm_client import LLMClient

logger = logging.getLogger("urban-recon-agent")


def extract_json_from_text(text: str) -> str:
    """Extract JSON object from text, handling markdown code blocks."""
    if not isinstance(text, str):
        raise TypeError(f"Expected str, got {type(text)}")
    
    text = text.strip()
    
    # Remove markdown code blocks
    if text.startswith("```"):
        lines = text.split("\n")
        if len(lines) > 1:
            if lines[-1].strip() == "```":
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
        lines = text.split('\n')
        for i in range(len(lines) - 1, -1, -1):
            line = lines[i].strip()
            if line.endswith('}') or line.endswith('],') or line.endswith(']'):
                end_idx = sum(len(l) + 1 for l in lines[:i+1])
                text = text[:end_idx] + '}' * brace_count
                break
    
    return text[start_idx:end_idx] if brace_count == 0 else text[start_idx:]


def parse_json_safely(content: Union[str, list, Any]) -> Dict[str, Any]:
    """Safely parse JSON from content, handling various formats and errors."""
    # Step 1: Ensure content is a string
    if isinstance(content, list):
        if len(content) == 0:
            raise ValueError("Content is an empty list")
        content = content[0] if isinstance(content[0], str) else str(content[0])
    elif not isinstance(content, str):
        content = str(content)
    
    # Step 2: Extract JSON from text
    json_str = extract_json_from_text(content)
    
    # Step 3: Try direct parsing
    try:
        return json.loads(json_str)
    except json.JSONDecodeError as e1:
        logger.warning(f"Direct JSON parse failed: {e1}. Trying regex extraction...")
        
        # Step 4: Try regex extraction as last resort
        try:
            json_match = re.search(r'\{.*\}', json_str, re.DOTALL)
            if json_match:
                extracted = json_match.group(0)
                return json.loads(extracted)
            else:
                raise e1
        except Exception as e2:
            logger.error(f"All parsing attempts failed. Content type: {type(content)}")
            logger.error(f"Content preview (first 1000 chars): {content[:1000]}")
            logger.error(f"Errors: direct={e1}, regex={e2}")
            raise ValueError(
                f"Failed to parse JSON after all attempts. "
                f"Original error: {e1}. "
                f"Content preview: {content[:500]}"
            )


async def synthesize_report(
    classification_result: Dict[str, Any],
    search_results: List[Dict[str, Any]],
    llm_client: LLMClient,
    system_prompt_path: Path,
) -> Dict[str, Any]:
    """
    Synthesize search results into final report using LLM.
    
    Args:
        classification_result: Classification result from Stage 1
        search_results: List of search result dictionaries
        llm_client: LLM client instance
        system_prompt_path: Path to synthesis prompt file
    
    Returns:
        Report dictionary with 'block_profile' and 'dynamic_insights' keys
    """
    # Load system prompt
    with open(system_prompt_path, "r", encoding="utf-8") as f:
        system_prompt = f.read()
    
    # Prepare input data
    synthesis_input = {
        "classification": classification_result,
        "search_results": [
            r for r in search_results if r.get("status") == "success"
        ]
    }
    
    user_input = json.dumps(synthesis_input, ensure_ascii=False)
    
    # Call LLM
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_input}
    ]
    
    response = await llm_client.chat_completion(messages, temperature=0.7)
    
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
    report = parse_json_safely(content)
    
    # Add usage to result
    report["usage"] = usage
    
    return report
