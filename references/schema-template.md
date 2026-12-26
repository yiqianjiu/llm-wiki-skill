# {{VAULT_NAME}} · LLM Wiki 知识库维护规范

> 本文件是知识库的 Schema 层，由 `llm-wiki` Skill 的 `init` 生成（{{DATE}}）。它告诉任何 LLM Agent：知识库怎么组织、页面怎么写、Ingest / Query / Lint 怎么做。可随使用共同演进。

## 一、三层架构

- `raw/`：**原始资料层，只读不可变**。用户整理的真实来源（文章、论文、记录、数据）。Agent 只读，不改写、不删除。
- `wiki/`：**知识层，由 LLM 编写维护**。持久化、互相链接的 Markdown 页面：来源摘要、实体、概念、对比、综合、归档问答。
- 本文件（Schema）：约定页面格式、引用规范与工作流。每次操作前先读它。

## 二、目录结构

```text
raw/                  # 原始资料（只读）
wiki/
  index.md            # 内容目录：按类别列出全部页面与一句话摘要（每次 ingest 更新）
  log.md              # 操作日志：只追加，前缀 ## [YYYY-MM-DD] <op> | <摘要>
  sources/            # 来源摘要页（type: summary），每个来源一页
  entities/           # 实体页（type: entity）
  concepts/           # 概念/主题页（type: concept）
  comparisons/        # 对比页（type: comparison）
  syntheses/          # 综合/论点页（type: synthesis）
  queries/            # 经用户确认后沉淀的问答页（type: query）
```

## 三、页面规范

1. 每个 `wiki/**/*.md` 必须有 YAML Frontmatter：`title`、`type`、`updated`（YYYY-MM-DD）必填；`sources` 列出支撑该页的 `raw/` 相对路径。
2. 页面类型：`summary | entity | concept | comparison | synthesis | query`；`index.md` / `log.md` 为导航页（`type: index`）。
3. 内部链接使用 `[[文件名]]` 或 `[[文件名|显示名]]`（表格内转义为 `[[文件名\|显示名]]`）；也可使用相对 Markdown 链接 `[标题](相对路径.md)`。每个知识页至少被 `index.md` 链接一次，并尽量互链。
4. 事实可追溯：关键数字、日期、结论注明来源文件，能到页码/章节就到页码/章节。没有出处的内容标为推断。
5. 不编造、不静默覆盖冲突：新来源与旧结论矛盾时，在相关页面写明双方说法、出处与“待核实”。
6. 合并优先于新建：同一实体/概念只有一个主页面；新来源先更新已有页面，确属新主题才新建。

## 四、三大工作流

### Ingest（新增入库）
1. 确认新来源；保证原始内容不被改动（放入 `raw/` 或登记已有 `raw/` 路径）。
2. 提取文本（按知识库现有工具/可读性；扫描件无 OCR 时如实说明）。
3. 阅读并理解；先看 `wiki/index.md` 与相关已有页面。
4. 写/更新：来源摘要页 → 相关实体页 → 相关概念页 → 必要的对比/综合页；标注冲突。
5. 更新 `wiki/index.md`；向 `wiki/log.md` 追加 `## [YYYY-MM-DD] ingest | <标题>`。
6. 运行 Lint 验证。

### Query（问答）
1. 先读 `wiki/index.md`，必要时用 `scripts/llmwiki.py search` 或知识库自带检索。
2. 深入阅读候选页，关键结论核对 `raw/` 原文出处。
3. 回答附 `[[Wiki页面]]` 与原始出处；区分来源事实与推断。
4. 默认只读；高价值回答经用户确认后可沉淀为 `wiki/queries/` 页面并更新索引与日志。

### Lint（体检）
1. 运行 `python scripts/llmwiki.py lint --vault "<本库路径>"` 做结构检查（Frontmatter、断链、孤立页、未索引页等）。
2. LLM 语义体检：页面间矛盾、过时结论、缺失页面/交叉引用、资料空白。
3. 默认只报告；用户确认后修复并重跑 Lint，追加日志。

## 五、更新日志格式

`## [YYYY-MM-DD] <init|ingest|query|lint|fix> | <摘要>`，正文 2–5 条要点。只追加，不改写历史。
