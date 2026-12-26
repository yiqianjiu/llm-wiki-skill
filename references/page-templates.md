# Page templates (defaults for vaults without their own conventions)

Use the vault's own templates when they exist. Otherwise these defaults follow the Karpathy LLM Wiki pattern.

## Common frontmatter

```yaml
---
title: "Page title"
type: summary | entity | concept | comparison | synthesis | query
updated: YYYY-MM-DD
sources:
  - "raw/path/to/source.md"
tags:
  - llm-wiki
---
```

- `updated` is required on every page (including `index.md` and `log.md` when they carry frontmatter).
- `sources` lists raw files (vault-relative paths) that back the page. Omit or leave empty only for pure navigation pages.
- Filenames: use a stable, descriptive name; kebab-case for English (`llm-wiki-pattern.md`), natural names are fine for Chinese (`LLM-Wiki-理念.md`). Avoid duplicate stems across folders.

## 1. Source summary (`type: summary`)

Path: `wiki/sources/<slug>.md` — one per ingested raw source.

```markdown
---
title: "<Source title>"
type: summary
updated: YYYY-MM-DD
source_url: "<optional>"
sources:
  - "raw/<path to source>"
tags: [summary]
---

# <Source title>

> 一句话说明这份来源是什么、为什么重要。

## 核心要点
- 要点 1（出处：raw/... P.N）
- 要点 2

## 关键数据 / 事实
| 项目 | 内容 | 出处 |
| :--- | :--- | :--- |
| ... | ... | P.N |

## 与现有知识的关系
- 更新了哪些实体/概念页；是否与已有结论冲突（列出并标“待核实”）。

## 关联
- [[相关实体页]] · [[相关概念页]]
```

## 2. Entity (`type: entity`)

Path: `wiki/entities/<name>.md` — one per named thing (person, org, product, project, standard, place, tool, dataset…).

```markdown
---
title: "<Entity name>"
type: entity
updated: YYYY-MM-DD
sources:
  - "raw/..."
tags: [entity]
---

# <Entity name>

> 一句话定义。

## 基本信息
- ...

## 在各来源中的记载
| 来源 | 要点 |
| :--- | :--- |
| [[Source summary]] | ... |

## 关联
- [[相关概念]] · [[相关实体]]
```

## 3. Concept / topic (`type: concept`)

Path: `wiki/concepts/<slug>.md` — cross-source thematic synthesis.

```markdown
---
title: "<Concept>"
type: concept
updated: YYYY-MM-DD
sources:
  - "raw/..."
tags: [concept]
---

# <Concept>

> 一句话定义。

## 核心观点
- ...（出处：...）

## 证据与案例
| 来源 | 证据/数据 |
| :--- | :--- |
| [[...]] | ... |

## 争议 / 未决问题
- ...

## 关联
- [[相关概念]] · [[相关实体]]
```

## 4. Comparison (`type: comparison`)

Path: `wiki/comparisons/<a>-vs-<b>.md`

```markdown
---
title: "<A> vs <B>"
type: comparison
updated: YYYY-MM-DD
sources:
  - "raw/..."
tags: [comparison]
---

# <A> vs <B>

> 一句话结论。

| 维度 | A | B | 出处 |
| :--- | :--- | :--- | :--- |
| ... | ... | ... | ... |

## 结论与适用场景
- ...
```

## 5. Synthesis (`type: synthesis`)

Path: `wiki/syntheses/<claim-slug>.md` — a higher-order conclusion drawn across pages.

```markdown
---
title: "<Synthesis title>"
type: synthesis
updated: YYYY-MM-DD
sources:
  - "raw/..."
tags: [synthesis]
---

# <Synthesis title>

> 核心论点。

## 论证
- ...（区分“来源事实”与“推断”）

## 依据页面
- [[...]] · [[...]]

## 不确定性
- ...
```

## 6. Filed query (`type: query`)

Path: `wiki/queries/<YYYY-MM-DD>-<slug>.md` — only when the user asks to save an answer.

```markdown
---
title: "<Question>"
type: query
updated: YYYY-MM-DD
sources:
  - "raw/..."
tags: [query]
---

# <Question>

> 直接回答。

## 依据
- [[Wiki page]] — ...

## 说明
- 回答日期、适用范围、未决问题。
```
