# 联网搜索智能体 - 使用指南

## 项目概述

**联网搜索智能体**是一个基于 AI 的城市地块分析工具，通过三阶段处理流程对城市地块进行智能分析：

1. **阶段一**：使用 LLM 对 POI（兴趣点）进行分类并生成定向搜索查询
2. **阶段二**：通过百度千帆 AI 搜索 API 执行搜索（3 QPS 速率限制）
3. **阶段三**：使用 LLM 将搜索结果综合为结构化 JSON 报告

## 功能特性

- **智能 POI 分类**：自动将 POI 按功能类别分组（居住、商业、商务办公、公共服务/机构、交通设施、工业仓储、其他）
- **地理锚定**：自动选择 1-2 个地标性 POI 用于定位搜索
- **优先级划分**：为搜索查询分配优先级（高/中/低）
- **速率限制**：内置速率限制器，确保不超出 API 限制
- **断点续传**：支持中断后继续处理，保存中间结果
- **批量处理**：支持从 CSV 文件批量处理多个地块

## 安装说明

### 环境要求

- Python 3.8 或更高版本

### 安装依赖

```bash
pip install -r requirements.txt
```

依赖包括：
- `aiohttp` - 异步 HTTP 客户端
- `pyyaml` - YAML 配置文件解析
- `tqdm` - 进度条显示
- `tenacity` - 带指数退避的重试逻辑

### API 密钥获取

本项目使用 **百度千帆 API**，您需要：

1. 访问 [百度千帆大模型平台](https://cloud.baidu.com/product/wenxinworkshop)
2. 注册并创建应用
3. 获取 API Key

**注意**：LLM API 和搜索 API 使用相同的密钥。

## 配置指南

### 1. 复制配置模板

```bash
cp config.yaml.example config.yaml
```

### 2. 编辑配置文件

编辑 `config.yaml`，填入您的 API Key：

```yaml
llm:
  api_key: "YOUR_BAIDU_QIANFAN_API_KEY"  # 替换为您的 API Key
  base_url: "https://qianfan.baidubce.com"
  classification_model: "deepseek-v3.2"  # 阶段一模型
  synthesis_model: "deepseek-v3.2"       # 阶段三模型

search:
  api_key: "YOUR_BAIDU_QIANFAN_API_KEY"  # 替换为您的 API Key
  api_url: "https://qianfan.baidubce.com/v2/ai_search/web_search"
  recency_filter: "year"                 # 搜索时效过滤：week/month/semiyear/year
  top_k: 10                             # 每次搜索返回结果数量

agent:
  max_search_count: 10                   # 每个地块最大搜索次数
  concurrency: 3                        # 搜索并发数（应≤3以匹配 QPS 限制）
  input_file_path: "./block_poi_list.csv"
  output_file_path: "./output/final_report.json"
  intermediate_dir: "./output/"
  auto_resume: false                    # 自动恢复：true=自动使用已有结果，false=询问用户
```

### 3. CLI 参数覆盖

所有配置参数都可以通过命令行参数覆盖，CLI 参数优先级高于配置文件。

```bash
python main.py --llm-api-key "YOUR_KEY" --search-api-key "YOUR_KEY"
```

**完整的 CLI 参数列表**：

```
--llm-api-key              LLM API Key
--llm-base-url             LLM API 基础 URL
--llm-classification-model 分类模型名称
--llm-synthesis-model      综合模型名称
--search-api-key           搜索 API Key
--search-api-url           搜索 API URL
--search-recency-filter    搜索时效过滤
--search-top-k             每次搜索返回结果数量
--max-search-count         最大搜索次数
--concurrency              并发数
--input-file-path          输入文件路径
--block-id                 指定处理单个地块 ID
--output-file-path         输出文件路径
--intermediate-dir         中间结果目录
--auto-resume              是否自动恢复
--config                   配置文件路径
```

## 快速开始

### 处理单个地块

```bash
python main.py --block-id "0"
```

### 批量处理

```bash
python main.py
```

### 使用 CLI 参数运行

```bash
python main.py \
  --llm-api-key "YOUR_API_KEY" \
  --search-api-key "YOUR_API_KEY" \
  --input-file-path "./tests/test_data.csv" \
  --output-file-path "./output/report.json"
```

## 输入格式

### CSV 格式

输入 CSV 文件需要包含以下列：

| 列名 | 说明 |
|------|------|
| Block_ID | 地块唯一标识符 |
| Tif_Name | 影像文件名（可选） |
| POI_Count | POI 总数 |
| Unique_Count | 唯一 POI 数量 |
| POI_Unique | 唯一 POI 列表（中文 `、` 或 `,` 分隔） |
| POI_List | 完整 POI 列表 |

**示例**：
```csv
Block_ID,POI_Unique
0,招商·云澜湾、招商·云澜湾1期、招商·云澜湾2期
1,新理想广场、益丰大药房(荣乐西路店)、肯德基(新理想广场店)
```

### JSON 格式

输入 JSON 文件格式：

```json
{
  "block_id": "BLOCK_001",
  "pois": [
    "POI名称1",
    "POI名称2",
    "POI名称3"
  ]
}
```

## 输出格式

### 最终 JSON 报告

每个地块生成以下报告：

```json
{
  "block_id": "0",
  "block_profile": "该地块位于松江区...",
  "dynamic_insights": "基于搜索结果的分析...",
  "search_results": [
    {
      "query": "招商·云澜湾",
      "results": [
        {
          "title": "网页标题",
          "url": "https://example.com",
          "snippet": "网页摘要",
          "publish_time": "2024-01-01",
          "source": "来源"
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

### 汇总 CSV

批量处理会生成汇总 CSV 文件：

| 字段 | 说明 |
|------|------|
| Block_ID | 地块 ID |
| Total_POIs | POI 总数 |
| Total_Searches | 搜索总数 |
| Searches_Succeeded | 成功的搜索数 |
| Searches_Failed | 失败的搜索数 |
| Synthesis_Tokens | 综合阶段使用的 Token 数 |
| Report_Path | 报告文件路径 |
| Generation_Timestamp | 生成时间戳 |
| Summary_JSON | 摘要 JSON 字符串 |

## 中间结果

为了支持断点续传，系统会保存中间结果：

- `output/intermediate_classification.json` - 阶段一结果
- `output/intermediate_search_results.json` - 阶段二结果

如果这些文件存在且 `auto_resume: true`，系统会自动跳过已完成的阶段。

## 速率限制

- **搜索 API**：严格限制 3 QPS（通过信号量 + 速率限制器实现）
- **LLM API**：60 QPS 限制（单次调用无需特殊限流）

## 使用示例

### 示例 1：处理测试数据

```bash
python main.py --input-file-path "./tests/test_data.csv"
```

### 示例 2：指定地块处理

```bash
python main.py --block-id "4"
```

### 示例 3：使用 CLI 参数（避免配置文件）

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

### 示例 4：启用自动恢复

```bash
python main.py --auto-resume true
```

## 提示词配置

系统提示词位于 `prompts/` 目录：

- `classification_prompt.txt` - 阶段一 POI 分类和查询生成提示词
- `system_prompt.txt` - 完整的系统提示词
- `synthesis_prompt.txt` - 阶段三结果综合提示词

如需自定义提示词，可以直接编辑这些文件。

## 常见问题

### Q: 如何处理 API 速率限制错误 (429)?

A: 系统已内置重试逻辑和速率限制。如仍遇到问题，可降低 `concurrency` 参数：

```bash
python main.py --concurrency 2
```

### Q: 输出报告在哪里？

A: 默认保存在 `./output/final_report.json`，可通过 `--output-file-path` 参数修改。

### Q: 如何查看处理进度？

A: 批量处理时会显示进度条，包含当前地块、总地块数、预计剩余时间等信息。

### Q: 如何只处理特定地块？

A: 使用 `--block-id` 参数指定地块 ID：

```bash
python main.py --block-id "5"
```

### Q: 中途失败后如何继续？

A: 确保 `auto_resume: true` 或使用 `--auto-resume true`，系统会自动从中断处继续。

## 项目结构

```
urban-recon-agent/
├── agent/                   # 核心代理模块
│   ├── classifier.py       # 阶段一：POI 分类
│   ├── poi_reader.py       # CSV/JSON 读取器
│   ├── priority.py         # 查询处理
│   ├── synthesizer.py      # 阶段三：结果综合
│   └── searcher/
│       ├── base.py         # 基础搜索接口
│       └── baidu_qianfan.py # 百度千帆实现
├── prompts/                # 系统提示词
│   ├── classification_prompt.txt
│   ├── system_prompt.txt
│   └── synthesis_prompt.txt
├── utils/                  # 工具模块
│   ├── config_loader.py    # 配置加载
│   ├── llm_client.py       # LLM 客户端
│   ├── logger_setup.py     # 日志配置
│   └── rate_limiter.py     # 速率限制器
├── tests/                  # 测试数据
│   └── test_data.csv       # 测试样本
├── config.yaml             # 配置文件（已忽略）
├── config.yaml.example     # 配置模板
├── main.py                 # 主入口
├── requirements.txt        # 依赖列表
└── README.md               # 项目说明
```

## 许可证

MIT License
