# llm-wiki-skill

**A vault-agnostic Agent Skill for [Karpathy's LLM Wiki pattern](https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f): query, ingest, initialize and lint any local Markdown knowledge base — just point the agent at its path.**

Unlike RAG (retrieving chunks from raw documents on every question), an LLM Wiki is a **persistent, interlinked Markdown knowledge base that the LLM incrementally builds and maintains** between immutable raw sources and the human reader. This skill packages the discipline into one reusable skill: the same `llm-wiki` works for any vault, any topic.

## What it does

| Operation | Trigger examples | Writes to the vault? |
|---|---|---|
| **Query** | "用 llm-wiki 查 @D:\My-Wiki：某主题有哪些相关项目？" | Read-only by default; saved answers only when asked |
| **Ingest** | "把 @D:\资料\新文件.pdf 入库到 @D:\My-Wiki" | Yes: wiki pages, `index.md`, `log.md`; raw originals never modified |
| **Lint** | "对 @D:\Research-Wiki 执行 lint" | Report only by default; fixes after confirmation |
| **Init** | "在 @D:\NewWiki 初始化一个 LLM Wiki" | Creates skeleton only; never overwrites |

## How the skill works

1. **Resolve the vault path** — the user names it (e.g. `@D:\My-Wiki`), or `LLM_WIKI_PATH` is set. Never hard-coded; asks when ambiguous.
2. **Read the vault's own schema** — `AGENTS.md` / `CLAUDE.md` / `SCHEMA.md`. Existing conventions (page types, red lines, citation style) win over the defaults.
3. **Run the operation** following `SKILL.md` and `references/workflows.md`: read `wiki/index.md` first for queries; compile into summaries/entities/concepts for ingest; structural checks via the helper CLI plus semantic checks by reading for lint.

## Repository layout

```text
llm-wiki-skill/
├─ SKILL.md                    # Skill entry: triggers, path resolution, rules, operation summaries
├─ references/
│  ├─ workflows.md             # Detailed Query / Ingest / Lint / Init procedures
│  ├─ page-templates.md        # Default page formats (summary, entity, concept, comparison, synthesis, query)
│  ├─ schema-template.md       # Default vault schema copied to AGENTS.md by `init`
│  └─ adapters.md              # Working with existing vaults (domain vaults with their own schema)
├─ scripts/llmwiki.py          # Deterministic helper CLI: init / inspect / search / lint
├─ examples/sample-vault/      # Tiny synthetic vault (no real data) showing the layout
├─ tests/test_smoke.py         # End-to-end tests on synthetic vaults
├─ REFERENCES.md               # Sources studied (Karpathy gist + public implementations)
├─ LICENSE                     # MIT
└─ README.md
```

## Install

**DSH (this harness):** copy or clone the repository into the skills folder:

```powershell
git clone https://github.com/yiqianjiu/llm-wiki-skill.git "$env:USERPROFILE\.dsh\skills\llm-wiki"
```

The folder name under `skills/` should be `llm-wiki` (the skill `name`). Restart or start a new session so the skill catalog refreshes.

**Other Agent Skills-compatible tools:** place the folder in the tool's skills directory (e.g. `~/.claude/skills/llm-wiki`, `.agents/skills/llm-wiki`). `SKILL.md` follows the Agent Skills `name` + `description` frontmatter convention.

**Requirements:** Python 3.10+ for the optional helper CLI. Standard library only; PyYAML is used when present (a basic fallback parser is built in). No network access needed for core operations.

## Usage examples

```text
读取 @D:\My-Wiki，用 llm-wiki 技能查询：<你的问题>？要求附 Wiki 页面和原始出处。
用 llm-wiki 技能对 @D:\Research-Wiki 执行 lint，先只报告问题，不要修改。
用 llm-wiki 技能把 @D:\incoming\paper.pdf 入库到 @D:\Research-Wiki，更新相关实体和概念页。
用 llm-wiki 技能在 @D:\My-Wiki 初始化一个关于竞品分析的知识库。
```

You can also set `LLM_WIKI_PATH` when you refer to "my wiki" without a path:

```powershell
$env:LLM_WIKI_PATH = "D:\My-Wiki"
```

## Helper CLI

```bash
python scripts/llmwiki.py inspect --vault "<VAULT>" [--json]
python scripts/llmwiki.py search  --vault "<VAULT>" --query "term1 term2" [--type T] [--tag T] [--ownership O] [--domain D] [--limit N] [--json]
python scripts/llmwiki.py lint    --vault "<VAULT>" [--json] [--strict] [--required-fields "title,type,updated"]
python scripts/llmwiki.py init    --vault "<VAULT>" [--name NAME] [--json]
```

- `inspect` — detect schema files, folder layout, page counts by type.
- `search` — keyword (AND) search over wiki pages with frontmatter filters.
- `lint` — structural checks: frontmatter validity/required fields, broken wikilinks and relative Markdown links, duplicate page names, orphan pages, pages missing from `index.md`, missing `sources:` paths, short/empty pages. Exit code 0 on pass, 1 on failure (errors, or warnings with `--strict`).
- `init` — create `raw/`, `wiki/` category folders, `wiki/index.md`, `wiki/log.md`, `AGENTS.md`; never overwrites existing files.

## Default vault layout (new vaults)

```text
<vault>/
├─ AGENTS.md            # schema
├─ raw/                 # immutable sources
└─ wiki/
   ├─ index.md          # content catalog
   ├─ log.md            # append-only operation log
   ├─ sources/          # one summary page per ingested source
   ├─ entities/         # people, orgs, products, standards, places…
   ├─ concepts/         # cross-source themes
   ├─ comparisons/      # A vs B pages
   ├─ syntheses/        # higher-order conclusions
   └─ queries/          # filed answers (only on request)
```

## Design principles

- **Raw sources are immutable** — the agent reads them, never rewrites them.
- **The wiki is owned by the LLM** — summaries, entities, concepts, comparisons and syntheses are created and updated by the agent.
- **The schema is configuration** — each vault's `AGENTS.md`/`CLAUDE.md`/`SCHEMA.md` defines structure and workflows; the skill adapts to it.
- **Compile, don't just retrieve** — ingest integrates new sources into existing pages and records contradictions instead of overwriting.
- **Citations and traceability** — facts link to wiki pages and raw sources; inference is marked.
- **Report before mutating** — lint is report-only by default; saved queries and fixes need confirmation.
- **No vault data in this repo** — examples and tests are synthetic.

## Tests

```bash
python -m unittest discover -s tests -v
```

## Sources and prior art

See [REFERENCES.md](REFERENCES.md). Primary source: Andrej Karpathy's [LLM Wiki gist](https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f). Public skills by wpzero, Hermes Agent (NousResearch), SuperCodeAgents and others were reviewed for inspiration; this repository is an independent implementation.

## License

MIT — see [LICENSE](LICENSE).