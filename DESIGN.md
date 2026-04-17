# Knowledge Base & Session Index Design Document

> **项目代号**: knowledge-base
> **当前版本**: v0.1.0
> **最后更新**: 2026-04-17
> **状态**: 编码完成 (Phase 2 Complete) → 待测试验证 (Phase 3)

---

## 1. 项目概述 (Overview)

本项目旨在解决 Hermes Agent 的核心痛点：**跨会话遗忘与上下文丢失**。随着对话量的增长，Agent 无法有效检索历史对话、沉淀知识，导致重复劳动与用户体验下降。

### 1.1 核心理念
- **三层架构**：原始数据 (Raw) → 语义索引 (Index) → 知识编译 (Wiki)
- **双范式融合**：向量检索解决"快速回溯"，Wiki 编译解决"知识复利"
- **自动化优先**：知识提取、索引构建、Wiki 维护全部由 Agent 自动完成
- **Human-in-the-loop**：人类负责策展源信息、审核关键变更、调整 Schema

### 1.2 解决的核心问题
| 问题 | 现状 | 解决方案 |
|---|---|---|
| **Session 过大导致摘要丢失** | `session_search` 是全文搜索，对长文本有损压缩，多主题 session 只抓主要话题 | Layer 2 向量索引按 chunk 检索，保留精确上下文定位 |
| **Memory 容量太小** | 仅 2200 字符，无法存储足够的上下文 | Layer 3 Wiki 持久化结构化知识，按需读取 |
| **检索靠关键词** | FTS5 全文搜索，换个说法就搜不到 | Qdrant 语义检索 + 元数据过滤 |
| **知识无积累** | 每次对话结束不自动沉淀，知识随 session 沉底 | Layer 2 自动提取 + Layer 3 定期编译，知识有复利效应 |

---

## 2. 系统架构 (Architecture)

```
+-----------------------------------------------------------+
|  Layer 3: Wiki (知识编译产物层)                              |
|  - 结构化 Markdown + 双向链接 [[like this]]                |
|  - index.md (内容目录) + log.md (时间线日志)               |
|  - LLM 定期编译，回答"是什么""怎么做"                         |
|  <- 从 Layer 2 编译而来                                    |
+-----------------------------------------------------------+
|  Layer 2: Session Index (对话检索引擎层)                    |
|  - Qdrant 存 embedding + metadata (session_id, 时间, 主题)  |
|  - 原始对话的语义索引，回答"当时说了什么""在哪里讨论的"        |
|  - 每个 chunk = {内容片段, session_id, 行号, 时间, embedding}|
|  <- 从 Layer 1 提取而来                                    |
+-----------------------------------------------------------+
|  Layer 1: Raw Sessions (原始数据层，不可变)                 |
|  - 完整对话记录 (.jsonl)                                   |
|  - 只读，永远不修改                                         |
+-----------------------------------------------------------+
```

### 2.1 检索优先级
1. **先查 Wiki**（已编译知识，最快最准）
2. **Wiki 不够 → 向量检索**定位到原始对话 chunk
3. **找到 chunk → 读取上下文**，用 `session_id + line_offset` 还原完整场景

---

## 3. Layer 1: Raw Sessions (原始数据层)

### 3.1 存储位置
`~/.hermes/sessions/*.jsonl`

### 3.2 特性
- **不可变 (Immutable)**：一旦写入，绝不修改
- **只读 (Read-only)**：系统只能读取，不能修改
- **完整性**：保留所有工具调用、模型输出、错误信息

### 3.3 数据格式
每行一条 JSON 消息，包含 role, content, timestamp 等字段。

---

## 4. Layer 2: Session Index (对话检索引擎层)

### 4.1 技术选型
| 组件 | 技术 | 理由 |
|---|---|---|
| **向量数据库** | Qdrant (Embedded 模式) | Rust 实现、性能优异、支持 payload filtering、增量更新 |
| **Embedding 模型** | BGE-M3 (FP16 量化) | 混合检索 (Dense+Sparse)、多语言、量化后内存占用低 |
| **Chunking 策略** | 按对话轮次切分 (按 role 边界) | 保留上下文完整性，避免跨轮次切断 |

### 4.1.1 Embedding 模型选型：BGE-M3 (FP16)

**选择 BGE-M3 的理由**：
1. **混合检索能力 (Dense + Sparse + Multi-Vector)**：
   - **Dense**：处理语义匹配（如"架构讨论"）。
   - **Sparse**：处理精确术语匹配（如"RNEYENC6"、"DESIGN.md"），这是纯 Dense 模型的盲区。
   - **Multi-Vector**：支持细粒度句子级检索，提升长文本召回率。
2. **FP16 量化 (Half-Precision)**：
   - 原始 FP32 模型约 2.8GB，FP16 压缩至 **~1.4GB**。
   - 精度损失极小（<1%），在 Apple Silicon (M1/M2/M3) 上利用 bfloat16 加速。
   - 内存占用约 **1.5GB**，对 Mac 友好。
3. **多语言支持**：原生支持中英双语，适合我们的混合语境。

**模型加载方式**：
```python
from sentence_transformers import SentenceTransformer

# 使用 torch.float16 (Apple Silicon 上自动使用 bfloat16)
model = SentenceTransformer("BAAI/bge-m3", model_kwargs={"torch_dtype": torch.float16})
# 首次下载 ~1.4GB，后续缓存到 ~/.cache/huggingface/
# 内存占用 ~1.5GB，支持稀疏检索 (Sparse) + 稠密检索 (Dense)
```

### 4.2 Qdrant Collection Schema

- **Vector size**: 1024 (BGE-M3 Dense 维度)
- **Distance**: Cosine
- **Optimizers**: memmap_threshold 20000 (超过 2 万条使用内存映射)

### 4.3 Metadata Payload
```json
{
    "session_id": "20260416_061427_b2ec7e87",
    "source_platform": "feishu",
    "timestamp": "2026-04-16T06:36:04.272835",
    "role": "assistant",
    "topic_tags": ["task_manager", "design", "architecture"],
    "line_offset": 8,
    "chunk_length": 2500,
    "has_tool_calls": false,
    "content_preview": "这是一个很好的系统设计问题..."
}
```

### 4.4 索引构建流程
1. 扫描 `~/.hermes/sessions/` 发现新 .jsonl 文件
2. 按对话轮次切分 chunk (保持完整性)
3. 调用 DashScope embedding API 生成向量
4. 批量写入 Qdrant (upsert 模式，按 session_id + line_offset 去重)
5. 更新 index.json (记录已索引的 sessions)

### 4.5 查询接口
```python
def search_sessions(query: str, filters: dict = None, top_k: int = 5) -> List[Chunk]:
    """语义搜索对话记录"""
```

---

## 5. Layer 3: Wiki (知识编译产物层)

### 5.1 存储位置
`~/.hermes/wiki/`

### 5.2 目录结构
```
~/.hermes/wiki/
├── pages/
│   ├── entities/           # 实体页 (项目、人物、概念)
│   ├── topics/             # 主题页 (架构、设计、流程)
│   └── decisions/          # 决策记录 (ADR)
├── index.md                # 内容目录 (自动维护)
├── log.md                  # 时间线日志 (append-only)
└── schema.md               # 规则配置 (LLM 的行为准则)
```

### 5.3 页面格式
```markdown
---
title: Task Manager 架构设计
created: 2026-04-16
updated: 2026-04-17
sources: [20260416_061427_b2ec7e87]
tags: [task-manager, architecture, design]
---

# Task Manager 架构设计

## 概述
基于 Agent 驱动的多维度个人任务管理系统...

## 核心概念
- [[实体模型]]：Task/Event/Project/Recurring/Milestone
- [[状态机]]：8 个状态 + Reopen 机制
- [[路径化标签]]：domain:context:sub_context

## 决策记录
- 选择 SQLite + FTS5 作为索引 (见 [[数据库选型]])
- 选择混合存储方案 (见 [[存储架构]])
```

### 5.4 编译流程 (Compile Pipeline)
1. 新对话结束 → 触发 Ingest
2. LLM 读取 chunk，提取知识单元
3. 更新/创建相关 Wiki 页面 (10-15 页/次)
4. 更新 index.md 和 log.md
5. 标记矛盾、更新交叉引用

### 5.5 健康检查 (Lint)
定期 (每周) 执行:
1. 扫描孤儿页 (无入链) → 建议补充链接或删除
2. 检测矛盾 (不同页面冲突) → 标记待确认
3. 补充缺失概念 (提到但无页面) → 创建新页面
4. 更新过期信息 → 标记需要更新

---

## 6. 操作工作流 (Operations)

### 6.1 Ingest (摄入)
- **触发**: 每次对话结束
- **执行者**: Hermes Agent (自动)
- **流程**: 扫描新 session → 切分 chunk → embedding → 写入 Qdrant → 提取关键知识 → 编译/更新 Wiki → 更新 index.json

### 6.2 Query (查询)
- **触发**: 用户提问 / Agent 需要上下文
- **执行者**: Hermes Agent
- **流程**: 先读 Wiki → 不够则向量检索 Layer 2 → 定位 session + line → 读取上下文 → 合成答案 → 高质量回答回写 Wiki

### 6.3 Filing (归档)
- **触发**: 产生高质量对话输出时
- **执行者**: LLM (自动) + 人类确认
- **流程**: 识别有价值内容 → 格式化 Markdown → 存入 Wiki → 更新 index/log

### 6.4 Lint (体检)
- **触发**: 每周自动执行 / 手动触发
- **执行者**: LLM Agent
- **流程**: 全局扫描一致性 → 修复矛盾 → 清理孤立页面 → 生成健康报告

---

## 7. API 接口定义

```python
class KnowledgeIndex:
    def ingest_session(session_path: str) -> dict
    def search(query: str, filters: dict = None, top_k: int = 5) -> List[Chunk]
    def get_session_context(session_id: str, line_offset: int, context_lines: int = 10) -> str

class KnowledgeWiki:
    def compile_chunk(chunk: Chunk) -> List[WikiUpdate]
    def query_wiki(query: str) -> WikiResult
    def lint_wiki() -> LintReport
    def add_page(page: WikiPage) -> bool

class KnowledgeBase:
    def query(query: str, mode: str = "auto") -> QueryResult
```

---

## 8. 目录结构

```
~/.hermes/knowledge/
├── DESIGN.md               # 本设计文档
├── config.yaml             # 配置文件
├── qdrant_db/              # Qdrant 嵌入式数据库
├── index.json              # 索引状态追踪
└── scripts/
    ├── ingest.py           # 索引构建脚本
    ├── compile.py          # Wiki 编译脚本
    ├── lint.py             # 健康检查脚本
    └── query.py            # 查询工具
```

---

## 9. 版本管理 (Versioning)

- **系统版本**: 遵循 SemVer
- **数据迁移**: Qdrant/Wiki 格式升级时自动迁移
- **索引重建**: 支持全量重建 (`knowledge rebuild --all`) 和增量更新

---

## 10. 工程标准与开发流程

遵循 `engineering-standard` skill 定义的全局规范。

### 开发阶段
- **Phase 1**: 设计文档 (当前阶段) → 用户批准
- **Phase 2**: 核心编码 → Claude Code 实现
- **Phase 3**: 全面测试 → 单元/冒烟/E2E
- **Phase 4**: 部署上线 → Dev/Test/Prod 隔离

### 质量门禁
- [ ] DESIGN.md 已批准
- [ ] Claude Code 编码
- [ ] 单元测试 > 80%
- [ ] E2E 测试通过
- [ ] 版本号已更新
