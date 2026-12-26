# Adapters — working with existing vaults that have their own conventions

`llm-wiki` is generic, but real vaults often already define their own layout, page types and red lines. **The vault's own schema wins.** This file explains how to recognise and follow common variations, with a worked example of a domain vault that has an `incoming/` drop folder, ownership labels and page-anchored parse caches.

## 1. Always inspect first

```bash
python "$SKILL/scripts/llmwiki.py" inspect --vault "<VAULT>" --json
```

Then read every schema file found (`AGENTS.md`, `CLAUDE.md`, `SCHEMA.md`). Note:

- Page types and folder names (`projects/`, `tech/`, `tenders/` … vs. the default `sources/`, `entities/` …).
- Required frontmatter fields (a domain vault might require `title`, `type`, `ownership`, `updated`; project pages may add `sources`, `tender_sources`, `has_tender` …).
- Special folders and rules: `incoming/` drop folder, `cache/` parsed text, `scripts/` extractors/auditors, `raw/` archive layout.
- Domain red lines (ownership isolation, confidentiality, citation style).

## 2. Worked example: a bid-document vault with ownership isolation

Suppose a vault follows this layout (all names are illustrative — read the actual vault schema):

- `AGENTS.md` — maintainer constitution (main schema).
- `raw/` — immutable originals, possibly grouped as `raw/<year>-<project>/<side>/` plus a historical folder.
- `incoming/` — drop folder for new files; the vault's own extractor archives them into `raw/` and empties `incoming/`.
- `cache/parsed/` — page-anchored Markdown extracted from PDF/DOCX by a vault script.
- `scripts/` — `extract_docs.py` (parse, OCR, archive), `audit_wiki.py` (vault-specific lint), `search_wiki.py` (keyword search).
- `wiki/` — `index.md`, `overview.md`, `log.md`, plus domain folders such as `projects/`, `tenders/`, `tech/`, `commercial/`, `company/`, `pricing/`, `entities/`, `playbooks/`, and an Obsidian Bases dashboard `.base` file.

### Query

1. Read the schema (`AGENTS.md`) and `wiki/index.md`.
2. Use the vault's own search script if present, or the generic `llmwiki.py search`.
3. Read the project/topic pages; verify key figures in `cache/parsed/` or `raw/` and cite page numbers.
4. Cite `[[WikiPage]]` plus the original file and page (e.g. `raw/... P.12`). If a fact comes from a page labelled `ownership: reference_only` (another company's bid kept as reference), say so and remind the user that company credentials and personnel must be replaced with the user's own.
5. Do not write unless asked. A high-value answer may be filed under a playbook/query folder after asking the user, then update `wiki/index.md` and `wiki/log.md`.

### Ingest

Follow the vault schema exactly. Typical flow:

1. User puts new files in `incoming/` and asks to ingest.
2. Run the vault's extractor (e.g. `python scripts/extract_docs.py --incoming`) which parses documents (possibly with local OCR) and writes page-anchored Markdown to `cache/parsed/`.
3. Read the parsed text; identify project, customer, agency, procurement method, budget limit, scoring weights, mandatory clauses, and the bidder (own vs. reference).
4. Create/update the project page and relevant domain pages; only own-company qualifications/people may update the `company/` folder.
5. Update `wiki/index.md`, `wiki/overview.md`, append `## [YYYY-MM-DD] ingest | ...` to `wiki/log.md`.
6. Archive originals with the vault's own command (e.g. `--archive-incoming --archive-mode project-split --project-dir "YYYY-项目名"`), keeping `incoming/` empty.
7. Run the vault's audit script and `llmwiki.py lint`; both should report zero errors.

### Lint

1. Run the vault's own audit script (frontmatter, broken links, orphans, index coverage, ownership red lines).
2. Run `python "$SKILL/scripts/llmwiki.py" lint --vault "<VAULT>" --required-fields "title,type,ownership,updated"` for generic structural checks.
3. Do semantic checks by reading: stale qualifications, conflicting specs for the same item, missing entity pages, index/overview consistency.
4. Fix and append `## [YYYY-MM-DD] lint | ...` to `wiki/log.md`.

### Typical red lines in such vaults

- `raw/` is the read-only source of truth; originals are never modified.
- Every project page and derived page carries an ownership label (`self | reference_only | mixed`).
- The own-company folder must never contain other companies' qualifications, financials, personnel or contract performance. `reference_only` material may only inform technical approach, generic commercial wording and price structure.
- Every `reference_only` project page starts with a visible warning callout; facts cite raw file and page.
- After any `wiki/` change, run the vault audit script.
- Commercial data is sensitive: never publish vault content to external services unless the user explicitly asks.

## 3. Other common variations

| Variation | How to adapt |
|---|---|
| Multiple domains in one vault (`<domain>/raw/`, `<domain>/wiki/`) as in some public skills | Resolve the domain the user means before acting; read the domain's own index; never silently pick a domain when several exist |
| Vault keeps wiki pages at root or under custom folders | Trust `inspect` output and the schema; do not create default folders that conflict |
| Vault has no schema file | Follow `SKILL.md` defaults; offer to create an `AGENTS.md` from `references/schema-template.md` (do not create it silently inside an existing vault unless the user agrees) |
| Vault uses relative Markdown links instead of wikilinks | `llmwiki.py lint` checks both; write links in the style the vault already uses |
| Vault has its own audit/search scripts | Prefer them for vault-specific checks; use `llmwiki.py` as an additional generic check |
| Vault has an `incoming/` workflow | Use the vault's documented ingest/archive commands rather than copying files ad hoc |
| Obsidian vault | Direct Markdown operations are enough; use Obsidian CLI only when the user wants UI actions (open note, Bases, properties) and Obsidian is running |
