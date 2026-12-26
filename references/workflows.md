# Workflows — Query / Ingest / Lint / Init

All commands below assume `<VAULT>` is the resolved knowledge-base root (the folder that contains `raw/`, `wiki/` and a schema file). Paths are shown for bash; on PowerShell quote paths the same way. `$SKILL` is this skill's directory.

## 1. Query (read-only by default)

**Goal:** answer the user's question from the compiled wiki, with traceable citations, without re-deriving everything from raw sources.

1. `python "$SKILL/scripts/llmwiki.py" inspect --vault "<VAULT>"` — confirm layout.
2. Read the vault schema (`AGENTS.md` / `CLAUDE.md` / `SCHEMA.md`) and `wiki/index.md`. The index is the first retrieval entry.
3. Shortlist candidate pages from the index; for large vaults also run `search --vault "<VAULT>" --query "term1 term2"` (terms are ANDed). Use `--type`, `--tag`, `--ownership`, `--domain` to filter.
4. Read the shortlisted pages **in full**. Follow `[[wikilinks]]` / relative links to related pages (entity → project → topic).
5. When a claim is numeric, legal, or contested, verify against the source listed in the page's frontmatter `sources:` — open the raw file or the vault's parsed cache (e.g. `cache/parsed/`) and note the page/section.
6. Write the answer:
   - Lead with the direct answer.
   - Cite each wiki page as `[[Page Name]]` and original evidence as `raw/... P.N` when available.
   - Mark inference vs. sourced fact; state uncertainty or conflicts plainly.
   - If the vault has ownership rules, label which project/owner each fact comes from.
7. Do **not** write files unless the user asks to file the answer. If they ask:
   - create a page under the vault's query/playbook folder (default `wiki/queries/`) using the query template;
   - update `wiki/index.md`; append `## [YYYY-MM-DD] query | <title>` to `wiki/log.md`;
   - run lint afterwards.

## 2. Ingest (incremental compile)

**Goal:** turn a new source into integrated, interlinked wiki knowledge — not just a summary.

### 2.1 Locate and protect the source

- If the vault has an `incoming/` drop folder and the new file is there, use the vault's own flow first (see `adapters.md`).
- Otherwise the user gives a file path, URL, or pasted text.
- The raw bytes must remain unchanged. Options, in order of preference:
  1. The file already lives in `raw/` — only read it.
  2. Copy it into `raw/<topic>/` (or `raw/<year>-<project>/...` per the vault's layout) without altering content; record `sha256` before/after if practical.
  3. If the vault's rule says `incoming/` originals are archived to `raw/` by a script, run that script per the vault schema.
- For URLs: fetch the page, save a faithful text/Markdown copy under `raw/` if the vault accepts it, and record the URL and retrieval date.

### 2.2 Extract readable text

- `.md` / `.txt` — read directly.
- `.pdf` / `.docx` / `.doc` — prefer the vault's own extractor (`scripts/extract_docs.py` or similar) which may write page-anchored Markdown to `cache/parsed/`. Otherwise use available local tools.
- Scanned PDFs / images without OCR available: stop and tell the user OCR is needed. Never fabricate.
- For long documents, read in sections; keep page numbers/section headings for citations.

### 2.3 Understand before writing

- Extract: core claims, key numbers/dates, named entities (people, orgs, products, projects, standards, places), concepts/themes, contradictions with existing wiki content.
- Read existing related pages (via index + search) so you update rather than duplicate.

### 2.4 Write / update pages

Follow the vault's own page types and frontmatter. If it has none, use the defaults in `page-templates.md`:

1. **Source summary** — always. One page per ingested source in `wiki/sources/` (or the vault's equivalent). Includes frontmatter (`type: summary`, `sources:` pointing to the raw file), key points, key data, open questions.
2. **Entities** — for each significant named entity, update the existing entity page (add this source to its references, refine facts) or create a new one in `wiki/entities/`.
3. **Concepts / topics** — for each theme, update the existing concept page with new evidence and synthesis, or create one in `wiki/concepts/`.
4. **Comparisons / syntheses** — when the source enables a cross-source comparison or a higher-level conclusion, create or update one in `wiki/comparisons/` or `wiki/syntheses/`.
5. **Contradictions** — when new data conflicts with an existing claim, add a clearly labelled "冲突 / 待核实" note on the affected page(s) with both sources; do not silently overwrite.
6. **Navigation** — update `wiki/index.md` (add/refresh entries grouped by category with one-line summaries) and, if present, `overview.md` / dashboards.
7. **Log** — append to `wiki/log.md`: `## [YYYY-MM-DD] ingest | <source title>` with 2–5 bullets of what changed.

### 2.5 Verify

- Run `python "$SKILL/scripts/llmwiki.py" lint --vault "<VAULT>"` and, if the vault has its own audit script (e.g. `scripts/audit_wiki.py`), run it too.
- Confirm raw file hashes are unchanged.
- Report: files created/updated, pages touched, conflicts found, lint result.

### Batch mode

- Process multiple sources sequentially; keep per-source summaries; update shared entity/concept pages after each source so later ones see earlier updates.
- For a vault with many existing pages, prefer updating existing pages over creating near-duplicates.

## 3. Lint (health check)

**Goal:** keep the wiki consistent as it grows.

### 3.1 Deterministic checks

```bash
python "$SKILL/scripts/llmwiki.py" lint --vault "<VAULT>"
```

Checks: missing/invalid YAML frontmatter, missing required fields (`title`, `type`, `updated` by default), broken `[[wikilinks]]` and relative Markdown links, duplicate page names, orphan pages (no inbound links), pages not listed in `index.md`, missing `sources:` paths (warning), very short/empty pages, missing index/log. If the vault has its own audit script, run that too and merge results.

Use `--required-fields` to match the vault's own required fields. Use `--strict` to treat warnings as failure.

### 3.2 Semantic checks (LLM reading)

Read `index.md`, overview and a sample of pages across categories; then look for:

- **Contradictions** between pages or between a page and its raw source (same metric, different values).
- **Stale claims** superseded by a newer source (old certificate status, old price, old standard version).
- **Missing pages** for concepts/entities mentioned frequently but lacking their own page.
- **Missing cross-references** between clearly related pages.
- **Thin coverage / data gaps** and suggested new questions or sources to look for.
- **Duplicated pages** covering the same concept under different names.

### 3.3 Report and fix

- Output a report grouped as Errors / Warnings / Suggestions, each with file path and a concrete fix.
- Default: do not modify anything. If the user asks to fix, apply fixes, re-run lint, append `## [YYYY-MM-DD] lint | ...` to `wiki/log.md` (with counts), and report remaining issues.

## 4. Init (new vault)

```bash
python "$SKILL/scripts/llmwiki.py" init --vault "<VAULT>" --name "<Name>"
```

- Creates `raw/`, `wiki/{sources,entities,concepts,comparisons,syntheses,queries}/`, `wiki/index.md`, `wiki/log.md`, `AGENTS.md` (from `schema-template.md`).
- Never overwrites existing files; safe to re-run.
- After init, tell the user how to add the first source (put it in `raw/` or give a path and ask to ingest).

## 5. Log entry format

```markdown
## [YYYY-MM-DD] ingest | Source Title
- 新增摘要页 [[...]]
- 更新实体页 [[...]]、概念页 [[...]]
- 冲突：[[...]] 与 ... 不一致，已标注待核实
- Lint：errors=0 warnings=2
```

Operation keywords: `init`, `ingest`, `query`, `lint`, `fix`.
