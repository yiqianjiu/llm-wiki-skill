#!/usr/bin/env python3
"""End-to-end tests for llmwiki.py on synthetic vaults (no real data)."""
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "llmwiki.py"


def run(*args):
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True, encoding="utf-8")


def write(path: Path, text: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


DEFAULT_BODY = "正文内容足够长，用于满足最小长度检查要求，从而避免触发过短警告；本句为合成测试数据。"


def page(title, ptype="concept", body=DEFAULT_BODY, sources=None, extra=""):
    src = "\n".join(f'  - "{s}"' for s in (sources or []))
    src_block = f"sources:\n{src}\n" if sources else ""
    return f'---\ntitle: "{title}"\ntype: {ptype}\nupdated: 2026-12-26\n{src_block}{extra}---\n\n# {title}\n\n{body}\n'


class VaultTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="llmwiki-test-"))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def init(self, name="test-vault"):
        vault = self.tmp / name
        r = run("init", "--vault", str(vault), "--json")
        self.assertEqual(r.returncode, 0, r.stderr)
        return vault

    def test_init_creates_skeleton(self):
        vault = self.init()
        for rel in ["AGENTS.md", "wiki/index.md", "wiki/log.md", "raw", "wiki/sources", "wiki/entities", "wiki/concepts", "wiki/queries"]:
            self.assertTrue((vault / rel).exists(), rel)
        self.assertIn("test-vault", (vault / "AGENTS.md").read_text(encoding="utf-8"))

    def test_init_never_overwrites(self):
        vault = self.init()
        marker = "# custom schema"
        write(vault / "AGENTS.md", marker)
        r = run("init", "--vault", str(vault), "--json")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual((vault / "AGENTS.md").read_text(encoding="utf-8"), marker)
        data = json.loads(r.stdout)
        self.assertIn("AGENTS.md", data["kept"])

    def test_inspect_counts(self):
        vault = self.init()
        write(vault / "raw/a.md", "raw source")
        write(vault / "wiki/concepts/c1.md", page("C1"))
        r = run("inspect", "--vault", str(vault), "--json")
        self.assertEqual(r.returncode, 0, r.stderr)
        info = json.loads(r.stdout)
        self.assertEqual(info["raw_files"], 1)
        self.assertEqual(info["pages"], 3)  # index, log, c1
        self.assertIn("AGENTS.md", info["schemas"])
        self.assertIn("concepts", info["folders"])

    def test_clean_vault_passes_lint(self):
        vault = self.init()
        write(vault / "raw/src.md", "source text")
        write(vault / "wiki/sources/s.md", page("S", "summary", sources=["raw/src.md"]))
        write(vault / "wiki/concepts/c.md", page("C", "concept", "本页链接到 [[S]] 与 [[index]] 两个页面，用于验证链接解析和索引登记检查。", sources=["raw/src.md"]))
        write(vault / "wiki/index.md", page("index", "index", "- [[S]] — summary\n- [[C]] — concept\n- 索引条目说明文字，用于满足最小正文长度要求。"))
        write(vault / "wiki/log.md", page("log", "index", "操作日志记录内容说明，用于满足最小正文长度要求，不会触发过短警告。"))
        r = run("lint", "--vault", str(vault), "--strict", "--json")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        report = json.loads(r.stdout)
        self.assertEqual(report["errors"], [])
        self.assertEqual(report["warnings"], [])
        self.assertTrue(report["ok"])

    def test_lint_detects_broken_link(self):
        vault = self.init()
        write(vault / "wiki/concepts/c.md", page("C", body="链接到 [[不存在的页面]] 结束。"))
        write(vault / "wiki/index.md", page("IndexPage", "index", "- [[C]] — concept"))
        r = run("lint", "--vault", str(vault), "--json")
        self.assertEqual(r.returncode, 1)
        report = json.loads(r.stdout)
        self.assertTrue(any("断链" in e and "不存在的页面" in e for e in report["errors"]), report["errors"])

    def test_lint_detects_missing_frontmatter_and_fields(self):
        vault = self.init()
        write(vault / "wiki/concepts/nofm.md", "# No frontmatter\n\n正文内容足够长，满足长度检查要求，不会触发过短警告。")
        write(vault / "wiki/concepts/nofield.md", "---\ntitle: X\nupdated: 2026-12-26\n---\n\n# X\n\n正文内容足够长，满足长度检查要求，不会触发过短警告。")
        r = run("lint", "--vault", str(vault), "--json")
        report = json.loads(r.stdout)
        self.assertTrue(any("nofm.md" in e and "Frontmatter" in e for e in report["errors"]), report["errors"])
        self.assertTrue(any("nofield.md" in e and "type" in e for e in report["errors"]), report["errors"])

    def test_lint_detects_orphan_and_unindexed(self):
        vault = self.init()
        write(vault / "wiki/concepts/c.md", page("C"))
        write(vault / "wiki/index.md", page("IndexPage", "index", "no links here"))
        r = run("lint", "--vault", str(vault), "--json")
        report = json.loads(r.stdout)
        self.assertTrue(any("孤立页" in w and "c.md" in w for w in report["warnings"]), report["warnings"])
        self.assertTrue(any("未登记在 index.md" in w and "c.md" in w for w in report["warnings"]), report["warnings"])

    def test_lint_detects_missing_source_and_duplicate_stem(self):
        vault = self.init()
        write(vault / "wiki/sources/a.md", page("A", "summary", sources=["raw/missing.md"]))
        write(vault / "wiki/entities/a.md", page("A2", "entity"))
        r = run("lint", "--vault", str(vault), "--json")
        report = json.loads(r.stdout)
        self.assertTrue(any("sources" in w and "raw/missing.md" in w for w in report["warnings"]), report["warnings"])
        self.assertTrue(any("重复页面名" in e for e in report["errors"]), report["errors"])

    def test_relative_markdown_links(self):
        vault = self.init()
        write(vault / "wiki/concepts/c.md", page("C", body="本页通过相对 Markdown 链接指向来源摘要页 [S](../sources/s.md)，用于测试链接解析。"))
        write(vault / "wiki/sources/s.md", page("S", "summary", body="本摘要页返回概念页 [C](../concepts/c.md)，用于测试相对路径链接解析是否正确。"))
        write(vault / "wiki/index.md", page("index", "index", "- [C](concepts/c.md)\n- [S](sources/s.md)\n- 索引条目说明文字，用于满足最小正文长度要求。"))
        r = run("lint", "--vault", str(vault), "--strict", "--json")
        self.assertEqual(r.returncode, 0, r.stdout)
        write(vault / "wiki/concepts/c.md", page("C", body="本页通过相对 Markdown 链接指向不存在的页面 [missing](../sources/nope.md)，用于测试断链检测。"))
        r = run("lint", "--vault", str(vault), "--json")
        report = json.loads(r.stdout)
        self.assertTrue(any("断链" in e and "nope.md" in e for e in report["errors"]), report["errors"])

    def test_search_and_filters(self):
        vault = self.init()
        write(vault / "wiki/concepts/radar.md", page("Radar", "concept", "相控阵 radar antenna 方案。", extra="ownership: self\ntags:\n  - bid-wiki\n"))
        write(vault / "wiki/concepts/other.md", page("Other", "entity", "无关内容。"))
        r = run("search", "--vault", str(vault), "--query", "radar 相控阵", "--type", "concept", "--json")
        data = json.loads(r.stdout)
        self.assertEqual(data["total"], 1)
        self.assertTrue(data["hits"][0]["path"].endswith("radar.md"))
        r = run("search", "--vault", str(vault), "--query", "radar", "--tag", "bid-wiki", "--json")
        self.assertEqual(json.loads(r.stdout)["total"], 1)
        r = run("search", "--vault", str(vault), "--query", "radar", "--ownership", "reference_only", "--json")
        self.assertEqual(json.loads(r.stdout)["total"], 0)

    def test_lint_does_not_modify_vault_and_raw_hash_stable(self):
        vault = self.init()
        raw = vault / "raw/src.md"
        write(raw, "immutable source bytes")
        before = hashlib.sha256(raw.read_bytes()).hexdigest()
        write(vault / "wiki/sources/s.md", page("S", "summary", sources=["raw/src.md"]))
        write(vault / "wiki/index.md", page("IndexPage", "index", "- [[S]] — summary"))
        run("lint", "--vault", str(vault), "--json")
        self.assertEqual(hashlib.sha256(raw.read_bytes()).hexdigest(), before)

    def test_two_vaults_are_independent(self):
        v1 = self.init("vault-one")
        v2 = self.init("vault-two")
        write(v1 / "wiki/concepts/only-in-one.md", page("OnlyOne"))
        r1 = run("inspect", "--vault", str(v1), "--json")
        r2 = run("inspect", "--vault", str(v2), "--json")
        self.assertEqual(json.loads(r1.stdout)["pages"], 3)
        self.assertEqual(json.loads(r2.stdout)["pages"], 2)
        self.assertFalse((v2 / "wiki/concepts/only-in-one.md").exists())

    def test_sample_vault_is_clean(self):
        sample = ROOT / "examples" / "sample-vault"
        r = run("lint", "--vault", str(sample), "--strict", "--json")
        self.assertEqual(r.returncode, 0, r.stdout)
        report = json.loads(r.stdout)
        self.assertEqual(report["errors"], [])
        self.assertEqual(report["warnings"], [])

    def test_custom_required_fields(self):
        vault = self.init()
        write(vault / "wiki/concepts/c.md", page("C"))  # no ownership field
        r = run("lint", "--vault", str(vault), "--required-fields", "title,type,ownership,updated", "--json")
        report = json.loads(r.stdout)
        self.assertTrue(any("ownership" in e for e in report["errors"]), report["errors"])

    def test_lint_handles_obsidian_escaped_table_links_and_anchors(self):
        vault = self.init()
        write(vault / "wiki/sources/s.md", page("S", "summary", sources=["raw/src.md"]))
        write(vault / "wiki/concepts/c.md", page("C", body="表格：| 项 | 链接 |\n| --- | --- |\n| 1 | [[S\\|显示名]] |\n另见 [[s#小节]]。"))
        write(vault / "raw/src.md", "source text")
        write(vault / "wiki/index.md", page("index", "index", "- [[S]] — summary\n- [[C]] — concept\n- 索引条目说明文字，用于满足最小正文长度要求。"))
        r = run("lint", "--vault", str(vault), "--strict", "--json")
        self.assertEqual(r.returncode, 0, r.stdout)


if __name__ == "__main__":
    unittest.main()
