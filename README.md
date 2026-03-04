
# arXiv 文献爬虫系统完整指南

## 📚 目录
1. [快速开始](#快速开始)
2. [JSON 字段规范](#json-字段规范)
3. [系统架构](#系统架构)
4. [使用说明](#使用说明)
5. [故障恢复](#故障恢复)
6. [常见问题](#常见问题)

---

## 快速开始

### 安装要求
```bash
pip install arxiv requests tqdm
```

### 三步开始爬取
```bash
# 1. 爬取论文
python arxiv_crawler.py

# 2. 恢复失败的下载（可选）
python recover_failed_downloads.py

# 3. 后续增量更新
python arxiv_crawler.py
```

---

## JSON 字段规范

### 📋 完整字段定义

元数据文件 `metadata_arxiv.jsonl` 中每条记录包含以下字段：

| 字段名 | 类型 | 必需 | 说明 | 示例 |
|--------|------|------|------|------|
| **id** | string | ✅ | 论文唯一标识符 | `"2306.13552v2"` |
| **doi** | string | ❌ | 数字对象标识符 | `"10.1016/j.rser.2023.114274"` |
| **title** | string | ✅ | 论文标题 | `"Techno-economic analysis of..."` |
| **authors** | array | ✅ | 作者列表 | `["Susan Babinec", "Ian Baring-Gould"]` |
| **abstract** | string | ✅ | 论文摘要 | `"Transitioning from fossil-fuel..."` |
| **publish_date** | string | ✅ | 发布日期 (YYYY-MM-DD) | `"2023-06-23"` |
| **categories** | array | ✅ | arXiv学科分类 | `["physics.soc-ph", "hep-ex"]` |
| **user_category_path** | string | ✅ | 用户自定义分类路径 | `"02_学术论文/05_可再生能源/英文"` |
| **keyword_trigger** | string | ✅ | 触发搜索的关键词 | `"renewable energy"` |
| **pdf_url** | string | ✅ | PDF下载链接 | `"https://arxiv.org/pdf/2306.13552v2"` |
| **local_path** | string | ✅ | 本地存储路径 | `"./dataset_raw/02_学术论文/.../2306.13552v2_xxx.pdf"` |
| **source** | string | ✅ | 数据源 | `"arxiv"` |
| **download_status** | string | ✅ | 下载状态 | `"success"` 或 `"failed"` |
| **download_error** | string | ❌ | 下载失败的错误信息 | `"HTTPError: 403 Forbidden"` |
| **download_time** | string | ✅ | 下载时间戳 (YYYY-MM-DD HH:MM:SS) | `"2026-03-03 10:30:45"` |

### 示例记录（JSON）
```json
{
  "id": "2306.13552v2",
  "doi": "10.1016/j.rser.2023.114274",
  "title": "Techno-economic analysis of renewable energy generation at the South Pole",
  "authors": ["Susan Babinec", "Ian Baring-Gould", "Amy N. Bender"],
  "abstract": "Transitioning from fossil-fuel power generation...",
  "publish_date": "2023-06-23",
  "categories": ["physics.soc-ph", "hep-ex"],
  "user_category_path": "02_学术论文/05_可再生能源/英文",
  "keyword_trigger": "renewable energy",
  "pdf_url": "https://arxiv.org/pdf/2306.13552v2",
  "local_path": "./dataset_raw/02_学术论文/05_可再生能源/英文/2306.13552v2_Techno-economic_analysis.pdf",
  "source": "arxiv",
  "download_status": "success",
  "download_time": "2026-03-03 10:30:45"
}
```

### 字段使用场景

**① 数据检索**
- `id` - 唯一定位论文
- `title`, `abstract` - 全文搜索
- `categories` - 学科分类搜索

**② 文件管理**
- `local_path` - 定位本地文件
- `download_status` - 检查文件完整性

**③ 源数据对齐**
- `source` - 区分数据来源
- `user_category_path` - 统一分类标准
- `keyword_trigger` - 记录爬取条件

**④ 故障诊断**
- `download_status`, `download_error` - 判断失败原因
- `download_time` - 追踪操作时间

---

## 系统架构

### 📁 文件结构
```
crawl/
├── 🐍 Python 脚本
│   ├── arxiv_crawler.py              # 主爬虫脚本
│   ├── recover_failed_downloads.py   # 故障恢复脚本
│   └── arxiv_converter.py            # PDF转换脚本（需marker库）
├── ⚙️ 配置文件
│   └── arxiv_config.json             # 关键词配置
├── 📚 使用文档
│   └── GUIDE.md                      # 本文件
├── 📊 数据文件
│   ├── metadata_arxiv.jsonl          # 元数据库（所有论文记录）
│   ├── metadata_arxiv.jsonl.backup   # 备份文件
│   └── dataset_raw/                  # PDF文件存储
│       └── 02_学术论文/05_可再生能源/...
└── 📋 废弃/临时文件
    ├── migrate_metadata.py           # 一次性迁移脚本（已执行）
    └── verify_improvements.py        # 一次性验证脚本（已执行）
```

### 核心工作流

```
┌─────────────────────────────────────────────┐
│  1. 配置关键词 (arxiv_config.json)         │
└────────────────┬────────────────────────────┘
                 ↓
┌─────────────────────────────────────────────┐
│  2. 爬虫爬取论文 (arxiv_crawler.py)        │
│     ├─ 搜索arXiv数据库（最多10,000篇）    │
│     ├─ 下载PDF文件                        │
│     └─ 保存元数据到metadata_arxiv.jsonl   │
└────────────────┬────────────────────────────┘
                 ↓
        ┌────────┴────────┐
        ↓                 ↓
    ✅ 成功         ❌ 失败
    (111篇)        (记录下来)
        ↓                 ↓
        └────────┬────────┘
                 ↓
┌─────────────────────────────────────────────┐
│  3. 故障恢复 (recover_failed_downloads.py) │
│     ├─ 识别失败的下载                     │
│     ├─ 智能重试                          │
│     └─ 更新元数据                        │
└────────────────┬────────────────────────────┘
                 ↓
    ✨ 完整的元数据库
```

---

## 使用说明

### 1️⃣ 配置爬虫 (`arxiv_config.json`)

指定要爬取的关键词和分类：

```json
{
  "02_学术论文/05_可再生能源/英文": [
    "renewable energy",
    "solar energy",
    "wind power"
  ],
  "02_学术论文/01_TMSR与核能工程/中文": [
    "熔盐堆",
    "钍基熔盐堆"
  ]
}
```

**说明：**
- 键 = 保存的文件夹路径
- 值 = 搜索关键词列表

### 2️⃣ 启动爬虫

```bash
python arxiv_crawler.py
```

**执行流程：**
```
✅ 已加载 0 篇历史文献，将自动跳过它们。

🔍 检查关键词: 'renewable energy' (分类: 02_学术论文/05_可再生能源/英文)
   🆕 发现新文献: Techno-economic analysis...
   🆕 发现新文献: The climatological relationships...
   ⬇️ 本轮新增下载: 85 篇。

✅ 该关键词无新增文献。
   ⬇️ 本轮新增下载: 3 篇。
```

**特性：**
- 自动去重（避免重复下载）
- 增量更新（只下载新论文）
- 实时进度提示
- 错误自动记录

### 3️⃣ 恢复故障

```bash
python recover_failed_downloads.py
```

**故障恢复步骤：**
1. 扫描所有 `download_status="failed"` 的论文
2. 检测文件存在但标记错误的情况
3. 重新尝试下载失败的论文
4. 更新元数据中的状态

**输出示例：**
```
📊 恢复统计:
   总失败记录数: 5
   成功恢复: 3
   仍然失败: 2
   恢复日志: ./recovery_log.jsonl
```

### 4️⃣ 转换 PDF 为文本（增量，用于预训练）

```bash
# 1. 安装 marker-pdf（首次使用）
pip install marker-pdf

# 2. 运行转换脚本（自动跳过已转换的）
python arxiv_converter.py
```

**改进的功能：**

| 功能 | 说明 |
|------|------|
| **增量转换** | 自动检测已转换的论文，跳过它们 |
| **目录结构保留** | 输出结构与 `dataset_raw` 完全一致 |
| **元数据合并** | 保存元数据 + 转换文本到 JSONL |
| **预训练数据** | 生成 `converted_summary.jsonl` 用于模型训练 |

**输出目录结构：**
```
converted_texts/
├── 02_学术论文/05_可再生能源/英文/
│   ├── 2306.13552v2.md
│   ├── 1211.0310v1.md
│   └── ...

converted_jsonl/
├── 02_学术论文/05_可再生能源/英文/
│   ├── 02_学术论文_05_可再生能源_英文.jsonl  <- 分类汇总
│   └── ...

converted_metadata/
└── converted_summary.jsonl  <- 全部论文汇总（预训练用）
```

**预训练数据格式（converted_summary.jsonl）：**
```json
{
  "id": "2306.13552v2",
  "title": "Techno-economic analysis...",
  "authors": ["Susan Babinec", ...],
  "abstract": "Transitioning from fossil-fuel...",
  "category": "02_学术论文/05_可再生能源/英文",
  "text": "[转换后的完整PDF文本...]",
  "converted_at": "2026-03-04T10:30:45",
  "conversion_status": "success"
}
```

**关键特性：**
- 增量处理：首次转换所有，后续只转换新增
- 目录同步：输出保持分类结构完全一致
- 双份保存：分类JSONL + 全局汇总JSONL
- 预训练就绪：直接用 converted_summary.jsonl 开始增量预训练

**性能参考：**
- 转换速度：2-5 分钟/篇（取决于GPU）
- 首次完整转换：4-10 小时（111篇）
- 增量转换：只处理新论文，极快

---

## 故障恢复

### 问题1：某些论文下载失败

**症状：** `metadata_arxiv.jsonl` 中有 `"download_status": "failed"` 的记录

**解决：**
```bash
python recover_failed_downloads.py
```

**原理：** 脚本会自动识别失败的论文，重新尝试下载，并更新元数据。

### 问题2：文件被破坏或不完整

**症状：** `local_path` 指向的文件不存在或过小

**解决：**
```bash
# 方案A：自动恢复
python recover_failed_downloads.py

# 方案B：手动恢复（修改metadata后再运行恢复脚本）
# 编辑 metadata_arxiv.jsonl，将对应记录的 download_status 改为 failed
```

### 问题3：被 arXiv 限流

**症状：** 爬虫缓慢或频繁出现 connection timeout

**解决：**
编辑 `arxiv_crawler.py`：
```python
client = arxiv.Client(
    delay_seconds=5.0,      # 改为5秒或更多
    num_retries=5           # 增加重试次数
)
```

### 问题4：磁盘空间不足

**症状：** 下载中途报磁盘满

**解决：**
```bash
# 查看磁盘使用量
du -sh dataset_raw/

# 清理旧论文（保留元数据）
rm -rf dataset_raw/02_学术论文/05_可再生能源/
```

---

## 常见问题

### ❓ Q: 如何对齐其他网站的数据？

**A:** 按照 **JSON 字段规范** 设计其他数据源的爬虫。关键字段：
- `id` - 唯一标识（必须）
- `source` - 数据来源（改为 "xxx_website"）
- `user_category_path` - 分类路径（保持一致）
- `download_status` - 下载状态（success/failed）
- `local_path` - 文件路径（统一格式）

**示例（爬取PubMed论文）：**
```json
{
  "id": "pubmed-12345",
  "title": "...",
  "source": "pubmed",
  "user_category_path": "02_学术论文/02_电解制氢与氢能系统/英文",
  "download_status": "success",
  "local_path": "./dataset_raw/02_学术论文/02_电解制氢.../pubmed-12345.pdf"
}
```

### ❓ Q: 爬虫只爬取第一页为什么？

**A:** 已解决。改爬虫设置 `max_results=10000`，支持获取最多 10,000 篇相关论文。

### ❓ Q: 下载失败的论文是否丢失？

**A:** 不会。所有论文都被记录到 `metadata_arxiv.jsonl`，即使下载失败也有 `download_error` 字段记录原因。可通过 `recover_failed_downloads.py` 自动恢复。

### ❓ Q: 如何避免重复下载？

**A:** 爬虫自动去重。通过读取 `metadata_arxiv.jsonl` 中的 `id`，跳过已存在的论文。

### ❓ Q: 配置文件格式有什么限制？

**A:** 必须是有效的 JSON 格式：
- 键是文件夹路径（英文/中文都可）
- 值是搜索关键词数组
- 关键词可以是单语言或多语言

### ❓ Q: 如何查找特定论文？

**A:** 使用 jq 或 grep：
```bash
# 查找标题中含有 "renewable" 的论文
grep -i "renewable" metadata_arxiv.jsonl | ...

# 查找特定作者的论文
grep "Susan Babinec" metadata_arxiv.jsonl | ...

# 查找失败的论文
grep '"download_status": "failed"' metadata_arxiv.jsonl
```

---

## 性能指标

```
搜索速度：      25-50 篇/分钟
平均文件大小：  3 MB/篇
恢复速度：      2-3 秒/篇
磁盘估计：      30 GB / 10,000 篇
```

---

## 维护计划

### 每周
- 运行 `python recover_failed_downloads.py` 恢复失败
- 清理过旧的日志文件

### 每月
- 运行 `python arxiv_crawler.py` 获取新论文
- 备份 `metadata_arxiv.jsonl`

### 每季度
- 检查磁盘使用量
- 清理不需要的 PDF 文件

---

## 标签

**改进版本：V2.0**
- ✅ 支持 10,000 篇搜索结果
- ✅ 完整的故障记录和恢复
- ✅ 详细的 JSON 字段规范
- ✅ 开箱即用

**最后更新：2026-03-03**
