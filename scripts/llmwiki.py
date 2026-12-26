#!/usr/bin/env python3
"""llmwiki.py — deterministic helper CLI for the llm-wiki Agent Skill.

Subcommands:
  init     Create a new LLM Wiki vault skeleton (never overwrites existing files).
  inspect  Detect a vault layout, schema files, page counts and types.
  search   Keyword search over wiki Markdown pages with frontmatter filters.
  lint     Structural health checks: frontmatter, links, orphans, index coverage, sources.

The script only does mechanical checks. Reading, synthesis, contradiction
detection and writing knowledge pages are the LLM's job (see SKILL.md).
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import re
import sys
from pathlib import Path
from urllib.parse import unquote

try:  # PyYAML is optional; a small fallback parser keeps the CLI dependency-free.
    import yaml  # type: ignore
except Exception:  # pragma: no cover
    yaml = None

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

SCHEMA_CANDIDATES = ["AGENTS.md", "CLAUDE.md", "SCHEMA.md"]
SYSTEM_STEMS = {"index", "log"}
DEFAULT_REQUIRED = ["title", "type", "updated"]
FM_RE = re.compile(r"\A---[ \t]*\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|\Z)", re.S)
WIKILINK_RE = re.compile(r"!?\[\[([^\[\]]+?)\]\]")
MDLINK_RE = re.compile(r"(?<!!)\[[^\]\n]*\]\(\s*<?([^)\s>]+)>?(?:\s+[\"'][^\"']*[\"'])?\s*\)")
SCHEME_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")

INDEX_TEMPLATE = """---
title: "{name} · 知识库总目录"
type: index
updated: {date}
---

# {name} · 知识库总目录

> 本页是 LLM 与人的检索入口：按类别列出全部知识页，每页附一句话摘要。每次 Ingest、保存问答或 Lint 修复后同步更新。

## 来源摘要（sources）

（暂无）

## 实体（entities）

（暂无）

## 概念与主题（concepts）

（暂无）

## 对比与分析（comparisons / syntheses）

（暂无）

## 已归档问答（queries）

（暂无）
"""

LOG_TEMPLATE = """---
title: "知识库操作日志"
type: index
updated: {date}
---

# 操作日志（Append-only）

> 只追加，不改写历史。每条以 `## [YYYY-MM-DD] <init|ingest|query|lint|fix> | <摘要>` 开头。

## [{date}] init | 初始化知识库
- 创建 raw/、wiki/ 骨架与默认 Schema（AGENTS.md）。
"""


def eprint(*args):
    print(*args, file=sys.stderr)


def rel_posix(path: Path, root: Path) -> str:
    try:
        return str(path.relative_to(root)).replace("\\", "/")
    except ValueError:
        return str(path)


def split_frontmatter(text: str):
    """Return (raw_frontmatter_or_None, body)."""
    m = FM_RE.match(text)
    if not m:
        return None, text
    return m.group(1), text[m.end():]


def _coerce_scalar(value: str):
    v = value.strip()
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
        return v[1:-1]
    low = v.lower()
    if low in ("true", "yes"):
        return True
    if low in ("false", "no"):
        return False
    if low in ("null", "~", ""):
        return None
    if re.fullmatch(r"-?\d+", v):
        try:
            return int(v)
        except ValueError:
            return v
    if v.startswith("[") and v.endswith("]"):
        inner = v[1:-1].strip()
        if not inner:
            return []
        return [_coerce_scalar(x) for x in inner.split(",")]
    return v


def _mini_yaml(raw: str) -> dict:
    """Fallback parser for simple key: value / key:\n  - item frontmatter."""
    data: dict = {}
    current_key = None
    for line in raw.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if re.match(r"^\s*-\s+", line) and current_key:
            item = re.sub(r"^\s*-\s+", "", line)
            if not isinstance(data.get(current_key), list):
                data[current_key] = []
            data[current_key].append(_coerce_scalar(item))
            continue
        m = re.match(r"^([A-Za-z0-9_\-]+)\s*:\s*(.*)$", line)
        if not m:
            continue
        key, value = m.group(1), m.group(2)
        if value.strip() == "":
            data[key] = []
            current_key = key
        else:
            data[key] = _coerce_scalar(value)
            current_key = None
    return data


def parse_frontmatter(text: str):
    """Return (frontmatter_dict_or_None, body, error_or_None)."""
    raw, body = split_frontmatter(text)
    if raw is None:
        return None, body, None
    if yaml is not None:
        try:
            data = yaml.safe_load(raw)
        except Exception as exc:  # noqa: BLE001
            return {}, body, f"YAML 解析错误: {exc}"
        if data is None:
            data = {}
        if not isinstance(data, dict):
            return {}, body, "Frontmatter 不是键值映射"
        return data, body, None
    return _mini_yaml(raw), body, None


def strip_code(text: str) -> str:
    """Remove fenced code blocks and inline code so links inside them are ignored."""
    out = []
    fence = None
    for line in text.splitlines():
        s = line.strip()
        if fence is None:
            if s.startswith("```") or s.startswith("~~~"):
                fence = s[:3]
                continue
            out.append(line)
        else:
            if s.startswith(fence):
                fence = None
    cleaned = "\n".join(out)
    return re.sub(r"`[^`\n]*`", "", cleaned)


def wikilink_targets(body: str):
    targets = []
    for m in WIKILINK_RE.finditer(strip_code(body)):
        raw = m.group(1)
        target = re.split(r"\\?\|", raw, maxsplit=1)[0]
        target = target.split("#", 1)[0].strip()
        if target:
            targets.append(target)
    return targets


def mdlink_targets(body: str):
    return [m.group(1).strip() for m in MDLINK_RE.finditer(strip_code(body))]


class VaultIndex:
    def __init__(self, vault: Path):
        self.vault = vault
        self.pages = sorted((vault / "wiki").rglob("*.md")) if (vault / "wiki").is_dir() else []
        self.stems: dict = {}
        self.stems_lower: dict = {}
        self.names = set()
        self.relpaths = set()
        for p in vault.rglob("*"):
            if not p.is_file():
                continue
            self.names.add(p.name)
            self.relpaths.add(rel_posix(p, vault))
        for p in self.pages:
            self.stems.setdefault(p.stem, []).append(p)
            self.stems_lower.setdefault(p.stem.lower(), []).append(p)

    def canonical_stem(self, name: str):
        if name in self.stems:
            return name
        matches = self.stems_lower.get(name.lower())
        if matches:
            return matches[0].stem
        return None

    def resolve_wikilink(self, target: str, page: Path) -> bool:
        t = target.strip().replace("\\", "/")
        if not t:
            return True
        t_noext = t[:-3] if t.endswith(".md") else t
        stem = Path(t_noext).name
        if stem in self.stems or stem.lower() in self.stems_lower:
            return True
        if Path(t).name in self.names:
            return True
        for base in (self.vault, page.parent):
            for cand in (t, t + ".md"):
                if (base / cand).exists():
                    return True
        return False

    def resolve_mdlink(self, href: str, page: Path) -> bool:
        h = href.strip().strip("<>")
        if not h or h.startswith("#") or SCHEME_RE.match(h):
            return True
        h = h.split("#", 1)[0].split("?", 1)[0]
        h = unquote(h).replace("\\", "/")
        if not h:
            return True
        for base in (page.parent, self.vault):
            if (base / h).exists():
                return True
        return False


def load_pages(vault: Path):
    pages = []
    wiki = vault / "wiki"
    if not wiki.is_dir():
        return pages
    for p in sorted(wiki.rglob("*.md")):
        try:
            text = p.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            text = p.read_text(encoding="utf-8", errors="replace")
        fm, body, err = parse_frontmatter(text)
        pages.append({"path": p, "rel": rel_posix(p, vault), "stem": p.stem, "text": text,
                      "fm": fm or {}, "body": body, "fm_error": err, "has_fm": fm is not None})
    return pages


def cmd_init(args) -> int:
    vault = Path(args.vault).expanduser().resolve()
    if vault.exists() and not vault.is_dir():
        eprint(f"错误: {vault} 已存在且不是目录")
        return 2
    template = Path(__file__).resolve().parent.parent / "references" / "schema-template.md"
    if not template.is_file():
        eprint(f"错误: 找不到 Schema 模板 {template}")
        return 2
    name = args.name or vault.name
    today = _dt.date.today().isoformat()
    created, kept = [], []
    for d in ["raw", "wiki", "wiki/sources", "wiki/entities", "wiki/concepts",
              "wiki/comparisons", "wiki/syntheses", "wiki/queries"]:
        p = vault / d
        if p.is_dir():
            kept.append(d + "/")
        else:
            p.mkdir(parents=True, exist_ok=True)
            created.append(d + "/")
    files = {
        vault / "AGENTS.md": template.read_text(encoding="utf-8")
            .replace("{{VAULT_NAME}}", name).replace("{{DATE}}", today),
        vault / "wiki" / "index.md": INDEX_TEMPLATE.replace("{name}", name).replace("{date}", today),
        vault / "wiki" / "log.md": LOG_TEMPLATE.replace("{date}", today),
    }
    for path, content in files.items():
        if path.exists():
            kept.append(rel_posix(path, vault))
            continue
        path.write_text(content, encoding="utf-8", newline="\n")
        created.append(rel_posix(path, vault))
    if args.json:
        print(json.dumps({"vault": str(vault), "created": created, "kept": kept}, ensure_ascii=False, indent=2))
    else:
        print(f"Vault: {vault}")
        print(f"Created: {len(created)}")
        for c in created:
            print(f"  + {c}")
        if kept:
            print(f"Kept existing (not overwritten): {len(kept)}")
            for k in kept:
                print(f"  = {k}")
    return 0


def cmd_inspect(args) -> int:
    vault = Path(args.vault).expanduser().resolve()
    info = {"vault": str(vault), "exists": vault.is_dir()}
    if not vault.is_dir():
        if args.json:
            print(json.dumps(info, ensure_ascii=False, indent=2))
        else:
            eprint(f"错误: 知识库目录不存在: {vault}")
        return 2
    info["schemas"] = [n for n in SCHEMA_CANDIDATES if (vault / n).is_file()]
    info["raw_exists"] = (vault / "raw").is_dir()
    info["wiki_exists"] = (vault / "wiki").is_dir()
    raw_files = [p for p in (vault / "raw").rglob("*") if p.is_file()] if info["raw_exists"] else []
    info["raw_files"] = len(raw_files)
    pages = load_pages(vault)
    by_type: dict = {}
    for pg in pages:
        t = str(pg["fm"].get("type") or ("(missing)" if pg["stem"] not in SYSTEM_STEMS else "index"))
        by_type[t] = by_type.get(t, 0) + 1
    info["pages"] = len(pages)
    info["by_type"] = by_type
    info["index"] = any(pg["stem"] == "index" for pg in pages)
    info["log"] = any(pg["stem"] == "log" for pg in pages)
    wiki_dir = vault / "wiki"
    info["folders"] = sorted(d.name for d in wiki_dir.iterdir() if d.is_dir()) if wiki_dir.is_dir() else []
    info["has_ownership_field"] = any("ownership" in pg["fm"] for pg in pages)
    if args.json:
        print(json.dumps(info, ensure_ascii=False, indent=2))
    else:
        print(f"Vault: {vault}")
        print(f"Schema files: {info['schemas'] or '(none)'}")
        print(f"raw/: {info['raw_files']} file(s)  |  wiki/: {info['pages']} Markdown page(s)")
        print(f"index.md: {info['index']}  |  log.md: {info['log']}  |  ownership field present: {info['has_ownership_field']}")
        print(f"wiki/ folders: {info['folders'] or '(none)'}")
        print("Pages by type: " + (", ".join(f"{k}={v}" for k, v in sorted(by_type.items())) or "(none)"))
    return 0


def cmd_search(args) -> int:
    vault = Path(args.vault).expanduser().resolve()
    if not (vault / "wiki").is_dir():
        eprint(f"错误: 找不到 {vault / 'wiki'}")
        return 2
    terms = [t.lower() for t in (args.query or "").split() if t.strip()]
    hits = []
    for pg in load_pages(vault):
        fm = pg["fm"]
        if args.type and str(fm.get("type", "")) != args.type:
            continue
        if args.ownership and str(fm.get("ownership", "")) != args.ownership:
            continue
        if args.domain:
            dom = fm.get("domain", [])
            dom_str = " ".join(dom) if isinstance(dom, list) else str(dom)
            if args.domain.lower() not in dom_str.lower():
                continue
        if args.tag:
            tags = fm.get("tags", [])
            if isinstance(tags, str):
                tags = [tags]
            if args.tag.lower() not in [str(t).lower() for t in tags]:
                continue
        text_lower = pg["text"].lower()
        if terms and not all(t in text_lower for t in terms):
            continue
        score = sum(text_lower.count(t) for t in terms)
        snippet = ""
        if terms:
            idx = text_lower.find(terms[0])
            start = max(0, idx - 60)
            end = min(len(pg["text"]), idx + 160)
            snippet = re.sub(r"\s+", " ", pg["text"][start:end]).strip()
        else:
            snippet = str(fm.get("title", pg["stem"]))
        hits.append({"path": pg["rel"], "title": str(fm.get("title", pg["stem"])),
                     "type": str(fm.get("type", "")), "ownership": str(fm.get("ownership", "")),
                     "score": score, "snippet": snippet})
    hits.sort(key=lambda h: (-h["score"], h["path"]))
    total = len(hits)
    hits = hits[: args.limit]
    if args.json:
        print(json.dumps({"total": total, "hits": hits}, ensure_ascii=False, indent=2))
    else:
        print(f"Found {total} page(s):")
        for h in hits:
            print(f"- [{h['type'] or '-'}] {h['path']}")
            print(f"  {h['snippet']}")
    return 0


def lint_vault(vault: Path, required_fields):
    report = {"vault": str(vault), "pages": 0, "errors": [], "warnings": [], "info": []}
    errors, warnings, info = report["errors"], report["warnings"], report["info"]
    wiki = vault / "wiki"
    if not wiki.is_dir():
        errors.append("缺少 wiki/ 目录")
        return report
    pages = load_pages(vault)
    report["pages"] = len(pages)
    idx = VaultIndex(vault)
    by_stem = idx.stems
    for stem, paths in by_stem.items():
        if len(paths) > 1:
            errors.append("重复页面名 [[%s]]: %s" % (stem, ", ".join(rel_posix(p, vault) for p in paths)))
    if not any(pg["stem"] == "index" for pg in pages):
        errors.append("缺少 wiki/index.md（内容目录）")
    if not any(pg["stem"] == "log" for pg in pages):
        warnings.append("缺少 wiki/log.md（操作日志）")
    index_targets = set()
    inbound = {stem: 0 for stem in by_stem}
    titles: dict = {}
    for pg in pages:
        rel, body, fm = pg["rel"], pg["body"], pg["fm"]
        if not pg["has_fm"]:
            errors.append(f"{rel}: 缺少 YAML Frontmatter")
        elif pg["fm_error"]:
            errors.append(f"{rel}: {pg['fm_error']}")
        else:
            missing = [k for k in required_fields if k not in fm or fm[k] in (None, "")]
            if missing:
                errors.append(f"{rel}: 缺少必填字段 {missing}")
            srcs = fm.get("sources") or []
            if isinstance(srcs, str):
                srcs = [srcs]
            for s in srcs:
                if not isinstance(s, str) or not s.strip():
                    continue
                if SCHEME_RE.match(s.strip()) or s.startswith("#") or "*" in s or "?" in s:
                    continue
                if not (vault / s).exists():
                    warnings.append(f"{rel}: sources 列出的路径不存在: {s}")
            title = str(fm.get("title", "")).strip()
            if title:
                titles.setdefault(title, []).append(rel)
        if len(re.sub(r"\s+", "", body)) < 30:
            warnings.append(f"{rel}: 正文为空或过短（< 30 个非空白字符）")
        for target in wikilink_targets(body):
            if not idx.resolve_wikilink(target, pg["path"]):
                errors.append(f"{rel}: 断链 [[{target}]]")
                continue
            t_stem = Path(target[:-3] if target.endswith(".md") else target).name
            canon = idx.canonical_stem(t_stem)
            if canon is None:
                continue
            if canon != pg["stem"]:
                inbound[canon] += 1
            if pg["stem"] == "index":
                index_targets.add(canon)
        for href in mdlink_targets(body):
            if not idx.resolve_mdlink(href, pg["path"]):
                errors.append(f"{rel}: 断链 ({href})")
                continue
            h = href.strip().strip("<>").split("#", 1)[0].split("?", 1)[0]
            h = unquote(h).replace("\\", "/")
            if not h.lower().endswith(".md"):
                continue
            resolved = None
            for base in (pg["path"].parent, vault):
                cand = (base / h).resolve()
                if cand.is_file():
                    resolved = cand
                    break
            if resolved is not None:
                for p2 in by_stem.get(resolved.stem, []):
                    if p2.resolve() == resolved:
                        if resolved.stem != pg["stem"]:
                            inbound[resolved.stem] += 1
                        if pg["stem"] == "index":
                            index_targets.add(resolved.stem)
                        break
    for pg in pages:
        stem = pg["stem"]
        if stem in SYSTEM_STEMS:
            continue
        if inbound.get(stem, 0) == 0:
            warnings.append(f"{pg['rel']}: 孤立页（没有其他页面链接到它）")
        if stem not in index_targets:
            warnings.append(f"{pg['rel']}: 未登记在 index.md")
    for title, rels in titles.items():
        if len(rels) > 1:
            info.append("多个页面使用同一标题 \"%s\": %s" % (title, ", ".join(rels)))
    return report


def cmd_lint(args) -> int:
    vault = Path(args.vault).expanduser().resolve()
    if not vault.is_dir():
        eprint(f"错误: 知识库目录不存在: {vault}")
        return 2
    required = [f.strip() for f in args.required_fields.split(",") if f.strip()]
    report = lint_vault(vault, required)
    ok = not report["errors"] and not (args.strict and report["warnings"])
    report["counts"] = {"errors": len(report["errors"]), "warnings": len(report["warnings"]), "info": len(report["info"])}
    report["ok"] = ok
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(f"=== LLM Wiki Lint · {vault} ===")
        print(f"Markdown pages: {report['pages']}")
        for label, key in (("Errors", "errors"), ("Warnings", "warnings"), ("Info", "info")):
            print(f"{label}: {len(report[key])}")
            for item in report[key]:
                print(f"  - {item}")
        print("LINT PASS" if ok else "LINT FAILED")
    return 0 if ok else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="llmwiki.py", description="Deterministic helper CLI for the llm-wiki Agent Skill")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("init", help="Create a new vault skeleton (never overwrites existing files)")
    p.add_argument("--vault", required=True, help="Path of the knowledge-base directory")
    p.add_argument("--name", default="", help="Human-readable vault name (default: folder name)")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_init)

    p = sub.add_parser("inspect", help="Detect vault layout, schema files and page counts")
    p.add_argument("--vault", required=True)
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_inspect)

    p = sub.add_parser("search", help="Keyword search over wiki pages (space-separated terms = AND)")
    p.add_argument("--vault", required=True)
    p.add_argument("--query", "-q", default="")
    p.add_argument("--type", default="")
    p.add_argument("--tag", default="")
    p.add_argument("--ownership", default="")
    p.add_argument("--domain", default="")
    p.add_argument("--limit", type=int, default=20)
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_search)

    p = sub.add_parser("lint", help="Structural lint of the wiki (read-only)")
    p.add_argument("--vault", required=True)
    p.add_argument("--json", action="store_true")
    p.add_argument("--strict", action="store_true", help="Warnings also fail the check")
    p.add_argument("--required-fields", default=",".join(DEFAULT_REQUIRED),
                   help="Comma-separated frontmatter fields required on every page")
    p.set_defaults(func=cmd_lint)
    return parser


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
