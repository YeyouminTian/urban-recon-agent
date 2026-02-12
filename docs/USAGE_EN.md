# Urban Recon Agent - Usage Guide

## Project Overview

**Urban Recon Agent** is an AI-powered urban block analysis tool that performs three-stage processing to analyze urban areas:

1. **Stage 1**: Classify POIs (Points of Interest) and generate targeted search queries using LLM
2. **Stage 2**: Execute searches via Baidu Qianfan AI Search API (with 3 QPS rate limiting)
3. **Stage 3**: Synthesize search results into structured JSON reports using LLM

## Features

- **Intelligent POI Classification**: Automatically categorize POIs by function (Residential, Commercial, Business Office, Public Services, Transportation, Industrial/Storage, Others)
- **Geographic Anchoring**: Automatically select 1-2 landmark POIs for location-based searches
- **Priority Assignment**: Assign priorities (high/medium/low) to search queries
- **Rate Limiting**: Built-in rate limiter to ensure API request limits are not exceeded
- **Checkpoint/Resume**: Support for resuming from interruptions with saved intermediate results
- **Batch Processing**: Process multiple blocks from CSV files

## Installation

### Requirements

- Python 3.8 or higher

### Install Dependencies

```bash
pip install -r requirements.txt
```

Dependencies include:
- `aiohttp` - Async HTTP client
- `pyyaml` - YAML configuration file parsing
- `tqdm` - Progress bar display
- `tenacity` - Retry logic with exponential backoff

### API Key Setup

This project uses **Baidu Qianfan API**. You need to:

1. Visit [Baidu Qianfan Platform](https://cloud.baidu.com/product/wenxinworkshop)
2. Register and create an application
3. Obtain your API Key

**Note**: The LLM API and Search API use the same key.

## Configuration

### 1. Copy Configuration Template

```bash
cp config.yaml.example config.yaml
```

### 2. Edit Configuration File

Edit `config.yaml` and fill in your API Key:

```yaml
llm:
  api_key: "YOUR_BAIDU_QIANFAN_API_KEY"  # Replace with your API Key
  base_url: "https://qianfan.baidubce.com"
  classification_model: "deepseek-v3.2"  # Stage 1 model
  synthesis_model: "deepseek-v3.2"       # Stage 3 model

search:
  api_key: "YOUR_BAIDU_QIANFAN_API_KEY"  # Replace with your API Key
  api_url: "https://qianfan.baidubce.com/v2/ai_search/web_search"
  recency_filter: "year"                 # Time filter: week/month/semiyear/year
  top_k: 10                             # Number of results per search

agent:
  max_search_count: 10                   # Maximum searches per block
  concurrency: 3                        # Search concurrency (<=3 to match QPS limit)
  input_file_path: "./block_poi_list.csv"
  output_file_path: "./output/final_report.json"
  intermediate_dir: "./output/"
  auto_resume: false                    # Auto resume: true=use existing results, false=ask user
```

### 3. CLI Parameter Override

All configuration parameters can be overridden via command-line arguments. CLI parameters have higher priority.

```bash
python main.py --llm-api-key "YOUR_KEY" --search-api-key "YOUR_KEY"
```

**Full CLI parameter list**:

```
--llm-api-key              LLM API Key
--llm-base-url             LLM API base URL
--llm-classification-model Classification model name
--llm-synthesis-model      Synthesis model name
--search-api-key           Search API Key
--search-api-url           Search API URL
--search-recency-filter    Search time filter
--search-top-k             Number of results per search
--max-search-count         Maximum search count
--concurrency              Concurrency level
--input-file-path          Input file path
--block-id                 Process single block ID
--output-file-path         Output file path
--intermediate-dir         Intermediate results directory
--auto-resume              Auto resume flag
--config                   Config file path
```

## Quick Start

### Process Single Block

```bash
python main.py --block-id "0"
```

### Batch Processing

```bash
python main.py
```

### Using CLI Parameters

```bash
python main.py \
  --llm-api-key "YOUR_API_KEY" \
  --search-api-key "YOUR_API_KEY" \
  --input-file-path "./tests/test_data.csv" \
  --output-file-path "./output/report.json"
```

## Input Format

### CSV Format

Input CSV file must contain the following columns:

| Column | Description |
|--------|-------------|
| Block_ID | Unique block identifier |
| Tif_Name | Image file name (optional) |
| POI_Count | Total POI count |
| Unique_Count | Unique POI count |
| POI_Unique | Unique POI list (separated by Chinese `、` or `,`) |
| POI_List | Complete POI list |

**Example**:
```csv
Block_ID,POI_Unique
0,招商·云澜湾、招商·云澜湾1期、招商·云澜湾2期
1,新理想广场、益丰大药房(荣乐西路店)、肯德基(新理想广场店)
```

### JSON Format

Input JSON file format:

```json
{
  "block_id": "BLOCK_001",
  "pois": [
    "POI Name 1",
    "POI Name 2",
    "POI Name 3"
  ]
}
```

## Output Format

### Final JSON Report

Each block generates the following report:

```json
{
  "block_id": "0",
  "block_profile": "This block is located in Songjiang District...",
  "dynamic_insights": "Analysis based on search results...",
  "search_results": [
    {
      "query": "招商·云澜湾",
      "results": [
        {
          "title": "Web Page Title",
          "url": "https://example.com",
          "snippet": "Web page snippet",
          "publish_time": "2024-01-01",
          "source": "Source"
        }
      ]
    }
  ],
  "metadata": {
    "total_pois": 25,
    "total_searches_executed": 48,
    "total_searches_succeeded": 45,
    "total_searches_failed": 3,
    "total_search_tokens_used": 85000,
    "synthesis_tokens_used": 5000,
    "generation_timestamp": "2026-02-07T01:08:43Z"
  }
}
```

### Summary CSV

Batch processing generates a summary CSV file:

| Field | Description |
|-------|-------------|
| Block_ID | Block ID |
| Total_POIs | Total POI count |
| Total_Searches | Total searches |
| Searches_Succeeded | Successful searches |
| Searches_Failed | Failed searches |
| Synthesis_Tokens | Tokens used in synthesis stage |
| Report_Path | Report file path |
| Generation_Timestamp | Generation timestamp |
| Summary_JSON | Summary JSON string |

## Intermediate Results

To support checkpoint/resume functionality, the system saves intermediate results:

- `output/intermediate_classification.json` - Stage 1 results
- `output/intermediate_search_results.json` - Stage 2 results

If these files exist and `auto_resume: true`, the system will automatically skip completed stages.

## Rate Limiting

- **Search API**: Strictly limited to 3 QPS (implemented with semaphore + rate limiter)
- **LLM API**: 60 QPS limit (no special rate limiting needed for single calls)

## Usage Examples

### Example 1: Process Test Data

```bash
python main.py --input-file-path "./tests/test_data.csv"
```

### Example 2: Process Specific Block

```bash
python main.py --block-id "4"
```

### Example 3: Use CLI Parameters (Avoid Config File)

```bash
python main.py \
  --llm-api-key "YOUR_KEY" \
  --llm-classification-model "deepseek-v3.2" \
  --llm-synthesis-model "deepseek-v3.2" \
  --search-api-key "YOUR_KEY" \
  --search-recency-filter "month" \
  --max-search-count 5 \
  --concurrency 3
```

### Example 4: Enable Auto Resume

```bash
python main.py --auto-resume true
```

## Prompt Configuration

System prompts are located in the `prompts/` directory:

- `classification_prompt.txt` - Stage 1 POI classification and query generation prompt
- `system_prompt.txt` - Complete system prompt
- `synthesis_prompt.txt` - Stage 3 result synthesis prompt

To customize prompts, you can edit these files directly.

## FAQ

### Q: How to handle API rate limit errors (429)?

A: The system has built-in retry logic and rate limiting. If you still encounter issues, reduce the `concurrency` parameter:

```bash
python main.py --concurrency 2
```

### Q: Where are the output reports saved?

A: By default, they are saved in `./output/final_report.json`. You can change this via the `--output-file-path` parameter.

### Q: How to view processing progress?

A: During batch processing, a progress bar is displayed showing the current block, total blocks, and estimated remaining time.

### Q: How to process only specific blocks?

A: Use the `--block-id` parameter to specify a block ID:

```bash
python main.py --block-id "5"
```

### Q: How to continue after interruption?

A: Ensure `auto_resume: true` or use `--auto-resume true`, and the system will automatically resume from the interruption point.

## Project Structure

```
urban-recon-agent/
├── agent/                   # Core agent modules
│   ├── classifier.py       # Stage 1: POI classification
│   ├── poi_reader.py       # CSV/JSON reader
│   ├── priority.py         # Query processing
│   ├── synthesizer.py      # Stage 3: Result synthesis
│   └── searcher/
│       ├── base.py         # Base search interface
│       └── baidu_qianfan.py # Baidu Qianfan implementation
├── prompts/                # System prompts
│   ├── classification_prompt.txt
│   ├── system_prompt.txt
│   └── synthesis_prompt.txt
├── utils/                  # Utility modules
│   ├── config_loader.py    # Configuration loader
│   ├── llm_client.py       # LLM client
│   ├── logger_setup.py     # Logger setup
│   └── rate_limiter.py     # Rate limiter
├── tests/                  # Test data
│   └── test_data.csv       # Test samples
├── config.yaml             # Configuration file (gitignored)
├── config.yaml.example     # Configuration template
├── main.py                 # Main entry point
├── requirements.txt        # Dependency list
└── README.md               # Project documentation
```

## License

MIT License
