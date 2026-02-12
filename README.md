# Urban Recon Agent / 联网搜索智能体

[English](#english) | [中文](#chinese)

---

<a name="english"></a>
## English / English Section

### Overview

AI Agent for POI classification, web search, and report generation. This agent performs a three-stage processing pipeline to analyze urban blocks through intelligent search and synthesis.

### Features

- **Intelligent POI Classification**: Automatically categorize POIs by function (Residential, Commercial, Business Office, Public Services, Transportation, Industrial/Storage, Others)
- **Smart Search Queries**: Generate targeted search queries with priority assignment
- **Rate Limiting**: Built-in rate limiter for Baidu Qianfan API (3 QPS limit)
- **Checkpoint/Resume**: Support for resuming from interruptions
- **Batch Processing**: Process multiple blocks from CSV files

### Quick Start

1. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

2. **Configure API keys**:
   ```bash
   cp config.yaml.example config.yaml
   # Edit config.yaml and fill in your Baidu Qianfan API Key
   ```

3. **Run the agent**:
   ```bash
   # Process single block
   python main.py --block-id "0"

   # Batch processing
   python main.py

   # With CLI parameters
   python main.py --llm-api-key "YOUR_KEY" --search-api-key "YOUR_KEY"
   ```

### Documentation

- [English Usage Guide](docs/USAGE_EN.md) - Detailed English documentation
- [中文使用指南](docs/USAGE_CN.md) - 详细中文文档

### Input Format

CSV file format:
```csv
Block_ID,POI_Unique
0,Point of Interest 1,Point of Interest 2,Point of Interest 3
```

JSON file format:
```json
{
  "block_id": "BLOCK_001",
  "pois": ["POI Name 1", "POI Name 2"]
}
```

### Output Format

```json
{
  "block_id": "0",
  "block_profile": "...",
  "dynamic_insights": "...",
  "search_results": [...],
  "metadata": {
    "total_pois": 25,
    "total_searches_executed": 48,
    "total_searches_succeeded": 45,
    "total_searches_failed": 3
  }
}
```

### Project Structure

```
urban-recon-agent/
├── agent/              # Core agent modules
├── prompts/            # System prompts
├── utils/              # Utility modules
├── tests/              # Test data
├── docs/               # Documentation
├── config.yaml         # Configuration (gitignored)
├── config.yaml.example # Configuration template
└── main.py             # Main entry point
```

### License

MIT

---

<a name="chinese"></a>
## 中文 / 中文部分

### 概述

联网搜索智能体是一个基于 AI 的 POI 分类、联网搜索和报告生成工具。该智能体通过三阶段处理流水线，通过智能搜索和综合分析来实现对城市地块的分析。

### 功能特性

- **智能 POI 分类**：自动将 POI 按功能类别分组（居住、商业、商务办公、公共服务/机构、交通设施、工业仓储、其他）
- **智能搜索查询**：生成带有优先级分配的定向搜索查询
- **速率限制**：内置百度千帆 API 速率限制器（3 QPS 限制）
- **断点续传**：支持中断后继续处理
- **批量处理**：支持从 CSV 文件批量处理多个地块

### 快速开始

1. **安装依赖**：
   ```bash
   pip install -r requirements.txt
   ```

2. **配置 API 密钥**：
   ```bash
   cp config.yaml.example config.yaml
   # 编辑 config.yaml 并填入您的百度千帆 API Key
   ```

3. **运行智能体**：
   ```bash
   # 处理单个地块
   python main.py --block-id "0"

   # 批量处理
   python main.py

   # 使用命令行参数
   python main.py --llm-api-key "YOUR_KEY" --search-api-key "YOUR_KEY"
   ```

### 文档

- [English Usage Guide](docs/USAGE_EN.md) - 详细的英文文档
- [中文使用指南](docs/USAGE_CN.md) - 详细中文文档

### 输入格式

CSV 文件格式：
```csv
Block_ID,POI_Unique
0,兴趣点1,兴趣点2,兴趣点3
```

JSON 文件格式：
```json
{
  "block_id": "BLOCK_001",
  "pois": ["POI名称1", "POI名称2"]
}
```

### 输出格式

```json
{
  "block_id": "0",
  "block_profile": "...",
  "dynamic_insights": "...",
  "search_results": [...],
  "metadata": {
    "total_pois": 25,
    "total_searches_executed": 48,
    "total_searches_succeeded": 45,
    "total_searches_failed": 3
  }
}
```

### 项目结构

```
urban-recon-agent/
├── agent/              # 核心代理模块
├── prompts/            # 系统提示词
├── utils/              # 工具模块
├── tests/              # 测试数据
├── docs/               # 文档
├── config.yaml         # 配置文件（已忽略）
├── config.yaml.example # 配置模板
└── main.py             # 主入口
```

### 许可证

MIT
