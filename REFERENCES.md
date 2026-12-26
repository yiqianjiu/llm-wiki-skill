# References and prior art

This skill is an original, vault-agnostic implementation of the LLM Wiki pattern. The following public sources were studied while designing it; wording in this repository is our own.

## Primary source

- **Andrej Karpathy, "LLM Wiki" (gist)** — https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f
  - Core idea: raw sources (immutable) + wiki (LLM-owned Markdown) + schema (agent instructions); operations Ingest / Query / Lint; `index.md` content catalog and append-only `log.md`; optional CLI tools (e.g. qmd); Obsidian as the IDE.

## Public implementations reviewed (not copied)

- **wpzero/karpathy-llm-wiki** — https://github.com/wpzero/karpathy-llm-wiki — skill packaging with page types summary/entity/concept/comparison/synthesis/archive, domain folders, templates in `references/`.
- **NousResearch/hermes-agent — optional skill `llm-wiki`** — https://github.com/NousResearch/hermes-agent/blob/main/optional-skills/research/llm-wiki/SKILL.md — `WIKI_PATH` env var, schema file, raw/entities/concepts/comparisons/queries folders.
- **SuperCodeAgents/karpathy-llm-wiki — SCHEMA.md** — https://github.com/SuperCodeAgents/karpathy-llm-wiki/blob/main/SCHEMA.md — practical schema: page conventions, ingest/query/lint step lists, log entry shapes.
- **kvokov/oh-my-ai — skills/llm-wiki** — https://github.com/kvokov/oh-my-ai/blob/main/skills/llm-wiki/SKILL.md — skill description and workflow framing.
- **astro-han/karpathy-llm-wiki** — https://github.com/astro-han/karpathy-llm-wiki — two-directory raw/wiki skill.

## Design choices specific to this skill

- **Vault path is always explicit** (user-named or `LLM_WIKI_PATH`), never hard-coded; the same skill works for any vault.
- **Existing vaults are adapted, not overwritten**: the skill reads `AGENTS.md` / `CLAUDE.md` / `SCHEMA.md` and follows the vault's own conventions (see `references/adapters.md`, with a bid-document vault as an example).
- **Deterministic helper CLI** (`scripts/llmwiki.py`) handles mechanical checks (frontmatter, links, orphans, index coverage) with Python standard library only; LLM handles reading, synthesis and semantic lint.
- **Lint is report-only by default**; fixes and saved queries require user confirmation.
- **Raw sources are never modified**; Ingest copies or registers sources, never rewrites originals.
- **No data is shipped with the skill**: examples and tests use synthetic content only.