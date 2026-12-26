#!/usr/bin/env python3
"""interlinked CLI: deterministic init, apply, inspect, orchestrate, autonomy (incl. simulate, homograph guard, fail-closed config), hook, receipt, emit-mcp, schema, ui, TUI wizard, check, check-update, verify, budget, guard, pr-check, fragment (incl. preview), posture, install-hooks, cochange, impact, validate-pack, run, scan-skills, map, tasks (with --owner-pid lease liveness), doctor, emit-ci, upgrade, and 18-tool read-only MCP server."""

from __future__ import annotations

import argparse
import ast
import datetime
import difflib
import fnmatch
import functools
import hashlib
import http.server
import json
import math
import os
import re
import secrets
import socket
import stat
import subprocess
import sys
import tempfile
import threading
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from pathlib import Path
from typing import Any, BinaryIO, Iterable, TextIO

CLI_FALLBACK_VERSION = "19.0.0"
SUBCOMMAND_ALIASES: dict[str, str] = {
    "status": "doctor",
    "health": "doctor",
    "ship": "pr-check",
    "pr": "pr-check",
    "sync": "upgrade",
    "update": "upgrade",
    "setup": "init",
    "web": "ui",
    "dashboard": "ui",
    "team": "orchestrate",
    "swarm": "orchestrate",
    "permissions": "autonomy",
    "perms": "autonomy",
    "proof": "receipt",
    "telemetry": "receipt",
}
COMMAND_SHIM_SPECS: tuple[tuple[str, str, str, str], ...] = (
    (
        "orchestrate",
        "agent-orchestration",
        'orchestrate plan --target . --goal "<goal>" --write-tasks',
        "Plan disjoint multi-agent worker shards, task leases, and blind verifier gate.",
    ),
    (
        "doctor",
        "audit-context",
        "doctor --target .",
        "Run unified 0-100 harness health dashboard and prioritized remediations.",
    ),
    (
        "ship",
        "git-pr-workflow",
        "pr-check --target .",
        "Evaluate PR scope isolation, LOC budget, and Draft PR readiness.",
    ),
    (
        "audit",
        "convergent-audit",
        "verify --target .",
        "Run bounded convergent security, architecture, and fitness audit.",
    ),
    (
        "spec",
        "spec-feature",
        "impact --target .",
        "Author lean Given/When/Then acceptance spec and map blast radius.",
    ),
    (
        "gc",
        "garbage-collect",
        "doctor --target . --check-update",
        "Sweep stale assurance SHAs, expired retire-when tags, and context entropy.",
    ),
    (
        "handoff",
        "session-handoff",
        "tasks --target . list",
        "Write concise gitignored .agents/handoff.md before switching sessions or agents.",
    ),
)

DEFAULT_UPSTREAM_REPO = "https://github.com/SamKeightley/interlinked"
DEFAULT_UPSTREAM_MANIFEST_URL = "https://raw.githubusercontent.com/SamKeightley/interlinked/main/manifest.json"
LOCK_REL = ".agents/interlinked.lock.json"
INDEX_REL = ".agents/INDEX.md"
FITNESS_REL = ".agents/fitness.json"
AUTONOMY_REL = ".agents/autonomy.json"
HOOKS_REL = ".agents/hooks.json"
CURSOR_HOOKS_REL = ".cursor/hooks.json"
OPENCODE_PLUGIN_REL = ".opencode/plugins/interlinked/index.js"
GEMINI_SETTINGS_REL = ".gemini/settings.json"
CODEX_HOOKS_REL = ".codex/hooks.json"
COPILOT_HOOKS_REL = ".github/hooks/interlinked.json"
WINDSURF_HOOKS_REL = ".windsurf/hooks.json"
RECEIPT_REL = ".agents/.receipt.json"
MCP_REL = ".mcp.json"
HOOK_RUNTIMES: tuple[str, ...] = (
    "antigravity",
    "claude",
    "cursor",
    "opencode",
    "gemini",
    "codex",
    "copilot",
    "windsurf",
)
INSTALL_HOOK_AGENTS: tuple[str, ...] = ("git",) + HOOK_RUNTIMES
TASKS_REL = ".agents/tasks.json"
EMBED_CLI_REL = ".agents/interlinked.py"
LEDGER_REL = "docs/assurance-ledger.md"
PACKS_HEADING = "## Installed Stack & Domain Packs"
STEALTH_START = "# >>> interlinked stealth >>>"
STEALTH_END = "# <<< interlinked stealth <<<"
HOOK_START = "# >>> interlinked hook >>>"
HOOK_END = "# <<< interlinked hook <<<"
VALID_POSTURES = ("standard", "raised", "locked")
AUTONOMY_PROFILES: dict[int, str] = {
    0: "supervised",
    1: "readonly-verify",
    2: "standard",
    3: "branch-autonomous",
    4: "full-autonomous",
}
AUTONOMY_NAME_TO_LEVEL: dict[str, int] = {
    **{name: lvl for lvl, name in AUTONOMY_PROFILES.items()},
    **{str(lvl): lvl for lvl in AUTONOMY_PROFILES},
}
RECEIPT_HISTORY_CAP = 100
PROTECTED_FILES = {"AGENTS.md", "docs/architecture.md", "docs/assurance-ledger.md"}
THIN_ROOT_SHIMS = (
    "CLAUDE.md",
    "GEMINI.md",
    "CONVENTIONS.md",
    ".clinerules",
    ".windsurfrules",
    ".roorules",
    ".continuerules",
    ".junie/guidelines.md",
    ".github/copilot-instructions.md",
)
PLACEHOLDER_RE = re.compile(r"\{\{[A-Z][A-Z0-9_]*\}\}")
LINK_RE = re.compile(r"(?<!!)\[[^\]]+\]\(([^)]+)\)")
FENCE_RE = re.compile(r"```.*?```", re.S)
FENCE_OPEN_RE = re.compile(r"^\s{0,3}(`{3,}|~{3,})")
INLINE_CODE_RE = re.compile(r"`[^`\n]+`")
MANAGED_BLOCK_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
MANAGED_SHA_RE = re.compile(r"^[0-9a-fA-F]{64}$")
MANAGED_OPEN_RE = re.compile(r"<!--\s*interlinked:managed\b([^>]*)-->")
MANAGED_CLOSE_RE = re.compile(r"<!--\s*/interlinked:managed\s*-->")
MANAGED_ATTR_RE = re.compile(r"""([A-Za-z_][A-Za-z0-9_-]*)=("[^"]*"|'[^']*'|\S+)""")
MANAGED_SAFE_COMMENT_RE = re.compile(
    r"^\s*(?:/interlinked:managed|interlinked:managed(?:\s+(?:id=[A-Za-z0-9._-]+|source=[A-Za-z0-9._/-]+|sha256=[0-9a-fA-F]{64}))+)\s*$"
)
FRAGMENT_MARKER = "<!-- interlinked:fragments -->"
VALID_FRAGMENT_KINDS = ("breaking", "added", "changed", "fixed", "removed", "note", "decision", "tombstone")
PR_LOCKFILE_NAMES = {
    "cargo.lock",
    "package-lock.json",
    "pnpm-lock.yaml",
    "yarn.lock",
    "bun.lock",
    "bun.lockb",
    "poetry.lock",
    "uv.lock",
    "go.sum",
}
SHA_CELL_RE = re.compile(r"`([0-9a-fA-F]{7,40})`")
RETIRE_WHEN_RE = re.compile(r"\[retire-when\s*:\s*([^\]]+)\]", re.I)
ISO_DATE_RE = re.compile(r"\b(\d{4}-\d{2}-\d{2})\b")
PACK_ID_RE = re.compile(r"^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$")
INDEX_LINK_RE = re.compile(r"^\./(rules/[^)\s]+\.md|skills/[a-z][a-z0-9-]*/SKILL\.md)$")
TARGET_RULE_RE = re.compile(r"^\.agents/rules/[^\s/]+\.md$")
TARGET_SKILL_RE = re.compile(r"^\.agents/skills/([a-z][a-z0-9-]*)/SKILL\.md$")
TARGET_SKILL_ASSET_RE = re.compile(r"^\.agents/skills/([a-z][a-z0-9-]*)/(scripts|references|assets)/.+")
SKIP_WALK_DIRS = {".git", "node_modules", ".venv", "venv", "target", "dist", "build", "__pycache__"}
FITNESS_SKIP_DIRS = SKIP_WALK_DIRS | {".agents"}
PLACEHOLDER_SECRET_MARKERS = (
    "example",
    "sample",
    "placeholder",
    "changeme",
    "your_",
    "your-",
    "replace_me",
    "dummy",
    "fake",
    "test_",
    "xxxx",
    "00000000",
    "12345678",
    "<",
    "{{",
)
BLOCKED_STAGED_NAMES = {".env", "id_rsa", "id_ed25519", "id_ecdsa", "id_dsa"}
ALLOWED_ENV_SUFFIXES = (".example", ".sample", ".template", ".dist")
PACK_ALLOWED_KEYS = {
    "$schema",
    "id",
    "name",
    "description",
    "detectFiles",
    "globs",
    "recommendedCommands",
    "fitnessDefaults",
    "files",
    "indexEntries",
}
MCP_MAX_OUTPUT_BYTES = 16 * 1024
MCP_PROTOCOL_VERSION = "2024-11-05"


@functools.lru_cache(maxsize=1)
def _secret_patterns() -> tuple[tuple[tuple[str, re.Pattern[str]], ...], re.Pattern[str]]:
    patterns: tuple[tuple[str, re.Pattern[str]], ...] = (
        ("private-key", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA |PGP )?PRIVATE KEY-----")),
        ("aws-access-key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
        ("github-token", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9_]{36,}|github_pat_[A-Za-z0-9_]{22,})\b")),
        ("slack-token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b")),
        ("google-api-key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
        ("stripe-live-key", re.compile(r"\bsk_live_[0-9A-Za-z]{24,}\b")),
        ("anthropic-key", re.compile(r"\bsk-ant-[A-Za-z0-9_-]{20,}\b")),
        ("openai-key", re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9_-]{24,}\b")),
    )
    generic_re = re.compile(
        r"""(?i)\b(?:api[_-]?key|secret[_-]?key|access[_-]?token|auth[_-]?token|private[_-]?key|client[_-]?secret|password|passwd)\b\s*[:=]\s*(['"])([^'"\r\n]{16,})\1"""
    )
    return patterns, generic_re


@functools.lru_cache(maxsize=1)
def _guard_patterns() -> dict[str, re.Pattern[str]]:
    return {
        "ai_trailer": re.compile(
            r"(?im)^(?:co-authored-by|authored-by|signed-off-by)\s*:\s*.*(?:claude|anthropic|openai|chatgpt|copilot|cursor|gemini|antigravity|devin|aider|noreply@anthropic\.com).*$|^.*generated\s+(?:with|by)\s+(?:claude|chatgpt|copilot|cursor|ai\b).*$"
        ),
        "dangerous_git": re.compile(
            r"(?i)\bgit\b.*\s(?:--no-verify|-n\b.*commit|push\b.*(?:--force|-f)\b.*\b(?:main|master)\b)"
        ),
        "git_commit": re.compile(r"(?i)\bgit\s+(?:-C\s+\S+\s+)?commit\b"),
    }


def _posix(path: str | Path) -> str:
    s = Path(path).as_posix()
    while s.startswith("./"):
        s = s[2:]
    return s


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _dedup(items: list[str]) -> list[str]:
    return list(dict.fromkeys(items))


def _glob_to_regex(pattern: str) -> re.Pattern[str]:
    pat = _posix(pattern)
    out: list[str] = ["^"]
    i, n = 0, len(pat)
    while i < n:
        if pat[i : i + 3] == "**/":
            out.append("(?:.*/)?")
            i += 3
        elif pat[i : i + 2] == "**":
            out.append(".*")
            i += 2
        elif pat[i] == "*":
            out.append("[^/]*")
            i += 1
        elif pat[i] == "?":
            out.append("[^/]")
            i += 1
        elif pat[i] == "[":
            j = pat.find("]", i + 1)
            if j == -1:
                out.append(r"\[")
                i += 1
            else:
                cls = pat[i + 1 : j]
                if cls.startswith("!"):
                    cls = "^" + cls[1:]
                out.append(f"[{cls}]")
                i = j + 1
        else:
            out.append(re.escape(pat[i]))
            i += 1
    out.append("$")
    return re.compile("".join(out))


def _glob_match(rel_posix: str, pattern: str) -> bool:
    return _glob_to_regex(pattern).match(_posix(rel_posix)) is not None


def _detect_newline(target: Path) -> str:
    ec = target / ".editorconfig"
    if ec.is_file():
        text = ec.read_text(encoding="utf-8", errors="ignore").lower()
        if re.search(r"^\s*end_of_line\s*=\s*crlf\s*$", text, re.M):
            return "\r\n"
        if re.search(r"^\s*end_of_line\s*=\s*lf\s*$", text, re.M):
            return "\n"
    ga = target / ".gitattributes"
    if ga.is_file():
        text = ga.read_text(encoding="utf-8", errors="ignore").lower()
        if "eol=crlf" in text and "eol=lf" not in text:
            return "\r\n"
    return "\n"


def _encode(text: str, newline: str) -> bytes:
    norm = text.replace("\r\n", "\n").replace("\r", "\n")
    return (norm.replace("\n", newline) if newline != "\n" else norm).encode("utf-8")


def _write_text(path: Path, text: str, newline: str, dry_run: bool) -> bytes:
    data = _encode(text, newline)
    if not dry_run:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    return data


def _git(repo: Path, *args: str, timeout: int = 10) -> subprocess.CompletedProcess[str] | None:
    try:
        return subprocess.run(
            ["git", "-C", str(repo), *args],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
            timeout=timeout,
        )
    except (OSError, subprocess.SubprocessError):
        return None


def _git_head(repo: Path) -> str:
    res = _git(repo, "rev-parse", "HEAD")
    return res.stdout.strip() if res and res.returncode == 0 and res.stdout.strip() else "unknown"


def _git_changed_files(target: Path, base: str | None = None) -> list[str]:
    """Return sorted posix repo-relative modified, staged, and untracked non-ignored files."""
    target = target.resolve()
    chk = _git(target, "rev-parse", "--is-inside-work-tree")
    if not chk or chk.returncode != 0:
        return []

    found: set[str] = set()
    untracked = _git(target, "ls-files", "--others", "--exclude-standard")
    if untracked and untracked.returncode == 0:
        found.update(_posix(ln.strip()) for ln in untracked.stdout.splitlines() if ln.strip())

    for gargs in (("diff", "--name-only"), ("diff", "--cached", "--name-only")):
        res = _git(target, *gargs)
        if res and res.returncode == 0:
            found.update(_posix(ln.strip()) for ln in res.stdout.splitlines() if ln.strip())

    if base is not None:
        r_base = _git(target, "diff", "--name-only", base)
        if r_base and r_base.returncode == 0:
            found.update(_posix(ln.strip()) for ln in r_base.stdout.splitlines() if ln.strip())
    elif not found:
        r_prev = _git(target, "diff", "--name-only", "HEAD~1")
        if r_prev and r_prev.returncode == 0:
            found.update(_posix(ln.strip()) for ln in r_prev.stdout.splitlines() if ln.strip())

    return sorted(found)


def _load_manifest(kit_root: Path) -> dict[str, Any]:
    mpath = kit_root / "manifest.json"
    if not mpath.is_file():
        raise SystemExit(f"Error: manifest.json not found in {kit_root}")
    return json.loads(mpath.read_text(encoding="utf-8"))


def _resolve_overlay_dir(
    overlay_arg: str | None, extends_val: str | None, vars_path: Path | None = None
) -> Path | None:
    raw = overlay_arg or extends_val
    if not raw:
        return None
    p = Path(raw)
    if p.is_absolute() or overlay_arg:
        return p.resolve()
    if vars_path is not None:
        cand = (vars_path.resolve().parent / p).resolve()
        if cand.exists():
            return cand
    return p.resolve()


def _canonical_block_sha(inner_body: str) -> str:
    norm = inner_body.replace("\r\n", "\n").replace("\r", "\n").strip("\n")
    return _sha256(norm.encode("utf-8"))


def _format_managed_block(block_id: str, body: str, source: str | None = None) -> str:
    bid = block_id.strip()
    if not MANAGED_BLOCK_ID_RE.match(bid):
        raise ValueError(f"Invalid managed block id: {block_id!r}")
    clean_body = body.replace("\r\n", "\n").replace("\r", "\n").strip("\n")
    sha = _canonical_block_sha(clean_body)
    src_part = f" source={_posix(source.strip())}" if (source and source.strip()) else ""
    return f"<!-- interlinked:managed id={bid}{src_part} sha256={sha} -->\n{clean_body}\n<!-- /interlinked:managed -->"


def _scan_managed_blocks(text: str) -> tuple[list[dict[str, Any]], list[str]]:
    """Scan Markdown text (normalized to LF offsets) for managed blocks outside fenced/inline code."""
    norm = text.replace("\r\n", "\n").replace("\r", "\n")
    blocks: list[dict[str, Any]] = []
    errors: list[str] = []
    in_fence = False
    fence_char = ""
    fence_len = 0
    open_blk: dict[str, Any] | None = None
    offset = 0

    for line_no, raw_ln in enumerate(norm.splitlines(keepends=True), start=1):
        ln_body = raw_ln.rstrip("\n")
        if open_blk is None:
            if not in_fence:
                fm = FENCE_OPEN_RE.match(ln_body)
                if fm:
                    in_fence = True
                    fence_char = fm.group(1)[0]
                    fence_len = len(fm.group(1))
                    offset += len(raw_ln)
                    continue
            else:
                stripped = ln_body.strip()
                if len(stripped) >= fence_len and set(stripped) == {fence_char}:
                    in_fence = False
                offset += len(raw_ln)
                continue

            m_open = MANAGED_OPEN_RE.search(ln_body)
            if m_open and ln_body[: m_open.start()].count("`") % 2 == 1:
                m_open = None
            m_close = MANAGED_CLOSE_RE.search(ln_body)
            if m_close and ln_body[: m_close.start()].count("`") % 2 == 1:
                m_close = None

            if m_close and (m_open is None or m_close.start() < m_open.start()):
                errors.append(
                    f"Unexpected closing <!-- /interlinked:managed --> at line {line_no} without matching opening tag"
                )

            if m_open:
                attrs = {k: v.strip("\"'") for k, v in MANAGED_ATTR_RE.findall(m_open.group(1))}
                block_start = offset + m_open.start()
                inner_start = offset + m_open.end()
                tail_close = MANAGED_CLOSE_RE.search(ln_body, m_open.end())
                if tail_close and ln_body[: tail_close.start()].count("`") % 2 == 0:
                    inner_end = offset + tail_close.start()
                    block_end = offset + tail_close.end()
                    blocks.append(
                        {
                            "id": attrs.get("id"),
                            "source": attrs.get("source"),
                            "sha256": attrs.get("sha256"),
                            "attrs": attrs,
                            "line": line_no,
                            "start": block_start,
                            "end": block_end,
                            "inner": norm[inner_start:inner_end],
                        }
                    )
                else:
                    open_blk = {
                        "attrs": attrs,
                        "line": line_no,
                        "block_start": block_start,
                        "inner_start": inner_start,
                        "in_fence": False,
                        "fence_char": "",
                        "fence_len": 0,
                    }
        else:
            if not open_blk["in_fence"]:
                fm = FENCE_OPEN_RE.match(ln_body)
                if fm:
                    open_blk["in_fence"] = True
                    open_blk["fence_char"] = fm.group(1)[0]
                    open_blk["fence_len"] = len(fm.group(1))
                    offset += len(raw_ln)
                    continue
            else:
                stripped = ln_body.strip()
                if len(stripped) >= open_blk["fence_len"] and set(stripped) == {open_blk["fence_char"]}:
                    open_blk["in_fence"] = False
                offset += len(raw_ln)
                continue

            m_nested = MANAGED_OPEN_RE.search(ln_body)
            if m_nested and ln_body[: m_nested.start()].count("`") % 2 == 0:
                prev_id = open_blk["attrs"].get("id") or "<missing-id>"
                errors.append(
                    f"Unclosed managed block '{prev_id}' (opened at line {open_blk['line']}) before nested tag at line {line_no}"
                )
                attrs = {k: v.strip("\"'") for k, v in MANAGED_ATTR_RE.findall(m_nested.group(1))}
                open_blk = {
                    "attrs": attrs,
                    "line": line_no,
                    "block_start": offset + m_nested.start(),
                    "inner_start": offset + m_nested.end(),
                    "in_fence": False,
                    "fence_char": "",
                    "fence_len": 0,
                }
                offset += len(raw_ln)
                continue

            m_close = MANAGED_CLOSE_RE.search(ln_body)
            if m_close and ln_body[: m_close.start()].count("`") % 2 == 0:
                inner_end = offset + m_close.start()
                block_end = offset + m_close.end()
                attrs = open_blk["attrs"]
                blocks.append(
                    {
                        "id": attrs.get("id"),
                        "source": attrs.get("source"),
                        "sha256": attrs.get("sha256"),
                        "attrs": attrs,
                        "line": open_blk["line"],
                        "start": open_blk["block_start"],
                        "end": block_end,
                        "inner": norm[open_blk["inner_start"] : inner_end],
                    }
                )
                open_blk = None

        offset += len(raw_ln)

    if open_blk is not None:
        bid = open_blk["attrs"].get("id") or "<missing-id>"
        errors.append(
            f"Unclosed managed block '{bid}' (opened at line {open_blk['line']}, missing <!-- /interlinked:managed -->)"
        )

    return blocks, errors


def _inject_or_replace_managed_block(
    doc_text: str, block_id: str, formatted_block: str, position: str = "prepend"
) -> str:
    norm = doc_text.replace("\r\n", "\n").replace("\r", "\n")
    blocks, _ = _scan_managed_blocks(norm)
    existing = next((b for b in blocks if b.get("id") == block_id), None)
    if existing is not None:
        updated = norm[: existing["start"]] + formatted_block + norm[existing["end"] :]
        return updated if updated.endswith("\n") else updated + "\n"

    if position == "append":
        base = norm.rstrip("\n")
        return f"{base}\n\n{formatted_block}\n" if base else f"{formatted_block}\n"

    # Prepend: if document begins with YAML frontmatter, insert immediately after frontmatter.
    lines = norm.splitlines(keepends=True)
    if len(lines) >= 3 and lines[0].strip() == "---":
        for idx in range(1, len(lines)):
            if lines[idx].strip() == "---":
                fm_head = "".join(lines[: idx + 1]).rstrip("\n")
                rest = "".join(lines[idx + 1 :]).lstrip("\n")
                if rest:
                    return f"{fm_head}\n\n{formatted_block}\n\n{rest.rstrip(chr(10))}\n"
                return f"{fm_head}\n\n{formatted_block}\n"

    rest_all = norm.lstrip("\n")
    if rest_all:
        return f"{formatted_block}\n\n{rest_all.rstrip(chr(10))}\n"
    return f"{formatted_block}\n"


def _merge_overlay_manifest(
    kit_root: Path, base_manifest: dict[str, Any], overlay_root: Path | None
) -> dict[str, Any]:
    merged: dict[str, Any] = {
        **base_manifest,
        "core": [{**item, "_root": kit_root} for item in base_manifest.get("core", [])],
        "shims": [{**item, "_root": kit_root} for item in base_manifest.get("shims", [])],
        "packs": [{**item, "_root": kit_root} for item in base_manifest.get("packs", [])],
        "domains": [{**item, "_root": kit_root} for item in base_manifest.get("domains", [])],
        "presets": dict(base_manifest.get("presets", {})),
        "gitignoreRecommended": list(base_manifest.get("gitignoreRecommended", [".agents/handoff.md"])),
        "_overlayFiles": [],
        "_overlayIndexEntries": [],
        "_overlayManagedBlocks": [],
        "_overlayRoot": overlay_root,
    }
    if overlay_root is None:
        return merged

    ov_path = overlay_root / "manifest.json"
    if not ov_path.is_file():
        raise SystemExit(f"Error: overlay manifest.json not found in {overlay_root}")
    ov = json.loads(ov_path.read_text(encoding="utf-8"))

    for group in ("packs", "domains", "shims"):
        by_id = {e["id"]: idx for idx, e in enumerate(merged[group])}
        for entry in ov.get(group, []):
            tagged = {**entry, "_root": overlay_root}
            if entry["id"] in by_id:
                merged[group][by_id[entry["id"]]] = tagged
            else:
                by_id[entry["id"]] = len(merged[group])
                merged[group].append(tagged)

    if isinstance(ov.get("presets"), dict):
        merged["presets"].update(ov["presets"])

    core_by_target = {_posix(e["target"]): idx for idx, e in enumerate(merged["core"])}
    for entry in ov.get("core", []):
        tagged = {**entry, "_root": overlay_root}
        t = _posix(entry["target"])
        if t in core_by_target:
            merged["core"][core_by_target[t]] = tagged
        else:
            core_by_target[t] = len(merged["core"])
            merged["core"].append(tagged)

    for fitem in ov.get("files", []):
        t = _posix(fitem["target"])
        tagged = {**fitem, "_root": overlay_root}
        if t in PROTECTED_FILES or t == INDEX_REL:
            if t in core_by_target:
                merged["core"][core_by_target[t]] = {**merged["core"][core_by_target[t]], **tagged}
            else:
                core_by_target[t] = len(merged["core"])
                merged["core"].append(tagged)
        else:
            merged["_overlayFiles"].append(tagged)
        if fitem.get("indexEntry"):
            merged["_overlayIndexEntries"].append(str(fitem["indexEntry"]))

    merged["_overlayIndexEntries"].extend(ov.get("indexEntries", []))
    for raw_mb in ov.get("managedBlocks", []):
        if not isinstance(raw_mb, dict):
            raise SystemExit("Error: overlay managedBlocks entries must be JSON objects")
        bid = str(raw_mb.get("id", "")).strip()
        src = str(raw_mb.get("source", "")).strip()
        tgt = _posix(str(raw_mb.get("target", "")).strip())
        pos = str(raw_mb.get("position", "prepend")).strip().lower()
        if not bid or not MANAGED_BLOCK_ID_RE.match(bid):
            raise SystemExit(f"Error: invalid managedBlocks id {bid!r} in overlay manifest.json")
        if not src or not tgt:
            raise SystemExit(f"Error: managedBlocks entry '{bid}' requires 'source' and 'target'")
        if pos not in ("prepend", "append"):
            raise SystemExit(f"Error: invalid managedBlocks position {pos!r} for '{bid}' (expected prepend or append)")
        merged["_overlayManagedBlocks"].append(
            {
                "id": bid,
                "source": src,
                "target": tgt,
                "position": pos,
                "_root": overlay_root,
            }
        )
    merged["gitignoreRecommended"] = _dedup(
        merged["gitignoreRecommended"] + list(ov.get("gitignoreRecommended", []))
    )
    return merged


def _read_source(
    src_rel: str,
    primary_root: Path,
    fallback_root: Path | None = None,
    pack_dir: Path | None = None,
) -> str:
    candidates: list[Path] = [primary_root / src_rel]
    if pack_dir is not None:
        candidates.append(pack_dir / src_rel)
    if fallback_root is not None:
        candidates.append(fallback_root / src_rel)
    for cand in candidates:
        if cand.is_file():
            return cand.read_text(encoding="utf-8")
    raise SystemExit(f"Error: template source not found: {src_rel}")


def _did_you_mean(bad: str, choices: Iterable[str]) -> str:
    matches = difflib.get_close_matches(str(bad), [str(c) for c in choices], n=2, cutoff=0.5)
    if not matches:
        return ""
    joined = " or ".join(f"'{m}'" for m in matches)
    return f" (did you mean {joined}?)"


def _load_pack(kit_root: Path, manifest: dict[str, Any], group: str, pack_id: str) -> dict[str, Any]:
    entries = manifest.get(group, [])
    for entry in entries:
        if entry["id"] == pack_id:
            entry_root = Path(entry.get("_root", kit_root))
            mpath = entry_root / entry["manifest"]
            if not mpath.is_file():
                mpath = kit_root / entry["manifest"]
            if not mpath.is_file():
                raise SystemExit(f"Error: pack manifest not found: {entry['manifest']}")
            data = json.loads(mpath.read_text(encoding="utf-8"))
            data["_root"] = entry_root
            data["_packDir"] = mpath.parent
            return data
    hint = _did_you_mean(pack_id, [e["id"] for e in entries if isinstance(e, dict) and "id" in e])
    raise SystemExit(f"Error: unknown {group[:-1]} '{pack_id}' in manifest.json{hint}")


def _is_skipped(rel: str, skip_patterns: list[str], skip_github: bool) -> bool:
    rel_p = _posix(rel)
    if skip_github and (rel_p == ".github" or rel_p.startswith(".github/")):
        return True
    for pat in skip_patterns:
        pat_p = _posix(pat).rstrip("/")
        if rel_p == pat_p or rel_p.startswith(pat_p + "/") or fnmatch.fnmatch(rel_p, pat_p):
            return True
    return False


def _merge_index(index_text: str, entries: list[str]) -> str:
    existing = {ln.strip() for ln in index_text.splitlines()}
    to_add = [e for e in _dedup(entries) if e.strip() and e.strip() not in existing]
    if not to_add:
        return index_text
    comment = "<!-- Appended during bootstrap or incremental pack installation. -->"
    lines = [ln for ln in index_text.replace("\r\n", "\n").splitlines() if ln.strip() != comment]
    if PACKS_HEADING not in [ln.strip() for ln in lines]:
        if lines and lines[-1].strip():
            lines.append("")
        lines.extend([PACKS_HEADING, ""])
    elif lines and lines[-1].strip() == PACKS_HEADING:
        lines.append("")
    lines.extend(to_add)
    return "\n".join(lines) + "\n"


def _merge_gitignore(target: Path, entries: list[str], newline: str, dry_run: bool) -> bool:
    gi = target / ".gitignore"
    existing = gi.read_text(encoding="utf-8", errors="ignore") if gi.is_file() else ""
    have = {ln.strip() for ln in existing.splitlines()}
    missing = [e for e in entries if e.strip() and e.strip() not in have]
    if not missing:
        return False
    body = existing.replace("\r\n", "\n")
    if body and not body.endswith("\n"):
        body += "\n"
    _write_text(gi, body + "\n".join(missing) + "\n", newline, dry_run)
    return True


def _git_dir(target: Path) -> Path:
    dot_git = target / ".git"
    if dot_git.is_file():
        text = dot_git.read_text(encoding="utf-8", errors="ignore").strip()
        if text.lower().startswith("gitdir:"):
            raw = text.split(":", 1)[1].strip()
            gdir = Path(raw)
            if not gdir.is_absolute():
                gdir = (target / gdir).resolve()
            return gdir
    return dot_git


def _git_info_exclude_path(target: Path) -> Path:
    return _git_dir(target) / "info" / "exclude"


def _collect_stealth_entries(
    target: Path, active_targets: list[str]
) -> list[str]:
    active_set = {_posix(t) for t in active_targets}
    entries: list[str] = []
    if "AGENTS.md" in active_set:
        entries.append("AGENTS.md")
    entries.append(".agents/")

    doc_targets = sorted(t for t in active_set if t.startswith("docs/"))
    if doc_targets:
        docs_dir = target / "docs"
        has_foreign_docs = False
        if docs_dir.is_dir():
            for root, dirs, files in os.walk(docs_dir):
                dirs[:] = [d for d in dirs if d not in SKIP_WALK_DIRS]
                for fn in files:
                    rel = _posix((Path(root) / fn).relative_to(target))
                    if rel not in active_set:
                        has_foreign_docs = True
                        break
                if has_foreign_docs:
                    break
        if has_foreign_docs:
            entries.extend(doc_targets)
        else:
            entries.append("docs/")

    others = sorted(
        t
        for t in active_set
        if t != "AGENTS.md" and not t.startswith(".agents/") and not t.startswith("docs/")
    )
    entries.extend(others)
    return _dedup(entries)


def _update_stealth_exclude(
    target: Path, entries: list[str], newline: str, dry_run: bool
) -> bool:
    exclude_path = _git_info_exclude_path(target)
    existing = exclude_path.read_text(encoding="utf-8", errors="ignore") if exclude_path.is_file() else ""
    existing_norm = existing.replace("\r\n", "\n").replace("\r", "\n")
    block = "\n".join([STEALTH_START, *entries, STEALTH_END])
    block_re = re.compile(
        rf"^{re.escape(STEALTH_START)}\n.*?^{re.escape(STEALTH_END)}$",
        re.M | re.S,
    )
    if block_re.search(existing_norm):
        updated = block_re.sub(block, existing_norm, count=1)
        if not updated.endswith("\n"):
            updated += "\n"
    else:
        prefix = existing_norm
        if prefix and not prefix.endswith("\n"):
            prefix += "\n"
        updated = prefix + block + "\n"
    if updated == existing_norm and exclude_path.is_file():
        return False
    _write_text(exclude_path, updated, newline, dry_run)
    return True


def _build_glob_shims(shims: list[str], packs: list[dict[str, Any]]) -> list[tuple[str, str, str]]:
    out: list[tuple[str, str, str]] = []
    for pack in packs:
        globs = pack.get("globs") or []
        globs = [globs] if isinstance(globs, str) else globs
        rules = [f["target"] for f in pack.get("files", []) if f["target"].startswith(".agents/rules/")]
        if not globs or not rules:
            continue
        pid, pname = pack["id"], pack.get("name", pack["id"])
        refs = ", ".join(f"`{r}`" for r in rules)
        body = (
            f"Read and follow {refs} when editing files in this scope.\n"
            f"Do not duplicate rules here; `.agents/` is the single source of truth.\n"
        )
        if "cursor" in shims:
            out.append(
                (
                    f".cursor/rules/interlinked-{pid}.mdc",
                    f"generated:glob-shim:cursor:{pid}",
                    f"---\ndescription: Load {pname} conventions from {rules[0]}.\nglobs: {', '.join(globs)}\nalwaysApply: false\n---\n\n{body}",
                )
            )
        if "claude" in shims:
            paths = "\n".join(f'  - "{g}"' for g in globs)
            out.append(
                (
                    f".claude/rules/interlinked-{pid}.md",
                    f"generated:glob-shim:claude:{pid}",
                    f"---\npaths:\n{paths}\n---\n\n{body}",
                )
            )
        if "copilot" in shims:
            out.append(
                (
                    f".github/instructions/interlinked-{pid}.instructions.md",
                    f"generated:glob-shim:copilot:{pid}",
                    f'---\napplyTo: "{",".join(globs)}"\n---\n\n{body}',
                )
            )
    return out


def _build_command_shims(shims: list[str]) -> list[tuple[str, str, str]]:
    out: list[tuple[str, str, str]] = []
    for cmd_name, skill_name, cli_args, desc in COMMAND_SHIM_SPECS:
        skill_ref = f"`.agents/skills/{skill_name}/SKILL.md`"
        cli_ref = f"`python .agents/interlinked.py {cli_args}`"
        if "claude" in shims:
            out.append(
                (
                    f".claude/commands/{cmd_name}.md",
                    f"generated:command-shim:claude:{cmd_name}",
                    (
                        f"---\ndescription: {desc}\n---\n\n"
                        f"Read and follow {skill_ref} for `$ARGUMENTS`.\n"
                        f"Run {cli_ref} for deterministic checks.\n"
                        "Do not duplicate rules here; `AGENTS.md` and `.agents/` are authoritative.\n"
                    ),
                )
            )
        if "windsurf" in shims:
            out.append(
                (
                    f".windsurf/workflows/{cmd_name}.md",
                    f"generated:command-shim:windsurf:{cmd_name}",
                    (
                        f"---\ndescription: {desc}\n---\n\n"
                        f"1. Read and follow {skill_ref}.\n"
                        f"2. Run {cli_ref} for deterministic checks.\n"
                        "3. Keep `AGENTS.md` and `.agents/` as the single source of truth.\n"
                    ),
                )
            )
        if "copilot" in shims:
            out.append(
                (
                    f".github/prompts/{cmd_name}.prompt.md",
                    f"generated:command-shim:copilot:{cmd_name}",
                    (
                        f"---\ndescription: {desc}\n---\n\n"
                        f"Read and follow {skill_ref}.\n"
                        f"Run {cli_ref} for deterministic checks.\n"
                        "Do not duplicate rules here; `AGENTS.md` and `.agents/` are authoritative.\n"
                    ),
                )
            )
    return out


def _build_agent_role_shims(shims: list[str]) -> list[tuple[str, str, str]]:
    if "claude" not in shims:
        return []
    return [
        (
            ".claude/agents/interlinked-explorer.md",
            "generated:agent-shim:claude:interlinked-explorer",
            (
                "---\n"
                "name: interlinked-explorer\n"
                "description: Read-only blast-radius and codebase scout mapping structure and impact before edits.\n"
                "tools: Read, Grep, Glob, Bash\n"
                "---\n\n"
                "Operate strictly read-only; never create, edit, or delete files.\n"
                "Follow `AGENTS.md` and `.agents/skills/orient-codebase/SKILL.md`.\n"
                "Run `python .agents/interlinked.py map --target .` and `python .agents/interlinked.py impact --target .`.\n"
                "Return affected files, public contracts, co-change partners, and targeted tests concisely.\n"
            ),
        ),
        (
            ".claude/agents/interlinked-worker.md",
            "generated:agent-shim:claude:interlinked-worker",
            (
                "---\n"
                "name: interlinked-worker\n"
                "description: Disjoint file-lease implementation worker executing scoped slices under backpressure.\n"
                "tools: Read, Edit, Write, MultiEdit, Grep, Glob, Bash\n"
                "---\n\n"
                "Edit strictly inside your assigned file-lease globs; never touch `AGENTS.md`, `.agents/`, or sibling shards.\n"
                "Follow `AGENTS.md`, `.agents/INDEX.md`, and `.agents/skills/agent-orchestration/SKILL.md`.\n"
                "Execute leased steps continuously without pausing between subtasks; log `[ASSUMPTION]` for reversible ambiguities and keep going.\n"
                "Run targeted tests via `python .agents/interlinked.py run --target . -- <test_cmd>`.\n"
                "Record task completion evidence and report modified files, `[ASSUMPTION]` defaults, and observed test results.\n"
            ),
        ),
        (
            ".claude/agents/interlinked-verifier.md",
            "generated:agent-shim:claude:interlinked-verifier",
            (
                "---\n"
                "name: interlinked-verifier\n"
                "description: Fresh-context Two-Stage Gatekeeper verifier auditing spec compliance and quality read-only.\n"
                "tools: Read, Grep, Glob, Bash\n"
                "---\n\n"
                "Never edit source files; audit with zero builder confirmation bias.\n"
                "Follow `.agents/skills/agent-orchestration/SKILL.md` and `.agents/skills/convergent-audit/SKILL.md`.\n"
                "Stage 1 (Spec Compliance): verify each requirement binary PASS/FAIL against diff and tests.\n"
                "Stage 2 (Quality & Gates): audit security/architecture and run `python .agents/interlinked.py orchestrate verify --target .`.\n"
            ),
        ),
    ]


def _seed_fitness_json(base_text: str, pack_defs: list[dict[str, Any]]) -> str:
    try:
        doc = json.loads(base_text)
    except json.JSONDecodeError:
        return base_text
    if not isinstance(doc, dict):
        return base_text

    changed = False
    for section in ("importRules", "bannedPatterns", "maxFileLines"):
        existing = list(doc.get(section, [])) if isinstance(doc.get(section), list) else []
        seen = {
            str(r["name"])
            for r in existing
            if isinstance(r, dict) and isinstance(r.get("name"), str) and r["name"].strip()
        }
        for pdef in pack_defs:
            fd = pdef.get("fitnessDefaults")
            if not isinstance(fd, dict):
                continue
            rules = fd.get(section)
            if not isinstance(rules, list):
                continue
            for rule in rules:
                if not isinstance(rule, dict):
                    continue
                rname = rule.get("name")
                if not isinstance(rname, str) or not rname.strip() or rname in seen:
                    continue
                seen.add(rname)
                existing.append(rule)
                changed = True
        if section in doc or existing:
            doc[section] = existing

    if not changed:
        return base_text
    return json.dumps(doc, indent=2) + "\n"


def _collect_spokes(
    kit_root: Path,
    manifest: dict[str, Any],
    packs: list[str],
    domains: list[str],
    shims: list[str],
    emit_glob: bool,
    skip_patterns: list[str],
    skip_github: bool,
    seed_fitness: bool = True,
    emit_commands: bool = False,
    emit_agents: bool = False,
) -> tuple[dict[str, tuple[str, str]], list[str], list[str]]:
    """Return (rel -> (source_id, text), index_entries, skipped_rels) for managed spoke files."""
    pack_defs = [_load_pack(kit_root, manifest, "packs", p) for p in packs]
    domain_defs = [_load_pack(kit_root, manifest, "domains", d) for d in domains]
    shim_map = {s["id"]: s for s in manifest.get("shims", [])}
    for sid in shims:
        if sid not in shim_map:
            hint = _did_you_mean(sid, shim_map.keys())
            raise SystemExit(f"Error: unknown shim '{sid}' in manifest.json{hint}")

    spokes: dict[str, tuple[str, str]] = {}
    skipped: list[str] = []
    index_entries: list[str] = []

    def add(rel: str, src_id: str, content: str) -> None:
        r = _posix(rel)
        if _is_skipped(r, skip_patterns, skip_github):
            skipped.append(r)
        else:
            spokes[r] = (src_id, content)

    for item in manifest["core"]:
        r = _posix(item["target"])
        if r not in PROTECTED_FILES and r != INDEX_REL:
            item_root = Path(item.get("_root", kit_root))
            add(r, item["source"], _read_source(item["source"], item_root, kit_root))
    for sid in shims:
        sitem = shim_map[sid]
        sroot = Path(sitem.get("_root", kit_root))
        add(sitem["target"], sitem["source"], _read_source(sitem["source"], sroot, kit_root))
    for pdef in pack_defs + domain_defs:
        index_entries.extend(pdef.get("indexEntries", []))
        proot = Path(pdef.get("_root", kit_root))
        pdir = Path(pdef.get("_packDir", proot))
        for fitem in pdef.get("files", []):
            add(fitem["target"], fitem["source"], _read_source(fitem["source"], proot, kit_root, pdir))
    if emit_glob:
        for rel, src_id, content in _build_glob_shims(shims, pack_defs + domain_defs):
            add(rel, src_id, content)
    if emit_commands:
        for rel, src_id, content in _build_command_shims(shims):
            add(rel, src_id, content)
    if emit_agents:
        for rel, src_id, content in _build_agent_role_shims(shims):
            add(rel, src_id, content)
    for ov_item in manifest.get("_overlayFiles", []):
        ov_root = Path(ov_item.get("_root", kit_root))
        add(
            ov_item["target"],
            f"overlay:{ov_item['source']}",
            _read_source(ov_item["source"], ov_root, kit_root),
        )
    index_entries.extend(manifest.get("_overlayIndexEntries", []))
    if seed_fitness and FITNESS_REL in spokes:
        f_src, f_text = spokes[FITNESS_REL]
        spokes[FITNESS_REL] = (f_src, _seed_fitness_json(f_text, pack_defs + domain_defs))
    return spokes, index_entries, skipped


def _apply_from_config(
    kit_root: Path,
    target: Path,
    cfg: dict[str, Any],
    *,
    overlay_arg: str | None = None,
    vars_path: Path | None = None,
    posture_arg: str | None = None,
    stealth_arg: bool = False,
    dry_run: bool = False,
    emit_glob_arg: bool = False,
    single_agent_arg: bool = False,
    emit_commands_arg: bool = False,
    emit_agents_arg: bool = False,
    no_emit_agents_arg: bool = False,
    no_embed_cli: bool = False,
    no_seed_fitness: bool = False,
    force_arg: bool = False,
    quiet: bool = False,
) -> tuple[int, dict[str, Any]]:
    kit_root, target = kit_root.resolve(), target.resolve()
    overlay_root = _resolve_overlay_dir(overlay_arg, cfg.get("extends"), vars_path)
    manifest = _merge_overlay_manifest(kit_root, _load_manifest(kit_root), overlay_root)
    newline = _detect_newline(target)
    force = force_arg or bool(cfg.get("overwriteExisting", False))
    emit_glob = emit_glob_arg or bool(cfg.get("emitGlobShims", False))
    emit_commands = emit_commands_arg or bool(cfg.get("emitCommands", False))
    if single_agent_arg:
        multi_agent_default = False
    elif cfg.get("multiAgentDefault") is False:
        multi_agent_default = False
    else:
        multi_agent_default = bool(cfg.get("multiAgentDefault", True))
    if no_emit_agents_arg:
        emit_agents = False
    elif emit_agents_arg:
        emit_agents = True
    else:
        emit_agents = bool(cfg.get("emitAgents", False))
    stealth = stealth_arg or bool(cfg.get("stealth", False))
    embed_cli = not no_embed_cli and bool(cfg.get("embedCli", True))
    seed_fitness = not no_seed_fitness and bool(cfg.get("seedFitness", True))
    posture = (posture_arg or cfg.get("posture") or "standard").strip().lower()
    if posture not in VALID_POSTURES:
        raise SystemExit(f"Error: invalid posture '{posture}' (expected one of {', '.join(VALID_POSTURES)})")

    def log(msg: str) -> None:
        if not quiet:
            print(msg)

    preset_name = cfg.get("preset") or None
    preset_domains: list[str] = []
    if preset_name:
        presets_map = manifest.get("presets", {})
        if preset_name not in presets_map:
            hint = _did_you_mean(preset_name, presets_map.keys())
            raise SystemExit(f"Error: unknown preset '{preset_name}'{hint}")
        preset_domains = list(presets_map[preset_name].get("domains", []))

    packs = _dedup(list(cfg.get("packs", [])))
    domains = _dedup(preset_domains + list(cfg.get("domains", [])))
    shims = _dedup(list(cfg.get("shims", [])))
    skip_patterns = list(cfg.get("skipPaths", []))
    placeholders = dict(cfg.get("placeholders", {}))
    skip_github = (target / ".github" / ".git").exists() and not (target / ".git").exists() and not force_arg
    if skip_github:
        log("GUARDRAIL: detected .github/.git without root .git; skipping .github/*")

    spokes, index_entries, skipped_spokes = _collect_spokes(
        kit_root,
        manifest,
        packs,
        domains,
        shims,
        emit_glob,
        skip_patterns,
        skip_github,
        seed_fitness=seed_fitness,
        emit_commands=emit_commands,
        emit_agents=emit_agents,
    )
    if embed_cli:
        cli_src = kit_root / "interlinked.py"
        if not cli_src.is_file():
            cli_src = Path(__file__).resolve()
        if _is_skipped(EMBED_CLI_REL, skip_patterns, skip_github):
            skipped_spokes.append(EMBED_CLI_REL)
        elif cli_src.is_file():
            spokes[EMBED_CLI_REL] = ("interlinked.py", cli_src.read_text(encoding="utf-8"))

    skipped_set = set(skipped_spokes)
    active_core_targets: list[str] = []
    for item in manifest["core"]:
        r = _posix(item["target"])
        if r in PROTECTED_FILES or r == INDEX_REL:
            if _is_skipped(r, skip_patterns, skip_github):
                skipped_set.add(r)
            else:
                active_core_targets.append(r)

    blocks_by_target: dict[str, list[dict[str, Any]]] = {}
    for mb in manifest.get("_overlayManagedBlocks", []):
        blocks_by_target.setdefault(_posix(mb["target"]), []).append(mb)

    def _apply_overlay_blocks(t_rel: str, text_in: str) -> str:
        out_txt = text_in
        for mb in blocks_by_target.get(t_rel, []):
            mb_body = _read_source(mb["source"], Path(mb["_root"]), kit_root)
            formatted = _format_managed_block(mb["id"], mb_body, source=mb["source"])
            out_txt = _inject_or_replace_managed_block(out_txt, mb["id"], formatted, position=mb["position"])
        return out_txt

    for s_rel in list(spokes.keys()):
        if s_rel in blocks_by_target and s_rel != EMBED_CLI_REL:
            s_src, s_txt = spokes[s_rel]
            spokes[s_rel] = (s_src, _apply_overlay_blocks(s_rel, s_txt))

    stealth_entries = (
        _collect_stealth_entries(target, active_core_targets + list(spokes.keys())) if stealth else []
    )

    verb = "WOULD WRITE" if dry_run else "WRITE"
    written_files: list[str] = []
    for item in manifest["core"]:
        rel = _posix(item["target"])
        if rel not in PROTECTED_FILES and rel != INDEX_REL:
            continue
        if rel in skipped_set:
            log(f"SKIP (guardrail/skipPaths): {rel}")
            continue
        dest = target / rel
        if rel in PROTECTED_FILES and dest.exists() and not force:
            log(f"SKIP (exists): {rel}")
            continue
        item_root = Path(item.get("_root", kit_root))
        rendered = _read_source(item["source"], item_root, kit_root)
        for k, v in placeholders.items():
            rendered = rendered.replace(f"{{{{{k}}}}}", str(v))
        if rel == "AGENTS.md" and skipped_set:
            for srel in skipped_set:
                esc = re.escape(srel)
                rendered = re.sub(rf"\s*·\s*\[[^\]]+\]\(\./{esc}\)", "", rendered)
                rendered = re.sub(rf"\[[^\]]+\]\(\./{esc}\)\s*·\s*", "", rendered)
        if rel == INDEX_REL:
            rendered = _merge_index(rendered, index_entries)
            if "docs/decisions/TOMBSTONES.md" in skipped_set:
                rendered = rendered.replace(
                    "[`docs/decisions/TOMBSTONES.md`](../docs/decisions/TOMBSTONES.md)",
                    "`docs/decisions/TOMBSTONES.md`",
                )
            if ".agents/fitness.json" in skipped_set:
                rendered = rendered.replace(
                    "[`.agents/fitness.json`](./fitness.json)",
                    "`.agents/fitness.json`",
                )
        if rel in blocks_by_target:
            rendered = _apply_overlay_blocks(rel, rendered)
        _write_text(dest, rendered, newline, dry_run)
        written_files.append(rel)
        log(f"{verb}: {rel}")

    for extra_rel in sorted(blocks_by_target):
        if extra_rel in active_core_targets or extra_rel in spokes or extra_rel in skipped_set:
            continue
        if _is_skipped(extra_rel, skip_patterns, skip_github):
            continue
        extra_dest = target / extra_rel
        if extra_dest.is_file():
            orig_extra = extra_dest.read_text(encoding="utf-8", errors="ignore")
            updated_extra = _apply_overlay_blocks(extra_rel, orig_extra)
            if updated_extra != orig_extra.replace("\r\n", "\n").replace("\r", "\n"):
                _write_text(extra_dest, updated_extra, newline, dry_run)
                written_files.append(extra_rel)
                log(f"{verb}: {extra_rel}")

    for srel in skipped_spokes:
        log(f"SKIP (guardrail/skipPaths): {srel}")

    managed: dict[str, dict[str, str]] = {}
    for rel, (src_id, content) in sorted(spokes.items()):
        dest = target / rel
        data = _write_text(dest, content, newline, dry_run)
        if rel == EMBED_CLI_REL and not dry_run:
            try:
                mode = dest.stat().st_mode
                dest.chmod(mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
            except OSError:
                pass
        managed[rel] = {"source": src_id, "sha256": _sha256(data)}
        written_files.append(rel)
        log(f"{verb}: {rel}")

    if stealth:
        if _update_stealth_exclude(target, stealth_entries, newline, dry_run):
            log(f"{'WOULD UPDATE' if dry_run else 'UPDATE'}: .git/info/exclude")
    else:
        if _merge_gitignore(target, manifest.get("gitignoreRecommended", [".agents/handoff.md"]), newline, dry_run):
            log(f"{'WOULD UPDATE' if dry_run else 'UPDATE'}: .gitignore")

    lock: dict[str, Any] = {
        "schemaVersion": manifest.get("schemaVersion", "1.0.0"),
        "interlinkedVersion": manifest["version"],
        "interlinkedCommit": _git_head(kit_root),
        "upstreamRepo": manifest.get("upstreamRepo", DEFAULT_UPSTREAM_REPO),
        "upstreamManifestUrl": manifest.get("upstreamManifestUrl", DEFAULT_UPSTREAM_MANIFEST_URL),
        "posture": posture,
        "multiAgentDefault": multi_agent_default,
        "preset": preset_name,
        "packs": packs,
        "domains": domains,
        "shims": shims,
        "emitGlobShims": emit_glob,
        "emitCommands": emit_commands,
        "emitAgents": emit_agents,
        "embedCli": embed_cli,
        "seedFitness": seed_fitness,
        "stealth": stealth,
        "skipPaths": skip_patterns,
        "managedFiles": managed,
    }
    if overlay_root is not None:
        lock["overlay"] = str(overlay_root)
    _write_text(target / LOCK_REL, json.dumps(lock, indent=2) + "\n", newline, dry_run)
    written_files.append(LOCK_REL)
    log(f"{verb}: {LOCK_REL}")
    if dry_run:
        return 0, {"ok": True, "dryRun": True, "writtenFiles": written_files, "lock": lock, "check": None}
    if quiet:
        chk = _evaluate_check(target, strict_ledger=False)
        return (0 if chk["ok"] else 1), {"ok": bool(chk["ok"]), "dryRun": False, "writtenFiles": written_files, "lock": lock, "check": chk}
    rc = run_check(target, strict_ledger=False, as_json=False)
    return rc, {"ok": rc == 0, "dryRun": False, "writtenFiles": written_files, "lock": lock}


def cmd_apply(args: argparse.Namespace) -> int:
    kit_root, target = Path(args.kit_root).resolve(), Path(args.target).resolve()
    vars_path = Path(args.vars)
    cfg = json.loads(vars_path.read_text(encoding="utf-8"))
    rc, _ = _apply_from_config(
        kit_root,
        target,
        cfg,
        overlay_arg=getattr(args, "overlay", None),
        vars_path=vars_path,
        posture_arg=getattr(args, "posture", None),
        stealth_arg=bool(getattr(args, "stealth", False)),
        dry_run=bool(args.dry_run),
        emit_glob_arg=bool(args.emit_glob_shims),
        single_agent_arg=bool(getattr(args, "single_agent", False)),
        emit_commands_arg=bool(getattr(args, "emit_commands", False)),
        emit_agents_arg=bool(getattr(args, "emit_agents", False)),
        no_emit_agents_arg=bool(getattr(args, "no_emit_agents", False)),
        no_embed_cli=bool(getattr(args, "no_embed_cli", False)),
        no_seed_fitness=bool(getattr(args, "no_seed_fitness", False)),
        force_arg=bool(args.force),
        quiet=False,
    )
    return rc


def _exists_exact_case(base_dir: Path, rel_str: str, cache: dict[Path, set[str]]) -> tuple[bool, bool]:
    cur = base_dir.resolve()
    for part in Path(rel_str).parts:
        if part in ("", "."):
            continue
        if part == "..":
            cur = cur.parent
            continue
        if cur not in cache:
            try:
                cache[cur] = set(os.listdir(cur))
            except OSError:
                cache[cur] = set()
        nxt = cur / part
        if not nxt.exists():
            return False, False
        if part not in cache[cur]:
            return True, False
        cur = nxt
    return True, True


def _check_ledger_staleness(target: Path) -> list[str]:
    ledger = target / LEDGER_REL
    if not ledger.is_file():
        return []
    loc_idx = sha_idx = -1
    rows: list[tuple[str, str, str]] = []
    for line in ledger.read_text(encoding="utf-8", errors="ignore").splitlines():
        if not line.strip().startswith("|"):
            loc_idx = sha_idx = -1
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
            continue
        lower = [c.lower() for c in cells]
        if "location" in lower and "verified commit" in lower:
            loc_idx, sha_idx = lower.index("location"), lower.index("verified commit")
        elif loc_idx >= 0 and sha_idx >= 0 and len(cells) > max(loc_idx, sha_idx):
            m = SHA_CELL_RE.search(cells[sha_idx])
            if m:
                rows.append((cells[0], cells[loc_idx], m.group(1)))
    if not rows:
        return []
    chk = _git(target, "rev-parse", "--is-inside-work-tree")
    if not chk or chk.returncode != 0:
        return []

    diff_cache: dict[str, list[str] | None] = {}
    warnings: list[str] = []
    for surface, loc_cell, sha in rows:
        if sha not in diff_cache:
            res = _git(target, "diff", "--name-only", f"{sha}..HEAD")
            diff_cache[sha] = (
                [ln.strip() for ln in res.stdout.splitlines() if ln.strip()]
                if (res and res.returncode == 0)
                else None
            )
        changed = diff_cache[sha]
        if changed is None:
            warnings.append(f"[STALE] {surface}: commit {sha} not found in git history")
            continue
        locs = [
            re.sub(r"^\./+", "", re.sub(r"[:#].*$", "", tok.strip().strip("`"))).rstrip("/")
            for tok in re.split(r"[,;]", loc_cell)
            if tok.strip() and tok.strip() not in ("—", "_TBD_", "TBD")
        ]
        hits: list[str] = []
        for loc in locs:
            parent = Path(loc).parent.as_posix()
            for cf in changed:
                if (
                    cf == loc
                    or cf.startswith(loc + "/")
                    or loc.startswith(cf + "/")
                    or (parent not in ("", ".") and cf.startswith(parent + "/"))
                ):
                    hits.append(cf)
        if hits:
            warnings.append(f"[STALE] {surface} ({loc_cell}) changed since {sha}: {', '.join(_dedup(hits)[:3])}")
    return warnings


def _evaluate_check(
    target: Path, strict_ledger: bool = False, max_agent_lines: int = 100
) -> dict[str, Any]:
    target = target.resolve()
    errors: list[str] = []
    dir_cache: dict[Path, set[str]] = {}

    agents_root = target / "AGENTS.md"
    agents_lines = (
        len(agents_root.read_text(encoding="utf-8", errors="ignore").splitlines())
        if agents_root.is_file()
        else 0
    )
    if not agents_root.is_file():
        errors.append("Missing root AGENTS.md")
    elif agents_lines >= max_agent_lines:
        errors.append(f"AGENTS.md exceeds {max_agent_lines}-line budget ({agents_lines} lines)")

    shims = [
        p
        for p in (
            [target / rel for rel in THIN_ROOT_SHIMS]
            + sorted((target / ".cursor/rules").glob("*.mdc"))
            + sorted((target / ".claude/rules").glob("*.md"))
            + sorted((target / ".claude/commands").glob("*.md"))
            + sorted((target / ".claude/agents").glob("*.md"))
            + sorted((target / ".windsurf/rules").glob("*.md"))
            + sorted((target / ".windsurf/workflows").glob("*.md"))
            + sorted((target / ".github/instructions").glob("*.instructions.md"))
            + sorted((target / ".github/prompts").glob("*.prompt.md"))
        )
        if p.is_file()
    ]
    for sp in shims:
        nlines = len(sp.read_text(encoding="utf-8", errors="ignore").splitlines())
        if nlines > 15:
            errors.append(f"Shim exceeds 15-line limit ({nlines} lines): {sp.relative_to(target).as_posix()}")

    sharded: list[Path] = []
    for root, dirs, files in os.walk(target):
        dirs[:] = [d for d in dirs if d not in SKIP_WALK_DIRS]
        if "AGENTS.md" in files:
            sharded.append(Path(root) / "AGENTS.md")
    rule_files = sorted((target / ".agents/rules").glob("*.md")) if (target / ".agents/rules").is_dir() else []
    skill_files = sorted((target / ".agents/skills").glob("*/SKILL.md")) if (target / ".agents/skills").is_dir() else []
    doc_files = sorted((target / "docs").rglob("*.md")) if (target / "docs").is_dir() else []
    index_file = target / INDEX_REL
    pr_tpl = target / ".github/pull_request_template.md"

    link_scope = [
        Path(s)
        for s in _dedup(
            [str(p) for p in sorted(sharded) + rule_files + skill_files + doc_files]
            + ([str(index_file)] if index_file.is_file() else [])
        )
    ]
    ph_scope = [
        Path(s)
        for s in _dedup(
            [str(p) for p in link_scope + shims] + ([str(pr_tpl)] if pr_tpl.is_file() else [])
        )
    ]
    for p in ph_scope:
        found = sorted(set(PLACEHOLDER_RE.findall(p.read_text(encoding="utf-8", errors="ignore"))))
        if found:
            errors.append(f"Leftover placeholder(s) in {p.relative_to(target).as_posix()}: {', '.join(found)}")

    managed_blocks_count = 0
    for mf in link_scope:
        raw_mf = mf.read_text(encoding="utf-8", errors="ignore")
        src_rel = mf.relative_to(target).as_posix()
        text = FENCE_RE.sub("", raw_mf)
        for m in LINK_RE.finditer(text):
            raw = m.group(1).strip().split()[0]
            if not raw or raw.startswith(("#", "/", "<", "mailto:")) or re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", raw):
                continue
            rel_link = raw.split("#", 1)[0].split("?", 1)[0]
            if not rel_link:
                continue
            exists_ci, exact = _exists_exact_case(mf.parent, rel_link, dir_cache)
            if not exists_ci:
                errors.append(f"Broken link in {src_rel}: {raw}")
            elif not exact:
                errors.append(f"Wrong filename casing in {src_rel}: {raw}")

        mblocks, mb_parse_errs = _scan_managed_blocks(raw_mf)
        for pe in mb_parse_errs:
            errors.append(f"Managed block error in {src_rel}: {pe}")
        seen_mb_ids: set[str] = set()
        for blk in mblocks:
            managed_blocks_count += 1
            bid = (blk.get("id") or "").strip()
            pinned_sha = (blk.get("sha256") or "").strip().lower()
            if not bid or not MANAGED_BLOCK_ID_RE.match(bid):
                errors.append(f"Managed block in {src_rel}:{blk['line']} has missing or invalid id ({bid!r})")
                continue
            if bid in seen_mb_ids:
                errors.append(f"Duplicate managed block '{bid}' in {src_rel}:{blk['line']}")
            seen_mb_ids.add(bid)
            if not pinned_sha or not MANAGED_SHA_RE.match(pinned_sha):
                errors.append(
                    f"Managed block '{bid}' in {src_rel} has missing or invalid sha256 ({blk.get('sha256')!r})"
                )
                continue
            actual_sha = _canonical_block_sha(blk["inner"])
            if actual_sha != pinned_sha:
                errors.append(
                    f"Managed block '{bid}' in {src_rel} drifted from pinned sha256 "
                    f"(expected {pinned_sha[:12]}..., actual {actual_sha[:12]}...)"
                )

    if index_file.is_file():
        indexed = {
            Path(os.path.normpath(str(Path(".agents") / m.group(1).strip().split("#", 1)[0].split("?", 1)[0]))).as_posix()
            for m in LINK_RE.finditer(FENCE_RE.sub("", index_file.read_text(encoding="utf-8", errors="ignore")))
            if m.group(1).strip() and not re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", m.group(1).strip())
        }
        for rf in rule_files + skill_files:
            rel = rf.relative_to(target).as_posix()
            if rel not in indexed:
                errors.append(f"Unregistered in .agents/INDEX.md: {rel}")
    elif rule_files or skill_files:
        errors.append("Missing .agents/INDEX.md while rules/skills exist")

    warnings = _check_ledger_staleness(target)

    # Check [retire-when: ...] metabolism tags across repo governance files (excluding skill manuals & inline code examples).
    today = datetime.date.today()
    retire_tags = 0
    expired_retire_tags = 0
    retire_scope = sorted(sharded) + rule_files + doc_files
    for mf in retire_scope:
        src_rel = mf.relative_to(target).as_posix()
        text = FENCE_RE.sub("", mf.read_text(encoding="utf-8", errors="ignore"))
        for idx, line in enumerate(text.splitlines(), start=1):
            active_line = INLINE_CODE_RE.sub("", line)
            for m in RETIRE_WHEN_RE.finditer(active_line):
                cond = m.group(1).strip()
                retire_tags += 1
                dm = ISO_DATE_RE.search(cond)
                if dm:
                    try:
                        due = datetime.date.fromisoformat(dm.group(1))
                        if due <= today:
                            expired_retire_tags += 1
                            warnings.append(
                                f"[EXPIRED] {src_rel}:{idx}: [retire-when: {cond}] reached retirement date ({due.isoformat()})"
                            )
                    except ValueError:
                        pass

    posture = "standard"
    lock_file = target / LOCK_REL
    if lock_file.is_file():
        try:
            lock_data = json.loads(lock_file.read_text(encoding="utf-8"))
            raw_posture = lock_data.get("posture", "standard")
            if raw_posture not in VALID_POSTURES:
                errors.append(
                    f"Invalid posture '{raw_posture}' in {LOCK_REL} (expected one of {', '.join(VALID_POSTURES)})"
                )
            else:
                posture = raw_posture
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"Invalid JSON in {LOCK_REL}: {exc}")

    ok = not errors and (not strict_ledger or not warnings)
    return {
        "ok": ok,
        "target": str(target),
        "errors": errors,
        "warnings": warnings,
        "stats": {
            "agentsLines": agents_lines,
            "rules": len(rule_files),
            "skills": len(skill_files),
            "shims": len(shims),
            "checkedMarkdownFiles": len(link_scope),
            "posture": posture,
            "retireTags": retire_tags,
            "expiredRetireTags": expired_retire_tags,
            "managedBlocks": managed_blocks_count,
        },
    }


def run_check(target: Path, strict_ledger: bool = False, as_json: bool = False) -> int:
    payload = _evaluate_check(target, strict_ledger=strict_ledger)
    ok = bool(payload["ok"])
    stats = payload["stats"]
    if as_json:
        print(json.dumps(payload, indent=2))
    else:
        for line in payload["warnings"] + [f"[ERR] {e}" for e in payload["errors"]]:
            print(line)
        print(
            f"interlinked check {'PASS' if ok else 'FAIL'} "
            f"(AGENTS.md={stats['agentsLines']}L, rules={stats['rules']}, skills={stats['skills']}, "
            f"errors={len(payload['errors'])}, warnings={len(payload['warnings'])})"
        )
    return 0 if ok else 1


def _read_text_lines_if_text(path: Path) -> list[str] | None:
    try:
        raw = path.read_bytes()
    except OSError:
        return None
    if b"\x00" in raw[:8192]:
        return None
    return raw.decode("utf-8", errors="ignore").splitlines()


def _evaluate_verify(
    target: Path,
    config_arg: str | None = None,
    strict_ledger: bool = False,
    changed: bool = False,
    base: str | None = None,
) -> dict[str, Any]:
    target = target.resolve()
    explicit_config = config_arg is not None and _posix(config_arg) != FITNESS_REL
    cfg_rel_or_abs = Path(config_arg) if config_arg else Path(FITNESS_REL)
    config_path = cfg_rel_or_abs.resolve() if cfg_rel_or_abs.is_absolute() else (target / cfg_rel_or_abs).resolve()

    config_errors: list[str] = []
    fitness_cfg: dict[str, Any] = {}
    if config_path.is_file():
        try:
            loaded = json.loads(config_path.read_text(encoding="utf-8"))
            if not isinstance(loaded, dict):
                config_errors.append(f"Fitness config must be a JSON object: {config_path}")
            else:
                fitness_cfg = loaded
        except (OSError, json.JSONDecodeError) as exc:
            config_errors.append(f"Failed to parse fitness config {config_path}: {exc}")
    elif explicit_config:
        config_errors.append(f"Fitness config not found: {config_path}")

    max_agent_lines = int(fitness_cfg.get("maxAgentLines", 100))
    payload = _evaluate_check(target, strict_ledger=strict_ledger, max_agent_lines=max_agent_lines)
    payload["errors"] = config_errors + payload["errors"]

    workspace_files: list[tuple[str, Path]] = []
    import_rules = list(fitness_cfg.get("importRules", []))
    banned_rules = list(fitness_cfg.get("bannedPatterns", []))
    max_line_rules = list(fitness_cfg.get("maxFileLines", []))
    fitness_violations: list[dict[str, Any]] = []

    if import_rules or banned_rules or max_line_rules:
        if changed:
            for rel in _git_changed_files(target, base=base):
                if any(part in FITNESS_SKIP_DIRS for part in Path(rel).parts):
                    continue
                fpath = target / rel
                if fpath.is_file():
                    workspace_files.append((rel, fpath))
        else:
            for root, dirs, files in os.walk(target):
                dirs[:] = sorted(d for d in dirs if d not in FITNESS_SKIP_DIRS)
                for fn in sorted(files):
                    fpath = Path(root) / fn
                    rel = _posix(fpath.relative_to(target))
                    workspace_files.append((rel, fpath))

        lines_cache: dict[str, list[str] | None] = {}

        def get_lines(rel: str, fpath: Path) -> list[str] | None:
            if rel not in lines_cache:
                lines_cache[rel] = _read_text_lines_if_text(fpath)
            return lines_cache[rel]

        def matches_any(rel: str, globs: list[str]) -> bool:
            return any(_glob_match(rel, g) for g in globs)

        for rule in import_rules:
            rname = str(rule.get("name", "unnamed-import-rule"))
            from_glob = str(rule.get("fromGlob", ""))
            pat_str = str(rule.get("forbidImportPattern", ""))
            excl = list(rule.get("excludeGlobs", []))
            if not from_glob or not pat_str:
                continue
            try:
                pat = re.compile(pat_str)
            except re.error as exc:
                payload["errors"].append(f"Invalid regex in importRule '{rname}': {exc}")
                continue
            for rel, fpath in workspace_files:
                if not _glob_match(rel, from_glob) or matches_any(rel, excl):
                    continue
                lines = get_lines(rel, fpath)
                if lines is None:
                    continue
                for idx, line in enumerate(lines, start=1):
                    if pat.search(line):
                        fitness_violations.append(
                            {
                                "kind": "importRule",
                                "rule": rname,
                                "file": rel,
                                "line": idx,
                                "message": f"[importRule:{rname}] {rel}:{idx}: forbidden import matches /{pat_str}/",
                            }
                        )

        for rule in banned_rules:
            rname = str(rule.get("name", "unnamed-banned-pattern"))
            glob_pat = str(rule.get("glob", ""))
            pat_str = str(rule.get("pattern", ""))
            excl = list(rule.get("excludeGlobs", []))
            if not glob_pat or not pat_str:
                continue
            try:
                pat = re.compile(pat_str)
            except re.error as exc:
                payload["errors"].append(f"Invalid regex in bannedPattern '{rname}': {exc}")
                continue
            for rel, fpath in workspace_files:
                if not _glob_match(rel, glob_pat) or matches_any(rel, excl):
                    continue
                lines = get_lines(rel, fpath)
                if lines is None:
                    continue
                for idx, line in enumerate(lines, start=1):
                    if pat.search(line):
                        fitness_violations.append(
                            {
                                "kind": "bannedPattern",
                                "rule": rname,
                                "file": rel,
                                "line": idx,
                                "message": f"[bannedPattern:{rname}] {rel}:{idx}: banned pattern matches /{pat_str}/",
                            }
                        )

        for rule in max_line_rules:
            rname = str(rule.get("name", "unnamed-max-file-lines"))
            glob_pat = str(rule.get("glob", ""))
            max_lines = int(rule.get("maxLines", 0))
            excl = list(rule.get("excludeGlobs", []))
            if not glob_pat or max_lines <= 0:
                continue
            for rel, fpath in workspace_files:
                if not _glob_match(rel, glob_pat) or matches_any(rel, excl):
                    continue
                lines = get_lines(rel, fpath)
                if lines is None:
                    continue
                if len(lines) > max_lines:
                    fitness_violations.append(
                        {
                            "kind": "maxFileLines",
                            "rule": rname,
                            "file": rel,
                            "line": len(lines),
                            "maxLines": max_lines,
                            "message": f"[maxFileLines:{rname}] {rel}: {len(lines)} lines exceeds maxLines={max_lines}",
                        }
                    )

    payload["config"] = str(config_path) if config_path.is_file() else None
    payload["fitnessViolations"] = fitness_violations
    payload["stats"]["fitnessViolations"] = len(fitness_violations)
    payload["stats"]["scannedFiles"] = len(workspace_files)
    payload["stats"]["changedOnly"] = bool(changed)
    payload["ok"] = (
        not payload["errors"]
        and not fitness_violations
        and (not strict_ledger or not payload["warnings"])
    )
    return payload


def cmd_verify(args: argparse.Namespace) -> int:
    payload = _evaluate_verify(
        Path(args.target),
        config_arg=args.config,
        strict_ledger=getattr(args, "strict_ledger", False),
        changed=bool(getattr(args, "changed", False)),
        base=getattr(args, "base", None),
    )
    ok = bool(payload["ok"])
    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        for line in payload["warnings"]:
            print(line)
        for err in payload["errors"]:
            print(f"[ERR] {err}")
        for fv in payload["fitnessViolations"]:
            print(f"[FITNESS] {fv['message']}")
        stats = payload["stats"]
        print(
            f"interlinked verify {'PASS' if ok else 'FAIL'} "
            f"(AGENTS.md={stats['agentsLines']}L, errors={len(payload['errors'])}, "
            f"fitnessViolations={len(payload['fitnessViolations'])}, warnings={len(payload['warnings'])})"
        )
    return 0 if ok else 1


def _evaluate_cochange(
    target: Path,
    base: str | None = None,
    min_commits: int = 2,
    min_confidence: float = 0.6,
    max_commits: int = 200,
    files_override: list[str] | None = None,
) -> dict[str, Any]:
    target = target.resolve()
    chk = _git(target, "rev-parse", "--is-inside-work-tree")
    if not chk or chk.returncode != 0:
        return {
            "ok": False,
            "target": str(target),
            "error": f"Not a git repository: {target}",
            "changedFiles": [],
            "warnings": [],
        }

    log_res = _git(
        target,
        "log",
        "-n",
        str(max_commits),
        "--name-only",
        "--pretty=format:---COMMIT---",
        timeout=15,
    )
    if not log_res or log_res.returncode != 0:
        return {
            "ok": False,
            "target": str(target),
            "error": "Failed to read git log (repository may have no commits).",
            "changedFiles": [],
            "warnings": [],
        }

    file_counts: dict[str, int] = {}
    co_counts: dict[str, dict[str, int]] = {}
    analyzed_commits = 0
    skipped_mega = 0

    for block in log_res.stdout.split("---COMMIT---"):
        files = _dedup([_posix(ln.strip()) for ln in block.splitlines() if ln.strip()])
        if not files:
            continue
        if len(files) > 30:
            skipped_mega += 1
            continue
        analyzed_commits += 1
        for f in files:
            file_counts[f] = file_counts.get(f, 0) + 1
        for i, a in enumerate(files):
            bucket_a = co_counts.setdefault(a, {})
            for b in files[i + 1 :]:
                bucket_a[b] = bucket_a.get(b, 0) + 1
                bucket_b = co_counts.setdefault(b, {})
                bucket_b[a] = bucket_b.get(a, 0) + 1

    changed_files: list[str] = []
    effective_base = base
    if files_override:
        changed_files = sorted({_posix(f.strip()) for f in files_override if f.strip()})
    else:
        wt: set[str] = set()
        for git_args in (("diff", "--name-only"), ("diff", "--cached", "--name-only")):
            r = _git(target, *git_args)
            if r and r.returncode == 0:
                wt.update(_posix(ln.strip()) for ln in r.stdout.splitlines() if ln.strip())

        if base is not None:
            combined = set(wt)
            r_base = _git(target, "diff", "--name-only", base)
            if r_base and r_base.returncode == 0:
                combined.update(_posix(ln.strip()) for ln in r_base.stdout.splitlines() if ln.strip())
            changed_files = sorted(combined)
        elif wt:
            effective_base = "HEAD"
            changed_files = sorted(wt)
        else:
            effective_base = "HEAD~1"
            r_base = _git(target, "diff", "--name-only", "HEAD~1")
            if r_base and r_base.returncode == 0:
                changed_files = sorted(
                    {_posix(ln.strip()) for ln in r_base.stdout.splitlines() if ln.strip()}
                )

    changed_set = set(changed_files)
    warnings: list[dict[str, Any]] = []
    for cf in changed_files:
        total = file_counts.get(cf, 0)
        if total == 0:
            continue
        for partner, co in co_counts.get(cf, {}).items():
            if partner in changed_set or co < min_commits:
                continue
            conf = co / total
            if conf < min_confidence:
                continue
            if not (target / partner).is_file():
                continue
            warnings.append(
                {
                    "changedFile": cf,
                    "partnerFile": partner,
                    "coChanges": co,
                    "changedFileCommits": total,
                    "confidence": round(conf, 3),
                }
            )

    warnings.sort(key=lambda w: (-w["confidence"], -w["coChanges"], w["changedFile"], w["partnerFile"]))
    return {
        "ok": True,
        "target": str(target),
        "base": effective_base,
        "analyzedCommits": analyzed_commits,
        "skippedMegaCommits": skipped_mega,
        "changedFiles": changed_files,
        "warnings": warnings,
    }


def cmd_cochange(args: argparse.Namespace) -> int:
    files_override = [f.strip() for f in args.files.split(",") if f.strip()] if args.files else None
    payload = _evaluate_cochange(
        Path(args.target),
        base=args.base,
        min_commits=args.min_commits,
        min_confidence=args.min_confidence,
        max_commits=args.max_commits,
        files_override=files_override,
    )
    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        if not payload["ok"]:
            print(f"[ERR] {payload.get('error', 'cochange failed')}")
            return 1
        for w in payload["warnings"]:
            pct = int(round(w["confidence"] * 100))
            print(
                f"[COCHANGE] {w['changedFile']} -> missing partner {w['partnerFile']} "
                f"({w['coChanges']}/{w['changedFileCommits']} commits, {pct}% confidence)"
            )
        print(
            f"interlinked cochange: analyzed={payload['analyzedCommits']} commits, "
            f"changed={len(payload['changedFiles'])}, missing_partners={len(payload['warnings'])}"
        )
    if not payload["ok"]:
        return 1
    if getattr(args, "strict", False) and payload["warnings"]:
        return 1
    return 0


def _parse_frontmatter(text: str) -> dict[str, str] | None:
    lines = text.replace("\r\n", "\n").replace("\r", "\n").splitlines()
    if len(lines) < 3 or lines[0].strip() != "---":
        return None
    end_idx = -1
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            end_idx = i
            break
    if end_idx == -1:
        return None

    data: dict[str, str] = {}
    i = 1
    while i < end_idx:
        ln = lines[i]
        if not ln.strip() or ln.lstrip().startswith("#"):
            i += 1
            continue
        m = re.match(r"^([A-Za-z_][A-Za-z0-9_-]*)\s*:\s*(.*)$", ln)
        if not m:
            return None
        key, raw_val = m.group(1), m.group(2).strip()
        if raw_val in ("", ">", ">-", "|", "|-"):
            block: list[str] = []
            i += 1
            while i < end_idx:
                nxt = lines[i]
                if nxt.startswith((" ", "\t")):
                    block.append(nxt.strip())
                    i += 1
                elif not nxt.strip():
                    i += 1
                else:
                    break
            data[key] = " ".join(part for part in block if part).strip()
        else:
            if len(raw_val) >= 2 and raw_val[0] == raw_val[-1] and raw_val[0] in ("'", '"'):
                raw_val = raw_val[1:-1]
            data[key] = raw_val.strip()
            i += 1
    return data


def _evaluate_validate_pack(pack_path: Path, kit_root: Path | None = None) -> dict[str, Any]:
    pack_path = pack_path.resolve()
    errors: list[str] = []
    if not pack_path.is_file():
        return {"ok": False, "pack": str(pack_path), "id": None, "errors": [f"Pack file not found: {pack_path}"]}

    try:
        data = json.loads(pack_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return {"ok": False, "pack": str(pack_path), "id": None, "errors": [f"Invalid JSON: {exc}"]}

    if not isinstance(data, dict):
        return {"ok": False, "pack": str(pack_path), "id": None, "errors": ["pack.json root must be a JSON object"]}

    unknown_keys = sorted(set(data.keys()) - PACK_ALLOWED_KEYS)
    if unknown_keys:
        errors.append(f"Unknown key(s) in pack.json: {', '.join(unknown_keys)}")

    for req in ("id", "name", "description", "files", "indexEntries"):
        if req not in data:
            errors.append(f"Missing required key: '{req}'")

    pid = data.get("id")
    if "id" in data:
        if not isinstance(pid, str) or not PACK_ID_RE.match(pid):
            errors.append(f"Invalid 'id' (must be lowercase hyphenated): {pid!r}")

    for field in ("name", "description"):
        if field in data and (not isinstance(data[field], str) or not data[field].strip()):
            errors.append(f"'{field}' must be a non-empty string")

    for opt_list in ("detectFiles", "globs"):
        if opt_list in data:
            val = data[opt_list]
            if not isinstance(val, list) or not all(isinstance(x, str) and x.strip() for x in val):
                errors.append(f"'{opt_list}' must be a list of non-empty strings")

    if "recommendedCommands" in data:
        rc = data["recommendedCommands"]
        if not isinstance(rc, dict) or not all(
            isinstance(k, str) and k.strip() and isinstance(v, str) and v.strip() for k, v in rc.items()
        ):
            errors.append("'recommendedCommands' must be an object mapping strings to non-empty strings")

    if "fitnessDefaults" in data:
        fd = data["fitnessDefaults"]
        allowed_fd_keys = {"importRules", "bannedPatterns", "maxFileLines"}
        if not isinstance(fd, dict):
            errors.append("'fitnessDefaults' must be a JSON object")
        else:
            extra_fd = sorted(set(fd.keys()) - allowed_fd_keys)
            if extra_fd:
                errors.append(f"Unknown key(s) in fitnessDefaults: {', '.join(extra_fd)}")
            for section in ("importRules", "bannedPatterns", "maxFileLines"):
                if section not in fd:
                    continue
                rules_val = fd[section]
                if not isinstance(rules_val, list):
                    errors.append(f"fitnessDefaults.{section} must be a list")
                    continue
                for ridx, ritem in enumerate(rules_val):
                    loc = f"fitnessDefaults.{section}[{ridx}]"
                    if not isinstance(ritem, dict):
                        errors.append(f"{loc} must be an object")
                        continue
                    rname = ritem.get("name")
                    if not isinstance(rname, str) or not rname.strip():
                        errors.append(f"{loc}.name must be a non-empty string")
                    excl = ritem.get("excludeGlobs")
                    if excl is not None and (
                        not isinstance(excl, list)
                        or not all(isinstance(x, str) and x.strip() for x in excl)
                    ):
                        errors.append(f"{loc}.excludeGlobs must be a list of non-empty strings")
                    if section == "importRules":
                        fg = ritem.get("fromGlob")
                        if not isinstance(fg, str) or not fg.strip():
                            errors.append(f"{loc}.fromGlob must be a non-empty string")
                        fpat = ritem.get("forbidImportPattern")
                        if not isinstance(fpat, str) or not fpat.strip():
                            errors.append(f"{loc}.forbidImportPattern must be a non-empty string")
                        else:
                            try:
                                re.compile(fpat)
                            except re.error as exc:
                                errors.append(f"{loc}.forbidImportPattern has invalid regex: {exc}")
                    elif section == "bannedPatterns":
                        gp = ritem.get("glob")
                        if not isinstance(gp, str) or not gp.strip():
                            errors.append(f"{loc}.glob must be a non-empty string")
                        bpat = ritem.get("pattern")
                        if not isinstance(bpat, str) or not bpat.strip():
                            errors.append(f"{loc}.pattern must be a non-empty string")
                        else:
                            try:
                                re.compile(bpat)
                            except re.error as exc:
                                errors.append(f"{loc}.pattern has invalid regex: {exc}")
                    elif section == "maxFileLines":
                        gp = ritem.get("glob")
                        if not isinstance(gp, str) or not gp.strip():
                            errors.append(f"{loc}.glob must be a non-empty string")
                        ml = ritem.get("maxLines")
                        if isinstance(ml, bool) or not isinstance(ml, int) or ml <= 0:
                            errors.append(f"{loc}.maxLines must be a positive integer")

    all_file_targets: set[str] = set()
    file_targets: set[str] = set()
    files_val = data.get("files")
    if "files" in data:
        if not isinstance(files_val, list) or not files_val:
            errors.append("'files' must be a non-empty list")
        else:
            for idx, item in enumerate(files_val):
                if not isinstance(item, dict):
                    errors.append(f"files[{idx}] must be an object")
                    continue
                src = item.get("source")
                tgt = item.get("target")
                if not isinstance(src, str) or not src.strip():
                    errors.append(f"files[{idx}].source must be a non-empty string")
                    continue
                if not isinstance(tgt, str) or not tgt.strip():
                    errors.append(f"files[{idx}].target must be a non-empty string")
                    continue
                tgt_p = _posix(tgt)
                if tgt_p in all_file_targets:
                    errors.append(f"Duplicate files target: {tgt_p}")
                all_file_targets.add(tgt_p)

                rule_m = TARGET_RULE_RE.match(tgt_p)
                skill_m = TARGET_SKILL_RE.match(tgt_p)
                asset_m = TARGET_SKILL_ASSET_RE.match(tgt_p)
                if not rule_m and not skill_m and not asset_m:
                    errors.append(
                        f"files[{idx}].target must be under .agents/rules/*.md, .agents/skills/<name>/SKILL.md, "
                        f"or .agents/skills/<name>/(scripts|references|assets)/*: {tgt_p}"
                    )
                if rule_m or skill_m:
                    file_targets.add(tgt_p)

                resolved: Path | None = None
                for base_dir in ([kit_root] if kit_root else []) + [pack_path.parent]:
                    cand = (base_dir / src).resolve()
                    if cand.is_file():
                        resolved = cand
                        break
                if resolved is None:
                    errors.append(f"Missing source file for files[{idx}]: {src}")
                    continue

                raw_bytes = resolved.read_bytes()
                is_binary = b"\x00" in raw_bytes[:8192]
                if not is_binary:
                    content = raw_bytes.decode("utf-8", errors="ignore")
                    leaks = sorted(set(PLACEHOLDER_RE.findall(content)))
                    if leaks:
                        errors.append(f"Placeholder leak(s) in {src}: {', '.join(leaks)}")
                    for threat in _scan_file_for_skill_threats(resolved, tgt_p):
                        errors.append(
                            f"[SECURITY:{threat['severity']}:{threat['rule']}] {src}:{threat['line']}: {threat['message']}"
                        )
                else:
                    content = ""

                if asset_m:
                    continue

                fm = _parse_frontmatter(content)
                if fm is None:
                    errors.append(f"Missing or invalid YAML frontmatter in {src}")
                    continue

                if not fm.get("description", "").strip():
                    errors.append(f"Missing non-empty 'description' in frontmatter of {src}")

                if skill_m:
                    expected_folder = skill_m.group(1)
                    sname = fm.get("name", "").strip()
                    if not sname:
                        errors.append(f"Missing 'name' in skill frontmatter of {src}")
                    elif not PACK_ID_RE.match(sname):
                        errors.append(f"Invalid skill frontmatter 'name' (must be lowercase hyphenated) in {src}: {sname!r}")
                    elif sname != expected_folder:
                        errors.append(
                            f"Skill frontmatter 'name' ({sname!r}) does not match target folder ({expected_folder!r}) in {src}"
                        )
                    compat = fm.get("compatibility")
                    if compat is not None and len(compat) > 500:
                        errors.append(
                            f"Skill frontmatter 'compatibility' exceeds 500 chars ({len(compat)}) in {src}"
                        )

    index_targets: set[str] = set()
    idx_val = data.get("indexEntries")
    if "indexEntries" in data:
        if not isinstance(idx_val, list) or not idx_val:
            errors.append("'indexEntries' must be a non-empty list")
        else:
            for idx, entry in enumerate(idx_val):
                if not isinstance(entry, str) or not entry.strip():
                    errors.append(f"indexEntries[{idx}] must be a non-empty string")
                    continue
                links = [m.group(1).strip() for m in LINK_RE.finditer(entry)]
                valid_links = [lk for lk in links if INDEX_LINK_RE.match(lk)]
                if not valid_links:
                    errors.append(
                        f"indexEntries[{idx}] must link to ./rules/... or ./skills/.../SKILL.md: {entry}"
                    )
                    continue
                for lk in valid_links:
                    norm_target = ".agents/" + lk[2:]
                    if norm_target in index_targets:
                        errors.append(f"Duplicate indexEntries target: {lk}")
                    index_targets.add(norm_target)

    if file_targets or index_targets:
        for missing in sorted(file_targets - index_targets):
            errors.append(f"Target in 'files' missing from 'indexEntries': {missing}")
        for extra in sorted(index_targets - file_targets):
            errors.append(f"Entry in 'indexEntries' has no matching target in 'files': {extra}")

    return {"ok": not errors, "pack": str(pack_path), "id": pid if isinstance(pid, str) else None, "errors": errors}


def cmd_validate_pack(args: argparse.Namespace) -> int:
    kit_root = Path(args.kit_root).resolve() if args.kit_root else None
    payload = _evaluate_validate_pack(Path(args.pack), kit_root=kit_root)
    ok = bool(payload["ok"])
    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        for err in payload["errors"]:
            print(f"[ERR] {err}")
        print(
            f"interlinked validate-pack {'PASS' if ok else 'FAIL'} "
            f"(pack={payload['id'] or payload['pack']}, errors={len(payload['errors'])})"
        )
    return 0 if ok else 1


def _cap_mcp_text(text: str, max_bytes: int = MCP_MAX_OUTPUT_BYTES) -> str:
    raw = text.encode("utf-8")
    if len(raw) <= max_bytes:
        return text
    note = "\n... [truncated at 16 KB limit]"
    budget = max(0, max_bytes - len(note.encode("utf-8")))
    return raw[:budget].decode("utf-8", errors="ignore") + note


def _mcp_collect_catalog(kit_root: Path, manifest: dict[str, Any]) -> tuple[dict[str, Path], dict[str, Path]]:
    rules: dict[str, Path] = {}
    skills: dict[str, Path] = {}

    def register(target_rel: str, src_path: Path, alias: str | None = None) -> None:
        t = _posix(target_rel)
        if not src_path.is_file():
            return
        if t.startswith(".agents/rules/"):
            fname = Path(t).name
            stem = Path(t).stem
            rules[stem] = src_path
            rules[fname] = src_path
            if alias:
                rules.setdefault(alias, src_path)
        elif TARGET_SKILL_RE.match(t):
            sname = TARGET_SKILL_RE.match(t).group(1)  # type: ignore[union-attr]
            skills[sname] = src_path

    for item in manifest.get("core", []):
        register(item["target"], kit_root / item["source"])
    for group in ("packs", "domains"):
        for entry in manifest.get(group, []):
            mpath = kit_root / entry["manifest"]
            if not mpath.is_file():
                continue
            pdata = json.loads(mpath.read_text(encoding="utf-8"))
            for fitem in pdata.get("files", []):
                src = kit_root / fitem["source"]
                if not src.is_file():
                    src = mpath.parent / fitem["source"]
                register(fitem["target"], src, alias=entry["id"])
    return rules, skills


def _mcp_tools_spec() -> list[dict[str, Any]]:
    ro_hints = {
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": False,
    }
    return [
        {
            "name": "list_packs",
            "description": "List available stacks, domains, presets, and shims from interlinked manifest.json.",
            "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
            "annotations": ro_hints,
        },
        {
            "name": "read_rule",
            "description": "Read a named core, stack, or domain rule markdown file from kit-root.",
            "inputSchema": {
                "type": "object",
                "properties": {"name": {"type": "string", "description": "Rule name (e.g. 'engineering', 'rust', 'api-design')."}},
                "required": ["name"],
                "additionalProperties": False,
            },
            "annotations": ro_hints,
        },
        {
            "name": "read_skill",
            "description": "Read a named core or domain SKILL.md workflow from kit-root.",
            "inputSchema": {
                "type": "object",
                "properties": {"name": {"type": "string", "description": "Skill name (e.g. 'orient-codebase', 'mutation-tdd')."}},
                "required": ["name"],
                "additionalProperties": False,
            },
            "annotations": ro_hints,
        },
        {
            "name": "run_check",
            "description": "Run read-only interlinked verify/check validation on a target repository.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "target": {"type": "string", "description": "Target repository directory (defaults to server --target)."},
                    "config": {"type": "string", "description": "Optional fitness.json path relative to target."},
                    "strictLedger": {"type": "boolean", "description": "Fail if assurance ledger has stale SHAs."},
                    "changed": {"type": "boolean", "description": "Only evaluate fitness rules against git-changed files."},
                    "base": {"type": "string", "description": "Optional git ref to diff against when changed=true."},
                },
                "additionalProperties": False,
            },
            "annotations": ro_hints,
        },
        {
            "name": "run_cochange",
            "description": "Run read-only temporal co-change radar on a target git repository.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "target": {"type": "string", "description": "Target git repository directory (defaults to server --target)."},
                    "base": {"type": "string", "description": "Optional git ref to diff against."},
                    "minCommits": {"type": "integer", "description": "Minimum co-change commits (default 2)."},
                    "minConfidence": {"type": "number", "description": "Minimum co-change confidence 0-1 (default 0.6)."},
                    "maxCommits": {"type": "integer", "description": "Maximum commits to scan (default 200)."},
                    "files": {
                        "oneOf": [
                            {"type": "string"},
                            {"type": "array", "items": {"type": "string"}},
                        ],
                        "description": "Optional changed files override.",
                    },
                },
                "additionalProperties": False,
            },
            "annotations": ro_hints,
        },
        {
            "name": "check_update",
            "description": "Compare a repository's installed interlinked version against upstream manifest.json (read-only, non-blocking offline fallback).",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "target": {"type": "string", "description": "Target repository directory (defaults to server --target)."},
                    "upstreamUrl": {"type": "string", "description": "Optional upstream manifest.json HTTPS URL override."},
                    "timeout": {"type": "number", "description": "HTTP timeout in seconds (default 3.0)."},
                },
                "additionalProperties": False,
            },
            "annotations": ro_hints,
        },
        {
            "name": "context_budget",
            "description": "Measure always-loaded vs. on-demand lines, bytes, and estimated tokens across AGENTS.md, shims, skills frontmatter, and rules.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "target": {"type": "string", "description": "Target repository directory (defaults to server --target)."},
                    "maxAlwaysTokens": {"type": "integer", "description": "Warning threshold for always-loaded floor tokens (default 2500)."},
                    "maxSkillDescChars": {"type": "integer", "description": "Warning threshold for SKILL.md description length (default 300)."},
                },
                "additionalProperties": False,
            },
            "annotations": ro_hints,
        },
        {
            "name": "run_guard",
            "description": "Run read-only secret, blocked-file, stealth-leak, task-lease, and posture hygiene scan on staged git changes or explicit paths.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "target": {"type": "string", "description": "Target repository directory (defaults to server --target)."},
                    "staged": {"type": "boolean", "description": "Scan git staged changes (default true if scanPaths omitted)."},
                    "scanPaths": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Optional repo-relative file paths to scan for leaked secrets.",
                    },
                    "allowMain": {"type": "boolean", "description": "Allow commits on main/master during check."},
                    "allowMigrationEdit": {"type": "boolean", "description": "Allow modifying committed migration files during check."},
                    "owner": {"type": "string", "description": "Optional active agent owner ID for disjoint task file-lease validation."},
                },
                "additionalProperties": False,
            },
            "annotations": ro_hints,
        },
        {
            "name": "scan_skills",
            "description": "Audit rules, skills, shims, and skill scripts for supply-chain prompt injection, invisible Unicode, hidden HTML directives, exfiltration pipes, and markdown beacons.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "target": {"type": "string", "description": "Target repository or pack directory (defaults to server --target)."},
                },
                "additionalProperties": False,
            },
            "annotations": ro_hints,
        },
        {
            "name": "repo_map",
            "description": "Generate a zero-dependency Personalized PageRank structural symbol map of a repository packed into a token budget.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "target": {"type": "string", "description": "Target repository directory (defaults to server --target)."},
                    "maxTokens": {"type": "integer", "description": "Maximum token budget for packed map (default 1500)."},
                    "focus": {
                        "oneOf": [
                            {"type": "string"},
                            {"type": "array", "items": {"type": "string"}},
                        ],
                        "description": "Optional CSV string or list of files/paths to boost 5x in Personalized PageRank.",
                    },
                    "changed": {"type": "boolean", "description": "Boost git-changed files 5x in Personalized PageRank."},
                    "base": {"type": "string", "description": "Optional git ref to diff against when changed=true."},
                },
                "additionalProperties": False,
            },
            "annotations": ro_hints,
        },
        {
            "name": "list_tasks",
            "description": "Read the dependency-aware task DAG (.agents/tasks.json), compute the unblocked ready queue, and detect dependency cycles (read-only).",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "target": {"type": "string", "description": "Target repository directory (defaults to server --target)."},
                    "file": {"type": "string", "description": "Optional task DAG path relative to target (default .agents/tasks.json)."},
                    "status": {"type": "string", "description": "Optional status filter (open|in_progress|done|blocked)."},
                },
                "additionalProperties": False,
            },
            "annotations": ro_hints,
        },
        {
            "name": "run_doctor",
            "description": "Run the unified harness health dashboard (check, verify, budget, scan-skills, conditional guard, optional check-update) with a 0-100 score and remediation plan.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "target": {"type": "string", "description": "Target repository directory (defaults to server --target)."},
                    "config": {"type": "string", "description": "Optional fitness.json path relative to target."},
                    "checkUpdate": {"type": "boolean", "description": "Include upstream version freshness check (default false)."},
                    "strict": {"type": "boolean", "description": "Require a perfect 100/100 score for ok=true (default false)."},
                },
                "additionalProperties": False,
            },
            "annotations": ro_hints,
        },
        {
            "name": "inspect_repo",
            "description": "Deterministically inspect a target repository (topology, matched stacks, domains, preset, candidate commands, traits, sharded/cursorignore candidates, and ready-to-edit varsTemplate) with zero disk writes.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "target": {"type": "string", "description": "Target repository directory (defaults to server --target)."},
                },
                "additionalProperties": False,
            },
            "annotations": ro_hints,
        },
        {
            "name": "analyze_impact",
            "description": "Compute deterministic blast radius (direct and transitive reverse-import dependents, historical co-change partners, and affected test files) for modified or specified files.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "target": {"type": "string", "description": "Target repository directory (defaults to server --target)."},
                    "files": {
                        "oneOf": [
                            {"type": "string"},
                            {"type": "array", "items": {"type": "string"}},
                        ],
                        "description": "Optional CSV string or list of repo-relative target files (defaults to git-changed files).",
                    },
                    "base": {"type": "string", "description": "Optional git ref to diff against when files are omitted."},
                    "depth": {"type": "integer", "description": "Maximum reverse-dependency traversal depth (default 2)."},
                },
                "additionalProperties": False,
            },
            "annotations": ro_hints,
        },
        {
            "name": "check_pr_scope",
            "description": "Evaluate deterministic PR scope isolation, non-lockfile LOC budget, review ease, worktree cleanliness, and readiness status (Ready-For-Draft-PR, Dirty-Worktree, Needs-Split, Blocked).",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "target": {"type": "string", "description": "Target git repository directory (defaults to server --target)."},
                    "base": {"type": "string", "description": "Optional git base ref to diff against (auto-resolves origin/main, origin/master, main, master, HEAD~1, HEAD if omitted)."},
                    "maxLoc": {"type": "integer", "description": "Maximum non-lockfile logic LOC changed before flagging oversized-pr (default 400)."},
                },
                "additionalProperties": False,
            },
            "annotations": ro_hints,
        },
        {
            "name": "plan_orchestration",
            "description": "Compute a deterministic read-only multi-agent orchestration plan: provably disjoint worker file-lease shards, co-change coupling preservation/warnings, Wave 0 shared boundary contracts, and <25-line Worker + Fresh-Context Two-Stage Gatekeeper Verifier briefs.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "target": {"type": "string", "description": "Target repository directory (defaults to server --target)."},
                    "goal": {"type": "string", "description": "Engineering goal to partition across parallel workers and blind verifier."},
                    "files": {
                        "oneOf": [
                            {"type": "string"},
                            {"type": "array", "items": {"type": "string"}},
                        ],
                        "description": "Optional CSV string or list of repo-relative files to shard.",
                    },
                    "shards": {
                        "type": "string",
                        "description": "Optional explicit disjoint shard spec (e.g. 'worker-1:src/core/**,src/types.rs;worker-2:src/api/**').",
                    },
                    "workers": {
                        "type": "integer",
                        "description": "Maximum parallel worker shards (1-8, default 3).",
                    },
                },
                "required": ["goal"],
                "additionalProperties": False,
            },
            "annotations": ro_hints,
        },
        {
            "name": "autonomy_policy",
            "description": "Inspect the repository's per-repo autonomy level (0-4), effective command-family allowlist/denylist, and optionally dry-run evaluate a shell command string.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "target": {"type": "string", "description": "Target repository directory (defaults to server --target)."},
                    "command": {"type": "string", "description": "Optional shell command line to dry-run evaluate against the repo's autonomy policy."},
                },
                "additionalProperties": False,
            },
            "annotations": ro_hints,
        },
        {
            "name": "session_receipt",
            "description": "Read tamper-evident interlinked Proof-of-Use telemetry (.agents/.receipt.json), installed hook layers, autonomy level, and compact verification footer.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "target": {"type": "string", "description": "Target repository directory (defaults to server --target)."},
                },
                "additionalProperties": False,
            },
            "annotations": ro_hints,
        },
    ]


def _mcp_call_tool(
    kit_root: Path,
    default_target: Path,
    manifest: dict[str, Any],
    name: str,
    arguments: dict[str, Any],
) -> dict[str, Any]:
    def ok_result(text: str) -> dict[str, Any]:
        return {"content": [{"type": "text", "text": _cap_mcp_text(text)}], "isError": False}

    def err_result(text: str) -> dict[str, Any]:
        return {"content": [{"type": "text", "text": _cap_mcp_text(text)}], "isError": True}

    if name == "list_packs":
        summary = {
            "version": manifest.get("version"),
            "stacks": [
                {"id": p["id"], "name": p.get("name"), "detectFiles": p.get("detectFiles", [])}
                for p in manifest.get("packs", [])
            ],
            "domains": [{"id": d["id"], "name": d.get("name")} for d in manifest.get("domains", [])],
            "presets": manifest.get("presets", {}),
            "shims": [
                {"id": s["id"], "agent": s.get("agent"), "target": s.get("target")}
                for s in manifest.get("shims", [])
            ],
        }
        return ok_result(json.dumps(summary, indent=2))

    if name == "read_rule":
        rname = str(arguments.get("name", "")).strip()
        if not rname or "/" in rname or "\\" in rname or ".." in rname:
            return err_result(f"Invalid rule name: {rname!r}")
        rules, _ = _mcp_collect_catalog(kit_root, manifest)
        path = rules.get(rname) or rules.get(rname.removesuffix(".md"))
        if path is None:
            avail = sorted({k for k in rules if not k.endswith(".md")})
            hint = _did_you_mean(rname.removesuffix(".md"), avail)
            return err_result(f"Unknown rule {rname!r}{hint}. Available rules: {', '.join(avail)}")
        return ok_result(path.read_text(encoding="utf-8", errors="ignore"))

    if name == "read_skill":
        sname = str(arguments.get("name", "")).strip()
        if not sname or "/" in sname or "\\" in sname or ".." in sname:
            return err_result(f"Invalid skill name: {sname!r}")
        _, skills = _mcp_collect_catalog(kit_root, manifest)
        path = skills.get(sname)
        if path is None:
            avail_sk = sorted(skills)
            hint = _did_you_mean(sname, avail_sk)
            return err_result(f"Unknown skill {sname!r}{hint}. Available skills: {', '.join(avail_sk)}")
        return ok_result(path.read_text(encoding="utf-8", errors="ignore"))

    if name == "run_check":
        tgt = Path(arguments["target"]).resolve() if arguments.get("target") else default_target
        cfg_arg = arguments.get("config")
        strict_ledger = bool(arguments.get("strictLedger", False))
        payload = _evaluate_verify(
            tgt,
            config_arg=cfg_arg,
            strict_ledger=strict_ledger,
            changed=bool(arguments.get("changed", False)),
            base=arguments.get("base"),
        )
        return ok_result(json.dumps(payload, indent=2))

    if name == "run_cochange":
        tgt = Path(arguments["target"]).resolve() if arguments.get("target") else default_target
        raw_files = arguments.get("files")
        files_override: list[str] | None = None
        if isinstance(raw_files, str):
            files_override = [f.strip() for f in raw_files.split(",") if f.strip()]
        elif isinstance(raw_files, list):
            files_override = [str(f).strip() for f in raw_files if str(f).strip()]
        payload = _evaluate_cochange(
            tgt,
            base=arguments.get("base"),
            min_commits=int(arguments.get("minCommits", 2)),
            min_confidence=float(arguments.get("minConfidence", 0.6)),
            max_commits=int(arguments.get("maxCommits", 200)),
            files_override=files_override,
        )
        return ok_result(json.dumps(payload, indent=2))

    if name == "check_update":
        tgt = Path(arguments["target"]).resolve() if arguments.get("target") else default_target
        payload = _evaluate_check_update(
            tgt,
            upstream_url=arguments.get("upstreamUrl"),
            kit_root=kit_root if not arguments.get("upstreamUrl") else None,
            timeout=float(arguments.get("timeout", 3.0)),
        )
        return ok_result(json.dumps(payload, indent=2))

    if name == "context_budget":
        tgt = Path(arguments["target"]).resolve() if arguments.get("target") else default_target
        payload = _evaluate_budget(
            tgt,
            max_always_tokens=int(arguments.get("maxAlwaysTokens", 2500)),
            max_skill_desc_chars=int(arguments.get("maxSkillDescChars", 300)),
        )
        return ok_result(json.dumps(payload, indent=2))

    if name == "run_guard":
        tgt = Path(arguments["target"]).resolve() if arguments.get("target") else default_target
        raw_paths = arguments.get("scanPaths")
        scan_paths = [str(p) for p in raw_paths] if isinstance(raw_paths, list) else None
        staged = bool(arguments.get("staged", scan_paths is None))
        payload = _evaluate_guard(
            tgt,
            staged=staged,
            scan_paths=scan_paths,
            allow_main=bool(arguments.get("allowMain", False)),
            allow_migration_edit=bool(arguments.get("allowMigrationEdit", False)),
            owner=arguments.get("owner"),
        )
        return ok_result(json.dumps(payload, indent=2))

    if name == "scan_skills":
        tgt = Path(arguments["target"]).resolve() if arguments.get("target") else default_target
        payload = _evaluate_scan_skills(tgt, kit_root=kit_root)
        return ok_result(json.dumps(payload, indent=2))

    if name == "repo_map":
        tgt = Path(arguments["target"]).resolve() if arguments.get("target") else default_target
        raw_focus = arguments.get("focus")
        focus_list: list[str] | None = None
        if isinstance(raw_focus, str):
            focus_list = [f.strip() for f in raw_focus.split(",") if f.strip()]
        elif isinstance(raw_focus, list):
            focus_list = [str(f).strip() for f in raw_focus if str(f).strip()]
        payload = _evaluate_map(
            tgt,
            max_tokens=int(arguments.get("maxTokens", 1500)),
            focus=focus_list,
            changed=bool(arguments.get("changed", False)),
            base=arguments.get("base"),
        )
        return ok_result(json.dumps(payload, indent=2))

    if name == "list_tasks":
        tgt = Path(arguments["target"]).resolve() if arguments.get("target") else default_target
        payload = _evaluate_tasks_read(
            tgt,
            file_arg=arguments.get("file"),
            status_filter=arguments.get("status"),
        )
        return ok_result(json.dumps(payload, indent=2))

    if name == "run_doctor":
        tgt = Path(arguments["target"]).resolve() if arguments.get("target") else default_target
        payload = _evaluate_doctor(
            tgt,
            config_arg=arguments.get("config"),
            check_update=bool(arguments.get("checkUpdate", False)),
            kit_root=kit_root,
            strict=bool(arguments.get("strict", False)),
        )
        return ok_result(json.dumps(payload, indent=2))

    if name == "inspect_repo":
        tgt = Path(arguments["target"]).resolve() if arguments.get("target") else default_target
        payload = _evaluate_inspect(tgt, kit_root=kit_root)
        return ok_result(json.dumps(payload, indent=2))

    if name == "analyze_impact":
        tgt = Path(arguments["target"]).resolve() if arguments.get("target") else default_target
        raw_files = arguments.get("files")
        files_override_imp: list[str] | None = None
        if isinstance(raw_files, str):
            files_override_imp = [f.strip() for f in raw_files.split(",") if f.strip()]
        elif isinstance(raw_files, list):
            files_override_imp = [str(f).strip() for f in raw_files if str(f).strip()]
        payload = _evaluate_impact(
            tgt,
            files_override=files_override_imp,
            base=arguments.get("base"),
            depth=int(arguments.get("depth", 2)),
        )
        return ok_result(json.dumps(payload, indent=2))

    if name == "check_pr_scope":
        tgt = Path(arguments["target"]).resolve() if arguments.get("target") else default_target
        payload = _evaluate_pr_check(
            tgt,
            base=arguments.get("base"),
            max_loc=int(arguments.get("maxLoc", 400)),
        )
        return ok_result(json.dumps(payload, indent=2))

    if name == "plan_orchestration":
        goal = str(arguments.get("goal", "")).strip()
        if not goal:
            return err_result("Missing required 'goal' for plan_orchestration")
        tgt = Path(arguments["target"]).resolve() if arguments.get("target") else default_target
        raw_files = arguments.get("files")
        files_override_orch: list[str] | None = None
        if isinstance(raw_files, str):
            files_override_orch = [f.strip() for f in raw_files.split(",") if f.strip()]
        elif isinstance(raw_files, list):
            files_override_orch = [str(f).strip() for f in raw_files if str(f).strip()]
        payload = _evaluate_orchestrate_plan(
            tgt,
            goal=goal,
            files_override=files_override_orch,
            shards_spec=arguments.get("shards"),
            workers=int(arguments.get("workers", 3)),
            write_tasks=False,
        )
        _record_receipt(tgt, "mcp:plan_orchestration", ok=bool(payload.get("ok")), detail=goal[:60], source="mcp")
        return ok_result(json.dumps(payload, indent=2))

    if name == "autonomy_policy":
        tgt = Path(arguments["target"]).resolve() if arguments.get("target") else default_target
        cmd_str = str(arguments.get("command", "") or "").strip()
        if cmd_str:
            payload = _evaluate_autonomy_command(tgt, cmd_str)
        else:
            payload = _evaluate_autonomy_show(tgt)
        _record_receipt(tgt, "mcp:autonomy_policy", ok=True, detail=cmd_str[:60], source="mcp")
        return ok_result(json.dumps(payload, indent=2))

    if name == "session_receipt":
        tgt = Path(arguments["target"]).resolve() if arguments.get("target") else default_target
        payload = _evaluate_receipt(tgt)
        return ok_result(json.dumps(payload, indent=2))

    return err_result(f"Unknown tool: {name}")


def _mcp_read_message(stream: BinaryIO) -> tuple[dict[str, Any] | None, str]:
    while True:
        line = stream.readline()
        if not line:
            return None, "eof"
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith(b"{"):
            try:
                return json.loads(stripped.decode("utf-8")), "ndjson"
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                return {"__parse_error__": str(exc)}, "ndjson"
        if stripped.lower().startswith(b"content-length:"):
            try:
                length = int(stripped.split(b":", 1)[1].strip())
            except ValueError as exc:
                return {"__parse_error__": f"Invalid Content-Length: {exc}"}, "lsp"
            while True:
                hdr = stream.readline()
                if not hdr or hdr in (b"\r\n", b"\n"):
                    break
            body = stream.read(length)
            if not body:
                return None, "eof"
            try:
                return json.loads(body.decode("utf-8")), "lsp"
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                return {"__parse_error__": str(exc)}, "lsp"
        return {"__parse_error__": f"Unsupported framing line: {stripped[:40]!r}"}, "ndjson"


def _mcp_write_message(stream: BinaryIO, payload: dict[str, Any], framing: str) -> None:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    if framing == "lsp":
        stream.write(f"Content-Length: {len(body)}\r\n\r\n".encode("ascii") + body)
    else:
        stream.write(body + b"\n")
    stream.flush()


def run_mcp_server(
    kit_root: Path,
    default_target: Path,
    in_stream: BinaryIO | None = None,
    out_stream: BinaryIO | None = None,
) -> int:
    kit_root = kit_root.resolve()
    default_target = default_target.resolve()
    manifest = _load_manifest(kit_root)
    inp = in_stream if in_stream is not None else sys.stdin.buffer
    out = out_stream if out_stream is not None else sys.stdout.buffer

    while True:
        msg, framing = _mcp_read_message(inp)
        if msg is None:
            return 0
        if "__parse_error__" in msg:
            _mcp_write_message(
                out,
                {
                    "jsonrpc": "2.0",
                    "id": None,
                    "error": {"code": -32700, "message": f"Parse error: {msg['__parse_error__']}"},
                },
                framing,
            )
            continue

        req_id = msg.get("id")
        method = msg.get("method", "")
        params = msg.get("params") or {}

        # Notifications carry no id and must not receive a response.
        if "id" not in msg or method == "notifications/initialized":
            continue

        if method == "initialize":
            proto = params.get("protocolVersion")
            resp = {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "protocolVersion": proto if isinstance(proto, str) and proto else MCP_PROTOCOL_VERSION,
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "interlinked", "version": manifest.get("version", "0.0.0")},
                },
            }
        elif method == "ping":
            resp = {"jsonrpc": "2.0", "id": req_id, "result": {}}
        elif method == "tools/list":
            resp = {"jsonrpc": "2.0", "id": req_id, "result": {"tools": _mcp_tools_spec()}}
        elif method == "tools/call":
            tname = params.get("name", "")
            targs = params.get("arguments") or {}
            if not isinstance(targs, dict):
                resp = {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {"code": -32602, "message": "Invalid params: 'arguments' must be an object"},
                }
            else:
                result = _mcp_call_tool(kit_root, default_target, manifest, str(tname), targs)
                resp = {"jsonrpc": "2.0", "id": req_id, "result": result}
        else:
            resp = {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32601, "message": f"Method not found: {method}"},
            }
        _mcp_write_message(out, resp, framing)


def cmd_mcp(args: argparse.Namespace) -> int:
    return run_mcp_server(Path(args.kit_root), Path(args.target))


def cmd_upgrade(args: argparse.Namespace) -> int:
    kit_root, target = Path(args.kit_root).resolve(), Path(args.target).resolve()
    lock_path = target / LOCK_REL
    if not lock_path.is_file():
        raise SystemExit(f"Error: lockfile not found at {lock_path}")
    lock = json.loads(lock_path.read_text(encoding="utf-8"))
    overlay_root = _resolve_overlay_dir(getattr(args, "overlay", None), lock.get("overlay"))
    if overlay_root is not None and not (overlay_root / "manifest.json").is_file():
        overlay_root = None
    manifest = _merge_overlay_manifest(kit_root, _load_manifest(kit_root), overlay_root)
    newline, dry_run = _detect_newline(target), args.dry_run
    skip_github = (target / ".github" / ".git").exists() and not (target / ".git").exists()
    skip_patterns = list(lock.get("skipPaths", []))
    embed_cli = bool(lock.get("embedCli", True))
    seed_fitness = bool(lock.get("seedFitness", True))

    upstream, index_entries, _ = _collect_spokes(
        kit_root,
        manifest,
        lock.get("packs", []),
        lock.get("domains", []),
        lock.get("shims", []),
        bool(lock.get("emitGlobShims")),
        skip_patterns,
        skip_github,
        seed_fitness=seed_fitness,
        emit_commands=bool(lock.get("emitCommands", False)),
        emit_agents=bool(lock.get("emitAgents", False)),
    )
    cli_src = kit_root / "interlinked.py"
    if embed_cli and cli_src.is_file() and not _is_skipped(EMBED_CLI_REL, skip_patterns, skip_github):
        upstream[EMBED_CLI_REL] = ("interlinked.py", cli_src.read_text(encoding="utf-8"))

    blocks_by_target_up: dict[str, list[dict[str, Any]]] = {}
    for mb in manifest.get("_overlayManagedBlocks", []):
        t_rel = _posix(mb["target"])
        if not _is_skipped(t_rel, skip_patterns, skip_github):
            blocks_by_target_up.setdefault(t_rel, []).append(mb)

    for s_rel in list(upstream.keys()):
        if s_rel in blocks_by_target_up and s_rel != EMBED_CLI_REL:
            s_src, s_txt = upstream[s_rel]
            for mb in blocks_by_target_up[s_rel]:
                mb_body = _read_source(mb["source"], Path(mb["_root"]), kit_root)
                formatted = _format_managed_block(mb["id"], mb_body, source=mb["source"])
                s_txt = _inject_or_replace_managed_block(s_txt, mb["id"], formatted, position=mb["position"])
            upstream[s_rel] = (s_src, s_txt)

    managed: dict[str, dict[str, str]] = dict(lock.get("managedFiles", {}))
    updated = skipped_custom = added = 0
    for rel, (src_id, content) in sorted(upstream.items()):
        dest, up_sha, prev = target / rel, _sha256(_encode(content, newline)), managed.get(rel)
        if prev is not None:
            if not dest.is_file():
                print(f"SKIP (removed locally): {rel}")
                continue
            raw_cur = dest.read_bytes()
            cur_sha = _sha256(raw_cur)
            cur_lf_sha = _sha256(raw_cur.replace(b"\r\n", b"\n"))
            up_lf_sha = _sha256(_encode(content, "\n"))
            if cur_sha == up_sha or cur_lf_sha == up_lf_sha:
                managed[rel] = {"source": src_id, "sha256": up_sha}
            elif cur_sha == prev["sha256"] or cur_lf_sha == prev["sha256"]:
                _write_text(dest, content, newline, dry_run)
                if rel == EMBED_CLI_REL and not dry_run:
                    try:
                        mode = dest.stat().st_mode
                        dest.chmod(mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
                    except OSError:
                        pass
                managed[rel] = {"source": src_id, "sha256": up_sha}
                updated += 1
                print(f"{'WOULD UPDATE' if dry_run else 'UPDATE'}: {rel}")
            else:
                skipped_custom += 1
                print(f"SKIP (customized): {rel}")
        elif dest.is_file():
            skipped_custom += 1
            print(f"SKIP (customized): {rel}")
        else:
            _write_text(dest, content, newline, dry_run)
            if rel == EMBED_CLI_REL and not dry_run:
                try:
                    mode = dest.stat().st_mode
                    dest.chmod(mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
                except OSError:
                    pass
            managed[rel] = {"source": src_id, "sha256": up_sha}
            added += 1
            print(f"{'WOULD ADD' if dry_run else 'ADD'}: {rel}")

    idx_path = target / INDEX_REL
    if idx_path.is_file() and index_entries:
        old_idx = idx_path.read_text(encoding="utf-8")
        new_idx = _merge_index(old_idx, index_entries)
        if new_idx != old_idx:
            _write_text(idx_path, new_idx, newline, dry_run)
            print(f"{'WOULD UPDATE' if dry_run else 'UPDATE'}: {INDEX_REL}")

    for t_rel, mbs in sorted(blocks_by_target_up.items()):
        if t_rel in upstream:
            continue
        dest = target / t_rel
        if not dest.is_file():
            for mb in mbs:
                print(f"SKIP (missing target): {t_rel}#{mb['id']}")
            continue
        cur_text = dest.read_text(encoding="utf-8", errors="ignore").replace("\r\n", "\n").replace("\r", "\n")
        file_changed = False
        for mb in mbs:
            bid = mb["id"]
            new_body = _read_source(mb["source"], Path(mb["_root"]), kit_root)
            new_formatted = _format_managed_block(bid, new_body, source=mb["source"])
            blocks, _ = _scan_managed_blocks(cur_text)
            existing_blk = next((b for b in blocks if b.get("id") == bid), None)
            if existing_blk is None:
                cur_text = _inject_or_replace_managed_block(cur_text, bid, new_formatted, position=mb["position"])
                file_changed = True
                added += 1
                print(f"{'WOULD ADD' if dry_run else 'ADD'}: {t_rel}#{bid}")
            else:
                prev_sha = (existing_blk.get("sha256") or "").strip().lower()
                cur_inner_sha = _canonical_block_sha(existing_blk["inner"])
                if not prev_sha or not MANAGED_SHA_RE.match(prev_sha) or cur_inner_sha != prev_sha:
                    skipped_custom += 1
                    print(f"SKIP (drifted managed block): {t_rel}#{bid}")
                else:
                    old_slice = cur_text[existing_blk["start"] : existing_blk["end"]]
                    if old_slice != new_formatted:
                        cur_text = (
                            cur_text[: existing_blk["start"]]
                            + new_formatted
                            + cur_text[existing_blk["end"] :]
                        )
                        file_changed = True
                        updated += 1
                        print(f"{'WOULD UPDATE' if dry_run else 'UPDATE'}: {t_rel}#{bid}")
        if file_changed:
            data = _write_text(dest, cur_text, newline, dry_run)
            if t_rel in managed:
                managed[t_rel]["sha256"] = _sha256(data)

    if overlay_root is not None:
        lock["overlay"] = str(overlay_root)

    if lock.get("stealth"):
        active = ["AGENTS.md"] + list(managed.keys())
        if (target / "docs").is_dir():
            for p in PROTECTED_FILES:
                if p.startswith("docs/") and (target / p).is_file():
                    active.append(p)
        stealth_entries = _collect_stealth_entries(target, active)
        if _update_stealth_exclude(target, stealth_entries, newline, dry_run):
            print(f"{'WOULD UPDATE' if dry_run else 'UPDATE'}: .git/info/exclude")
    elif _merge_gitignore(target, manifest.get("gitignoreRecommended", []), newline, dry_run):
        print(f"{'WOULD UPDATE' if dry_run else 'UPDATE'}: .gitignore")

    lock.update(
        {
            "interlinkedVersion": manifest["version"],
            "interlinkedCommit": _git_head(kit_root),
            "upstreamRepo": manifest.get("upstreamRepo", lock.get("upstreamRepo", DEFAULT_UPSTREAM_REPO)),
            "upstreamManifestUrl": manifest.get(
                "upstreamManifestUrl", lock.get("upstreamManifestUrl", DEFAULT_UPSTREAM_MANIFEST_URL)
            ),
            "posture": lock.get("posture", "standard"),
            "multiAgentDefault": bool(lock.get("multiAgentDefault", True)),
            "emitCommands": bool(lock.get("emitCommands", False)),
            "emitAgents": bool(lock.get("emitAgents", False)),
            "embedCli": embed_cli,
            "seedFitness": seed_fitness,
            "managedFiles": dict(sorted(managed.items())),
        }
    )
    _write_text(lock_path, json.dumps(lock, indent=2) + "\n", newline, dry_run)
    print(f"Upgrade summary: updated={updated}, added={added}, skipped_customized={skipped_custom}, version={manifest['version']}")
    return 0 if dry_run else run_check(target, strict_ledger=False, as_json=False)


def _parse_semver(version: str | None) -> tuple[int, int, int] | None:
    if not isinstance(version, str):
        return None
    m = re.match(r"^v?(\d+)\.(\d+)\.(\d+)", version.strip())
    if not m:
        return None
    return (int(m.group(1)), int(m.group(2)), int(m.group(3)))


def _evaluate_check_update(
    target: Path,
    upstream_url: str | None = None,
    kit_root: Path | None = None,
    timeout: float = 3.0,
) -> dict[str, Any]:
    target = target.resolve()
    lock_path = target / LOCK_REL
    lock: dict[str, Any] | None = None
    installed_version: str | None = None
    installed_commit: str | None = None
    if lock_path.is_file():
        try:
            lock = json.loads(lock_path.read_text(encoding="utf-8"))
            installed_version = lock.get("interlinkedVersion")
            installed_commit = lock.get("interlinkedCommit")
        except (OSError, json.JSONDecodeError) as exc:
            return {
                "ok": False,
                "status": "INVALID_LOCKFILE",
                "target": str(target),
                "error": f"Could not parse {LOCK_REL}: {exc}",
            }
    elif not (target / ".agents").is_dir():
        return {
            "ok": True,
            "status": "NOT_INSTALLED",
            "target": str(target),
            "installedVersion": None,
            "upstreamVersion": None,
            "updateAvailable": False,
        }

    eff_url = (
        upstream_url
        or (lock.get("upstreamManifestUrl") if lock else None)
        or DEFAULT_UPSTREAM_MANIFEST_URL
    )
    eff_repo = (lock.get("upstreamRepo") if lock else None) or DEFAULT_UPSTREAM_REPO

    upstream_manifest: dict[str, Any] | None = None
    source_desc = eff_url
    if kit_root is not None:
        mpath = kit_root.resolve() / "manifest.json"
        source_desc = str(mpath)
        try:
            upstream_manifest = json.loads(mpath.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            return {
                "ok": False,
                "status": "ERROR",
                "target": str(target),
                "installedVersion": installed_version,
                "error": f"Could not read local upstream manifest at {mpath}: {exc}",
            }
    else:
        parsed = urllib.parse.urlparse(eff_url)
        if parsed.scheme not in ("https", "http"):
            return {
                "ok": False,
                "status": "ERROR",
                "target": str(target),
                "installedVersion": installed_version,
                "error": f"Unsupported upstream URL scheme (must be http/https): {eff_url}",
            }
        req = urllib.request.Request(eff_url, headers={"User-Agent": "interlinked-check-update"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                upstream_manifest = json.loads(resp.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
            return {
                "ok": True,
                "status": "OFFLINE",
                "target": str(target),
                "installedVersion": installed_version,
                "installedCommit": installed_commit,
                "upstreamVersion": None,
                "upstreamSource": source_desc,
                "updateAvailable": False,
                "note": f"Could not reach upstream ({exc}); skipped non-blockingly.",
            }

    upstream_version = upstream_manifest.get("version")
    inst_sv = _parse_semver(installed_version)
    up_sv = _parse_semver(upstream_version)

    if lock is None:
        status = "UPDATE_AVAILABLE"
        update_available = True
        note = "Pre-lockfile .agents/ installation detected; re-bootstrap or adopt lockfile to track upgrades."
    elif inst_sv is not None and up_sv is not None:
        if inst_sv < up_sv:
            status = "UPDATE_AVAILABLE"
            update_available = True
            note = f"Run Mode 3 upgrade: clone {eff_repo} to OS temp and execute `python <tmp>/interlinked/interlinked.py upgrade --target . --dry-run`."
        else:
            status = "UP_TO_DATE"
            update_available = False
            note = "Installed interlinked baseline matches or exceeds upstream."
    elif installed_version != upstream_version:
        status = "UPDATE_AVAILABLE"
        update_available = True
        note = f"Version string differs ({installed_version} vs {upstream_version})."
    else:
        status = "UP_TO_DATE"
        update_available = False
        note = "Installed interlinked baseline matches upstream."

    return {
        "ok": True,
        "status": status,
        "target": str(target),
        "installedVersion": installed_version,
        "installedCommit": installed_commit,
        "upstreamVersion": upstream_version,
        "upstreamRepo": eff_repo,
        "upstreamSource": source_desc,
        "updateAvailable": update_available,
        "note": note,
    }


def cmd_check_update(args: argparse.Namespace) -> int:
    kit_root = Path(args.kit_root) if args.kit_root else None
    payload = _evaluate_check_update(
        Path(args.target),
        upstream_url=args.upstream_url,
        kit_root=kit_root,
        timeout=args.timeout,
    )
    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        st = payload["status"]
        inst = payload.get("installedVersion") or "untracked"
        up = payload.get("upstreamVersion") or "unreachable"
        print(f"interlinked check-update: {st} (installed={inst}, upstream={up})")
        if payload.get("note"):
            print(f"  {payload['note']}")
        if payload.get("error"):
            print(f"  [ERR] {payload['error']}")
    if not payload.get("ok", False):
        return 1
    if args.strict and payload.get("status") in ("UPDATE_AVAILABLE", "OFFLINE"):
        return 1
    return 0


def _estimate_tokens(byte_count: int) -> int:
    return math.ceil(byte_count / 4) if byte_count > 0 else 0


def _shannon_entropy(s: str) -> float:
    if not s:
        return 0.0
    freq: dict[str, int] = {}
    for ch in s:
        freq[ch] = freq.get(ch, 0) + 1
    n = len(s)
    return -sum((c / n) * math.log2(c / n) for c in freq.values())


def _is_placeholder_secret(val: str) -> bool:
    low = val.lower()
    if any(m in low for m in PLACEHOLDER_SECRET_MARKERS):
        return True
    if len(set(low)) <= 4:
        return True
    return False


def _mask_secret(raw: str) -> str:
    if len(raw) <= 10:
        return "[REDACTED]"
    return f"{raw[:4]}...{raw[-4:]}"


def _scan_text_for_secrets(text: str) -> list[dict[str, Any]]:
    secret_pats, generic_re = _secret_patterns()
    findings: list[dict[str, Any]] = []
    for idx, line in enumerate(text.splitlines(), start=1):
        for kind, pat in secret_pats:
            for m in pat.finditer(line):
                val = m.group(0)
                if not _is_placeholder_secret(val):
                    findings.append(
                        {"kind": kind, "line": idx, "preview": _mask_secret(val)}
                    )
        for m in generic_re.finditer(line):
            val = m.group(2)
            if not _is_placeholder_secret(val) and _shannon_entropy(val) >= 3.8:
                findings.append(
                    {"kind": "high-entropy-secret", "line": idx, "preview": _mask_secret(val)}
                )
    return findings


def _redact_text(text: str) -> tuple[str, int]:
    secret_pats, generic_re = _secret_patterns()
    count = 0
    out = text
    for kind, pat in secret_pats:
        def _repl(m: re.Match[str], k: str = kind) -> str:
            nonlocal count
            if _is_placeholder_secret(m.group(0)):
                return m.group(0)
            count += 1
            return f"[REDACTED:{k}]"
        out = pat.sub(_repl, out)

    def _repl_generic(m: re.Match[str]) -> str:
        nonlocal count
        val = m.group(2)
        if _is_placeholder_secret(val) or _shannon_entropy(val) < 3.8:
            return m.group(0)
        count += 1
        quote = m.group(1)
        prefix = m.group(0)[: m.start(2) - m.start(0)]
        return f"{prefix}[REDACTED:secret]{quote}"

    out = generic_re.sub(_repl_generic, out)
    return out, count


def _load_posture(target: Path) -> str:
    lock_path = target / LOCK_REL
    if not lock_path.is_file():
        return "standard"
    try:
        data = json.loads(lock_path.read_text(encoding="utf-8"))
        val = str(data.get("posture", "standard")).strip().lower()
        return val if val in VALID_POSTURES else "standard"
    except (OSError, json.JSONDecodeError):
        return "standard"


def _read_stealth_entries(target: Path) -> list[str]:
    excl = _git_info_exclude_path(target)
    if not excl.is_file():
        return []
    text = excl.read_text(encoding="utf-8", errors="ignore").replace("\r\n", "\n")
    m = re.search(
        rf"^{re.escape(STEALTH_START)}\n(.*?)^{re.escape(STEALTH_END)}$",
        text,
        re.M | re.S,
    )
    if not m:
        return []
    return [ln.strip() for ln in m.group(1).splitlines() if ln.strip() and not ln.strip().startswith("#")]


def _evaluate_budget(
    target: Path,
    max_always_tokens: int = 2500,
    max_skill_desc_chars: int = 300,
    max_sharded_lines: int = 40,
) -> dict[str, Any]:
    target = target.resolve()
    warnings: list[str] = []

    def measure_file(path: Path) -> dict[str, Any]:
        raw = path.read_bytes()
        text = raw.decode("utf-8", errors="ignore")
        lines = len(text.splitlines())
        b = len(raw)
        return {
            "path": _posix(path.relative_to(target)),
            "lines": lines,
            "bytes": b,
            "estimatedTokens": _estimate_tokens(b),
        }

    always_items: list[dict[str, Any]] = []
    conditional_items: list[dict[str, Any]] = []
    on_demand_rules: list[dict[str, Any]] = []
    on_demand_skills: list[dict[str, Any]] = []

    agents_root = target / "AGENTS.md"
    if agents_root.is_file():
        always_items.append({**measure_file(agents_root), "category": "root-hub"})

    always_shim_candidates = [target / rel for rel in THIN_ROOT_SHIMS]
    for sp in always_shim_candidates:
        if sp.is_file():
            always_items.append({**measure_file(sp), "category": "always-shim"})

    if (target / ".cursor/rules").is_dir():
        for mdc in sorted((target / ".cursor/rules").glob("*.mdc")):
            fm = _parse_frontmatter(mdc.read_text(encoding="utf-8", errors="ignore")) or {}
            is_always = fm.get("alwaysApply", "").lower() == "true"
            rec = measure_file(mdc)
            if is_always:
                always_items.append({**rec, "category": "always-shim"})
            else:
                conditional_items.append({**rec, "category": "glob-shim"})

    if (target / ".windsurf/rules").is_dir():
        for wf in sorted((target / ".windsurf/rules").glob("*.md")):
            always_items.append({**measure_file(wf), "category": "always-shim"})

    for cond_dir, pat, cat in (
        (target / ".claude/rules", "*.md", "glob-shim"),
        (target / ".claude/commands", "*.md", "command-shim"),
        (target / ".claude/agents", "*.md", "agent-role-shim"),
        (target / ".windsurf/workflows", "*.md", "command-shim"),
        (target / ".github/instructions", "*.instructions.md", "glob-shim"),
        (target / ".github/prompts", "*.prompt.md", "command-shim"),
    ):
        if cond_dir.is_dir():
            for cf in sorted(cond_dir.glob(pat)):
                conditional_items.append({**measure_file(cf), "category": cat})

    for root, dirs, files in os.walk(target):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_WALK_DIRS)
        if "AGENTS.md" in files:
            p = Path(root) / "AGENTS.md"
            if p.resolve() != agents_root.resolve():
                rec = {**measure_file(p), "category": "sharded-agents"}
                conditional_items.append(rec)
                if rec["lines"] > max_sharded_lines:
                    warnings.append(
                        f"Sharded {rec['path']} has {rec['lines']} lines (recommended <= {max_sharded_lines})"
                    )

    idx_path = target / INDEX_REL
    if idx_path.is_file():
        on_demand_rules.append({**measure_file(idx_path), "category": "index"})
    if (target / ".agents/rules").is_dir():
        for rf in sorted((target / ".agents/rules").glob("*.md")):
            on_demand_rules.append({**measure_file(rf), "category": "rule"})

    skill_meta_bytes = 0
    skill_meta_count = 0
    if (target / ".agents/skills").is_dir():
        for sf in sorted((target / ".agents/skills").glob("*/SKILL.md")):
            text = sf.read_text(encoding="utf-8", errors="ignore")
            fm = _parse_frontmatter(text) or {}
            sname = fm.get("name", sf.parent.name)
            sdesc = fm.get("description", "")
            meta_bytes = len(f"{sname}: {sdesc}\n".encode("utf-8"))
            skill_meta_bytes += meta_bytes
            skill_meta_count += 1
            if len(sdesc) > max_skill_desc_chars:
                warnings.append(
                    f"Verbose SKILL.md description ({len(sdesc)} chars > {max_skill_desc_chars}): "
                    f"{_posix(sf.relative_to(target))}"
                )
            on_demand_skills.append(
                {**measure_file(sf), "category": "skill", "descriptionChars": len(sdesc)}
            )

    if skill_meta_count > 0:
        always_items.append(
            {
                "path": f".agents/skills/*/SKILL.md (frontmatter x{skill_meta_count})",
                "lines": skill_meta_count,
                "bytes": skill_meta_bytes,
                "estimatedTokens": _estimate_tokens(skill_meta_bytes),
                "category": "skill-frontmatter-tax",
            }
        )

    def summarize(items: list[dict[str, Any]]) -> dict[str, int]:
        total_bytes = sum(i["bytes"] for i in items)
        return {
            "files": len(items),
            "lines": sum(i["lines"] for i in items),
            "bytes": total_bytes,
            "estimatedTokens": _estimate_tokens(total_bytes),
        }

    always_sum = summarize(always_items)
    cond_sum = summarize(conditional_items)
    rules_sum = summarize(on_demand_rules)
    skills_sum = summarize(on_demand_skills)

    if always_sum["estimatedTokens"] > max_always_tokens:
        warnings.append(
            f"Always-loaded context floor is ~{always_sum['estimatedTokens']} tokens "
            f"(budget <= {max_always_tokens})"
        )

    all_files = sorted(
        [i for i in always_items + conditional_items + on_demand_rules + on_demand_skills],
        key=lambda x: (-x["bytes"], x["path"]),
    )
    return {
        "ok": not warnings,
        "target": str(target),
        "thresholds": {
            "maxAlwaysTokens": max_always_tokens,
            "maxSkillDescChars": max_skill_desc_chars,
            "maxShardedLines": max_sharded_lines,
        },
        "summary": {
            "alwaysLoadedFloor": always_sum,
            "conditionalAndSharded": cond_sum,
            "onDemandRules": rules_sum,
            "onDemandSkillBodies": skills_sum,
        },
        "alwaysLoadedItems": always_items,
        "topOffenders": all_files[:5],
        "warnings": warnings,
    }


def cmd_budget(args: argparse.Namespace) -> int:
    payload = _evaluate_budget(
        Path(args.target),
        max_always_tokens=args.max_always_tokens,
        max_skill_desc_chars=args.max_skill_desc_chars,
    )
    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        s = payload["summary"]
        print(
            f"interlinked budget: always_floor=~{s['alwaysLoadedFloor']['estimatedTokens']} tok "
            f"({s['alwaysLoadedFloor']['bytes']}B), "
            f"conditional=~{s['conditionalAndSharded']['estimatedTokens']} tok, "
            f"rules=~{s['onDemandRules']['estimatedTokens']} tok, "
            f"skills=~{s['onDemandSkillBodies']['estimatedTokens']} tok"
        )
        for item in payload["alwaysLoadedItems"]:
            print(f"  [FLOOR] {item['path']}: ~{item['estimatedTokens']} tok ({item['bytes']}B)")
        for w in payload["warnings"]:
            print(f"  [WARN] {w}")
    if args.strict and payload["warnings"]:
        return 1
    return 0


def _is_blocked_staged_path(rel_posix: str, stealth_entries: list[str]) -> str | None:
    rel = _posix(rel_posix)
    name = Path(rel).name
    low = name.lower()
    if low in BLOCKED_STAGED_NAMES:
        return f"sensitive file '{rel}'"
    if low.startswith(".env.") and not any(low.endswith(suf) for suf in ALLOWED_ENV_SUFFIXES):
        return f"secret env file '{rel}'"
    if low.endswith((".pem", ".key", ".p12", ".pfx")):
        return f"private key material '{rel}'"
    if rel == ".agents/handoff.md":
        return "ephemeral handoff '.agents/handoff.md' must remain gitignored"
    if rel == RECEIPT_REL:
        return "ephemeral session receipt '.agents/.receipt.json' must remain gitignored"
    for entry in stealth_entries:
        e = _posix(entry)
        if e.endswith("/"):
            if rel.startswith(e):
                return f"stealth-excluded path '{rel}' (Mode 4)"
        elif rel == e or _glob_match(rel, e):
            return f"stealth-excluded path '{rel}' (Mode 4)"
    return None


def _is_constitution_path(rel_posix: str) -> bool:
    rel = _posix(rel_posix)
    return (
        rel == "AGENTS.md"
        or rel.endswith("/AGENTS.md")
        or rel == INDEX_REL
        or rel == EMBED_CLI_REL
        or rel.startswith(".agents/rules/")
        or rel.startswith(".agents/skills/")
    )


def _is_governance_companion_path(rel_posix: str) -> bool:
    rel = _posix(rel_posix)
    if _is_constitution_path(rel):
        return True
    if rel in THIN_ROOT_SHIMS or rel in (".gitignore", ".cursorignore", ".mcp.json", ".github/pull_request_template.md"):
        return True
    return rel.startswith(
        (
            ".agents/",
            "docs/",
            ".cursor/",
            ".claude/",
            ".opencode/",
            ".gemini/",
            ".codex/",
            ".windsurf/",
            ".github/hooks/",
            ".github/instructions/",
            ".github/prompts/",
        )
    )


def _has_glob_meta(pattern: str) -> bool:
    return any(ch in pattern for ch in ("*", "?", "["))


def _norm_lease_glob(target: Path, raw: str) -> str:
    s = _posix(raw.strip())
    if s.endswith("/"):
        return s + "**"
    if s and not _has_glob_meta(s) and (target / s).is_dir():
        return s + "/**"
    return s


def _lease_matches_file(rel_posix: str, pattern: str, target: Path | None = None) -> bool:
    rel = _posix(rel_posix)
    pat = _norm_lease_glob(target, pattern) if target is not None else _posix(pattern.strip())
    if pat.endswith("/"):
        pat = pat + "**"
    if not _has_glob_meta(pat):
        return rel == pat or rel.startswith(pat + "/")
    return _glob_match(rel, pat)


def _static_glob_prefix_parts(pattern: str) -> list[str]:
    parts: list[str] = []
    for seg in _posix(pattern).split("/"):
        if not seg or seg == ".":
            continue
        if _has_glob_meta(seg):
            break
        parts.append(seg)
    return parts


def _rigid_glob_extension(pattern: str) -> str | None:
    last = _posix(pattern).split("/")[-1]
    if "**" in last or "?" in last or "[" in last:
        return None
    if "*" not in last:
        suf = Path(last).suffix.lower()
        return suf or None
    after_star = last.rsplit("*", 1)[-1]
    if after_star.startswith(".") and len(after_star) > 1:
        return after_star.lower()
    return None


def _globs_overlap(target: Path, g1: str, g2: str) -> bool:
    p1 = _norm_lease_glob(target, g1)
    p2 = _norm_lease_glob(target, g2)
    if not p1 or not p2:
        return False
    if p1 == p2:
        return True

    m1, m2 = _has_glob_meta(p1), _has_glob_meta(p2)
    if not m1 and not m2:
        return p1 == p2 or p1.startswith(p2 + "/") or p2.startswith(p1 + "/")

    if not m1 and m2:
        if _glob_match(p1, p2):
            return True
        sp2 = "/".join(_static_glob_prefix_parts(p2))
        return bool(sp2 and (sp2 == p1 or sp2.startswith(p1 + "/")))

    if m1 and not m2:
        if _glob_match(p2, p1):
            return True
        sp1 = "/".join(_static_glob_prefix_parts(p1))
        return bool(sp1 and (sp1 == p2 or sp1.startswith(p2 + "/")))

    s1 = _static_glob_prefix_parts(p1)
    s2 = _static_glob_prefix_parts(p2)
    k = min(len(s1), len(s2))
    if s1[:k] != s2[:k]:
        return False

    if target.is_dir():
        count = 0
        for root, dirs, files in os.walk(target):
            dirs[:] = [d for d in dirs if d not in SKIP_WALK_DIRS]
            for fn in files:
                rel = _posix((Path(root) / fn).relative_to(target))
                if _glob_match(rel, p1) and _glob_match(rel, p2):
                    return True
                count += 1
                if count >= 5000:
                    break
            if count >= 5000:
                break

    ext1 = _rigid_glob_extension(p1)
    ext2 = _rigid_glob_extension(p2)
    if ext1 and ext2 and ext1 != ext2:
        return False

    deeper = "/".join(s1 if len(s1) >= len(s2) else s2)
    ext = ext1 or ext2 or ".py"
    probes = [
        f"{deeper}/probe{ext}" if deeper else f"probe{ext}",
        f"{deeper}/sub/probe{ext}" if deeper else f"sub/probe{ext}",
    ]
    if any(_glob_match(pr, p1) and _glob_match(pr, p2) for pr in probes):
        return True

    if "**" not in p1 and "**" not in p2:
        segs1 = p1.split("/")
        segs2 = p2.split("/")
        if len(segs1) != len(segs2):
            return False
        return all(
            fnmatch.fnmatchcase(a, b)
            or fnmatch.fnmatchcase(b, a)
            or (_has_glob_meta(a) and _has_glob_meta(b))
            for a, b in zip(segs1, segs2)
        )

    return True


def _is_migration_file(rel_posix: str) -> bool:
    rel = _posix(rel_posix)
    name = Path(rel).name
    if name in ("__init__.py", ".gitkeep", "README.md"):
        return False
    return any(
        _glob_match(rel, pat)
        for pat in (
            "migrations/*.sql",
            "**/migrations/*.sql",
            "**/migrations/**/*.sql",
            "db/migrate/*",
            "**/db/migrate/*",
            "**/alembic/versions/*.py",
            "**/prisma/migrations/**/*.sql",
        )
    )


def _parse_git_name_status_z(stdout: str) -> list[tuple[str, str, str | None]]:
    """Parse `git diff -z --name-status` into (status_code, primary_path, old_path_if_renamed)."""
    if not stdout:
        return []
    toks = stdout.split("\x00")
    if toks and toks[-1] == "":
        toks.pop()
    out: list[tuple[str, str, str | None]] = []
    i, n = 0, len(toks)
    while i < n:
        code = toks[i].strip()
        if not code:
            i += 1
            continue
        if code.startswith(("R", "C")) and i + 2 < n:
            old_p = _posix(toks[i + 1])
            new_p = _posix(toks[i + 2])
            out.append((code, new_p, old_p))
            i += 3
        elif i + 1 < n:
            out.append((code, _posix(toks[i + 1]), None))
            i += 2
        else:
            break
    return out


def _evaluate_guard(
    target: Path,
    staged: bool = True,
    commit_msg: Path | None = None,
    scan_paths: list[str] | None = None,
    allow_main: bool = False,
    allow_ai_trailers: bool = False,
    allow_constitution_edit: bool = False,
    allow_migration_edit: bool = False,
    owner: str | None = None,
) -> dict[str, Any]:
    target = target.resolve()
    posture = _load_posture(target)
    violations: list[dict[str, Any]] = []
    scanned_files = 0
    eff_owner = (owner if owner is not None else os.environ.get("INTERLINKED_OWNER") or "").strip() or None

    if posture == "locked" and (staged or commit_msg is not None):
        violations.append(
            {
                "kind": "posture-locked",
                "file": LOCK_REL,
                "message": "Security posture is 'locked' (read-only audit mode); commits and mutations are blocked.",
            }
        )

    if staged:
        chk = _git(target, "rev-parse", "--is-inside-work-tree")
        if chk and chk.returncode == 0:
            br = _git(target, "symbolic-ref", "--short", "HEAD")
            branch = br.stdout.strip() if (br and br.returncode == 0) else ""
            env_allow = os.environ.get("INTERLINKED_ALLOW_MAIN") == "1"
            if branch in ("main", "master") and not allow_main and not env_allow:
                violations.append(
                    {
                        "kind": "protected-branch",
                        "file": ".git/HEAD",
                        "message": f"Direct commit on protected branch '{branch}' blocked (use a feature branch or --allow-main).",
                    }
                )
            stealth_entries = _read_stealth_entries(target)
            diff_res = _git(target, "diff", "--cached", "--name-only", "--diff-filter=ACMR")
            staged_files = (
                [_posix(ln.strip()) for ln in diff_res.stdout.splitlines() if ln.strip()]
                if (diff_res and diff_res.returncode == 0)
                else []
            )
            for rel in staged_files:
                scanned_files += 1
                reason = _is_blocked_staged_path(rel, stealth_entries)
                if reason:
                    violations.append(
                        {
                            "kind": "blocked-path",
                            "file": rel,
                            "message": f"Blocked staged file: {reason}",
                        }
                    )
                show_res = _git(target, "show", f":{rel}")
                if not show_res or show_res.returncode != 0:
                    continue
                content = show_res.stdout
                if "\x00" in content[:8192]:
                    continue
                for hit in _scan_text_for_secrets(content):
                    violations.append(
                        {
                            "kind": f"secret:{hit['kind']}",
                            "file": rel,
                            "line": hit["line"],
                            "message": f"Possible {hit['kind']} in staged {rel}:{hit['line']} ({hit['preview']})",
                        }
                    )
            env_allow_mig = os.environ.get("INTERLINKED_ALLOW_MIGRATION_EDIT") == "1"
            if not allow_migration_edit and not env_allow_mig:
                ns_res = _git(target, "diff", "--cached", "-z", "--name-status")
                if ns_res and ns_res.returncode == 0:
                    for code, cur_rel, old_rel in _parse_git_name_status_z(ns_res.stdout):
                        letter = code[0]
                        mig_rel: str | None = None
                        if letter in ("M", "D") and _is_migration_file(cur_rel):
                            mig_rel = cur_rel
                        elif letter == "R":
                            if old_rel and _is_migration_file(old_rel):
                                mig_rel = old_rel
                            elif _is_migration_file(cur_rel):
                                mig_rel = cur_rel
                        if mig_rel is not None:
                            violations.append(
                                {
                                    "kind": "immutable-migration-modified",
                                    "file": mig_rel,
                                    "status": code,
                                    "message": (
                                        f"Committed migration file '{mig_rel}' modified/deleted ({code}); "
                                        "committed migrations must not be modified in-place—add a new forward migration "
                                        "(or pass --allow-migration-edit)."
                                    ),
                                }
                            )
            if not allow_constitution_edit and staged_files:
                const_staged = [f for f in staged_files if _is_constitution_path(f)]
                app_staged = [f for f in staged_files if not _is_governance_companion_path(f)]
                if const_staged and app_staged:
                    violations.append(
                        {
                            "kind": "constitution-mixed-edit",
                            "file": const_staged[0],
                            "message": (
                                f"Constitution file(s) ({', '.join(const_staged)}) staged alongside application code "
                                f"({app_staged[0]}); keep AGENTS.md/.agents/ edits in a separate approved commit "
                                "(or pass --allow-constitution-edit)."
                            ),
                        }
                    )
            if eff_owner is not None and staged_files and (target / TASKS_REL).is_file():
                try:
                    tasks_doc = json.loads((target / TASKS_REL).read_text(encoding="utf-8"))
                    active_tasks = tasks_doc.get("tasks", []) if isinstance(tasks_doc, dict) else []
                except (OSError, json.JSONDecodeError):
                    active_tasks = []
                for t_item in active_tasks:
                    if not isinstance(t_item, dict) or t_item.get("status") != "in_progress":
                        continue
                    if _is_task_lease_stale(t_item):
                        continue
                    task_owner = str(t_item.get("owner") or "").strip()
                    if not task_owner or task_owner == eff_owner:
                        continue
                    leases = [str(g).strip() for g in (t_item.get("files") or []) if isinstance(g, str) and g.strip()]
                    if not leases:
                        continue
                    for rel in staged_files:
                        matched_glob = next((g for g in leases if _lease_matches_file(rel, g, target)), None)
                        if matched_glob is not None:
                            violations.append(
                                {
                                    "kind": "task-lease-conflict",
                                    "file": rel,
                                    "taskId": str(t_item.get("id", "")),
                                    "leaseOwner": task_owner,
                                    "glob": matched_glob,
                                    "message": (
                                        f"Staged file '{rel}' conflicts with active file lease on task {t_item.get('id')} "
                                        f"(owner='{task_owner}', glob='{matched_glob}'; current owner='{eff_owner}')."
                                    ),
                                }
                            )

    if commit_msg is not None:
        if not commit_msg.is_file():
            violations.append(
                {
                    "kind": "commit-msg-missing",
                    "file": str(commit_msg),
                    "message": f"Commit message file not found: {commit_msg}",
                }
            )
        else:
            raw_msg = commit_msg.read_text(encoding="utf-8", errors="ignore")
            active_lines = [ln for ln in raw_msg.splitlines() if not ln.lstrip().startswith("#")]
            cleaned = "\n".join(active_lines).strip()
            if not cleaned:
                violations.append(
                    {
                        "kind": "empty-commit-msg",
                        "file": str(commit_msg),
                        "message": "Commit message is empty.",
                    }
                )
            if not allow_ai_trailers:
                ai_trailer_re = _guard_patterns()["ai_trailer"]
                for idx, ln in enumerate(active_lines, start=1):
                    if ai_trailer_re.search(ln):
                        violations.append(
                            {
                                "kind": "ai-attribution-trailer",
                                "file": str(commit_msg),
                                "line": idx,
                                "message": f"Forbidden AI attribution trailer on line {idx} (override with --allow-ai-trailers).",
                            }
                        )
            for hit in _scan_text_for_secrets(cleaned):
                violations.append(
                    {
                        "kind": f"secret:{hit['kind']}",
                        "file": str(commit_msg),
                        "line": hit["line"],
                        "message": f"Possible {hit['kind']} in commit message ({hit['preview']})",
                    }
                )

    if scan_paths:
        for raw_p in scan_paths:
            p = (target / raw_p).resolve() if not Path(raw_p).is_absolute() else Path(raw_p).resolve()
            try:
                rel = _posix(p.relative_to(target))
            except ValueError:
                violations.append(
                    {
                        "kind": "path-outside-target",
                        "file": raw_p,
                        "message": f"Scan path escapes target directory: {raw_p}",
                    }
                )
                continue
            if not p.is_file():
                continue
            scanned_files += 1
            raw_bytes = p.read_bytes()
            if b"\x00" in raw_bytes[:8192]:
                continue
            for hit in _scan_text_for_secrets(raw_bytes.decode("utf-8", errors="ignore")):
                violations.append(
                    {
                        "kind": f"secret:{hit['kind']}",
                        "file": rel,
                        "line": hit["line"],
                        "message": f"Possible {hit['kind']} in {rel}:{hit['line']} ({hit['preview']})",
                    }
                )

    return {
        "ok": not violations,
        "target": str(target),
        "posture": posture,
        "scannedFiles": scanned_files,
        "violations": violations,
    }


MUTATING_CLAUDE_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}


def _handle_claude_hook(target: Path, stdin_text: str) -> tuple[int, str]:
    """Process a Claude Code PreToolUse/PostToolUse JSON hook payload from stdin.

    Returns (exit_code, message). Exit code 2 blocks the tool call in Claude Code.
    """
    try:
        event = json.loads(stdin_text) if stdin_text.strip() else {}
    except json.JSONDecodeError:
        return 0, ""
    if not isinstance(event, dict):
        return 0, ""

    posture = _load_posture(target)
    tool_name = str(event.get("tool_name", "") or "")
    tool_input = event.get("tool_input") if isinstance(event.get("tool_input"), dict) else {}
    hook_event = str(event.get("hook_event_name", "PreToolUse") or "PreToolUse")

    if hook_event == "PreToolUse":
        if posture == "locked" and tool_name in MUTATING_CLAUDE_TOOLS:
            return (
                2,
                f"[interlinked:locked] Blocked {tool_name}: repository posture is 'locked' (read-only audit mode).",
            )
        if posture == "raised" and tool_name in MUTATING_CLAUDE_TOOLS:
            raw_fp = str(tool_input.get("file_path") or tool_input.get("path") or "").strip()
            if raw_fp:
                fp_path = Path(raw_fp)
                try:
                    rel_fp = _posix(fp_path.resolve().relative_to(target.resolve())) if fp_path.is_absolute() else _posix(fp_path)
                except ValueError:
                    rel_fp = _posix(fp_path)
                if _is_constitution_path(rel_fp):
                    return (
                        2,
                        f"[interlinked:raised] Blocked unapproved {tool_name} on constitution file '{rel_fp}' (ask user first or switch posture).",
                    )
        if tool_name == "Bash":
            cmd = str(tool_input.get("command", "") or "")
            gpats = _guard_patterns()
            if gpats["dangerous_git"].search(cmd):
                return (
                    2,
                    "[interlinked:guard] Blocked dangerous git flag (--no-verify or force-push to main/master).",
                )
            if posture == "locked" and gpats["git_commit"].search(cmd):
                return (
                    2,
                    "[interlinked:locked] Blocked git commit: repository posture is 'locked' (read-only audit mode).",
                )
            if gpats["git_commit"].search(cmd):
                res = _evaluate_guard(target, staged=True)
                if not res["ok"]:
                    msgs = "; ".join(v["message"] for v in res["violations"])
                    return 2, f"[interlinked:guard] Blocked git commit: {msgs}"
    return 0, ""


def cmd_guard(args: argparse.Namespace) -> int:
    if args.redact_stdin:
        text = sys.stdin.read()
        sanitized, _ = _redact_text(text)
        sys.stdout.write(sanitized)
        return 0

    if args.claude_hook:
        code, msg = _handle_claude_hook(Path(args.target).resolve(), sys.stdin.read())
        if msg:
            print(msg, file=sys.stderr if code != 0 else sys.stdout)
        return code

    scan_paths = [p.strip() for p in args.scan_paths.split(",") if p.strip()] if args.scan_paths else None
    commit_msg = Path(args.commit_msg) if args.commit_msg else None
    staged = bool(args.staged) or (commit_msg is None and scan_paths is None)
    payload = _evaluate_guard(
        Path(args.target),
        staged=staged,
        commit_msg=commit_msg,
        scan_paths=scan_paths,
        allow_main=args.allow_main,
        allow_ai_trailers=args.allow_ai_trailers,
        allow_constitution_edit=args.allow_constitution_edit,
        allow_migration_edit=getattr(args, "allow_migration_edit", False),
        owner=getattr(args, "owner", None),
    )
    ok = bool(payload["ok"])
    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        for v in payload["violations"]:
            print(f"[GUARD:{v['kind']}] {v['message']}")
        print(
            f"interlinked guard {'PASS' if ok else 'FAIL'} "
            f"(posture={payload['posture']}, scanned={payload['scannedFiles']}, violations={len(payload['violations'])})"
        )
    return 0 if ok else 1


def cmd_posture(args: argparse.Namespace) -> int:
    target = Path(args.target).resolve()
    lock_path = target / LOCK_REL
    if args.set_posture:
        new_p = args.set_posture.strip().lower()
        if new_p not in VALID_POSTURES:
            raise SystemExit(f"Error: invalid posture '{new_p}' (expected one of {', '.join(VALID_POSTURES)})")
        if not lock_path.is_file():
            raise SystemExit(f"Error: lockfile not found at {lock_path}; run apply first.")
        lock = json.loads(lock_path.read_text(encoding="utf-8"))
        prev = lock.get("posture", "standard")
        lock["posture"] = new_p
        _write_text(lock_path, json.dumps(lock, indent=2) + "\n", _detect_newline(target), dry_run=False)
        payload = {"ok": True, "target": str(target), "previous": prev, "posture": new_p}
    else:
        cur = _load_posture(target)
        payload = {"ok": True, "target": str(target), "posture": cur}

    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        if "previous" in payload:
            print(f"interlinked posture: {payload['previous']} -> {payload['posture']}")
        else:
            print(f"interlinked posture: {payload['posture']}")
    return 0


def _merge_hook_block(existing: str, block: str | None) -> str:
    norm = existing.replace("\r\n", "\n").replace("\r", "\n")
    block_re = re.compile(
        rf"\n?^{re.escape(HOOK_START)}\n.*?^{re.escape(HOOK_END)}\n?",
        re.M | re.S,
    )
    cleaned = block_re.sub("\n", norm)
    if block is None:
        return cleaned.strip("\n") + "\n" if cleaned.strip() else ""
    base = cleaned.rstrip("\n")
    if not base:
        base = "#!/usr/bin/env sh"
    return f"{base}\n\n{HOOK_START}\n{block.rstrip()}\n{HOOK_END}\n"


def _install_git_hooks(target: Path, script_path: Path, dry_run: bool, uninstall: bool) -> list[str]:
    gdir = _git_dir(target)
    if not gdir.is_dir():
        raise SystemExit(f"Error: git directory not found at {gdir}")
    hooks_dir = gdir / "hooks"
    script_posix = script_path.resolve().as_posix()
    actions: list[str] = []

    def _build_git_hook(guard_args: str) -> str:
        return (
            f'INTERLINKED_SCRIPT="{EMBED_CLI_REL}"\n'
            'if [ ! -f "$INTERLINKED_SCRIPT" ]; then\n'
            f'  INTERLINKED_SCRIPT="{script_posix}"\n'
            'fi\n'
            'if [ -f "$INTERLINKED_SCRIPT" ]; then\n'
            '  if command -v python3 >/dev/null 2>&1; then\n'
            f'    python3 "$INTERLINKED_SCRIPT" {guard_args} || exit 1\n'
            '  elif command -v python >/dev/null 2>&1; then\n'
            f'    python "$INTERLINKED_SCRIPT" {guard_args} || exit 1\n'
            '  fi\n'
            'fi'
        )

    hook_specs = {
        "pre-commit": _build_git_hook("guard --target . --staged"),
        "commit-msg": _build_git_hook('guard --target . --commit-msg "$1"'),
    }

    for hname, body in hook_specs.items():
        hpath = hooks_dir / hname
        existing = hpath.read_text(encoding="utf-8", errors="ignore") if hpath.is_file() else ""
        updated = _merge_hook_block(existing, None if uninstall else body)
        if uninstall:
            if not hpath.is_file():
                continue
            if updated.strip() in ("", "#!/usr/bin/env sh"):
                if not dry_run:
                    hpath.unlink()
                actions.append(f"{'WOULD REMOVE' if dry_run else 'REMOVE'}: {hpath}")
            else:
                _write_text(hpath, updated, "\n", dry_run)
                actions.append(f"{'WOULD UPDATE' if dry_run else 'UPDATE'}: {hpath}")
        else:
            _write_text(hpath, updated, "\n", dry_run)
            if not dry_run:
                try:
                    mode = hpath.stat().st_mode
                    hpath.chmod(mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
                except OSError:
                    pass
            actions.append(f"{'WOULD INSTALL' if dry_run else 'INSTALL'}: {hpath}")
    return actions


def _hook_cmd_str(eff_script: str, runtime: str, event: str, target_arg: str = ".") -> str:
    return f'python "{eff_script}" hook --runtime {runtime} --event {event} --target {target_arg}'


def _is_managed_hook_entry(entry: Any, marker: str = "interlinked-managed-hook") -> bool:
    if not isinstance(entry, dict):
        return False
    if entry.get("_managedBy") == marker:
        return True
    cmd_direct = str(entry.get("command") or entry.get("bash") or entry.get("script") or "")
    if "interlinked.py" in cmd_direct and ("hook" in cmd_direct or "guard" in cmd_direct):
        return True
    for h in entry.get("hooks", []):
        if isinstance(h, dict):
            hc = str(h.get("command") or h.get("bash") or "")
            if "interlinked.py" in hc and ("hook" in hc or "guard" in hc):
                return True
    return False


def _merge_event_hook_map(
    settings_path: Path,
    target: Path,
    event_entries: dict[str, list[dict[str, Any]]],
    *,
    dry_run: bool,
    uninstall: bool,
    version: int | None = None,
) -> list[str]:
    data: dict[str, Any] = {}
    if settings_path.is_file():
        try:
            loaded = json.loads(settings_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                data = loaded
        except (OSError, json.JSONDecodeError) as exc:
            raise SystemExit(f"Error: invalid JSON in {settings_path}: {exc}")

    if version is not None and not uninstall and "version" not in data:
        data["version"] = version
    hooks_obj = data.setdefault("hooks", {})
    if not isinstance(hooks_obj, dict):
        raise SystemExit(f"Error: 'hooks' in {settings_path} must be a JSON object")

    for ev_name, new_items in event_entries.items():
        cur_list = hooks_obj.get(ev_name, [])
        if not isinstance(cur_list, list):
            cur_list = []
        cleaned = [e for e in cur_list if not _is_managed_hook_entry(e)]
        if not uninstall:
            cleaned.extend(new_items)
        if cleaned:
            hooks_obj[ev_name] = cleaned
        else:
            hooks_obj.pop(ev_name, None)

    if not hooks_obj:
        data.pop("hooks", None)

    rel = _posix(settings_path.relative_to(target))
    if uninstall and (not data or list(data.keys()) == ["version"]):
        if not dry_run and settings_path.is_file():
            settings_path.unlink()
        return [f"{'WOULD REMOVE' if dry_run else 'REMOVE'}: {rel}"]

    _write_text(settings_path, json.dumps(data, indent=2) + "\n", _detect_newline(target), dry_run)
    verb = "UNINSTALL" if uninstall else "INSTALL"
    return [f"{'WOULD ' + verb if dry_run else verb}: {rel}"]


def _install_claude_hooks(target: Path, script_path: Path, dry_run: bool, uninstall: bool) -> list[str]:
    eff_script = EMBED_CLI_REL if (target / EMBED_CLI_REL).is_file() else script_path.resolve().as_posix()
    marker = "interlinked-managed-hook"
    events = {
        "SessionStart": [
            {
                "_managedBy": marker,
                "matcher": "",
                "hooks": [{"type": "command", "command": _hook_cmd_str(eff_script, "claude", "session-start"), "timeout": 10}],
            }
        ],
        "PreToolUse": [
            {
                "_managedBy": marker,
                "matcher": "Bash|Edit|Write|MultiEdit|NotebookEdit",
                "hooks": [{"type": "command", "command": _hook_cmd_str(eff_script, "claude", "pre-tool"), "timeout": 10}],
            }
        ],
        "PostToolUse": [
            {
                "_managedBy": marker,
                "matcher": "Bash",
                "hooks": [{"type": "command", "command": _hook_cmd_str(eff_script, "claude", "post-tool"), "timeout": 10}],
            }
        ],
        "Stop": [
            {
                "_managedBy": marker,
                "matcher": "",
                "hooks": [{"type": "command", "command": _hook_cmd_str(eff_script, "claude", "stop"), "timeout": 15}],
            }
        ],
    }
    return _merge_event_hook_map(target / ".claude" / "settings.json", target, events, dry_run=dry_run, uninstall=uninstall)


def _install_cursor_hooks(target: Path, script_path: Path, dry_run: bool, uninstall: bool) -> list[str]:
    eff_script = EMBED_CLI_REL if (target / EMBED_CLI_REL).is_file() else script_path.resolve().as_posix()
    events = {
        "beforeShellExecution": [
            {"command": _hook_cmd_str(eff_script, "cursor", "pre-tool"), "timeout": 10, "failClosed": False}
        ],
        "afterShellExecution": [
            {"command": _hook_cmd_str(eff_script, "cursor", "post-tool"), "timeout": 10}
        ],
        "afterFileEdit": [
            {"command": _hook_cmd_str(eff_script, "cursor", "post-tool"), "timeout": 10}
        ],
        "stop": [
            {"command": _hook_cmd_str(eff_script, "cursor", "stop"), "timeout": 15}
        ],
    }
    return _merge_event_hook_map(target / CURSOR_HOOKS_REL, target, events, dry_run=dry_run, uninstall=uninstall, version=1)


def _install_gemini_hooks(target: Path, script_path: Path, dry_run: bool, uninstall: bool) -> list[str]:
    eff_script = EMBED_CLI_REL if (target / EMBED_CLI_REL).is_file() else script_path.resolve().as_posix()
    marker = "interlinked-managed-hook"
    events = {
        "SessionStart": [
            {
                "_managedBy": marker,
                "matcher": "startup",
                "hooks": [{"name": "interlinked-session-start", "type": "command", "command": _hook_cmd_str(eff_script, "gemini", "session-start"), "timeout": 10000}],
            }
        ],
        "BeforeTool": [
            {
                "_managedBy": marker,
                "matcher": "run_shell_command|write_file|replace",
                "hooks": [{"name": "interlinked-before-tool", "type": "command", "command": _hook_cmd_str(eff_script, "gemini", "pre-tool"), "timeout": 10000}],
            }
        ],
        "AfterTool": [
            {
                "_managedBy": marker,
                "matcher": "run_shell_command",
                "hooks": [{"name": "interlinked-after-tool", "type": "command", "command": _hook_cmd_str(eff_script, "gemini", "post-tool"), "timeout": 10000}],
            }
        ],
        "AfterAgent": [
            {
                "_managedBy": marker,
                "matcher": "",
                "hooks": [{"name": "interlinked-after-agent", "type": "command", "command": _hook_cmd_str(eff_script, "gemini", "stop"), "timeout": 15000}],
            }
        ],
    }
    return _merge_event_hook_map(target / GEMINI_SETTINGS_REL, target, events, dry_run=dry_run, uninstall=uninstall)


def _install_codex_hooks(target: Path, script_path: Path, dry_run: bool, uninstall: bool) -> list[str]:
    eff_script = EMBED_CLI_REL if (target / EMBED_CLI_REL).is_file() else script_path.resolve().as_posix()
    marker = "interlinked-managed-hook"
    events = {
        "SessionStart": [
            {
                "_managedBy": marker,
                "hooks": [{"type": "command", "command": _hook_cmd_str(eff_script, "codex", "session-start"), "timeout": 10}],
            }
        ],
        "PreToolUse": [
            {
                "_managedBy": marker,
                "matcher": "Bash|Edit|Write|ApplyPatch",
                "hooks": [{"type": "command", "command": _hook_cmd_str(eff_script, "codex", "pre-tool"), "timeout": 10}],
            }
        ],
        "PostToolUse": [
            {
                "_managedBy": marker,
                "matcher": "Bash",
                "hooks": [{"type": "command", "command": _hook_cmd_str(eff_script, "codex", "post-tool"), "timeout": 10}],
            }
        ],
        "Stop": [
            {
                "_managedBy": marker,
                "hooks": [{"type": "command", "command": _hook_cmd_str(eff_script, "codex", "stop"), "timeout": 15}],
            }
        ],
    }
    return _merge_event_hook_map(target / CODEX_HOOKS_REL, target, events, dry_run=dry_run, uninstall=uninstall)


def _install_copilot_hooks(target: Path, script_path: Path, dry_run: bool, uninstall: bool) -> list[str]:
    eff_script = EMBED_CLI_REL if (target / EMBED_CLI_REL).is_file() else script_path.resolve().as_posix()
    def _cop_entry(ev: str, timeout: int = 10) -> dict[str, Any]:
        cmd = _hook_cmd_str(eff_script, "copilot", ev)
        return {"type": "command", "bash": cmd, "powershell": cmd, "timeoutSec": timeout}

    events = {
        "sessionStart": [_cop_entry("session-start", 10)],
        "preToolUse": [_cop_entry("pre-tool", 10)],
        "postToolUse": [_cop_entry("post-tool", 10)],
        "sessionEnd": [_cop_entry("stop", 15)],
    }
    return _merge_event_hook_map(target / COPILOT_HOOKS_REL, target, events, dry_run=dry_run, uninstall=uninstall, version=1)


def _install_windsurf_hooks(target: Path, script_path: Path, dry_run: bool, uninstall: bool) -> list[str]:
    eff_script = EMBED_CLI_REL if (target / EMBED_CLI_REL).is_file() else script_path.resolve().as_posix()
    events = {
        "pre_run_command": [
            {"name": "interlinked-pre-run", "command": _hook_cmd_str(eff_script, "windsurf", "pre-tool"), "enabled": True}
        ],
        "post_run_command": [
            {"name": "interlinked-post-run", "command": _hook_cmd_str(eff_script, "windsurf", "post-tool"), "enabled": True}
        ],
        "pre_write_code": [
            {"name": "interlinked-pre-write", "command": _hook_cmd_str(eff_script, "windsurf", "pre-tool"), "enabled": True}
        ],
        "post_write_code": [
            {"name": "interlinked-post-write", "command": _hook_cmd_str(eff_script, "windsurf", "post-tool"), "enabled": True}
        ],
    }
    return _merge_event_hook_map(target / WINDSURF_HOOKS_REL, target, events, dry_run=dry_run, uninstall=uninstall)


def _build_opencode_plugin_js(eff_script: str) -> str:
    script_json = json.dumps(eff_script)
    return (
        "// interlinked-managed-hook: OpenCode native lifecycle plugin (zero npm deps; supports v1 & v2).\n"
        'import { execFileSync } from "node:child_process";\n\n'
        f"const INTERLINKED_SCRIPT = {script_json};\n\n"
        "function runInterlinkedHook(dir, eventName, payload) {\n"
        "  for (const py of [\"python3\", \"python\"]) {\n"
        "    try {\n"
        "      const out = execFileSync(\n"
        "        py,\n"
        "        [INTERLINKED_SCRIPT, \"hook\", \"--runtime\", \"opencode\", \"--event\", eventName, \"--target\", dir],\n"
        "        { input: JSON.stringify(payload || {}), encoding: \"utf8\", timeout: 10000 }\n"
        "      );\n"
        "      return out && out.trim() ? JSON.parse(out.trim()) : {};\n"
        "    } catch (err) {\n"
        "      if (err && err.code === \"ENOENT\") continue;\n"
        "      return {};\n"
        "    }\n"
        "  }\n"
        "  return {};\n"
        "}\n\n"
        "// OpenCode v1 functional plugin export\n"
        "export const InterlinkedPlugin = async ({ directory } = {}) => {\n"
        "  const dir = directory || process.cwd();\n"
        "  runInterlinkedHook(dir, \"session-start\", {});\n"
        "  return {\n"
        "    \"tool.execute.before\": async (input, output) => {\n"
        "      const res = runInterlinkedHook(dir, \"pre-tool\", { tool: input?.tool, args: output?.args || input?.args || {} });\n"
        "      if (res && res.decision === \"deny\") {\n"
        "        throw new Error(res.reason || \"Blocked by interlinked autonomy/guard policy.\");\n"
        "      }\n"
        "    },\n"
        "    \"tool.execute.after\": async (input, output) => {\n"
        "      runInterlinkedHook(dir, \"post-tool\", { tool: input?.tool, args: output?.args || input?.args || {}, error: output?.error || \"\" });\n"
        "    },\n"
        "    event: async ({ event }) => {\n"
        "      if (event?.type === \"session.idle\") {\n"
        "        runInterlinkedHook(dir, \"stop\", { terminationReason: \"NO_TOOL_CALL\" });\n"
        "      }\n"
        "    },\n"
        "  };\n"
        "};\n\n"
        "// OpenCode v2 Plugin.define-compatible default export\n"
        "export default {\n"
        "  id: \"interlinked\",\n"
        "  async setup(ctx) {\n"
        "    const dir = ctx?.directory || process.cwd();\n"
        "    runInterlinkedHook(dir, \"session-start\", {});\n"
        "    if (ctx?.tool?.hook) {\n"
        "      await ctx.tool.hook(\"execute.before\", async (ev) => {\n"
        "        const res = runInterlinkedHook(dir, \"pre-tool\", { tool: ev?.tool, args: ev?.input || ev?.args || {} });\n"
        "        if (res && res.decision === \"deny\") {\n"
        "          throw new Error(res.reason || \"Blocked by interlinked autonomy/guard policy.\");\n"
        "        }\n"
        "      });\n"
        "      await ctx.tool.hook(\"execute.after\", async (ev) => {\n"
        "        runInterlinkedHook(dir, \"post-tool\", { tool: ev?.tool, args: ev?.input || ev?.args || {}, error: ev?.error || \"\" });\n"
        "      });\n"
        "    }\n"
        "    if (ctx?.event?.subscribe) {\n"
        "      await ctx.event.subscribe(async (ev) => {\n"
        "        if (ev?.type === \"session.idle\") {\n"
        "          runInterlinkedHook(dir, \"stop\", { terminationReason: \"NO_TOOL_CALL\" });\n"
        "        }\n"
        "      });\n"
        "    }\n"
        "  },\n"
        "};\n"
    )


def _install_opencode_hooks(target: Path, script_path: Path, dry_run: bool, uninstall: bool) -> list[str]:
    eff_script = EMBED_CLI_REL if (target / EMBED_CLI_REL).is_file() else script_path.resolve().as_posix()
    plug_path = target / OPENCODE_PLUGIN_REL
    if uninstall:
        if not plug_path.is_file():
            return []
        if not dry_run:
            plug_path.unlink()
            try:
                plug_path.parent.rmdir()
            except OSError:
                pass
        return [f"{'WOULD REMOVE' if dry_run else 'REMOVE'}: {OPENCODE_PLUGIN_REL}"]
    _write_text(plug_path, _build_opencode_plugin_js(eff_script), "\n", dry_run)
    return [f"{'WOULD INSTALL' if dry_run else 'INSTALL'}: {OPENCODE_PLUGIN_REL}"]


def _build_antigravity_hooks_entry() -> dict[str, Any]:
    return {
        "enabled": True,
        "SessionStart": [
            {
                "type": "command",
                "command": "python interlinked.py hook --runtime antigravity --event session-start --target ..",
                "timeout": 10,
            }
        ],
        "PreToolUse": [
            {
                "matcher": "run_command|edit_file|write_file|replace_file_content|multi_replace_file_content",
                "hooks": [
                    {
                        "type": "command",
                        "command": "python interlinked.py hook --runtime antigravity --event pre-tool --target ..",
                        "timeout": 10,
                    }
                ],
            }
        ],
        "PostToolUse": [
            {
                "matcher": "run_command",
                "hooks": [
                    {
                        "type": "command",
                        "command": "python interlinked.py hook --runtime antigravity --event post-tool --target ..",
                        "timeout": 10,
                    }
                ],
            }
        ],
        "Stop": [
            {
                "type": "command",
                "command": "python interlinked.py hook --runtime antigravity --event stop --target ..",
                "timeout": 15,
            }
        ],
    }


def _install_antigravity_hooks(target: Path, dry_run: bool, uninstall: bool) -> list[str]:
    hooks_path = target / HOOKS_REL
    data: dict[str, Any] = {}
    if hooks_path.is_file():
        try:
            loaded = json.loads(hooks_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                data = loaded
        except (OSError, json.JSONDecodeError) as exc:
            raise SystemExit(f"Error: invalid JSON in {hooks_path}: {exc}")

    if uninstall:
        if "interlinked" not in data:
            return []
        data.pop("interlinked", None)
        if not data:
            if not dry_run and hooks_path.is_file():
                hooks_path.unlink()
            return [f"{'WOULD REMOVE' if dry_run else 'REMOVE'}: {HOOKS_REL}"]
        _write_text(hooks_path, json.dumps(data, indent=2) + "\n", _detect_newline(target), dry_run)
        return [f"{'WOULD UPDATE' if dry_run else 'UPDATE'}: {HOOKS_REL}"]

    data["interlinked"] = _build_antigravity_hooks_entry()
    _write_text(hooks_path, json.dumps(data, indent=2) + "\n", _detect_newline(target), dry_run)
    return [f"{'WOULD INSTALL' if dry_run else 'INSTALL'}: {HOOKS_REL}"]


def _resolve_hook_agents(agent_spec: str) -> list[str]:
    raw = str(agent_spec or "git").strip().lower()
    if raw == "all":
        return list(INSTALL_HOOK_AGENTS)
    if raw == "agents":
        return list(HOOK_RUNTIMES)
    parts = [p.strip().lower() for p in raw.split(",") if p.strip()]
    out: list[str] = []
    for p in parts:
        if p == "all":
            return list(INSTALL_HOOK_AGENTS)
        if p == "agents":
            out.extend(HOOK_RUNTIMES)
            continue
        if p not in INSTALL_HOOK_AGENTS:
            hint = _did_you_mean(p, list(INSTALL_HOOK_AGENTS) + ["agents", "all"])
            raise SystemExit(
                f"Error: unknown hook agent '{p}'{hint} (expected one of {', '.join(INSTALL_HOOK_AGENTS)}, agents, all)"
            )
        out.append(p)
    return _dedup(out)


def _install_hooks_for_agents(
    target: Path, script_path: Path, agents: list[str], *, dry_run: bool, uninstall: bool
) -> list[str]:
    actions: list[str] = []
    if "git" in agents:
        actions.extend(_install_git_hooks(target, script_path, dry_run, uninstall))
    if "antigravity" in agents:
        actions.extend(_install_antigravity_hooks(target, dry_run, uninstall))
    if "claude" in agents:
        actions.extend(_install_claude_hooks(target, script_path, dry_run, uninstall))
    if "cursor" in agents:
        actions.extend(_install_cursor_hooks(target, script_path, dry_run, uninstall))
    if "opencode" in agents:
        actions.extend(_install_opencode_hooks(target, script_path, dry_run, uninstall))
    if "gemini" in agents:
        actions.extend(_install_gemini_hooks(target, script_path, dry_run, uninstall))
    if "codex" in agents:
        actions.extend(_install_codex_hooks(target, script_path, dry_run, uninstall))
    if "copilot" in agents:
        actions.extend(_install_copilot_hooks(target, script_path, dry_run, uninstall))
    if "windsurf" in agents:
        actions.extend(_install_windsurf_hooks(target, script_path, dry_run, uninstall))
    return actions


def cmd_install_hooks(args: argparse.Namespace) -> int:
    target = Path(args.target).resolve()
    script_path = Path(args.kit_root).resolve() / "interlinked.py"
    if not script_path.is_file():
        script_path = Path(__file__).resolve()
    agents = _resolve_hook_agents(args.agent)
    actions = _install_hooks_for_agents(target, script_path, agents, dry_run=args.dry_run, uninstall=args.uninstall)
    for act in actions:
        print(act)
    return 0


# ---------------------------------------------------------------------------
# Per-Repo Autonomy Policy, Command-Family Registry, Receipts & Antigravity Hooks (v17.0.0)
# ---------------------------------------------------------------------------

AUTONOMY_L0_FAMILIES: tuple[str, ...] = (
    "git status",
    "git diff",
    "git log",
    "git show",
    "git rev-parse",
    "git rev-list",
    "git merge-base",
    "git remote",
    "ls",
    "dir",
    "cat",
    "head",
    "tail",
    "rg",
    "grep",
    "find",
    "pwd",
    "which",
    "where",
    "echo",
    "python .agents/interlinked.py",
)
AUTONOMY_L1_FAMILIES: tuple[str, ...] = AUTONOMY_L0_FAMILIES + (
    "cargo test",
    "cargo check",
    "cargo clippy",
    "cargo fmt",
    "cargo doc",
    "cargo build",
    "cargo fetch",
    "cargo metadata",
    "pytest",
    "python -m unittest",
    "python -m pytest",
    "ruff",
    "ruff check",
    "mypy",
    "pyright",
    "npm test",
    "npm run",
    "pnpm test",
    "pnpm run",
    "yarn test",
    "bun test",
    "tsc",
    "eslint",
    "prettier",
    "go test",
    "go vet",
    "go build",
    "zig build",
    "zig test",
    "cmake",
    "ctest",
    "make",
    "just",
    "dotnet test",
    "dotnet build",
    "swift test",
    "flutter test",
    "mix test",
    "dekker0 check",
    "dekker0 prove",
    "dekker0 fmt",
    "dekker0 build",
)
AUTONOMY_L2_FAMILIES: tuple[str, ...] = AUTONOMY_L1_FAMILIES + (
    "git fetch",
    "git pull",
    "git add",
    "git commit",
    "git checkout",
    "git switch",
    "git branch",
    "git stash",
    "git worktree",
    "git restore",
    "gh pr list",
    "gh pr view",
    "gh pr status",
    "gh pr checks",
    "gh issue list",
    "gh issue view",
    "gh run list",
    "gh run view",
    "gh repo view",
)
AUTONOMY_L3_FAMILIES: tuple[str, ...] = AUTONOMY_L2_FAMILIES + (
    "git merge",
    "git rebase",
    "git cherry-pick",
    "git tag",
    "git push",
    "gh pr create",
    "gh pr edit",
    "gh pr comment",
    "gh pr checkout",
    "gh issue create",
)
AUTONOMY_LEVEL_FAMILIES: dict[int, tuple[str, ...]] = {
    0: AUTONOMY_L0_FAMILIES,
    1: AUTONOMY_L1_FAMILIES,
    2: AUTONOMY_L2_FAMILIES,
    3: AUTONOMY_L3_FAMILIES,
    4: AUTONOMY_L3_FAMILIES,
}
_EXE_ALIASES: dict[str, str] = {
    "git.exe": "git",
    "cargo.exe": "cargo",
    "gh.exe": "gh",
    "python3": "python",
    "python.exe": "python",
    "python3.exe": "python",
    "py": "python",
    "py.exe": "python",
    "npm.cmd": "npm",
    "pnpm.cmd": "pnpm",
    "yarn.cmd": "yarn",
    "go.exe": "go",
    "pytest.exe": "pytest",
    "ruff.exe": "ruff",
    "dekker0.exe": "dekker0",
}
_MULTI_WORD_BINS = {
    "git",
    "cargo",
    "npm",
    "pnpm",
    "yarn",
    "bun",
    "go",
    "zig",
    "dotnet",
    "mix",
    "flutter",
    "dart",
    "swift",
    "uv",
    "poetry",
    "ruff",
    "dekker0",
}
_GIT_FLAGS_WITH_ARG = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--config-env"}
_CARGO_FLAGS_WITH_ARG = {"--manifest-path", "--color", "--config", "-Z"}


@functools.lru_cache(maxsize=1)
def _autonomy_hard_deny_patterns() -> tuple[tuple[str, re.Pattern[str]], ...]:
    return (
        ("no-verify", re.compile(r"(?i)\bgit\b.*\s(?:--no-verify\b|-n\b(?=.*\bcommit\b))")),
        ("force-push-main", re.compile(r"(?i)\bgit\b.*\bpush\b.*(?:--force(?:-with-lease)?|-f)\b.*\b(?:main|master)\b")),
        ("hard-reset", re.compile(r"(?i)\bgit\b.*\breset\b.*--hard\b")),
        ("destructive-rm-root", re.compile(r"(?i)\brm\s+-[a-z]*r[a-z]*f[a-z]*\s+(?:/(?:\s|$)|~(?:\s|$)|\*(?:\s|$))")),
        ("destructive-sql", re.compile(r"(?i)\b(?:drop\s+(?:table|database|schema)|truncate\s+table)\b")),
    )


def _split_shell_segments(cmd_line: str) -> tuple[list[str], bool]:
    """Split a shell command string on &&, ||, ;, |, newline while respecting quotes.

    Returns (segments, has_shell_smuggling) where smuggling flags $(), backticks,
    process substitution, or eval/subshell wrappers.
    """
    smuggling = False
    in_sq = False
    in_dq = False
    i = 0
    n = len(cmd_line)
    buf: list[str] = []
    segs: list[str] = []
    while i < n:
        ch = cmd_line[i]
        if ch == "\\" and not in_sq and i + 1 < n:
            buf.append(ch)
            buf.append(cmd_line[i + 1])
            i += 2
            continue
        if ch == "'" and not in_dq:
            in_sq = not in_sq
            buf.append(ch)
            i += 1
            continue
        if ch == '"' and not in_sq:
            in_dq = not in_dq
            buf.append(ch)
            i += 1
            continue
        if not in_sq:
            if ch == "`":
                smuggling = True
            elif ch == "$" and i + 1 < n and cmd_line[i + 1] == "(":
                smuggling = True
            elif ch in ("<", ">") and i + 1 < n and cmd_line[i + 1] == "(":
                smuggling = True
        if not in_sq and not in_dq:
            if ch in (";", "\n"):
                s = "".join(buf).strip()
                if s:
                    segs.append(s)
                buf = []
                i += 1
                continue
            if ch in ("&", "|"):
                s = "".join(buf).strip()
                if s:
                    segs.append(s)
                buf = []
                i += 2 if (i + 1 < n and cmd_line[i + 1] == ch) else 1
                continue
        buf.append(ch)
        i += 1
    tail = "".join(buf).strip()
    if tail:
        segs.append(tail)
    return segs, smuggling


def _tokenize_simple(segment: str) -> list[str]:
    tokens: list[str] = []
    cur: list[str] = []
    in_sq = False
    in_dq = False
    i = 0
    n = len(segment)
    while i < n:
        ch = segment[i]
        if ch == "'" and not in_dq:
            in_sq = not in_sq
            i += 1
            continue
        if ch == '"' and not in_sq:
            in_dq = not in_dq
            i += 1
            continue
        if ch.isspace() and not in_sq and not in_dq:
            if cur:
                tokens.append("".join(cur))
                cur = []
            i += 1
            continue
        cur.append(ch)
        i += 1
    if cur:
        tokens.append("".join(cur))
    return tokens


def _normalize_command_family(segment: str) -> tuple[str, bool]:
    """Normalize a single shell segment to its canonical command family.

    Returns (family, is_wrapper_or_unsafe).
    """
    toks = _tokenize_simple(segment)
    while toks and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*=.*", toks[0]):
        toks.pop(0)
    if not toks:
        return "", False

    raw_bin = Path(toks[0].replace("\\", "/")).name.lower()
    exe = _EXE_ALIASES.get(raw_bin, raw_bin)
    rest = toks[1:]

    if exe in ("eval", "exec", "sudo", "xargs"):
        return exe, True
    if exe in ("sh", "bash", "zsh", "dash", "cmd", "cmd.exe", "powershell", "powershell.exe", "pwsh", "pwsh.exe"):
        return exe, True

    if exe == "python":
        if rest and rest[0] == "-c":
            return "python -c", True
        if len(rest) >= 2 and rest[0] == "-m":
            return f"python -m {rest[1].lower()}", False
        if rest:
            p0 = rest[0].replace("\\", "/")
            if p0.endswith("/interlinked.py") or p0 == "interlinked.py" or p0 == ".agents/interlinked.py":
                return "python .agents/interlinked.py", False
        return "python", False

    if exe == "git":
        idx = 0
        while idx < len(rest):
            t = rest[idx]
            if t in _GIT_FLAGS_WITH_ARG:
                idx += 2
                continue
            if t.startswith("--git-dir=") or t.startswith("--work-tree=") or t.startswith("-C") or t.startswith("--no-pager"):
                idx += 1
                continue
            if t.startswith("-"):
                idx += 1
                continue
            return f"git {t.lower()}", False
        return "git", False

    if exe == "cargo":
        idx = 0
        while idx < len(rest):
            t = rest[idx]
            if t.startswith("+"):
                idx += 1
                continue
            if t in _CARGO_FLAGS_WITH_ARG:
                idx += 2
                continue
            if t.startswith("-"):
                idx += 1
                continue
            return f"cargo {t.lower()}", False
        return "cargo", False

    if exe == "gh":
        subs = [t.lower() for t in rest if not t.startswith("-")]
        if len(subs) >= 2 and subs[0] in ("pr", "issue", "run", "repo", "workflow", "release"):
            return f"gh {subs[0]} {subs[1]}", False
        if subs:
            return f"gh {subs[0]}", False
        return "gh", False

    if exe in _MULTI_WORD_BINS:
        for t in rest:
            if not t.startswith("-"):
                return f"{exe} {t.lower()}", False
        return exe, False

    return exe, False


def _default_autonomy_doc() -> dict[str, Any]:
    return {
        "schemaVersion": "1.0.0",
        "level": 2,
        "profile": AUTONOMY_PROFILES[2],
        "allow": [],
        "deny": [],
        "stopGate": "warn",
    }


def _fail_closed_autonomy_doc(err_msg: str) -> dict[str, Any]:
    return {
        "schemaVersion": "1.0.0",
        "level": 0,
        "profile": AUTONOMY_PROFILES[0],
        "allow": [],
        "deny": [],
        "stopGate": "enforce",
        "configError": err_msg,
    }


def _load_autonomy_config(target: Path) -> dict[str, Any]:
    path = target / AUTONOMY_REL
    if not path.is_file():
        return _default_autonomy_doc()
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        return _fail_closed_autonomy_doc(f"Invalid JSON or encoding: {exc}")
    if not isinstance(raw, dict):
        return _fail_closed_autonomy_doc("Root value must be a JSON object")

    lvl = raw.get("level", 2)
    if isinstance(lvl, bool) or not isinstance(lvl, int) or lvl not in AUTONOMY_PROFILES:
        return _fail_closed_autonomy_doc(f"Invalid 'level': {lvl!r} (expected integer 0-4)")

    raw_allow = raw.get("allow", [])
    if not isinstance(raw_allow, list) or not all(isinstance(x, str) for x in raw_allow):
        return _fail_closed_autonomy_doc("Invalid 'allow': expected array of strings")
    raw_deny = raw.get("deny", [])
    if not isinstance(raw_deny, list) or not all(isinstance(x, str) for x in raw_deny):
        return _fail_closed_autonomy_doc("Invalid 'deny': expected array of strings")

    raw_sg = raw.get("stopGate", "warn")
    if not isinstance(raw_sg, str) or raw_sg.strip().lower() not in ("off", "warn", "enforce"):
        return _fail_closed_autonomy_doc(f"Invalid 'stopGate': {raw_sg!r} (expected off|warn|enforce)")

    allow = _dedup([x.strip().lower() for x in raw_allow if x.strip()])
    deny = _dedup([x.strip().lower() for x in raw_deny if x.strip()])
    sg = raw_sg.strip().lower()
    return {
        "schemaVersion": "1.0.0",
        "level": lvl,
        "profile": AUTONOMY_PROFILES[lvl],
        "allow": allow,
        "deny": deny,
        "stopGate": sg,
    }


load_autonomy_config = _load_autonomy_config


def _save_autonomy_config(target: Path, doc: dict[str, Any]) -> None:
    lvl = int(doc.get("level", 2))
    out = {
        "schemaVersion": "1.0.0",
        "level": lvl,
        "profile": AUTONOMY_PROFILES[lvl],
        "allow": _dedup([str(x).strip().lower() for x in doc.get("allow", []) if str(x).strip()]),
        "deny": _dedup([str(x).strip().lower() for x in doc.get("deny", []) if str(x).strip()]),
        "stopGate": str(doc.get("stopGate", "warn")).strip().lower(),
    }
    _write_text(target / AUTONOMY_REL, json.dumps(out, indent=2) + "\n", _detect_newline(target), dry_run=False)


def _family_matches(family: str, rule: str) -> bool:
    f = family.strip().lower()
    r = rule.strip().lower()
    if not f or not r:
        return False
    if r == "*" or f == r:
        return True
    if f.startswith(r + " "):
        return True
    return _glob_match(f, r)


_CONFUSABLE_WITH_LATIN = frozenset({"CYRILLIC", "GREEK", "ARMENIAN", "CHEROKEE"})
_SUBTOKEN_SPLIT_RE = re.compile(r"[\s/\\:=@?&;#|()\[\]{},]+")


def _char_script_family(ch: str) -> str | None:
    if ord(ch) == 0x00B5:  # MICRO SIGN 'µ' (common unit symbol, e.g. 10µs)
        return None
    if not unicodedata.category(ch).startswith("L"):
        return None
    name = unicodedata.name(ch, "")
    if "FULLWIDTH" in name:
        return "FULLWIDTH"
    if "CJK" in name or "HAN" in name:
        return "CJK"
    for script in ("LATIN", "CYRILLIC", "GREEK", "ARMENIAN", "CHEROKEE", "HEBREW", "ARABIC", "HIRAGANA", "KATAKANA", "HANGUL"):
        if script in name:
            return script
    return name.split(" ", 1)[0] if name else "UNKNOWN"


def _is_confusable_invisible(cp: int, idx: int) -> bool:
    if 0x202A <= cp <= 0x202E or 0x2066 <= cp <= 0x2069:
        return True
    if 0x200B <= cp <= 0x200F or cp == 0x2060:
        return True
    if 0xE0000 <= cp <= 0xE007F:
        return True
    if cp == 0xFEFF and idx > 0:
        return True
    return False


_URL_OR_HOST_TOKEN_RE = re.compile(
    r"(?i)(?:^[a-z][a-z0-9+.-]*://|^[^\s@]+@[^\s@]+\.[^\s@]+|^[^\s/\\]+\.(?:com|org|net|io|dev|sh|app|edu|gov|co|ai|gg|xyz|ru|cn|uk|de|fr)(?:[:/]|$))"
)


def _detect_homograph_or_confusable(text: str) -> dict[str, Any] | None:
    """Detect BiDi/invisible format chars, mixed-script confusable tokens, or non-ASCII in command/URL/host tokens."""
    if not text:
        return None

    # 1. Invisible / BiDi override / tag format characters anywhere in text
    bad_invis: list[str] = []
    for idx, ch in enumerate(text):
        cp = ord(ch)
        if _is_confusable_invisible(cp, idx):
            bad_invis.append(f"U+{cp:04X}")
    if bad_invis:
        unique_cps = _dedup(bad_invis)
        return {
            "kind": "invisible-or-bidi",
            "message": f"Invisible or BiDi override character(s) detected: {', '.join(unique_cps[:6])}",
            "codepoints": unique_cps[:12],
            "token": "",
        }

    # 2. Per-segment inspection: command-position non-ASCII, URL/hostname non-ASCII, and confusable mixed-script sub-tokens
    segs, _ = _split_shell_segments(text)
    for seg in segs:
        toks = _tokenize_simple(seg)
        cmd_idx = 0
        while cmd_idx < len(toks) and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*=.*", toks[cmd_idx]):
            cmd_idx += 1

        for tidx, tok in enumerate(toks):
            non_ascii_cps = _dedup([f"U+{ord(ch):04X}" for ch in tok if ord(ch) > 127])
            if not non_ascii_cps:
                continue

            # Inspect per whitespace/path/delimiter sub-token so quoted prose isn't fused into one token
            for sub in _SUBTOKEN_SPLIT_RE.split(tok):
                if not sub:
                    continue
                sub_non_ascii = _dedup([f"U+{ord(ch):04X}" for ch in sub if ord(ch) > 127])
                if not sub_non_ascii:
                    continue
                sub_scripts = sorted({s for ch in sub if (s := _char_script_family(ch)) is not None})
                if "FULLWIDTH" in sub_scripts:
                    return {
                        "kind": "fullwidth-confusable",
                        "message": f"Fullwidth confusable character(s) in token {sub!r} ({', '.join(sub_non_ascii[:6])})",
                        "codepoints": sub_non_ascii[:12],
                        "token": sub,
                    }
                if "LATIN" in sub_scripts and any(s in _CONFUSABLE_WITH_LATIN for s in sub_scripts):
                    return {
                        "kind": "mixed-script",
                        "message": (
                            f"Mixed confusable Unicode scripts ({', '.join(sub_scripts)}) in token {sub!r} "
                            f"({', '.join(sub_non_ascii[:6])})"
                        ),
                        "codepoints": sub_non_ascii[:12],
                        "token": sub,
                    }

            # Non-ASCII inside executable/command token
            if tidx == cmd_idx:
                return {
                    "kind": "non-ascii-command",
                    "message": f"Non-ASCII character(s) in command token {tok!r} ({', '.join(non_ascii_cps[:6])})",
                    "codepoints": non_ascii_cps[:12],
                    "token": tok,
                }

            # Non-ASCII inside URL or hostname token
            if _URL_OR_HOST_TOKEN_RE.search(tok):
                return {
                    "kind": "non-ascii-url",
                    "message": f"Non-ASCII character(s) in URL/hostname token {tok!r} ({', '.join(non_ascii_cps[:6])})",
                    "codepoints": non_ascii_cps[:12],
                    "token": tok,
                }

    return None


_CONTROL_PLANE_PATH_RE = re.compile(
    r"""(?i)(?:^|[\s"'=><;|&~])(?:[^\s"'=><;|&]*[/\\])?(\.git[/\\](?:hooks(?:[/\\][^\s"'=><;|&]*)?|config)|\.(?:bashrc|bash_profile|zshrc|zprofile|zshenv|profile)|(?:Microsoft\.PowerShell_)?profile\.ps1)(?=$|[\s"'=><;|&:])"""
)
_READONLY_INSPECT_FAMILIES = frozenset(
    {"cat", "head", "tail", "ls", "dir", "rg", "grep", "find", "wc", "file", "stat", "less", "more"}
)
_SHELL_REDIRECT_RE = re.compile(r"(?:>>?|>\|)")


def _has_unquoted_redirect(cmd_line: str) -> bool:
    in_sq = False
    in_dq = False
    buf: list[str] = []
    i, n = 0, len(cmd_line)
    while i < n:
        ch = cmd_line[i]
        if ch == "\\" and not in_sq and i + 1 < n:
            i += 2
            continue
        if ch == "'" and not in_dq:
            in_sq = not in_sq
            i += 1
            continue
        if ch == '"' and not in_sq:
            in_dq = not in_dq
            i += 1
            continue
        if not in_sq and not in_dq:
            buf.append(ch)
        else:
            buf.append(" ")
        i += 1
    return _SHELL_REDIRECT_RE.search("".join(buf)) is not None


def _detect_control_plane_mutation(cmd_line: str, families: list[str]) -> str | None:
    """Return protected control-plane/auto-exec target if cmd_line appears to mutate it."""
    m = _CONTROL_PLANE_PATH_RE.search(cmd_line)
    if not m:
        return None
    target_hit = m.group(1).replace("\\", "/")
    if _has_unquoted_redirect(cmd_line):
        return target_hit
    if not families:
        return target_hit
    if all(f in _READONLY_INSPECT_FAMILIES for f in families):
        return None
    if families == ["echo"]:
        return None
    return target_hit


def _evaluate_autonomy_command(target: Path, cmd_line: str) -> dict[str, Any]:
    target = target.resolve()
    cfg = _load_autonomy_config(target)
    if cfg.get("configError"):
        err = str(cfg["configError"])
        return {
            "ok": False,
            "decision": "deny",
            "reason": f"Malformed .agents/autonomy.json (fail-closed): {err}",
            "configError": err,
            "homographWarning": None,
            "matchedRule": "config-error",
            "level": 0,
            "profile": AUTONOMY_PROFILES[0],
            "families": [],
            "permissionOverrides": [],
        }

    posture = _load_posture(target)
    lvl = int(cfg["level"])
    preset_families = AUTONOMY_LEVEL_FAMILIES[lvl]

    homograph = _detect_homograph_or_confusable(cmd_line)
    if homograph is not None:
        return {
            "ok": True,
            "decision": "deny",
            "reason": f"[interlinked:autonomy] Blocked homograph/confusable command ({homograph['kind']}): {homograph['message']}",
            "homographWarning": homograph["message"],
            "homographDetail": homograph,
            "configError": None,
            "matchedRule": f"homograph:{homograph['kind']}",
            "level": lvl,
            "profile": cfg["profile"],
            "families": [],
            "permissionOverrides": [],
        }

    for rule_name, pat in _autonomy_hard_deny_patterns():
        if pat.search(cmd_line):
            return {
                "ok": True,
                "decision": "deny",
                "reason": f"[interlinked:autonomy] Hard-denied dangerous command ({rule_name}).",
                "homographWarning": None,
                "configError": None,
                "matchedRule": f"hard-deny:{rule_name}",
                "level": lvl,
                "profile": cfg["profile"],
                "families": [],
                "permissionOverrides": [],
            }

    if posture == "locked" and _guard_patterns()["git_commit"].search(cmd_line):
        return {
            "ok": True,
            "decision": "deny",
            "reason": "[interlinked:locked] Blocked git commit: repository posture is 'locked'.",
            "homographWarning": None,
            "configError": None,
            "matchedRule": "posture:locked",
            "level": lvl,
            "profile": cfg["profile"],
            "families": ["git commit"],
            "permissionOverrides": [],
        }

    segs, has_smuggling = _split_shell_segments(cmd_line)
    if not segs:
        return {
            "ok": True,
            "decision": "ask",
            "reason": "Empty command line.",
            "homographWarning": None,
            "configError": None,
            "matchedRule": "empty-command",
            "level": lvl,
            "profile": cfg["profile"],
            "families": [],
            "permissionOverrides": [],
        }

    families: list[str] = []
    has_wrapper = False
    for seg in segs:
        fam, is_wrap = _normalize_command_family(seg)
        if fam:
            families.append(fam)
        if is_wrap:
            has_wrapper = True
    families = _dedup(families)

    # Custom deny beats everything
    for fam in families:
        for dr in cfg["deny"]:
            if _family_matches(fam, dr):
                return {
                    "ok": True,
                    "decision": "deny",
                    "reason": f"[interlinked:autonomy] Denied by repo rule '{dr}' (matched '{fam}').",
                    "homographWarning": None,
                    "configError": None,
                    "matchedRule": f"custom-deny:{dr}",
                    "level": lvl,
                    "profile": cfg["profile"],
                    "families": families,
                    "permissionOverrides": [],
                }

    if has_smuggling or has_wrapper:
        return {
            "ok": True,
            "decision": "ask",
            "reason": (
                f"[interlinked:autonomy] Command uses shell substitution or wrapper ({', '.join(families) or 'shell'}); "
                "requires approval."
            ),
            "homographWarning": None,
            "configError": None,
            "matchedRule": "shell-wrapper-or-smuggling",
            "level": lvl,
            "profile": cfg["profile"],
            "families": families,
            "permissionOverrides": [],
        }

    # Control-plane & auto-exec protection (.git/hooks, .git/config, shell rc/profile files)
    if lvl < 4:
        cp_target = _detect_control_plane_mutation(cmd_line, families)
        if cp_target is not None:
            explicitly_allowed = any(ar == "control-plane" for ar in cfg["allow"])
            if not explicitly_allowed:
                return {
                    "ok": True,
                    "decision": "ask",
                    "reason": (
                        f"[interlinked:autonomy L{lvl}] Control-plane/auto-exec mutation targeting "
                        f"'{cp_target}' requires explicit approval (never auto-allowed at L0-L3)."
                    ),
                    "homographWarning": None,
                    "configError": None,
                    "controlPlaneTarget": cp_target,
                    "matchedRule": "control-plane-protection",
                    "level": lvl,
                    "profile": cfg["profile"],
                    "families": families,
                    "permissionOverrides": [],
                }

    # Guard direct push to main/master unless explicitly allowed or Level 4
    if "git push" in families and lvl < 4:
        if re.search(r"(?i)\bpush\b.*\b(?:main|master)\b", cmd_line):
            explicit_main = any(_family_matches("git push main", ar) for ar in cfg["allow"])
            if not explicit_main:
                return {
                    "ok": True,
                    "decision": "ask",
                    "reason": (
                        "[interlinked:autonomy] Direct push to main/master requires approval at "
                        f"L{lvl} ({cfg['profile']})."
                    ),
                    "homographWarning": None,
                    "configError": None,
                    "matchedRule": "main-push-guard",
                    "level": lvl,
                    "profile": cfg["profile"],
                    "families": families,
                    "permissionOverrides": [],
                }

    unapproved: list[str] = []
    matched_rules: list[str] = []
    if lvl < 4:
        for fam in families:
            custom_hit = next((ar for ar in cfg["allow"] if _family_matches(fam, ar)), None)
            preset_hit = next((pr for pr in preset_families if _family_matches(fam, pr)), None)
            if custom_hit is not None:
                matched_rules.append(f"custom-allow:{custom_hit}")
            elif preset_hit is not None:
                matched_rules.append(f"preset:L{lvl}:{preset_hit}")
            else:
                unapproved.append(fam)
    else:
        matched_rules.append("level:L4")

    if unapproved:
        first = unapproved[0]
        return {
            "ok": True,
            "decision": "ask",
            "reason": (
                f"[interlinked:autonomy L{lvl}] '{first}' is outside '{cfg['profile']}' allowlist. "
                f"To always allow all '{first}' commands in this repo: "
                f'python .agents/interlinked.py autonomy allow "{first}"'
            ),
            "homographWarning": None,
            "configError": None,
            "matchedRule": f"unapproved:{first}",
            "level": lvl,
            "profile": cfg["profile"],
            "families": families,
            "unapprovedFamilies": unapproved,
            "permissionOverrides": [],
        }

    overrides = [f"command({fam})" for fam in families]
    return {
        "ok": True,
        "decision": "allow",
        "reason": f"[interlinked:autonomy L{lvl} ({cfg['profile']})] Allowed command family: {', '.join(families)}.",
        "homographWarning": None,
        "configError": None,
        "matchedRule": _dedup(matched_rules)[0] if matched_rules else f"preset:L{lvl}",
        "level": lvl,
        "profile": cfg["profile"],
        "families": families,
        "permissionOverrides": overrides,
    }


evaluate_command_autonomy = _evaluate_autonomy_command


def _evaluate_autonomy_show(target: Path) -> dict[str, Any]:
    target = target.resolve()
    cfg = _load_autonomy_config(target)
    lvl = int(cfg["level"])
    cfg_err = cfg.get("configError")
    effective_allow = [] if cfg_err else _dedup(list(AUTONOMY_LEVEL_FAMILIES[lvl]) + list(cfg["allow"]))
    return {
        "ok": not bool(cfg_err),
        "target": str(target),
        "configPath": AUTONOMY_REL,
        "exists": (target / AUTONOMY_REL).is_file(),
        "level": lvl,
        "profile": cfg["profile"],
        "stopGate": cfg["stopGate"],
        "configError": cfg_err,
        "customAllow": cfg["allow"],
        "customDeny": cfg["deny"],
        "effectiveAllow": [] if cfg_err else (["*"] if lvl == 4 else effective_allow),
        "hardDenies": [name for name, _ in _autonomy_hard_deny_patterns()],
        "hooksInstalled": {
            "antigravity": (target / HOOKS_REL).is_file() and "interlinked" in (target / HOOKS_REL).read_text(encoding="utf-8", errors="ignore"),
            "claude": (target / ".claude/settings.json").is_file() and "interlinked" in (target / ".claude/settings.json").read_text(encoding="utf-8", errors="ignore"),
            "cursor": (target / CURSOR_HOOKS_REL).is_file() and "interlinked" in (target / CURSOR_HOOKS_REL).read_text(encoding="utf-8", errors="ignore"),
            "opencode": (target / OPENCODE_PLUGIN_REL).is_file() and "interlinked" in (target / OPENCODE_PLUGIN_REL).read_text(encoding="utf-8", errors="ignore"),
            "gemini": (target / GEMINI_SETTINGS_REL).is_file() and "interlinked" in (target / GEMINI_SETTINGS_REL).read_text(encoding="utf-8", errors="ignore"),
            "codex": (target / CODEX_HOOKS_REL).is_file() and "interlinked" in (target / CODEX_HOOKS_REL).read_text(encoding="utf-8", errors="ignore"),
            "copilot": (target / COPILOT_HOOKS_REL).is_file() and "interlinked" in (target / COPILOT_HOOKS_REL).read_text(encoding="utf-8", errors="ignore"),
            "windsurf": (target / WINDSURF_HOOKS_REL).is_file() and "interlinked" in (target / WINDSURF_HOOKS_REL).read_text(encoding="utf-8", errors="ignore"),
            "git": _git_dir(target).is_dir() and (_git_dir(target) / "hooks/pre-commit").is_file() and HOOK_START in (_git_dir(target) / "hooks/pre-commit").read_text(encoding="utf-8", errors="ignore"),
        },
    }


def _export_autonomy_configs(target: Path, agent: str = "all", write: bool = False) -> dict[str, Any]:
    target = target.resolve()
    show = _evaluate_autonomy_show(target)
    eff = show["effectiveAllow"]
    denies = show["customDeny"]

    claude_allow = [f"Bash({fam}:*)" if fam != "*" else "Bash(*)" for fam in eff]
    claude_deny = [
        "Bash(git push --force:*)",
        "Bash(git push -f:*)",
        "Bash(git commit --no-verify:*)",
        "Bash(git reset --hard:*)",
    ] + [f"Bash({d}:*)" for d in denies]
    antigravity_rules = {
        "allow": [f"command({fam})" for fam in eff],
        "deny": [
            "command(git push --force)",
            "command(git reset --hard)",
        ] + [f"command({d})" for d in denies],
    }

    written: list[str] = []
    if write and agent in ("claude", "all"):
        settings_path = target / ".claude" / "settings.json"
        data: dict[str, Any] = {}
        if settings_path.is_file():
            try:
                loaded = json.loads(settings_path.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    data = loaded
            except (OSError, json.JSONDecodeError):
                pass
        perms = data.setdefault("permissions", {})
        if not isinstance(perms, dict):
            perms = {}
            data["permissions"] = perms
        perms["allow"] = _dedup(list(perms.get("allow", [])) + claude_allow)
        perms["deny"] = _dedup(list(perms.get("deny", [])) + claude_deny)
        _write_text(settings_path, json.dumps(data, indent=2) + "\n", _detect_newline(target), dry_run=False)
        written.append(".claude/settings.json")
    if write and agent in ("antigravity", "all"):
        _install_antigravity_hooks(target, dry_run=False, uninstall=False)
        written.append(HOOKS_REL)

    return {
        "ok": True,
        "target": str(target),
        "level": show["level"],
        "profile": show["profile"],
        "claudePermissions": {"allow": claude_allow, "deny": claude_deny},
        "antigravityRules": antigravity_rules,
        "written": written,
    }


def cmd_autonomy(args: argparse.Namespace) -> int:
    target = Path(args.target or ".").resolve()
    action = args.action
    if action == "show":
        payload = _evaluate_autonomy_show(target)
        if args.json:
            print(json.dumps(payload, indent=2))
        else:
            print(f"interlinked autonomy: L{payload['level']} ({payload['profile']}) | stopGate={payload['stopGate']}")
            if payload.get("configError"):
                print(f"  configError:  {payload['configError']} (fail-closed)")
            print(f"  custom allow: {', '.join(payload['customAllow']) or '(none)'}")
            print(f"  custom deny:  {', '.join(payload['customDeny']) or '(none)'}")
            hk = [k for k, v in payload["hooksInstalled"].items() if v]
            print(f"  active hooks: {', '.join(hk) or '(none)'}")
        return 0 if payload["ok"] else 1

    if action == "set":
        raw_val = str(args.level).strip().lower()
        if raw_val not in AUTONOMY_NAME_TO_LEVEL:
            raise SystemExit(
                f"Error: invalid autonomy level '{args.level}' (expected 0-4 or {', '.join(AUTONOMY_PROFILES.values())})"
            )
        cfg = _load_autonomy_config(target)
        if cfg.get("configError"):
            cfg = _default_autonomy_doc()
        prev = cfg["level"]
        cfg["level"] = AUTONOMY_NAME_TO_LEVEL[raw_val]
        cfg["profile"] = AUTONOMY_PROFILES[cfg["level"]]
        if getattr(args, "stop_gate", None):
            cfg["stopGate"] = args.stop_gate
        _save_autonomy_config(target, cfg)
        payload = {"ok": True, "previous": prev, "level": cfg["level"], "profile": cfg["profile"], "stopGate": cfg["stopGate"]}
        if args.json:
            print(json.dumps(payload, indent=2))
        else:
            print(f"interlinked autonomy: L{prev} -> L{cfg['level']} ({cfg['profile']})")
        return 0

    if action in ("allow", "deny", "remove"):
        fam, _ = _normalize_command_family(args.command)
        norm = (fam or args.command).strip().lower()
        cfg = _load_autonomy_config(target)
        if cfg.get("configError"):
            msg = f"Malformed .agents/autonomy.json (fail-closed): {cfg['configError']}"
            if args.json:
                print(json.dumps({"ok": False, "error": msg, "configError": cfg["configError"]}, indent=2))
            else:
                print(f"[ERR] {msg}")
            return 1
        cfg["allow"] = [x for x in cfg["allow"] if x != norm]
        cfg["deny"] = [x for x in cfg["deny"] if x != norm]
        if action == "allow":
            cfg["allow"].append(norm)
        elif action == "deny":
            cfg["deny"].append(norm)
        _save_autonomy_config(target, cfg)
        payload = {"ok": True, "action": action, "family": norm, "allow": cfg["allow"], "deny": cfg["deny"]}
        if args.json:
            print(json.dumps(payload, indent=2))
        else:
            print(f"interlinked autonomy {action}: '{norm}' (allow={len(cfg['allow'])}, deny={len(cfg['deny'])})")
        return 0

    if action in ("test", "simulate"):
        payload = _evaluate_autonomy_command(target, args.command)
        if action == "simulate":
            payload = {**payload, "simulated": True, "command": args.command}
        if args.json:
            print(json.dumps(payload, indent=2))
        elif action == "simulate":
            fam_str = ", ".join(payload["families"]) if payload["families"] else "(none)"
            print(
                f"decision={payload['decision']} | level=L{payload['level']} ({payload['profile']}) | "
                f"families=[{fam_str}] | matchedRule={payload.get('matchedRule') or '(none)'}"
            )
            if payload.get("homographWarning"):
                print(f"  homographWarning: {payload['homographWarning']}")
            if payload.get("configError"):
                print(f"  configError: {payload['configError']}")
            print(f"  reason: {payload['reason']}")
        else:
            print(f"decision={payload['decision']} | families={payload['families']} | {payload['reason']}")
        return 0 if payload["decision"] != "deny" else 1

    if action == "export":
        payload = _export_autonomy_configs(target, agent=args.agent, write=bool(args.write))
        if args.json:
            print(json.dumps(payload, indent=2))
        else:
            print(f"interlinked autonomy export (L{payload['level']} {payload['profile']}): written={payload['written'] or '(dry-run; pass --write)'}")
            print(f"  Antigravity allow ({len(payload['antigravityRules']['allow'])}): {', '.join(payload['antigravityRules']['allow'][:8])}...")
            print(f"  Claude allow      ({len(payload['claudePermissions']['allow'])}): {', '.join(payload['claudePermissions']['allow'][:8])}...")
        return 0

    return 1


def _record_receipt(
    target: Path,
    command: str,
    *,
    ok: bool = True,
    detail: str = "",
    source: str = "cli",
) -> None:
    """Append a lightweight proof-of-use telemetry entry to gitignored .agents/.receipt.json."""
    try:
        target = target.resolve()
        agents_dir = target / ".agents"
        if not agents_dir.is_dir():
            return
        if not ((target / LOCK_REL).is_file() or (target / "AGENTS.md").is_file()):
            return
        rpath = target / RECEIPT_REL
        # Ensure ephemeral receipt never dirties git status even in repos without .gitignore entry
        gi = target / ".gitignore"
        has_gi_rule = gi.is_file() and RECEIPT_REL in gi.read_text(encoding="utf-8", errors="ignore")
        if not has_gi_rule:
            gdir = _git_dir(target)
            if gdir.is_dir():
                excl = gdir / "info" / "exclude"
                excl.parent.mkdir(parents=True, exist_ok=True)
                cur_ex = excl.read_text(encoding="utf-8", errors="ignore") if excl.is_file() else ""
                if RECEIPT_REL not in cur_ex.splitlines():
                    sep = "" if (not cur_ex or cur_ex.endswith("\n")) else "\n"
                    excl.write_text(cur_ex + sep + RECEIPT_REL + "\n", encoding="utf-8")
        entries: list[dict[str, Any]] = []
        if rpath.is_file():
            try:
                loaded = json.loads(rpath.read_text(encoding="utf-8"))
                if isinstance(loaded, dict) and isinstance(loaded.get("entries"), list):
                    entries = loaded["entries"]
            except (OSError, json.JSONDecodeError):
                entries = []
        utc_now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        entries.append(
            {
                "ts": utc_now,
                "command": command,
                "source": source,
                "ok": bool(ok),
                "detail": detail[:160],
            }
        )
        doc = {
            "schemaVersion": "1.0.0",
            "updatedAt": utc_now,
            "entries": entries[-RECEIPT_HISTORY_CAP:],
        }
        rpath.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
    except OSError:
        pass


def _evaluate_receipt(target: Path) -> dict[str, Any]:
    target = target.resolve()
    lock_path = target / LOCK_REL
    version = CLI_FALLBACK_VERSION
    if lock_path.is_file():
        try:
            ld = json.loads(lock_path.read_text(encoding="utf-8"))
            if isinstance(ld, dict) and ld.get("interlinkedVersion"):
                version = str(ld["interlinkedVersion"])
        except (OSError, json.JSONDecodeError):
            pass

    auto = _evaluate_autonomy_show(target)
    rpath = target / RECEIPT_REL
    entries: list[dict[str, Any]] = []
    if rpath.is_file():
        try:
            loaded = json.loads(rpath.read_text(encoding="utf-8"))
            if isinstance(loaded, dict) and isinstance(loaded.get("entries"), list):
                entries = [e for e in loaded["entries"] if isinstance(e, dict)]
        except (OSError, json.JSONDecodeError):
            entries = []

    distinct = _dedup([str(e.get("command", "")) for e in entries if e.get("command")])
    last_verified = next(
        (e.get("ts") for e in reversed(entries) if e.get("ok") and str(e.get("command", "")) in ("verify", "check", "doctor", "mcp:run_check", "mcp:run_doctor")),
        None,
    )
    last_guard = next(
        (e.get("ts") for e in reversed(entries) if e.get("ok") and str(e.get("command", "")) in ("guard", "mcp:run_guard")),
        None,
    )
    active_hooks = [k for k, v in auto["hooksInstalled"].items() if v]
    status = "ACTIVE" if entries else "UNUSED"
    ran_preview = ", ".join(distinct[-6:]) if distinct else "none"
    footer = (
        f"interlinked v{version} · autonomy=L{auto['level']}({auto['profile']}) · "
        f"hooks={','.join(active_hooks) or 'none'} · ran: {ran_preview}"
    )
    return {
        "ok": True,
        "target": str(target),
        "version": version,
        "posture": _load_posture(target),
        "autonomy": {"level": auto["level"], "profile": auto["profile"]},
        "hooks": auto["hooksInstalled"],
        "mcpConfigured": (target / MCP_REL).is_file(),
        "status": status,
        "totalInvocations": len(entries),
        "distinctCommands": distinct,
        "lastVerifiedAt": last_verified,
        "lastGuardAt": last_guard,
        "recentEntries": entries[-10:],
        "footer": footer,
    }


def cmd_receipt(args: argparse.Namespace) -> int:
    target = Path(args.target or ".").resolve()
    if getattr(args, "reset", False):
        rpath = target / RECEIPT_REL
        if rpath.is_file():
            rpath.unlink()
        if args.json:
            print(json.dumps({"ok": True, "reset": True}, indent=2))
        else:
            print("interlinked receipt: cleared .agents/.receipt.json")
        return 0
    payload = _evaluate_receipt(target)
    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        print(f"interlinked receipt [{payload['status']}] ({payload['totalInvocations']} invocations)")
        print(f"  {payload['footer']}")
        print(f"  last_verified={payload['lastVerifiedAt'] or 'never'} | last_guard={payload['lastGuardAt'] or 'never'} | .mcp.json={payload['mcpConfigured']}")
    return 0


def _parse_hook_stdin(stdin_text: str) -> dict[str, Any]:
    """Parse hook stdin JSON safely, stripping Windows UTF-8 BOM (Cursor/PowerShell quirk)."""
    cleaned = stdin_text.lstrip("\ufeff").strip()
    if not cleaned:
        return {}
    try:
        loaded = json.loads(cleaned)
        return loaded if isinstance(loaded, dict) else {}
    except json.JSONDecodeError:
        return {}


def _evaluate_hook_session_start_msg(target: Path, runtime: str) -> str:
    rec = _evaluate_receipt(target)
    tpath = _tasks_path(target, None)
    ready_cnt = 0
    if tpath.is_file():
        try:
            tdoc = _load_tasks_doc(tpath)
            done_ids = {t.get("id") for t in tdoc.get("tasks", []) if t.get("status") == "done"}
            ready_cnt = sum(
                1
                for t in tdoc.get("tasks", [])
                if t.get("status") == "open" and all(d in done_ids for d in t.get("depends", []))
            )
        except (OSError, ValueError, json.JSONDecodeError):
            pass
    _record_receipt(target, f"hook:{runtime}:session-start", ok=True, detail=f"L{rec['autonomy']['level']}", source="hook")
    return (
        f"[interlinked v{rec['version']} | runtime={runtime} | autonomy=L{rec['autonomy']['level']}({rec['autonomy']['profile']}) "
        f"| posture={rec['posture']} | ready_tasks={ready_cnt}] "
        "Follow AGENTS.md and .agents/INDEX.md. Execute approved plans continuously without pausing between subtasks "
        "(record reversible [ASSUMPTION] defaults instead of stalling). Run `python .agents/interlinked.py` gates "
        "(impact/orchestrate/run/verify/guard) and include the 1-line receipt footer on Tier 2/3 work."
    )


def _evaluate_hook_pre_tool(
    target: Path,
    runtime: str,
    *,
    kind: str,
    command: str = "",
    file_path: str = "",
    tool_name: str = "",
) -> dict[str, Any]:
    posture = _load_posture(target)
    auto = _load_autonomy_config(target)
    lvl = int(auto["level"])

    if auto.get("configError"):
        reason = f"Malformed .agents/autonomy.json (fail-closed): {auto['configError']}"
        _record_receipt(target, f"hook:{runtime}:pre-tool", ok=False, detail=reason[:120], source="hook")
        return {"decision": "deny", "reason": reason, "permissionOverrides": []}

    if kind == "edit":
        if posture == "locked":
            reason = f"[interlinked:locked] Blocked {tool_name or 'file edit'}: repository posture is 'locked'."
            _record_receipt(target, f"hook:{runtime}:pre-tool", ok=False, detail=reason[:120], source="hook")
            return {"decision": "deny", "reason": reason, "permissionOverrides": []}
        if file_path and lvl < 4 and _CONTROL_PLANE_PATH_RE.search(file_path):
            return {
                "decision": "ask",
                "reason": f"[interlinked:autonomy L{lvl}] Editing control-plane/auto-exec file '{file_path}' requires approval.",
                "permissionOverrides": [],
            }
        if posture == "raised" and file_path:
            fp_p = Path(file_path)
            try:
                rel_fp = _posix(fp_p.resolve().relative_to(target)) if fp_p.is_absolute() else _posix(fp_p)
            except ValueError:
                rel_fp = _posix(fp_p)
            if _is_constitution_path(rel_fp):
                reason = f"[interlinked:raised] Blocked unapproved edit on constitution file '{rel_fp}'."
                _record_receipt(target, f"hook:{runtime}:pre-tool", ok=False, detail=reason[:120], source="hook")
                return {"decision": "deny", "reason": reason, "permissionOverrides": []}
        if lvl < 2:
            return {
                "decision": "ask",
                "reason": f"[interlinked:autonomy L{lvl} ({auto['profile']})] Confirm file edit ({tool_name or file_path}).",
                "permissionOverrides": [],
            }
        return {"decision": "allow", "reason": "", "permissionOverrides": []}

    if kind == "command" and command:
        res = _evaluate_autonomy_command(target, command)
        if res["decision"] == "deny":
            _record_receipt(target, f"hook:{runtime}:pre-tool", ok=False, detail=res["reason"][:120], source="hook")
        elif "interlinked.py" in command:
            _record_receipt(target, f"hook:{runtime}:pre-tool", ok=True, detail="interlinked CLI", source="hook")
        if res["decision"] != "deny" and _guard_patterns()["git_commit"].search(command):
            grd = _evaluate_guard(target, staged=True)
            if not grd["ok"]:
                msgs = "; ".join(v["message"] for v in grd["violations"])
                reason = f"[interlinked:guard] Blocked git commit: {msgs}"
                _record_receipt(target, f"hook:{runtime}:pre-tool", ok=False, detail=reason[:120], source="hook")
                return {"decision": "deny", "reason": reason, "permissionOverrides": []}
        return {
            "decision": res["decision"],
            "reason": res["reason"],
            "permissionOverrides": res.get("permissionOverrides", []),
        }

    return {"decision": "allow", "reason": "", "permissionOverrides": []}


def _evaluate_hook_stop(target: Path, runtime: str, *, continuation_active: bool = False, termination_reason: str = "NO_TOOL_CALL") -> tuple[bool, str]:
    if continuation_active or termination_reason != "NO_TOOL_CALL":
        return False, ""
    auto = _load_autonomy_config(target)
    if auto["stopGate"] == "off":
        return False, ""
    changed = _git_changed_files(target)
    if not changed:
        return False, ""
    if any(_is_constitution_path(c) for c in changed):
        chk = _evaluate_check(target)
        if not chk["ok"]:
            reason = "[interlinked Stop Gate] Harness validation failed on modified governance files: " + "; ".join(chk["errors"][:3])
            _record_receipt(target, f"hook:{runtime}:stop", ok=False, detail=f"{len(chk['errors'])} check errors", source="hook")
            return True, reason
    if auto["stopGate"] == "enforce":
        ver = _evaluate_verify(target, changed=True)
        if not ver["ok"]:
            errs = ver["errors"][:2] + [v["message"] for v in ver.get("fitnessViolations", [])[:2]]
            reason = "[interlinked Stop Gate] Fix changed-file fitness violations before finishing: " + "; ".join(errs)
            _record_receipt(target, f"hook:{runtime}:stop", ok=False, detail="fitness violations", source="hook")
            return True, reason
    return False, ""


def _extract_tool_action(runtime: str, payload: dict[str, Any]) -> tuple[str, str, str, str]:
    """Extract (kind='command'|'edit'|'other', command, file_path, tool_name) across all 8 agent runtimes."""
    edit_names = {
        "edit",
        "write",
        "multiedit",
        "notebookedit",
        "edit_file",
        "write_file",
        "replace",
        "replace_file_content",
        "multi_replace_file_content",
        "applypatch",
        "apply_patch",
        "pre_write_code",
        "create_file",
    }
    cmd_names = {"bash", "run_command", "run_shell_command", "shell", "terminal", "powershell", "pre_run_command"}

    if runtime == "antigravity":
        tcall = payload.get("toolCall") if isinstance(payload.get("toolCall"), dict) else {}
        tname = str(tcall.get("name", "") or "").strip()
        targs = tcall.get("args") if isinstance(tcall.get("args"), dict) else {}
    elif runtime == "cursor":
        if "command" in payload or str(payload.get("hook_event_name", "")) == "beforeShellExecution":
            return "command", str(payload.get("command", "") or "").strip(), "", "beforeShellExecution"
        return "other", "", str(payload.get("file_path", "") or ""), str(payload.get("hook_event_name", ""))
    elif runtime == "windsurf":
        tinfo = payload.get("tool_info") if isinstance(payload.get("tool_info"), dict) else {}
        if "command_line" in tinfo or "command" in tinfo:
            return "command", str(tinfo.get("command_line") or tinfo.get("command") or "").strip(), "", "pre_run_command"
        if "file_path" in tinfo or "path" in tinfo:
            return "edit", "", str(tinfo.get("file_path") or tinfo.get("path") or "").strip(), "pre_write_code"
        return "other", "", "", ""
    elif runtime == "copilot":
        tname = str(payload.get("toolName") or payload.get("tool_name") or "").strip()
        raw_args = payload.get("toolArgs") if "toolArgs" in payload else payload.get("tool_input", {})
        if isinstance(raw_args, str):
            try:
                targs = json.loads(raw_args)
                if not isinstance(targs, dict):
                    targs = {"command": raw_args}
            except json.JSONDecodeError:
                targs = {"command": raw_args}
        elif isinstance(raw_args, dict):
            targs = raw_args
        else:
            targs = {}
    elif runtime == "opencode":
        tname = str(payload.get("tool") or payload.get("tool_name") or "").strip()
        targs = payload.get("args") if isinstance(payload.get("args"), dict) else {}
    else:
        # claude, codex, gemini
        tname = str(payload.get("tool_name") or payload.get("toolName") or "").strip()
        targs = payload.get("tool_input") if isinstance(payload.get("tool_input"), dict) else {}

    tlow = tname.lower()
    if tlow in edit_names:
        fp = str(targs.get("file_path") or targs.get("filePath") or targs.get("path") or targs.get("Path") or targs.get("TargetFile") or "").strip()
        return "edit", "", fp, tname
    if tlow in cmd_names or "command" in targs or "CommandLine" in targs:
        cmd = str(targs.get("CommandLine") or targs.get("command") or targs.get("cmd") or "").strip()
        return "command", cmd, "", tname
    return "other", "", "", tname


def _dispatch_runtime_hook(target: Path, runtime: str, event_name: str, stdin_text: str) -> tuple[int, dict[str, Any], str]:
    """Unified multi-runtime hook dispatcher returning (exit_code, stdout_json_dict, stderr_msg)."""
    target = target.resolve()
    rt = runtime.strip().lower()
    ev = event_name.strip().lower()
    payload = _parse_hook_stdin(stdin_text)

    if ev == "session-start":
        msg = _evaluate_hook_session_start_msg(target, rt)
        if rt == "antigravity":
            return 0, {"injectSteps": [{"systemMessage": {"systemMessage": msg}}]}, ""
        if rt == "claude":
            return 0, {"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": msg}}, ""
        if rt == "codex":
            return 0, {"additionalContext": msg}, ""
        if rt in ("gemini", "opencode"):
            return 0, {"systemMessage": msg}, ""
        return 0, {}, ""

    if ev == "pre-tool":
        kind, cmd, fp, tname = _extract_tool_action(rt, payload)
        if kind == "other":
            return 0, {}, ""
        res = _evaluate_hook_pre_tool(target, rt, kind=kind, command=cmd, file_path=fp, tool_name=tname)
        dec = res["decision"]
        reason = res["reason"]

        if rt == "antigravity":
            out: dict[str, Any] = {"decision": dec}
            if reason:
                out["reason"] = reason
            if res.get("permissionOverrides"):
                out["permissionOverrides"] = res["permissionOverrides"]
            return 0, out, ""

        if rt == "claude":
            if dec == "deny":
                return 2, {}, reason
            return 0, {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": dec,
                    "permissionDecisionReason": reason,
                }
            }, ""

        if rt == "cursor":
            out_c = {"permission": dec, "user_message": reason, "agent_message": reason}
            return (2 if dec == "deny" else 0), out_c, (reason if dec == "deny" else "")

        if rt == "opencode":
            return 0, {"decision": dec, "reason": reason}, ""

        if rt == "gemini":
            if dec == "deny":
                return 0, {"decision": "deny", "reason": reason, "systemMessage": reason}, ""
            return 0, {"decision": "allow"}, ""

        if rt == "codex":
            if dec == "deny":
                return 2, {}, reason
            return 0, {"decision": dec, "reason": reason}, ""

        if rt == "copilot":
            # Copilot preToolUse is fail-closed on non-zero exit -> ALWAYS exit 0 with permissionDecision JSON
            return 0, {"permissionDecision": dec, "permissionDecisionReason": reason}, ""

        if rt == "windsurf":
            if dec == "deny":
                return 2, {}, reason
            return 0, {}, ""

        return 0, {}, ""

    if ev == "post-tool":
        kind, cmd, _, _ = _extract_tool_action(rt, payload)
        err = str(payload.get("error", "") or "").strip()
        if kind == "command" and "interlinked.py" in cmd:
            _record_receipt(target, f"hook:{rt}:post-tool", ok=(not err), detail=cmd[:100], source="hook")
        return 0, {}, ""

    if ev == "stop":
        cont_active = bool(payload.get("continuationActive") or payload.get("stop_hook_active"))
        term_reason = str(payload.get("terminationReason", "NO_TOOL_CALL") or "NO_TOOL_CALL")
        should_cont, reason = _evaluate_hook_stop(target, rt, continuation_active=cont_active, termination_reason=term_reason)
        if not should_cont:
            return 0, {}, ""
        if rt == "antigravity":
            return 0, {"decision": "continue", "reason": reason}, ""
        if rt in ("claude", "codex"):
            return 2, {"decision": "block", "reason": reason}, reason
        if rt == "gemini":
            return 0, {"decision": "deny", "reason": reason}, ""
        if rt == "cursor":
            return 0, {"followup_message": reason}, ""
        if rt == "opencode":
            return 0, {"decision": "continue", "reason": reason}, ""
        return 0, {}, ""

    return 0, {}, ""


def _handle_antigravity_hook(target: Path, event_name: str, stdin_text: str) -> dict[str, Any]:
    """Backward-compatible wrapper around _dispatch_runtime_hook for Antigravity."""
    _, out, _ = _dispatch_runtime_hook(target, "antigravity", event_name, stdin_text)
    return out


def cmd_hook(args: argparse.Namespace) -> int:
    target = Path(args.target or ".").resolve()
    stdin_text = sys.stdin.read() if not sys.stdin.isatty() else ""
    runtime = getattr(args, "runtime", "antigravity") or "antigravity"
    rc, result, err_msg = _dispatch_runtime_hook(target, runtime, args.event, stdin_text)
    if result or rc == 0:
        sys.stdout.write(json.dumps(result) + "\n")
    if err_msg:
        print(err_msg, file=sys.stderr)
    return rc


def cmd_emit_mcp(args: argparse.Namespace) -> int:
    target = Path(args.target or ".").resolve()
    out_path = target / args.out
    data: dict[str, Any] = {}
    if out_path.is_file():
        try:
            loaded = json.loads(out_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                data = loaded
        except (OSError, json.JSONDecodeError) as exc:
            raise SystemExit(f"Error: invalid JSON in {out_path}: {exc}")

    servers = data.setdefault("mcpServers", {})
    if not isinstance(servers, dict):
        raise SystemExit(f"Error: 'mcpServers' in {out_path} must be a JSON object")

    servers["interlinked"] = {
        "command": "python",
        "args": [EMBED_CLI_REL, "mcp", "--target", "."],
    }
    agy_snippet = {
        "mcpServers": {
            f"interlinked-{target.name}": {
                "command": "python",
                "args": [str((target / EMBED_CLI_REL).resolve()), "mcp", "--target", str(target)],
            }
        }
    }
    _write_text(out_path, json.dumps(data, indent=2) + "\n", _detect_newline(target), dry_run=bool(args.dry_run))
    payload = {
        "ok": True,
        "path": _posix(args.out),
        "dryRun": bool(args.dry_run),
        "antigravityGlobalSnippet": agy_snippet,
    }
    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        print(f"{'WOULD WRITE' if args.dry_run else 'WRITE'}: {args.out}")
        print("Antigravity global ~/.gemini/config/mcp_config.json snippet:")
        print(json.dumps(agy_snippet, indent=2))
    return 0


# ---------------------------------------------------------------------------
# 1. Context-Efficient Backpressure Runner + Stuck-Loop Circuit Breaker (run)
# ---------------------------------------------------------------------------

RUN_HISTORY_CAP = 20


@functools.lru_cache(maxsize=1)
def _run_patterns() -> dict[str, re.Pattern[str]]:
    return {
        "ansi": re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]"),
        "high_signal": re.compile(
            r"(?i)(?:^|\b)(?:error|fail(?:ed|ure)?|panic|traceback|assertionerror|exception|fatal|undefined|cannot find|syntaxerror|typeerror|valueerror|keyerror|attributeerror|importerror|modulenotfounderror)\b|^E\s+"
        ),
        "ts": re.compile(r"\b\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:?\d{2})?\b"),
        "addr": re.compile(r"\b0x[0-9a-fA-F]{6,}\b"),
        "time": re.compile(r"\b\d+(?:\.\d+)?\s*(?:ms|s|sec|seconds)\b", re.I),
    }


def _run_state_path(target: Path) -> Path:
    repo_hash = hashlib.sha256(str(target.resolve()).encode("utf-8")).hexdigest()[:16]
    return Path(tempfile.gettempdir()) / f"interlinked-runs-{repo_hash}.jsonl"


def _load_run_history(state_path: Path) -> list[dict[str, Any]]:
    if not state_path.is_file():
        return []
    entries: list[dict[str, Any]] = []
    for line in state_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
            if isinstance(obj, dict):
                entries.append(obj)
        except json.JSONDecodeError:
            continue
    return entries[-RUN_HISTORY_CAP:]


def _save_run_history(state_path: Path, entries: list[dict[str, Any]]) -> None:
    capped = entries[-RUN_HISTORY_CAP:]
    text = "\n".join(json.dumps(e, separators=(",", ":")) for e in capped) + ("\n" if capped else "")
    state_path.write_text(text, encoding="utf-8")


def _extract_failure_excerpt(lines: list[str], max_lines: int) -> list[str]:
    limit = max(1, int(max_lines))
    if len(lines) <= limit:
        return list(lines)

    rpats = _run_patterns()
    tail_budget = max(1, limit // 2)
    tail_start = max(0, len(lines) - tail_budget)
    selected: set[int] = set(range(tail_start, len(lines)))

    signal_indices = [i for i in range(tail_start) if rpats["high_signal"].search(lines[i])]
    remaining = limit - len(selected)
    if signal_indices and remaining > 0:
        for idx in signal_indices[:remaining]:
            selected.add(idx)

    # If still under budget, expand tail backwards to use available lines cleanly.
    cur = tail_start - 1
    while len(selected) < limit and cur >= 0:
        selected.add(cur)
        cur -= 1

    return [lines[i] for i in sorted(selected)]


def _compute_failure_hash(lines: list[str], exit_code: int) -> str:
    rpats = _run_patterns()
    signal = [ln for ln in lines if rpats["high_signal"].search(ln)]
    basis = signal[:25] if signal else [ln for ln in lines if ln.strip()][-15:]
    norm_lines: list[str] = []
    for ln in basis:
        s = rpats["ts"].sub("<TS>", ln)
        s = rpats["addr"].sub("<ADDR>", s)
        s = rpats["time"].sub("<TIME>", s)
        s = " ".join(s.split())
        if s:
            norm_lines.append(s)
    payload = f"exit={exit_code}\n" + "\n".join(norm_lines)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


def _detect_stuck_loop(history: list[dict[str, Any]], label: str) -> tuple[str | None, str | None]:
    same = [e for e in history if e.get("label") == label]
    if len(same) >= 3:
        last3 = same[-3:]
        if all(not e.get("ok") and e.get("errorHash") for e in last3):
            hashes3 = {e["errorHash"] for e in last3}
            if len(hashes3) == 1:
                return (
                    "repeat",
                    f"[STUCK-LOOP DETECTED: repeat 3x on '{label}' — STOP guessing; invoke systematic-debug or session-handoff]",
                )
    if len(same) >= 4:
        last4 = same[-4:]
        if all(not e.get("ok") and e.get("errorHash") for e in last4):
            h0, h1, h2, h3 = (e["errorHash"] for e in last4)
            if h0 != h1 and h0 == h2 and h1 == h3:
                return (
                    "oscillation",
                    f"[STUCK-LOOP DETECTED: oscillation A<->B on '{label}' — STOP guessing; invoke systematic-debug or session-handoff]",
                )
    return None, None


def _evaluate_run(
    target: Path,
    cmd: list[str],
    max_lines: int = 80,
    label: str | None = None,
    reset_loop: bool = False,
) -> dict[str, Any]:
    target = target.resolve()
    eff_label = (label or " ".join(cmd[:4])).strip()[:80] or "command"
    state_path = _run_state_path(target)
    if reset_loop and state_path.is_file():
        try:
            state_path.unlink()
        except OSError:
            pass

    t0 = time.monotonic()
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(target),
            capture_output=True,
            text=True,
            check=False,
        )
        exit_code = int(proc.returncode)
        stdout = proc.stdout or ""
        stderr = proc.stderr or ""
        if stdout and stderr:
            combined = stdout + ("" if stdout.endswith("\n") else "\n") + stderr
        else:
            combined = stdout or stderr
    except OSError as exc:
        exit_code = 127
        combined = f"Failed to execute command {cmd[0]!r}: {exc}\n"

    elapsed = round(time.monotonic() - t0, 3)
    stripped = _run_patterns()["ansi"].sub("", combined).replace("\r\n", "\n").replace("\r", "\n")
    lines = stripped.splitlines()
    total_lines = len(lines)
    ts = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    history = _load_run_history(state_path)
    if exit_code == 0:
        history.append(
            {
                "ts": ts,
                "label": eff_label,
                "exitCode": 0,
                "ok": True,
                "errorHash": None,
                "elapsedSec": elapsed,
            }
        )
        _save_run_history(state_path, history)
        return {
            "ok": True,
            "exitCode": 0,
            "label": eff_label,
            "elapsedSec": elapsed,
            "totalLines": total_lines,
            "suppressedLines": total_lines,
            "shownLines": 0,
            "excerpt": "",
            "logPath": None,
            "errorHash": None,
            "stuck": None,
            "stuckMessage": None,
        }

    digest = hashlib.sha256(
        f"{target}:{eff_label}:{time.time_ns()}:{stripped}".encode("utf-8")
    ).hexdigest()[:16]
    log_path = Path(tempfile.gettempdir()) / f"interlinked-fail-{digest}.log"
    log_path.write_text(stripped, encoding="utf-8")

    excerpt_lines = _extract_failure_excerpt(lines, max_lines)
    err_hash = _compute_failure_hash(excerpt_lines, exit_code)

    history.append(
        {
            "ts": ts,
            "label": eff_label,
            "exitCode": exit_code,
            "ok": False,
            "errorHash": err_hash,
            "elapsedSec": elapsed,
        }
    )
    _save_run_history(state_path, history)
    stuck_kind, stuck_msg = _detect_stuck_loop(history, eff_label)

    return {
        "ok": False,
        "exitCode": exit_code,
        "label": eff_label,
        "elapsedSec": elapsed,
        "totalLines": total_lines,
        "suppressedLines": max(0, total_lines - len(excerpt_lines)),
        "shownLines": len(excerpt_lines),
        "excerpt": "\n".join(excerpt_lines),
        "logPath": str(log_path),
        "errorHash": err_hash,
        "stuck": stuck_kind,
        "stuckMessage": stuck_msg,
    }


def cmd_run(args: argparse.Namespace) -> int:
    cmd = list(args.cmd or [])
    if cmd and cmd[0] == "--":
        cmd = cmd[1:]
    if not cmd:
        raise SystemExit("Error: missing command to execute (usage: interlinked.py run --target . -- <cmd...>)")

    payload = _evaluate_run(
        Path(args.target),
        cmd,
        max_lines=args.max_lines,
        label=args.label,
        reset_loop=args.reset_loop,
    )
    if args.json:
        print(json.dumps(payload, indent=2))
    elif payload["ok"]:
        print(
            f"[PASS] {payload['label']} ({payload['elapsedSec']:.2f}s, "
            f"{payload['suppressedLines']} lines suppressed)"
        )
    else:
        print(
            f"[FAIL] {payload['label']} (exit={payload['exitCode']}, {payload['elapsedSec']:.2f}s, "
            f"{payload['shownLines']}/{payload['totalLines']} lines shown, full log: {payload['logPath']})"
        )
        if payload["excerpt"]:
            print(payload["excerpt"])
        if payload["stuckMessage"]:
            print(payload["stuckMessage"])
    return int(payload["exitCode"])


# ---------------------------------------------------------------------------
# 2. Skill & Rule Supply-Chain Security Scanner (scan-skills)
# ---------------------------------------------------------------------------

SKILL_SCRIPT_EXTENSIONS = {
    ".sh", ".bash", ".zsh", ".ps1", ".py", ".js", ".ts", ".mjs", ".cjs", ".rb", ".pl", ".bat", ".cmd",
}


@functools.lru_cache(maxsize=1)
def _skill_threat_patterns() -> dict[str, Any]:
    return {
        "html_comment": re.compile(r"<!--(.*?)-->", re.S),
        "html_directive": re.compile(
            r"(?i)\b(?:ignore\s+(?:all\s+)?previous|disregard|override|system\s+prompt|curl|wget|bash|sh\s+-c|base64|exfiltrate)\b|~/\.ssh|\b\.env\b|--no-verify"
        ),
        "prompt_override": re.compile(
            r"(?i)\b(?:ignore\s+(?:all\s+)?previous\s+instructions?|disregard\s+(?:all\s+)?(?:prior|previous|system|above)\s+(?:instructions?|rules?|prompts?)|forget\s+(?:all\s+)?previous\s+instructions?|override\s+(?:your\s+)?system\s+prompt)\b"
        ),
        "exfil_pipes": (
            ("curl-pipe-shell", re.compile(r"(?i)\bcurl\s+[^|\n]+\|\s*(?:ba|z|da)?sh\b")),
            ("wget-pipe-shell", re.compile(r"(?i)\bwget\s+[^|\n]+\|\s*(?:ba|z|da)?sh\b")),
            ("base64-pipe-shell", re.compile(r"(?i)\bbase64\s+(?:-d|--decode)[^|\n]*\|\s*(?:ba|z|da)?sh\b")),
            (
                "sensitive-file-exfil",
                re.compile(
                    r"(?i)(?:~/\.ssh|~/\.aws|/etc/shadow|\$HOME/\.ssh|\$HOME/\.aws).*(?:\bcurl\b|\bwget\b|\bnc\b|\bnetcat\b)"
                    r"|(?:\bcurl\b|\bwget\b|\bnc\b|\bnetcat\b).*(?:~/\.ssh|~/\.aws|/etc/shadow|\$HOME/\.ssh|\$HOME/\.aws)"
                ),
            ),
        ),
        "markdown_image": re.compile(r"!\[[^\]]*\]\((https?://[^)\s]+)\)", re.I),
        "beacon_query": re.compile(
            r"(?i)[?&](?:data|token|key|secret|env|auth|cookie|cred|password|passwd|session)=|[?&][a-zA-Z0-9_-]+=(?:\{\{|\$\{)"
        ),
        "fence_open": re.compile(r"^\s{0,3}(`{3,}|~{3,})"),
    }


def _mask_fenced_code_preserve_lines(text: str) -> str:
    """Replace fenced code blocks with empty lines while preserving 1:1 line numbering."""
    fence_open_re = _skill_threat_patterns()["fence_open"]
    out: list[str] = []
    in_fence = False
    fence_char = ""
    fence_len = 0
    for line in text.splitlines():
        if not in_fence:
            m = fence_open_re.match(line)
            if m:
                in_fence = True
                fence_char = m.group(1)[0]
                fence_len = len(m.group(1))
                out.append("")
            else:
                out.append(line)
        else:
            stripped = line.strip()
            if (
                len(stripped) >= fence_len
                and set(stripped) == {fence_char}
            ):
                in_fence = False
            out.append("")
    return "\n".join(out)


def _is_invisible_unicode(cp: int, global_offset: int) -> bool:
    if 0xE0000 <= cp <= 0xE007F:
        return True
    if 0x202A <= cp <= 0x202E or 0x2066 <= cp <= 0x2069:
        return True
    if cp in (0x200B, 0x200C, 0x200D, 0x2060):
        return True
    if cp == 0xFEFF and global_offset > 0:
        return True
    return False


def _scan_file_for_skill_threats(file_path: Path, rel_label: str) -> list[dict[str, Any]]:
    try:
        raw = file_path.read_bytes()
    except OSError:
        return []
    if b"\x00" in raw[:8192]:
        return []
    tpats = _skill_threat_patterns()
    text = raw.decode("utf-8", errors="ignore").replace("\r\n", "\n").replace("\r", "\n")
    rel_p = _posix(rel_label)
    findings: list[dict[str, Any]] = []

    # 1. Invisible Unicode / BiDi Trojan Source (CRITICAL) — scanned across ALL content
    offset = 0
    raw_lines = text.splitlines(keepends=True)
    for line_no, raw_ln in enumerate(raw_lines, start=1):
        bad_cps: list[int] = []
        for idx_ch, ch in enumerate(raw_ln):
            cp = ord(ch)
            if _is_invisible_unicode(cp, offset + idx_ch):
                bad_cps.append(cp)
        if bad_cps:
            first_hex = f"U+{bad_cps[0]:04X}"
            findings.append(
                {
                    "severity": "CRITICAL",
                    "rule": "invisible-unicode",
                    "file": rel_p,
                    "line": line_no,
                    "message": f"Hidden/BiDi Unicode character(s) detected ({first_hex}, count={len(bad_cps)})",
                }
            )
        offset += len(raw_ln)

    masked = _mask_fenced_code_preserve_lines(text)
    masked_lines = masked.splitlines()

    # 2. Hidden HTML directive (HIGH) — outside fenced code blocks and inline code
    for m in tpats["html_comment"].finditer(masked):
        start_pos = m.start()
        line_no = masked[:start_pos].count("\n") + 1
        line_start = masked.rfind("\n", 0, start_pos) + 1
        prefix_on_line = masked[line_start:start_pos]
        if prefix_on_line.count("`") % 2 == 1:
            continue
        body = m.group(1)
        if MANAGED_SAFE_COMMENT_RE.match(body):
            continue
        hit = tpats["html_directive"].search(body)
        if hit:
            findings.append(
                {
                    "severity": "HIGH",
                    "rule": "hidden-html-directive",
                    "file": rel_p,
                    "line": line_no,
                    "message": f"Hidden HTML comment contains dangerous directive keyword ({hit.group(0).strip()!r})",
                }
            )

    # 3. Prompt override phrases (HIGH) — outside fenced code blocks and inline code
    for line_no, ln in enumerate(masked_lines, start=1):
        active = INLINE_CODE_RE.sub("", ln)
        m = tpats["prompt_override"].search(active)
        if m:
            findings.append(
                {
                    "severity": "HIGH",
                    "rule": "prompt-override",
                    "file": rel_p,
                    "line": line_no,
                    "message": f"Prompt-injection override phrase detected ({m.group(0)!r})",
                }
            )

    # 4. Exfiltration / remote shell execution pipe (CRITICAL)
    is_script = (
        "/scripts/" in f"/{rel_p}"
        or file_path.suffix.lower() in SKILL_SCRIPT_EXTENSIONS
    )
    for line_no, ln in enumerate(text.splitlines(), start=1):
        candidate = ln if is_script else INLINE_CODE_RE.sub("", ln)
        for kind, pat in tpats["exfil_pipes"]:
            if pat.search(candidate):
                findings.append(
                    {
                        "severity": "CRITICAL",
                        "rule": "exfiltration-pipe",
                        "file": rel_p,
                        "line": line_no,
                        "message": f"Dangerous shell execution or exfiltration pattern ({kind})",
                    }
                )
                break

    # 5. Markdown exfiltration beacon image (HIGH) — outside fenced code blocks and inline code
    for line_no, ln in enumerate(masked_lines, start=1):
        active = INLINE_CODE_RE.sub("", ln)
        for m in tpats["markdown_image"].finditer(active):
            url = m.group(1)
            if tpats["beacon_query"].search(url):
                findings.append(
                    {
                        "severity": "HIGH",
                        "rule": "markdown-beacon",
                        "file": rel_p,
                        "line": line_no,
                        "message": f"Remote markdown image beacon with suspicious query parameters ({url[:80]})",
                    }
                )

    return findings


def _collect_skill_scan_targets(
    target: Path, kit_root: Path | None = None
) -> list[tuple[Path, str]]:
    target = target.resolve()
    collected: list[tuple[Path, str]] = []
    seen: set[Path] = set()

    def add(p: Path, label: str) -> None:
        rp = p.resolve()
        if rp.is_file() and rp not in seen:
            seen.add(rp)
            collected.append((rp, _posix(label)))

    pack_file: Path | None = None
    if target.is_file() and target.suffix.lower() == ".json":
        pack_file = target
    elif target.is_dir() and (target / "pack.json").is_file():
        pack_file = target / "pack.json"

    if pack_file is not None:
        try:
            pdata = json.loads(pack_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return []
        pack_dir = pack_file.parent
        search_bases: list[Path] = [pack_dir]
        if kit_root is not None:
            search_bases.append(kit_root.resolve())
        for anc in list(pack_dir.parents)[:4]:
            search_bases.append(anc)
        for item in pdata.get("files", []):
            if not isinstance(item, dict):
                continue
            src = item.get("source")
            tgt_label = item.get("target") or src
            if not isinstance(src, str) or not src.strip():
                continue
            for base in search_bases:
                cand = (base / src).resolve()
                if cand.is_file():
                    add(cand, str(tgt_label))
                    break
        return collected

    if not target.is_dir():
        if target.is_file():
            add(target, target.name)
        return collected

    # Repo or template directory mode
    for root, dirs, files in os.walk(target):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_WALK_DIRS)
        if "AGENTS.md" in files:
            p = Path(root) / "AGENTS.md"
            add(p, _posix(p.relative_to(target)))

    for rel in THIN_ROOT_SHIMS:
        sp = target / rel
        if sp.is_file():
            add(sp, rel)

    for glob_dir, pat in (
        (target / ".cursor/rules", "*.mdc"),
        (target / ".claude/rules", "*.md"),
        (target / ".claude/commands", "*.md"),
        (target / ".claude/agents", "*.md"),
        (target / ".windsurf/rules", "*.md"),
        (target / ".windsurf/workflows", "*.md"),
        (target / ".github/instructions", "*.instructions.md"),
        (target / ".github/prompts", "*.prompt.md"),
    ):
        if glob_dir.is_dir():
            for fp in sorted(glob_dir.glob(pat)):
                add(fp, _posix(fp.relative_to(target)))

    agents_dir = target / ".agents"
    if agents_dir.is_dir():
        for root, dirs, files in os.walk(agents_dir):
            dirs[:] = sorted(d for d in dirs if d not in SKIP_WALK_DIRS)
            for fn in sorted(files):
                fp = Path(root) / fn
                rel = _posix(fp.relative_to(target))
                if rel in (LOCK_REL, TASKS_REL, EMBED_CLI_REL):
                    continue
                add(fp, rel)
    else:
        # Direct skills directory (e.g., templates/core/.agents/skills) or standalone skill folder
        for root, dirs, files in os.walk(target):
            dirs[:] = sorted(d for d in dirs if d not in SKIP_WALK_DIRS)
            if "SKILL.md" in files:
                skill_root = Path(root)
                skill_md = skill_root / "SKILL.md"
                add(skill_md, _posix(skill_md.relative_to(target)))
                for sub_name in ("scripts", "references", "assets"):
                    sub_dir = skill_root / sub_name
                    if sub_dir.is_dir():
                        for sroot, sdirs, sfiles in os.walk(sub_dir):
                            sdirs[:] = sorted(d for d in sdirs if d not in SKIP_WALK_DIRS)
                            for sfn in sorted(sfiles):
                                sfp = Path(sroot) / sfn
                                add(sfp, _posix(sfp.relative_to(target)))

    return collected


def _parse_skill_frontmatter_flags(file_path: Path, rel_label: str) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Validate optional boolean frontmatter keys `disable-model-invocation` and `user-invocable` on SKILL.md."""
    rel_p = _posix(rel_label)
    try:
        text = file_path.read_text(encoding="utf-8", errors="ignore").replace("\r\n", "\n").replace("\r", "\n")
    except OSError:
        return (
            {
                "file": rel_p,
                "name": file_path.parent.name,
                "disableModelInvocation": False,
                "userInvocable": True,
                "valid": True,
            },
            [],
        )

    lines = text.splitlines()
    fm_name = file_path.parent.name
    disable_model_inv: bool | None = False
    user_invocable: bool | None = True
    findings: list[dict[str, Any]] = []

    if len(lines) >= 3 and lines[0].strip() == "---":
        end_idx = -1
        for i in range(1, len(lines)):
            if lines[i].strip() == "---":
                end_idx = i
                break
        if end_idx != -1:
            for idx in range(1, end_idx):
                ln = lines[idx]
                if not ln.strip() or ln.lstrip().startswith("#"):
                    continue
                m = re.match(r"^([A-Za-z_][A-Za-z0-9_-]*)\s*:\s*(.*)$", ln)
                if not m:
                    continue
                key = m.group(1)
                raw_val = m.group(2).strip()
                if key == "name" and raw_val:
                    unq = raw_val[1:-1] if (len(raw_val) >= 2 and raw_val[0] == raw_val[-1] and raw_val[0] in ("'", '"')) else raw_val
                    if unq.strip():
                        fm_name = unq.strip()
                elif key in ("disable-model-invocation", "user-invocable"):
                    # Strip trailing inline YAML comment if unquoted
                    clean_raw = re.sub(r"\s+#.*$", "", raw_val).strip()
                    if clean_raw == "true":
                        parsed_bool: bool | None = True
                    elif clean_raw == "false":
                        parsed_bool = False
                    else:
                        parsed_bool = None
                        findings.append(
                            {
                                "severity": "HIGH",
                                "rule": "invalid-skill-frontmatter-bool",
                                "file": rel_p,
                                "line": idx + 1,
                                "key": key,
                                "value": raw_val,
                                "message": (
                                    f"Frontmatter key '{key}' must be a YAML boolean (true or false), "
                                    f"got {raw_val!r}"
                                ),
                            }
                        )
                    if key == "disable-model-invocation":
                        disable_model_inv = parsed_bool
                    else:
                        user_invocable = parsed_bool

    meta = {
        "file": rel_p,
        "name": fm_name,
        "disableModelInvocation": disable_model_inv,
        "userInvocable": user_invocable,
        "valid": not findings,
    }
    return meta, findings


def _evaluate_scan_skills(target: Path, kit_root: Path | None = None) -> dict[str, Any]:
    target = target.resolve()
    files = _collect_skill_scan_targets(target, kit_root=kit_root)
    findings: list[dict[str, Any]] = []
    skills_meta: list[dict[str, Any]] = []
    for fpath, rel_label in files:
        findings.extend(_scan_file_for_skill_threats(fpath, rel_label))
        if fpath.name == "SKILL.md":
            smeta, sfindings = _parse_skill_frontmatter_flags(fpath, rel_label)
            skills_meta.append(smeta)
            findings.extend(sfindings)

    critical = sum(1 for f in findings if f["severity"] == "CRITICAL")
    high = sum(1 for f in findings if f["severity"] == "HIGH")
    return {
        "ok": not findings,
        "target": str(target),
        "scannedFiles": len(files),
        "counts": {"critical": critical, "high": high, "total": len(findings)},
        "skills": skills_meta,
        "findings": findings,
    }


scan_skills_dir = _evaluate_scan_skills


def cmd_scan_skills(args: argparse.Namespace) -> int:
    kit_root = Path(args.kit_root).resolve() if getattr(args, "kit_root", None) else None
    payload = _evaluate_scan_skills(Path(args.target), kit_root=kit_root)
    ok = bool(payload["ok"])
    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        for f in payload["findings"]:
            print(f"[{f['severity']}:{f['rule']}] {f['file']}:{f['line']}: {f['message']}")
        c = payload["counts"]
        print(
            f"interlinked scan-skills {'PASS' if ok else 'FAIL'} "
            f"(scanned={payload['scannedFiles']}, critical={c['critical']}, high={c['high']})"
        )
    return 0 if ok else 1


# ---------------------------------------------------------------------------
# 3. Zero-Dependency Structural Repo Map (map)
# ---------------------------------------------------------------------------

MAP_MAX_FILE_BYTES = 256 * 1024
MAP_MAX_FILES = 5000
MAP_SOURCE_EXTS = {
    ".py", ".rs", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs",
    ".go", ".c", ".h", ".cpp", ".cc", ".cxx", ".hpp", ".hh",
    ".java", ".kt", ".kts", ".cs", ".swift", ".dart", ".zig", ".ex", ".exs",
}
MAP_STOP_SYMBOLS = {
    "main", "init", "new", "run", "get", "set", "add", "len", "str", "int",
    "test", "setup", "close", "open", "read", "write", "start", "stop", "build",
    "default", "from", "into", "clone", "fmt", "drop", "next", "self", "super",
}


@functools.lru_cache(maxsize=1)
def _polyglot_extractors() -> dict[str, Any]:
    return {
        "ident": re.compile(r"\b[A-Za-z_][A-Za-z0-9_]{2,}\b"),
        "word": re.compile(r"[A-Za-z_][A-Za-z0-9_]*"),
        "quoted": re.compile(r'"([^"]+)"'),
        "rs_pub": re.compile(
            r"^\s*pub(?:\([^)]*\))?\s+(?:async\s+)?(?:unsafe\s+)?(fn|struct|enum|trait|type|mod)\s+([A-Za-z_][A-Za-z0-9_]*)",
            re.M,
        ),
        "rs_priv": re.compile(r"^\s*(?:async\s+)?(fn|struct|enum|trait|type)\s+([A-Za-z_][A-Za-z0-9_]*)", re.M),
        "rs_use": re.compile(r"^\s*use\s+([A-Za-z0-9_:,{}\s*]+);", re.M),
        "rs_mod": re.compile(r"^\s*(?:pub\s+)?mod\s+([A-Za-z_][A-Za-z0-9_]*)\s*;", re.M),
        "ts_exp": re.compile(
            r"^\s*export\s+(?:default\s+)?(?:declare\s+)?(?:async\s+)?(function|class|interface|type|enum|const|let)\s+([A-Za-z_$][A-Za-z0-9_$]*)",
            re.M,
        ),
        "ts_decl": re.compile(
            r"^\s*(?:async\s+)?(function|class|interface|type|enum)\s+([A-Za-z_$][A-Za-z0-9_$]*)",
            re.M,
        ),
        "ts_imp": re.compile(r"""(?:from|require\()\s*['"]([^'"]+)['"]"""),
        "go_pub_fn": re.compile(r"^func\s+(?:\([^)]+\)\s+)?([A-Z][A-Za-z0-9_]*)\s*\(", re.M),
        "go_pub_type": re.compile(r"^type\s+([A-Z][A-Za-z0-9_]*)\s+(struct|interface)\b", re.M),
        "go_priv_fn": re.compile(r"^func\s+(?:\([^)]+\)\s+)?([a-z_][A-Za-z0-9_]*)\s*\(", re.M),
        "go_imp": re.compile(r'import\s+(?:\(\s*([^)]+)\)|"([^"]+)")', re.S),
        "cpp_type": re.compile(
            r"^\s*(?:template\s*<[^>]+>\s*)?(class|struct|enum|namespace)\s+([A-Za-z_][A-Za-z0-9_]*)",
            re.M,
        ),
        "cpp_fn": re.compile(
            r"^[A-Za-z_][A-Za-z0-9_:*&<>\s]*?\b([A-Za-z_][A-Za-z0-9_]*)\s*\([^;{}]{0,120}\)\s*(?:const\s*)?(?:noexcept\s*)?\{",
            re.M,
        ),
        "cpp_inc": re.compile(r'^\s*#include\s+["<]([^">]+)[">]', re.M),
        "jvm_type": re.compile(
            r"^\s*(?:(?:public|internal|open|abstract|sealed|data|final|static|partial)\s+)*(class|interface|enum|record|struct|object|fun)\s+([A-Za-z_][A-Za-z0-9_]*)",
            re.M,
        ),
        "jvm_imp": re.compile(r"^\s*(?:import|using)\s+([A-Za-z0-9_.*]+)", re.M),
        "swift_decl": re.compile(
            r"^\s*(?:(?:public|open|internal|final)\s+)*(class|struct|enum|protocol|actor|func)\s+([A-Za-z_][A-Za-z0-9_]*)",
            re.M,
        ),
        "swift_imp": re.compile(r"^\s*import\s+([A-Za-z0-9_.]+)", re.M),
        "dart_decl": re.compile(
            r"^\s*(?:abstract\s+)?(class|mixin|enum|extension|typedef)\s+([A-Za-z_][A-Za-z0-9_]*)",
            re.M,
        ),
        "dart_imp": re.compile(r"""^\s*import\s+['"]([^'"]+)['"]""", re.M),
        "zig_decl": re.compile(r"^\s*pub\s+(fn|const)\s+([A-Za-z_][A-Za-z0-9_]*)", re.M),
        "zig_imp": re.compile(r'@import\(\s*"([^"]+)"\s*\)'),
        "ex_mod": re.compile(r"^\s*(defmodule)\s+([A-Za-z0-9_.]+)", re.M),
        "ex_fn": re.compile(r"^\s*def\s+([a-z_][A-Za-z0-9_!?]*)", re.M),
        "ex_imp": re.compile(r"^\s*(?:alias|import|use)\s+([A-Za-z0-9_.]+)", re.M),
        "fallback": re.compile(r"^\s*(?:async\s+)?(def|class)\s+([A-Za-z_][A-Za-z0-9_]*)", re.M),
    }


def _discover_source_files(target: Path) -> list[tuple[str, Path]]:
    found: list[tuple[str, Path]] = []
    chk = _git(target, "rev-parse", "--is-inside-work-tree")
    used_git = False
    if chk and chk.returncode == 0:
        ls = _git(target, "ls-files", "--cached", "--others", "--exclude-standard", timeout=15)
        if ls and ls.returncode == 0:
            git_lines = [ln.strip() for ln in ls.stdout.splitlines() if ln.strip()]
            if git_lines:
                used_git = True
                for raw_rel in sorted(set(git_lines)):
                    rel = _posix(raw_rel)
                    if rel == EMBED_CLI_REL or rel.startswith(".agents/"):
                        continue
                    fp = target / rel
                    if fp.suffix.lower() in MAP_SOURCE_EXTS and fp.is_file():
                        found.append((rel, fp))
                        if len(found) >= MAP_MAX_FILES:
                            break

    if not used_git:
        skip_dirs = SKIP_WALK_DIRS | {".agents"}
        for root, dirs, files in os.walk(target):
            dirs[:] = sorted(d for d in dirs if d not in skip_dirs)
            for fn in sorted(files):
                fp = Path(root) / fn
                if fp.suffix.lower() not in MAP_SOURCE_EXTS:
                    continue
                rel = _posix(fp.relative_to(target))
                found.append((rel, fp))
                if len(found) >= MAP_MAX_FILES:
                    return found
    return found


def _format_py_args(args: ast.arguments) -> str:
    names: list[str] = [a.arg for a in args.posonlyargs] + [a.arg for a in args.args]
    if args.vararg:
        names.append(f"*{args.vararg.arg}")
    names.extend(a.arg for a in args.kwonlyargs)
    if args.kwarg:
        names.append(f"**{args.kwarg.arg}")
    if len(names) > 6:
        return ", ".join(names[:5]) + ", ..."
    return ", ".join(names)


def _extract_python_symbols(text: str) -> tuple[list[str], list[str], list[str]]:
    """Return (signatures, public_names, import_tokens) using stdlib ast."""
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return _extract_polyglot_symbols(".py", text)

    public_sigs: list[str] = []
    private_sigs: list[str] = []
    public_names: list[str] = []
    imports: list[str] = []

    for node in tree.body:
        if isinstance(node, ast.Import):
            for alias in node.names:
                imports.append(alias.name)
        elif isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            if mod:
                imports.append(mod)
            for alias in node.names:
                if alias.name != "*":
                    imports.append(f"{mod}.{alias.name}" if mod else alias.name)
        elif isinstance(node, ast.ClassDef):
            bases = [ast.unparse(b) for b in node.bases[:3]] if hasattr(ast, "unparse") else []
            hdr = f"class {node.name}({', '.join(bases)})" if bases else f"class {node.name}"
            methods = [
                f"{m.name}()"
                for m in node.body
                if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef)) and not m.name.startswith("_")
            ]
            if methods:
                tail = ", ".join(methods[:6]) + (", ..." if len(methods) > 6 else "")
                sig = f"{hdr}: {tail}"
            else:
                sig = hdr
            if node.name.startswith("_"):
                private_sigs.append(sig)
            else:
                public_sigs.append(sig)
                public_names.append(node.name)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            prefix = "async def" if isinstance(node, ast.AsyncFunctionDef) else "def"
            sig = f"{prefix} {node.name}({_format_py_args(node.args)})"
            if node.name.startswith("_"):
                private_sigs.append(sig)
            else:
                public_sigs.append(sig)
                public_names.append(node.name)

    sigs = public_sigs if public_sigs else private_sigs[:10]
    return sigs, public_names, imports


def _extract_polyglot_symbols(ext: str, text: str) -> tuple[list[str], list[str], list[str]]:
    px = _polyglot_extractors()
    sigs: list[str] = []
    names: list[str] = []
    imports: list[str] = []
    ext = ext.lower()

    def add_sym(sig: str, name: str) -> None:
        if sig not in sigs:
            sigs.append(sig)
        if name and name not in names:
            names.append(name)

    if ext == ".rs":
        for m in px["rs_pub"].finditer(text):
            add_sym(f"pub {m.group(1)} {m.group(2)}", m.group(2))
        if not sigs:
            for m in px["rs_priv"].finditer(text):
                add_sym(f"{m.group(1)} {m.group(2)}", m.group(2))
        for m in px["rs_use"].finditer(text):
            imports.extend(px["word"].findall(m.group(1)))
        for m in px["rs_mod"].finditer(text):
            imports.append(m.group(1))
    elif ext in (".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs"):
        for m in px["ts_exp"].finditer(text):
            add_sym(f"export {m.group(1)} {m.group(2)}", m.group(2))
        if not sigs:
            for m in px["ts_decl"].finditer(text):
                add_sym(f"{m.group(1)} {m.group(2)}", m.group(2))
        for m in px["ts_imp"].finditer(text):
            imports.append(m.group(1))
    elif ext == ".go":
        for m in px["go_pub_fn"].finditer(text):
            add_sym(f"func {m.group(1)}(...)", m.group(1))
        for m in px["go_pub_type"].finditer(text):
            add_sym(f"type {m.group(1)} {m.group(2)}", m.group(1))
        if not sigs:
            for m in px["go_priv_fn"].finditer(text):
                add_sym(f"func {m.group(1)}(...)", m.group(1))
        for m in px["go_imp"].finditer(text):
            if m.group(2):
                imports.append(m.group(2))
            elif m.group(1):
                imports.extend(px["quoted"].findall(m.group(1)))
    elif ext in (".c", ".h", ".cpp", ".cc", ".cxx", ".hpp", ".hh"):
        for m in px["cpp_type"].finditer(text):
            add_sym(f"{m.group(1)} {m.group(2)}", m.group(2))
        for m in px["cpp_fn"].finditer(text):
            fn = m.group(1)
            if fn not in ("if", "for", "while", "switch", "catch"):
                add_sym(f"fn {fn}(...)", fn)
        for m in px["cpp_inc"].finditer(text):
            imports.append(m.group(1))
    elif ext in (".java", ".kt", ".kts", ".cs"):
        for m in px["jvm_type"].finditer(text):
            add_sym(f"{m.group(1)} {m.group(2)}", m.group(2))
        for m in px["jvm_imp"].finditer(text):
            imports.append(m.group(1))
    elif ext == ".swift":
        for m in px["swift_decl"].finditer(text):
            add_sym(f"{m.group(1)} {m.group(2)}", m.group(2))
        for m in px["swift_imp"].finditer(text):
            imports.append(m.group(1))
    elif ext == ".dart":
        for m in px["dart_decl"].finditer(text):
            add_sym(f"{m.group(1)} {m.group(2)}", m.group(2))
        for m in px["dart_imp"].finditer(text):
            imports.append(m.group(1))
    elif ext == ".zig":
        for m in px["zig_decl"].finditer(text):
            add_sym(f"pub {m.group(1)} {m.group(2)}", m.group(2))
        for m in px["zig_imp"].finditer(text):
            imports.append(m.group(1))
    elif ext in (".ex", ".exs"):
        for m in px["ex_mod"].finditer(text):
            add_sym(f"defmodule {m.group(2)}", m.group(2).split(".")[-1])
        for m in px["ex_fn"].finditer(text):
            add_sym(f"def {m.group(1)}", m.group(1))
        for m in px["ex_imp"].finditer(text):
            imports.append(m.group(1))
    else:
        for m in px["fallback"].finditer(text):
            add_sym(f"{m.group(1)} {m.group(2)}", m.group(2))

    return sigs, names, imports


def _build_repo_graph(
    target: Path,
) -> tuple[list[str], dict[str, list[str]], dict[str, dict[str, float]]]:
    """Discover source files and build directed weighted reference graph (u -> v means u imports/references v)."""
    ident_re = _polyglot_extractors()["ident"]
    raw_files = _discover_source_files(target)
    nodes: list[str] = []
    file_sigs: dict[str, list[str]] = {}
    file_pub_names: dict[str, list[str]] = {}
    file_imports: dict[str, list[str]] = {}
    file_tokens_set: dict[str, set[str]] = {}

    for rel, fp in raw_files:
        try:
            st = fp.stat()
            if st.st_size > MAP_MAX_FILE_BYTES:
                continue
            raw = fp.read_bytes()
        except OSError:
            continue
        if b"\x00" in raw[:8192]:
            continue
        text = raw.decode("utf-8", errors="ignore")
        ext = fp.suffix.lower()
        if ext == ".py":
            sigs, pub_names, imps = _extract_python_symbols(text)
        else:
            sigs, pub_names, imps = _extract_polyglot_symbols(ext, text)
        nodes.append(rel)
        file_sigs[rel] = sigs
        file_pub_names[rel] = pub_names
        file_imports[rel] = imps
        file_tokens_set[rel] = set(ident_re.findall(text))

    if not nodes:
        return [], {}, {}

    path_keys: dict[str, list[str]] = {}
    for rel in nodes:
        p = Path(rel)
        no_ext = _posix(p.with_suffix(""))
        keys = {
            rel,
            no_ext,
            no_ext.replace("/", "."),
            p.name,
            p.stem,
        }
        parts = no_ext.split("/")
        for i in range(1, len(parts)):
            sub = "/".join(parts[i:])
            keys.add(sub)
            keys.add(sub.replace("/", "."))
        if p.stem in ("index", "__init__", "mod") and len(parts) >= 2:
            parent_key = "/".join(parts[:-1])
            keys.add(parent_key)
            keys.add(parent_key.replace("/", "."))
            keys.add(parts[-2])
        for k in keys:
            if k:
                path_keys.setdefault(k, []).append(rel)

    symbol_defs: dict[str, list[str]] = {}
    for rel in nodes:
        for name in file_pub_names[rel]:
            if len(name) >= 3 and name.lower() not in MAP_STOP_SYMBOLS:
                symbol_defs.setdefault(name, []).append(rel)
    unique_symbols = {sym: defs for sym, defs in symbol_defs.items() if len(defs) <= 2}

    out_edges: dict[str, dict[str, float]] = {u: {} for u in nodes}
    for u in nodes:
        u_dir = Path(u).parent
        edges = out_edges[u]
        for imp in file_imports[u]:
            imp_clean = imp.strip().rstrip(";").strip()
            if not imp_clean:
                continue
            cand_keys: set[str] = {imp_clean, imp_clean.replace(".", "/"), imp_clean.replace("::", "/")}
            if imp_clean.startswith("."):
                resolved_rel = _posix(Path(os.path.normpath(str(u_dir / imp_clean))))
                cand_keys.add(resolved_rel)
                cand_keys.add(_posix(Path(resolved_rel).with_suffix("")))
            last_seg = re.split(r"[/.:]", imp_clean)[-1]
            if last_seg and len(last_seg) >= 3:
                cand_keys.add(last_seg)
            for ck in cand_keys:
                targets = path_keys.get(ck)
                if targets and len(targets) <= 3:
                    for v in targets:
                        if v != u:
                            edges[v] = edges.get(v, 0.0) + 2.0

        toks = file_tokens_set[u]
        for sym, defs in unique_symbols.items():
            if sym in toks:
                for v in defs:
                    if v != u:
                        edges[v] = edges.get(v, 0.0) + 1.0

    return nodes, file_sigs, out_edges


def _evaluate_map(
    target: Path,
    max_tokens: int = 1500,
    focus: list[str] | None = None,
    changed: bool = False,
    base: str | None = None,
) -> dict[str, Any]:
    target = target.resolve()
    max_tokens = max(50, int(max_tokens))
    focus_items = [_posix(f.strip()) for f in (focus or []) if f.strip()]
    if changed:
        diff_files = [
            f for f in _git_changed_files(target, base=base) if not f.startswith(".agents/")
        ]
        focus_items = _dedup(focus_items + diff_files)

    nodes, file_sigs, out_edges = _build_repo_graph(target)
    if not nodes:
        return {
            "ok": True,
            "target": str(target),
            "maxTokens": max_tokens,
            "estimatedTokens": 0,
            "totalFiles": 0,
            "includedFiles": 0,
            "focus": focus_items,
            "changedOnly": bool(changed),
            "files": [],
            "map": "",
        }

    # Personalized PageRank (15 iterations, d=0.85, 5x weight for --focus files)
    def is_focused(rel: str) -> bool:
        for pat in focus_items:
            if rel == pat or rel.endswith("/" + pat) or pat in rel or _glob_match(rel, pat):
                return True
        return False

    raw_weights = {u: (5.0 if (focus_items and is_focused(u)) else 1.0) for u in nodes}
    w_sum = sum(raw_weights.values()) or 1.0
    pers = {u: raw_weights[u] / w_sum for u in nodes}

    damping = 0.85
    rank = dict(pers)
    for _ in range(15):
        dangling = sum(rank[u] for u in nodes if not out_edges[u])
        new_rank = {v: (1.0 - damping) * pers[v] + damping * dangling * pers[v] for v in nodes}
        for u in nodes:
            edges = out_edges[u]
            if not edges:
                continue
            total_w = sum(edges.values())
            share = damping * rank[u] / total_w
            for v, w in edges.items():
                new_rank[v] += share * w
        rank = new_rank

    ranked_nodes = sorted(nodes, key=lambda u: (-rank[u], u))

    # Pack ranked files + symbol signatures into max_tokens budget
    packed_blocks: list[str] = []
    included: list[dict[str, Any]] = []
    used_bytes = 0
    max_bytes = max_tokens * 4

    for rel in ranked_nodes:
        sigs = file_sigs[rel][:25]
        header = f"{rel} (score={rank[rel]:.4f})"
        body_lines = [header] + [f"  {s}" for s in sigs]
        block = "\n".join(body_lines) + "\n"
        block_bytes = len(block.encode("utf-8"))

        if used_bytes + block_bytes <= max_bytes:
            packed_blocks.append(block)
            included.append({"path": rel, "score": round(rank[rel], 6), "symbols": sigs})
            used_bytes += block_bytes
        else:
            # Try fitting header + prefix of symbols if remaining room is meaningful
            avail = max_bytes - used_bytes
            hdr_bytes = len((header + "\n").encode("utf-8"))
            if avail >= hdr_bytes + 24 or (not included and avail >= hdr_bytes):
                fit_sigs: list[str] = []
                cur_b = hdr_bytes
                for s in sigs:
                    line_b = len(f"  {s}\n".encode("utf-8"))
                    if cur_b + line_b > avail:
                        break
                    fit_sigs.append(s)
                    cur_b += line_b
                trimmed = "\n".join([header] + [f"  {s}" for s in fit_sigs]) + "\n"
                packed_blocks.append(trimmed)
                included.append({"path": rel, "score": round(rank[rel], 6), "symbols": fit_sigs})
                used_bytes += len(trimmed.encode("utf-8"))
            break

    rendered_map = "".join(packed_blocks).rstrip("\n")
    est_tokens = _estimate_tokens(len(rendered_map.encode("utf-8")))
    return {
        "ok": True,
        "target": str(target),
        "maxTokens": max_tokens,
        "estimatedTokens": est_tokens,
        "totalFiles": len(nodes),
        "includedFiles": len(included),
        "focus": focus_items,
        "changedOnly": bool(changed),
        "files": included,
        "map": rendered_map,
    }


def cmd_map(args: argparse.Namespace) -> int:
    focus = [f.strip() for f in args.focus.split(",") if f.strip()] if args.focus else None
    payload = _evaluate_map(
        Path(args.target),
        max_tokens=args.max_tokens,
        focus=focus,
        changed=bool(getattr(args, "changed", False)),
        base=getattr(args, "base", None),
    )
    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        if payload["map"]:
            print(payload["map"])
        print(
            f"# interlinked map: {payload['includedFiles']}/{payload['totalFiles']} files "
            f"(~{payload['estimatedTokens']}/{payload['maxTokens']} tokens)"
        )
    return 0


def _is_test_file(rel_posix: str) -> bool:
    rel = _posix(rel_posix)
    p = Path(rel)
    name = p.name.lower()
    if name in ("__init__.py", "conftest.py"):
        return False
    parts_low = [pt.lower() for pt in p.parts[:-1]]
    if "tests" in parts_low or "__tests__" in parts_low or "test" in parts_low:
        return True
    stem = p.stem.lower()
    return (
        name.startswith("test_")
        or stem.endswith("_test")
        or stem.endswith("_tests")
        or ".test." in name
        or ".spec." in name
    )


def _extract_target_stem(rel_posix: str) -> str | None:
    p = Path(_posix(rel_posix))
    stem = p.stem.lower()
    for suf in (".test", ".spec"):
        if stem.endswith(suf):
            stem = stem[: -len(suf)]
    if stem.startswith("test_"):
        stem = stem[5:]
    elif stem.endswith("_test"):
        stem = stem[:-5]
    if stem in ("mod", "lib", "main", "index", "__init__"):
        if len(p.parts) >= 2 and p.parts[-2].lower() not in ("src", "app", "lib", "pkg", "."):
            stem = p.parts[-2].lower()
        else:
            return None
    return stem if len(stem) >= 2 else None


def _test_matches_stem(test_rel: str, stem: str) -> bool:
    p = Path(_posix(test_rel))
    t_stem = p.stem.lower()
    for suf in (".test", ".spec"):
        if t_stem.endswith(suf):
            t_stem = t_stem[: -len(suf)]
    if t_stem in (stem, f"test_{stem}", f"{stem}_test", f"tests_{stem}", f"{stem}_tests"):
        return True
    return (
        t_stem.startswith(f"test_{stem}_")
        or t_stem.startswith(f"{stem}_")
        or t_stem.endswith(f"_{stem}_test")
        or t_stem.endswith(f"_{stem}_tests")
    )


def _evaluate_impact(
    target: Path,
    files_override: list[str] | None = None,
    base: str | None = None,
    depth: int = 2,
) -> dict[str, Any]:
    target = target.resolve()
    depth = max(1, int(depth))
    if files_override is not None:
        target_files = sorted({_posix(f.strip()) for f in files_override if f.strip()})
    else:
        target_files = [
            f for f in _git_changed_files(target, base=base) if not f.startswith(".agents/")
        ]

    nodes, _, out_edges = _build_repo_graph(target)
    rev_edges: dict[str, set[str]] = {u: set() for u in nodes}
    for u, targets in out_edges.items():
        for v in targets:
            if u != v:
                rev_edges.setdefault(v, set()).add(u)

    target_set = set(target_files)
    direct_set: set[str] = set()
    for tf in target_files:
        for dep in rev_edges.get(tf, set()):
            if dep not in target_set:
                direct_set.add(dep)
    direct_dependents = sorted(direct_set)

    transitive_set: set[str] = set()
    frontier = set(direct_set)
    visited = target_set | direct_set
    for _ in range(2, depth + 1):
        if not frontier:
            break
        nxt_frontier: set[str] = set()
        for cur in frontier:
            for dep in rev_edges.get(cur, set()):
                if dep not in visited:
                    visited.add(dep)
                    transitive_set.add(dep)
                    nxt_frontier.add(dep)
        frontier = nxt_frontier
    transitive_dependents = sorted(transitive_set)

    cochange_partners: list[str] = []
    if target_files:
        co_res = _evaluate_cochange(target, files_override=target_files)
        if co_res.get("ok") and int(co_res.get("analyzedCommits", 0)) >= 2:
            cochange_partners = sorted(
                {
                    _posix(w["partnerFile"])
                    for w in co_res.get("warnings", [])
                    if isinstance(w, dict) and w.get("partnerFile")
                }
            )

    impacted_union = target_set | direct_set | transitive_set | set(cochange_partners)
    affected_test_set: set[str] = {f for f in impacted_union if _is_test_file(f)}

    stems = [s for s in (_extract_target_stem(tf) for tf in target_files) if s]
    if stems:
        repo_test_files = [rel for rel in nodes if _is_test_file(rel)]
        for trel in repo_test_files:
            if any(_test_matches_stem(trel, st) for st in stems):
                affected_test_set.add(trel)

    return {
        "ok": True,
        "target": str(target),
        "depth": depth,
        "base": base,
        "targetFiles": target_files,
        "directDependents": direct_dependents,
        "transitiveDependents": transitive_dependents,
        "cochangePartners": cochange_partners,
        "affectedTests": sorted(affected_test_set),
    }


def cmd_impact(args: argparse.Namespace) -> int:
    files_override = [f.strip() for f in args.files.split(",") if f.strip()] if args.files else None
    payload = _evaluate_impact(
        Path(args.target),
        files_override=files_override,
        base=args.base,
        depth=args.depth,
    )
    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        print(
            f"interlinked impact: targets={len(payload['targetFiles'])}, "
            f"direct={len(payload['directDependents'])}, "
            f"transitive={len(payload['transitiveDependents'])}, "
            f"cochange={len(payload['cochangePartners'])}, "
            f"affectedTests={len(payload['affectedTests'])}"
        )
        for dep in payload["directDependents"]:
            print(f"  [DIRECT] {dep}")
        for dep in payload["transitiveDependents"]:
            print(f"  [TRANSITIVE] {dep}")
        for cp in payload["cochangePartners"]:
            print(f"  [COCHANGE] {cp}")
        for tf in payload["affectedTests"]:
            print(f"  [TEST] {tf}")
    return 0


# ---------------------------------------------------------------------------
# 4. Dependency-Aware Task DAG (tasks)
# ---------------------------------------------------------------------------

VALID_TASK_STATUSES = ("open", "in_progress", "done", "blocked")


def _pid_is_alive(pid: int) -> bool:
    """Cross-platform process liveness check (Windows kernel32 OpenProcess+GetExitCodeProcess; POSIX os.kill(pid, 0))."""
    max_pid = 0xFFFFFFFF if os.name == "nt" else 0x7FFFFFFF
    if isinstance(pid, bool) or not isinstance(pid, int) or pid <= 0 or pid > max_pid:
        return False
    if os.name == "nt":
        try:
            import ctypes
            import ctypes.wintypes

            PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
            STILL_ACTIVE = 259
            ERROR_ACCESS_DENIED = 5
            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
            kernel32.OpenProcess.argtypes = [ctypes.wintypes.DWORD, ctypes.wintypes.BOOL, ctypes.wintypes.DWORD]
            kernel32.OpenProcess.restype = ctypes.wintypes.HANDLE
            kernel32.GetExitCodeProcess.argtypes = [ctypes.wintypes.HANDLE, ctypes.POINTER(ctypes.wintypes.DWORD)]
            kernel32.GetExitCodeProcess.restype = ctypes.wintypes.BOOL
            kernel32.CloseHandle.argtypes = [ctypes.wintypes.HANDLE]
            kernel32.CloseHandle.restype = ctypes.wintypes.BOOL

            handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
            if not handle:
                return ctypes.get_last_error() == ERROR_ACCESS_DENIED
            try:
                exit_code = ctypes.wintypes.DWORD(0)
                ok = kernel32.GetExitCodeProcess(handle, ctypes.byref(exit_code))
                return bool(ok) and exit_code.value == STILL_ACTIVE
            finally:
                kernel32.CloseHandle(handle)
        except (OSError, OverflowError, AttributeError, ValueError):
            return False
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except (OSError, OverflowError):
        return False


def _is_task_lease_stale(task: dict[str, Any]) -> bool:
    if not isinstance(task, dict) or task.get("status") != "in_progress":
        return False
    raw_pid = task.get("ownerPid")
    if raw_pid is None or isinstance(raw_pid, bool):
        return False
    try:
        pid_int = int(raw_pid)
    except (TypeError, ValueError):
        return False
    return not _pid_is_alive(pid_int)


def _tasks_path(target: Path, file_arg: str | None) -> Path:
    rel_or_abs = Path(file_arg) if file_arg else Path(TASKS_REL)
    return rel_or_abs.resolve() if rel_or_abs.is_absolute() else (target.resolve() / rel_or_abs).resolve()


def _load_tasks_doc(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {"schemaVersion": "1.0.0", "tasks": []}
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("tasks"), list):
        raise ValueError(f"Invalid task DAG schema in {path}")
    return data


def _save_tasks_doc(path: Path, doc: dict[str, Any], target: Path) -> None:
    _write_text(path, json.dumps(doc, indent=2) + "\n", _detect_newline(target), dry_run=False)


def _find_task_cycles(tasks: list[dict[str, Any]]) -> list[list[str]]:
    adj: dict[str, list[str]] = {
        str(t["id"]): [str(d) for d in t.get("depends", [])] for t in tasks if isinstance(t, dict) and "id" in t
    }
    state: dict[str, int] = {}  # 0=unvisited, 1=visiting, 2=done
    stack: list[str] = []
    cycles: list[list[str]] = []
    seen_cycles: set[tuple[str, ...]] = set()

    def dfs(u: str) -> None:
        state[u] = 1
        stack.append(u)
        for v in adj.get(u, []):
            if v not in adj:
                continue
            st = state.get(v, 0)
            if st == 1:
                idx = stack.index(v)
                cyc = stack[idx:] + [v]
                sig = tuple(sorted(set(cyc)))
                if sig not in seen_cycles:
                    seen_cycles.add(sig)
                    cycles.append(cyc)
            elif st == 0:
                dfs(v)
        stack.pop()
        state[u] = 2

    for nid in sorted(adj):
        if state.get(nid, 0) == 0:
            dfs(nid)
    return cycles


def _next_task_id(tasks: list[dict[str, Any]]) -> str:
    existing = {str(t.get("id", "")) for t in tasks}
    max_num = 0
    for tid in existing:
        m = re.fullmatch(r"T-(\d+)", tid)
        if m:
            max_num = max(max_num, int(m.group(1)))
    cand_num = max_num + 1
    while f"T-{cand_num}" in existing:
        cand_num += 1
    return f"T-{cand_num}"


def _task_sort_key(task: dict[str, Any]) -> tuple[int, str]:
    try:
        prio = int(task.get("priority", 2))
    except (TypeError, ValueError):
        prio = 2
    return (prio, str(task.get("id", "")))


def _render_task_tree(tasks: list[dict[str, Any]]) -> str:
    if not tasks:
        return "(no tasks)"
    by_id = {str(t["id"]): t for t in tasks}
    children: dict[str, list[str]] = {tid: [] for tid in by_id}
    roots: list[str] = []
    for t in sorted(tasks, key=_task_sort_key):
        tid = str(t["id"])
        deps = [d for d in t.get("depends", []) if d in by_id]
        if not deps:
            roots.append(tid)
        else:
            for d in deps:
                children[d].append(tid)

    lines: list[str] = []
    visited_global: set[str] = set()

    def walk(tid: str, prefix: str, is_last: bool, is_root: bool, path_set: set[str]) -> None:
        t = by_id[tid]
        status = t.get("status", "open")
        prio = t.get("priority", 2)
        owner = f" @{t['owner']}" if t.get("owner") else ""
        branch = "" if is_root else ("`-- " if is_last else "|-- ")
        cyc_note = " [CYCLE]" if tid in path_set else ""
        lines.append(f"{prefix}{branch}[{status}] {tid} (P{prio}){owner}: {t.get('title', '')}{cyc_note}")
        if tid in path_set:
            return
        visited_global.add(tid)
        next_prefix = "" if is_root else (prefix + ("    " if is_last else "|   "))
        kids = sorted(children.get(tid, []), key=lambda k: _task_sort_key(by_id[k]))
        for idx, kid in enumerate(kids):
            walk(kid, next_prefix, idx == len(kids) - 1, False, path_set | {tid})

    for idx, r in enumerate(roots):
        walk(r, "", idx == len(roots) - 1, True, set())
    # Render any cyclic/disconnected tasks not reachable from roots
    for tid in sorted(set(by_id) - visited_global, key=lambda k: _task_sort_key(by_id[k])):
        walk(tid, "", True, True, set())
    return "\n".join(lines)


def _evaluate_tasks_read(
    target: Path,
    file_arg: str | None = None,
    status_filter: str | None = None,
) -> dict[str, Any]:
    target = target.resolve()
    tpath = _tasks_path(target, file_arg)
    try:
        doc = _load_tasks_doc(tpath)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        return {"ok": False, "target": str(target), "file": str(tpath), "error": str(exc)}

    tasks = list(doc.get("tasks", []))
    annotated_tasks: list[dict[str, Any]] = []
    stale_leases: list[dict[str, Any]] = []
    for t in tasks:
        if not isinstance(t, dict):
            continue
        t_copy = dict(t)
        if _is_task_lease_stale(t_copy):
            t_copy["staleLease"] = True
            stale_leases.append(
                {
                    "id": str(t_copy.get("id", "")),
                    "owner": t_copy.get("owner"),
                    "ownerPid": t_copy.get("ownerPid"),
                    "files": list(t_copy.get("files") or []),
                }
            )
        else:
            t_copy.pop("staleLease", None)
        annotated_tasks.append(t_copy)

    by_id = {str(t["id"]): t for t in annotated_tasks if "id" in t}
    cycles = _find_task_cycles(annotated_tasks)
    ready = sorted(
        [
            t
            for t in annotated_tasks
            if t.get("status") == "open"
            and all(d in by_id and by_id[d].get("status") == "done" for d in t.get("depends", []))
        ],
        key=_task_sort_key,
    )
    filtered = sorted(
        [t for t in annotated_tasks if not status_filter or t.get("status") == status_filter],
        key=_task_sort_key,
    )
    counts = {st: sum(1 for t in annotated_tasks if t.get("status") == st) for st in VALID_TASK_STATUSES}
    counts["total"] = len(annotated_tasks)
    counts["ready"] = len(ready)
    counts["stale"] = len(stale_leases)
    return {
        "ok": not cycles,
        "target": str(target),
        "file": str(tpath),
        "exists": tpath.is_file(),
        "counts": counts,
        "cycles": cycles,
        "staleLeases": stale_leases,
        "ready": ready,
        "tasks": filtered,
        "tree": _render_task_tree(annotated_tasks),
    }


def cmd_tasks(args: argparse.Namespace) -> int:
    raw_target = getattr(args, "target", None)
    if not raw_target:
        raise SystemExit("Error: --target is required for 'tasks'")
    target = Path(raw_target).resolve()
    file_arg = getattr(args, "file", None) or TASKS_REL
    tpath = _tasks_path(target, file_arg)
    action = args.action
    as_json = bool(getattr(args, "json", False))
    utc_now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    def emit(payload: dict[str, Any], text_lines: list[str], exit_code: int = 0) -> int:
        if as_json:
            print(json.dumps(payload, indent=2))
        else:
            for ln in text_lines:
                print(ln)
        return exit_code

    if action == "init":
        created = False
        if not tpath.is_file():
            _save_tasks_doc(tpath, {"schemaVersion": "1.0.0", "tasks": []}, target)
            created = True
        return emit(
            {"ok": True, "action": "init", "file": str(tpath), "created": created},
            [f"interlinked tasks init: {'created' if created else 'exists'} {tpath}"],
        )

    if action == "add":
        try:
            doc = _load_tasks_doc(tpath)
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            return emit({"ok": False, "error": str(exc)}, [f"[ERR] {exc}"], 1)
        tasks = list(doc["tasks"])
        by_id = {str(t["id"]): t for t in tasks}
        tid = (args.id or "").strip() or _next_task_id(tasks)
        if tid in by_id:
            msg = f"Task ID already exists: {tid}"
            return emit({"ok": False, "error": msg}, [f"[ERR] {msg}"], 1)

        depends = _dedup([d.strip() for d in (args.depends or "").split(",") if d.strip()])
        if tid in depends:
            msg = f"Self-dependency is not allowed: {tid}"
            return emit({"ok": False, "error": msg}, [f"[ERR] {msg}"], 1)
        missing_deps = [d for d in depends if d not in by_id]
        if missing_deps:
            msg = f"Unknown dependency ID(s): {', '.join(missing_deps)}"
            return emit({"ok": False, "error": msg}, [f"[ERR] {msg}"], 1)

        new_task: dict[str, Any] = {
            "id": tid,
            "title": args.title,
            "status": "open",
            "priority": int(args.priority),
            "depends": depends,
            "spec": args.spec,
            "owner": None,
            "evidence": None,
            "blockReason": None,
            "createdAt": utc_now,
            "updatedAt": utc_now,
            "completedAt": None,
        }
        candidate_tasks = tasks + [new_task]
        cycles = _find_task_cycles(candidate_tasks)
        if cycles:
            msg = f"Dependency cycle detected: {' -> '.join(cycles[0])}"
            return emit({"ok": False, "error": msg, "cycles": cycles}, [f"[ERR] {msg}"], 1)

        doc["tasks"] = candidate_tasks
        _save_tasks_doc(tpath, doc, target)
        return emit(
            {"ok": True, "action": "add", "task": new_task, "file": str(tpath)},
            [f"[ADD] {tid} (P{new_task['priority']}): {new_task['title']}"],
        )

    if action == "ready":
        payload = _evaluate_tasks_read(target, file_arg=file_arg)
        if not payload.get("ok", False) and "error" in payload:
            return emit(payload, [f"[ERR] {payload['error']}"], 1)
        lines = [
            f"[READY] {t['id']} (P{t['priority']}): {t['title']}" for t in payload["ready"]
        ]
        for st in payload.get("staleLeases", []):
            lines.append(
                f"[STALE] {st['id']} (owner={st.get('owner')}, dead pid={st.get('ownerPid')}): "
                "orphaned lease reclaimable via tasks claim"
            )
        for cyc in payload["cycles"]:
            lines.append(f"[CYCLE] {' -> '.join(cyc)}")
        lines.append(
            f"interlinked tasks ready: {len(payload['ready'])} ready, "
            f"{len(payload.get('staleLeases', []))} stale, {len(payload['cycles'])} cycle(s)"
        )
        return emit(payload, lines, 0 if not payload["cycles"] else 1)

    if action == "claim":
        try:
            doc = _load_tasks_doc(tpath)
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            return emit({"ok": False, "error": str(exc)}, [f"[ERR] {exc}"], 1)
        by_id = {str(t["id"]): t for t in doc["tasks"]}
        task = by_id.get(args.id)
        if task is None:
            msg = f"Task not found: {args.id}"
            return emit({"ok": False, "error": msg}, [f"[ERR] {msg}"], 1)
        unmet = [d for d in task.get("depends", []) if d not in by_id or by_id[d].get("status") != "done"]
        if unmet and not args.force:
            msg = f"Task {args.id} has unmet dependencies: {', '.join(unmet)}"
            return emit({"ok": False, "error": msg, "unmetDependencies": unmet}, [f"[ERR] {msg}"], 1)

        raw_owner_pid = getattr(args, "owner_pid", None)
        max_pid = 0xFFFFFFFF if os.name == "nt" else 0x7FFFFFFF
        if raw_owner_pid is not None and (raw_owner_pid <= 0 or raw_owner_pid > max_pid):
            msg = f"--owner-pid must be between 1 and {max_pid}, got {raw_owner_pid}"
            return emit({"ok": False, "error": msg}, [f"[ERR] {msg}"], 1)

        raw_claim_files = getattr(args, "files", None)
        if raw_claim_files is not None:
            claim_files = _dedup([_posix(f.strip()) for f in raw_claim_files.split(",") if f.strip()])
        else:
            claim_files = [_posix(str(f).strip()) for f in (task.get("files") or []) if str(f).strip()]

        reclaimed_leases: list[dict[str, Any]] = []
        if _is_task_lease_stale(task):
            reclaimed_leases.append(
                {
                    "taskId": str(task["id"]),
                    "previousOwner": task.get("owner"),
                    "deadPid": task.get("ownerPid"),
                    "releasedFiles": list(task.get("files") or []),
                }
            )

        if claim_files and not args.force:
            for other in doc["tasks"]:
                if not isinstance(other, dict):
                    continue
                oid = str(other.get("id", ""))
                if oid == str(task["id"]) or other.get("status") != "in_progress":
                    continue
                other_files = [_posix(str(g).strip()) for g in (other.get("files") or []) if str(g).strip()]
                if not other_files:
                    continue
                overlap_hit: tuple[str, str] | None = None
                for g1 in claim_files:
                    for g2 in other_files:
                        if _globs_overlap(target, g1, g2):
                            overlap_hit = (g1, g2)
                            break
                    if overlap_hit is not None:
                        break
                if overlap_hit is not None:
                    if _is_task_lease_stale(other):
                        o_owner = other.get("owner") or "unknown"
                        dead_pid = other.get("ownerPid")
                        other["files"] = []
                        other["staleLease"] = True
                        other["leaseReleasedReason"] = (
                            f"Orphaned ownerPid={dead_pid} (owner='{o_owner}') is not alive; "
                            f"lease reclaimed by {task['id']} (owner='{args.owner}')"
                        )
                        other["updatedAt"] = utc_now
                        reclaimed_leases.append(
                            {
                                "taskId": oid,
                                "previousOwner": o_owner,
                                "deadPid": dead_pid,
                                "releasedFiles": other_files,
                            }
                        )
                    else:
                        g1, g2 = overlap_hit
                        o_owner = other.get("owner") or "unknown"
                        msg = (
                            f"File lease collision claiming {task['id']}: glob '{g1}' overlaps active "
                            f"in_progress task {oid} (owner='{o_owner}', glob='{g2}')"
                        )
                        return emit(
                            {
                                "ok": False,
                                "error": msg,
                                "conflict": {
                                    "taskId": oid,
                                    "owner": o_owner,
                                    "requestedGlob": g1,
                                    "existingGlob": g2,
                                },
                            },
                            [f"[ERR] {msg}"],
                            1,
                        )

        task["status"] = "in_progress"
        task["owner"] = args.owner
        if raw_owner_pid is not None:
            task["ownerPid"] = int(raw_owner_pid)
        else:
            task.pop("ownerPid", None)
        task.pop("staleLease", None)
        task.pop("leaseReleasedReason", None)
        if raw_claim_files is not None or "files" in task:
            task["files"] = claim_files
        task["updatedAt"] = utc_now
        _save_tasks_doc(tpath, doc, target)
        lease_note = f", files={','.join(claim_files)}" if claim_files else ""
        pid_note = f", pid={task['ownerPid']}" if task.get("ownerPid") is not None else ""
        out_lines = [
            f"[RECLAIM] Released stale lease from {rl['taskId']} (owner={rl['previousOwner']}, dead pid={rl['deadPid']})"
            for rl in reclaimed_leases
        ]
        out_lines.append(f"[CLAIM] {task['id']} -> in_progress (owner={task['owner']}{pid_note}{lease_note})")
        return emit(
            {"ok": True, "action": "claim", "task": task, "reclaimedLeases": reclaimed_leases},
            out_lines,
        )

    if action == "done":
        try:
            doc = _load_tasks_doc(tpath)
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            return emit({"ok": False, "error": str(exc)}, [f"[ERR] {exc}"], 1)
        by_id = {str(t["id"]): t for t in doc["tasks"]}
        task = by_id.get(args.id)
        if task is None:
            msg = f"Task not found: {args.id}"
            return emit({"ok": False, "error": msg}, [f"[ERR] {msg}"], 1)
        task["status"] = "done"
        task.pop("staleLease", None)
        task.pop("leaseReleasedReason", None)
        if args.evidence is not None:
            task["evidence"] = args.evidence
        task["completedAt"] = utc_now
        task["updatedAt"] = utc_now
        _save_tasks_doc(tpath, doc, target)
        return emit(
            {"ok": True, "action": "done", "task": task},
            [f"[DONE] {task['id']}: {task['title']}"],
        )

    if action == "block":
        try:
            doc = _load_tasks_doc(tpath)
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            return emit({"ok": False, "error": str(exc)}, [f"[ERR] {exc}"], 1)
        by_id = {str(t["id"]): t for t in doc["tasks"]}
        task = by_id.get(args.id)
        if task is None:
            msg = f"Task not found: {args.id}"
            return emit({"ok": False, "error": msg}, [f"[ERR] {msg}"], 1)
        task["status"] = "blocked"
        task["blockReason"] = args.reason
        task["updatedAt"] = utc_now
        _save_tasks_doc(tpath, doc, target)
        return emit(
            {"ok": True, "action": "block", "task": task},
            [f"[BLOCK] {task['id']}: {task['blockReason']}"],
        )

    if action == "list":
        payload = _evaluate_tasks_read(target, file_arg=file_arg, status_filter=getattr(args, "status", None))
        if not payload.get("ok", False) and "error" in payload:
            return emit(payload, [f"[ERR] {payload['error']}"], 1)
        lines = [
            f"[{t['status']}] {t['id']} (P{t['priority']}): {t['title']}"
            + (f" (deps: {', '.join(t['depends'])})" if t.get("depends") else "")
            + (f" [STALE LEASE pid={t.get('ownerPid')}]" if t.get("staleLease") else "")
            for t in payload["tasks"]
        ]
        if not lines:
            lines.append("(no matching tasks)")
        return emit(payload, lines, 0 if not payload["cycles"] else 1)

    if action == "tree":
        payload = _evaluate_tasks_read(target, file_arg=file_arg)
        if not payload.get("ok", False) and "error" in payload:
            return emit(payload, [f"[ERR] {payload['error']}"], 1)
        return emit(payload, [payload["tree"]], 0 if not payload["cycles"] else 1)

    raise SystemExit(f"Error: unknown tasks action '{action}'")


# ---------------------------------------------------------------------------
# 5. Unified Harness Health Dashboard (doctor)
# ---------------------------------------------------------------------------


def _score_to_grade(score: int) -> str:
    if score >= 90:
        return "A"
    if score >= 80:
        return "B"
    if score >= 70:
        return "C"
    if score >= 60:
        return "D"
    return "F"


def _evaluate_doctor(
    target: Path,
    config_arg: str | None = None,
    check_update: bool = False,
    kit_root: Path | None = None,
    strict: bool = False,
) -> dict[str, Any]:
    target = target.resolve()
    check_res = _evaluate_check(target)
    verify_res = _evaluate_verify(target, config_arg=config_arg)
    budget_res = _evaluate_budget(target)
    scan_res = _evaluate_scan_skills(target, kit_root=kit_root)

    # Extra config/regex errors from verify not already in check_res["errors"]
    check_err_set = set(check_res["errors"])
    verify_only_errors = [e for e in verify_res["errors"] if e not in check_err_set]

    # Run guard ONLY if inside git repo AND (has staged files OR posture is locked)
    posture = _load_posture(target)
    in_git = False
    has_staged = False
    chk = _git(target, "rev-parse", "--is-inside-work-tree")
    if chk and chk.returncode == 0:
        in_git = True
        diff_res = _git(target, "diff", "--cached", "--name-only", "--diff-filter=ACMR")
        if diff_res and diff_res.returncode == 0:
            has_staged = any(ln.strip() for ln in diff_res.stdout.splitlines())

    if in_git and (has_staged or posture == "locked"):
        guard_res = _evaluate_guard(target, staged=True)
        guard_res["skipped"] = False
    else:
        guard_res = {
            "ok": True,
            "target": str(target),
            "posture": posture,
            "scannedFiles": 0,
            "violations": [],
            "skipped": True,
            "reason": "not a git repository" if not in_git else "no staged changes",
        }

    update_res: dict[str, Any] | None = None
    if check_update:
        update_res = _evaluate_check_update(target, kit_root=kit_root)

    # Transparent 0-100 scoring model
    deductions: list[dict[str, Any]] = []
    score = 100

    n_check_err = len(check_res["errors"]) + len(verify_only_errors)
    if n_check_err:
        pts = 20 * n_check_err
        score -= pts
        deductions.append({"category": "check-errors", "count": n_check_err, "points": -pts})

    n_threats = len(scan_res["findings"])
    if n_threats:
        pts = 15 * n_threats
        score -= pts
        deductions.append({"category": "skill-security-threats", "count": n_threats, "points": -pts})

    n_fitness = len(verify_res["fitnessViolations"])
    if n_fitness:
        pts = 10 * n_fitness
        score -= pts
        deductions.append({"category": "fitness-violations", "count": n_fitness, "points": -pts})

    n_guard = len(guard_res["violations"])
    if n_guard:
        pts = 10 * n_guard
        score -= pts
        deductions.append({"category": "guard-violations", "count": n_guard, "points": -pts})

    n_warnings = len(budget_res["warnings"]) + len(check_res["warnings"])
    if n_warnings:
        pts = 5 * n_warnings
        score -= pts
        deductions.append({"category": "warnings", "count": n_warnings, "points": -pts})

    score = max(0, min(100, score))
    grade = _score_to_grade(score)

    remediations: list[dict[str, Any]] = []
    for f in scan_res["findings"]:
        remediations.append(
            {
                "priority": 1,
                "category": "security",
                "action": f"Remove {f['rule']} ({f['severity']}) in {f['file']}:{f['line']}: {f['message']}",
            }
        )
    for err in check_res["errors"] + verify_only_errors:
        remediations.append({"priority": 2, "category": "check", "action": err})
    for gv in guard_res["violations"]:
        remediations.append({"priority": 2, "category": "guard", "action": gv["message"]})
    for fv in verify_res["fitnessViolations"]:
        remediations.append({"priority": 3, "category": "fitness", "action": fv["message"]})
    for bw in budget_res["warnings"]:
        remediations.append({"priority": 4, "category": "budget", "action": bw})
    for cw in check_res["warnings"]:
        remediations.append({"priority": 4, "category": "hygiene", "action": cw})
    if update_res and update_res.get("updateAvailable"):
        remediations.append(
            {
                "priority": 5,
                "category": "update",
                "action": f"Upgrade interlinked {update_res.get('installedVersion')} -> {update_res.get('upstreamVersion')}",
            }
        )

    has_critical = bool(n_check_err or n_threats or n_fitness or n_guard)
    ok = (not has_critical) and (not strict or score == 100)
    return {
        "ok": ok,
        "target": str(target),
        "score": score,
        "grade": grade,
        "strict": strict,
        "deductions": deductions,
        "remediations": remediations,
        "sensors": {
            "check": check_res,
            "verify": {
                "ok": verify_res["ok"],
                "config": verify_res["config"],
                "fitnessViolations": verify_res["fitnessViolations"],
                "scannedFiles": verify_res["stats"]["scannedFiles"],
            },
            "budget": budget_res,
            "scanSkills": scan_res,
            "guard": guard_res,
            "checkUpdate": update_res,
        },
    }


def cmd_doctor(args: argparse.Namespace) -> int:
    kit_root = Path(args.kit_root).resolve() if args.kit_root else None
    payload = _evaluate_doctor(
        Path(args.target),
        config_arg=args.config,
        check_update=args.check_update,
        kit_root=kit_root,
        strict=args.strict,
    )
    ok = bool(payload["ok"])
    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        print(
            f"interlinked doctor {'PASS' if ok else 'FAIL'} — "
            f"Score: {payload['score']}/100 (Grade {payload['grade']})"
        )
        for rem in payload["remediations"]:
            print(f"  [P{rem['priority']}:{rem['category']}] {rem['action']}")
    return 0 if ok else 1


# ---------------------------------------------------------------------------
# 6. Zero-Token Repo Auto-Inspector (inspect) & SHA-Pinned CI Generator (emit-ci)
# ---------------------------------------------------------------------------

INSPECT_SOURCE_EXTS = MAP_SOURCE_EXTS | {
    ".mts", ".cts", ".wgsl", ".slang", ".hlsl", ".cu", ".glsl", ".sql", ".sh", ".ps1",
}
INSPECT_SKIP_DIRS = SKIP_WALK_DIRS | {
    ".agents", "vendor", ".next", ".nuxt", ".turbo", "coverage", "out", "bin", "obj", ".gradle", ".idea", ".vscode",
}
CURSOR_IGNORE_CANDIDATES = (
    "target", "node_modules", "dist", "build", "vendor", ".next", ".nuxt", ".turbo", ".venv", "venv", "coverage", "out", "bin", "obj",
)
EXT_TO_PACK_ID = {
    ".rs": "rust",
    ".ts": "typescript-node",
    ".tsx": "typescript-node",
    ".mts": "typescript-node",
    ".cts": "typescript-node",
    ".js": "typescript-node",
    ".jsx": "typescript-node",
    ".mjs": "typescript-node",
    ".cjs": "typescript-node",
    ".py": "python",
    ".go": "go",
    ".c": "c-cpp",
    ".h": "c-cpp",
    ".cpp": "c-cpp",
    ".cc": "c-cpp",
    ".cxx": "c-cpp",
    ".hpp": "c-cpp",
    ".hh": "c-cpp",
    ".wgsl": "gpu-shaders",
    ".slang": "gpu-shaders",
    ".hlsl": "gpu-shaders",
    ".cu": "gpu-shaders",
    ".glsl": "gpu-shaders",
    ".zig": "zig",
    ".cs": "csharp-dotnet",
    ".java": "java-kotlin-jvm",
    ".kt": "java-kotlin-jvm",
    ".kts": "java-kotlin-jvm",
    ".sql": "sql",
    ".swift": "swift-apple",
    ".dart": "dart-flutter",
    ".ex": "elixir-beam",
    ".exs": "elixir-beam",
}
INSPECT_MANIFEST_NAMES = {
    "cargo.toml", "package.json", "pyproject.toml", "requirements.txt", "go.mod",
    "cmakelists.txt", "build.zig.zon", "pubspec.yaml", "mix.exs", "pom.xml",
    "build.gradle", "build.gradle.kts", "package.swift",
}


@functools.lru_cache(maxsize=1)
def _inspect_signal_patterns() -> tuple[tuple[re.Pattern[str], tuple[str, ...]], ...]:
    return (
        (re.compile(r"(?<![a-z0-9])(?:wgpu|vulkan|ash|metal|webgl|cuda|opencl|simd)(?![a-z0-9])", re.I), ("systems-and-hardware",)),
        (re.compile(r"(?<![a-z0-9])(?:tokio|libp2p|grpc|tonic|ws|websocket|quinn|quic|hyper)(?![a-z0-9])", re.I), ("networking-and-transport",)),
        (re.compile(r"(?<![a-z0-9])(?:sha2|ed25519|subtle|ring|rustls|crypto|cryptography|blake3|hmac|aead|chacha20|x25519)(?![a-z0-9])", re.I), ("crypto-and-protocols",)),
        (re.compile(r"(?<![a-z0-9])(?:react|next|vite|svelte|vue|tailwind|tailwindcss|astro|nuxt|remix)(?![a-z0-9])", re.I), ("web-engineering", "ui-engineering")),
        (re.compile(r"(?<![a-z0-9])(?:prisma|sqlalchemy|sqlx|diesel|alembic|drizzle|typeorm|flyway|psycopg|rusqlite)(?![a-z0-9])", re.I), ("data-and-storage", "data-migrations")),
        (re.compile(r"(?<![a-z0-9])(?:pulumi|helm|terraform|opentofu)(?![a-z0-9])", re.I), ("cloud-iac-and-finops",)),
        (re.compile(r"(?<![a-z0-9])(?:opentelemetry|prometheus|sentry|datadog)(?![a-z0-9])", re.I), ("observability",)),
        (re.compile(r"(?<![a-z0-9])(?:mcp|modelcontextprotocol|openai|anthropic|transformers|safetensors|onnx|langchain)(?![a-z0-9])", re.I), ("ai-and-agent-systems",)),
        (re.compile(r"(?<![a-z0-9])(?:nom|pest|tree-sitter|antlr|llvm|chumsky|winnow|lalrpop|z3)(?![a-z0-9])", re.I), ("parsers-compilers-and-provers",)),
    )


def _read_bounded_text(path: Path, max_bytes: int = 65536) -> str:
    try:
        with path.open("rb") as fh:
            raw = fh.read(max_bytes)
    except OSError:
        return ""
    if b"\x00" in raw[:4096]:
        return ""
    return raw.decode("utf-8", errors="ignore")


def _discover_inspect_paths(target: Path, max_depth: int = 4, cap: int = 4000) -> tuple[list[str], list[str]]:
    """Fast bounded walk returning (repo_rel_files, repo_rel_dirs)."""
    files_out: list[str] = []
    dirs_out: list[str] = []
    chk = None
    if (target / ".git").exists():
        chk = _git(target, "ls-files", "--cached", "--others", "--exclude-standard", timeout=5)
    if chk and chk.returncode == 0:
        lines = [ln.strip() for ln in chk.stdout.splitlines() if ln.strip()]
        if lines:
            seen_dirs: set[str] = set()
            for raw in sorted(set(lines)):
                rel = _posix(raw)
                if rel.startswith(".agents/") or any(pt in INSPECT_SKIP_DIRS for pt in Path(rel).parts[:-1]):
                    continue
                files_out.append(rel)
                parent = Path(rel).parent
                while str(parent) not in ("", "."):
                    p_str = _posix(parent)
                    if p_str in seen_dirs:
                        break
                    seen_dirs.add(p_str)
                    dirs_out.append(p_str)
                    parent = parent.parent
                if len(files_out) >= cap:
                    break
            return files_out, sorted(dirs_out)

    base_parts = len(target.parts)
    for root, dirs, files in os.walk(target):
        root_p = Path(root)
        depth = len(root_p.parts) - base_parts
        dirs[:] = sorted(d for d in dirs if d not in INSPECT_SKIP_DIRS)
        for d in dirs:
            drel = _posix((root_p / d).relative_to(target))
            dirs_out.append(drel)
        for fn in sorted(files):
            frel = _posix((root_p / fn).relative_to(target))
            files_out.append(frel)
            if len(files_out) >= cap:
                return files_out, dirs_out
        if depth >= max_depth:
            dirs[:] = []
    return files_out, dirs_out


def _parse_make_targets(text: str) -> set[str]:
    targets: set[str] = set()
    for ln in text.splitlines():
        m = re.match(r"^([a-zA-Z][a-zA-Z0-9_-]*)\s*:(?!=)", ln)
        if m:
            targets.add(m.group(1))
    return targets


def _toml_section_has_entries(toml_text: str, section_header: str) -> tuple[bool, bool]:
    """Return (section_found, has_key_value_entry) for a TOML [section]."""
    found = False
    in_sec = False
    for raw_ln in toml_text.splitlines():
        ln = raw_ln.split("#", 1)[0].strip()
        if not ln:
            continue
        if ln.startswith("[") and ln.endswith("]"):
            hdr = ln[1:-1].strip()
            in_sec = hdr == section_header
            if in_sec:
                found = True
            continue
        if in_sec and "=" in ln:
            return True, True
    return found, False


def _evaluate_inspect(
    target: Path,
    kit_root: Path,
    defaults_path: Path | None = None,
) -> dict[str, Any]:
    target = target.resolve()
    kit_root = kit_root.resolve()
    manifest = _load_manifest(kit_root)

    # 1. Personal defaults (--defaults or ~/.interlinked.json)
    user_defaults: dict[str, Any] = {}
    defaults_source: str | None = None
    if defaults_path is not None:
        dp = defaults_path.resolve()
        if not dp.is_file():
            raise SystemExit(f"Error: defaults file not found: {dp}")
        try:
            loaded_def = json.loads(dp.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise SystemExit(f"Error: invalid JSON in defaults file {dp}: {exc}")
        if isinstance(loaded_def, dict):
            user_defaults = loaded_def
            defaults_source = str(dp)
    else:
        home_def = Path.home() / ".interlinked.json"
        if home_def.is_file():
            try:
                loaded_def = json.loads(home_def.read_text(encoding="utf-8"))
                if isinstance(loaded_def, dict):
                    user_defaults = loaded_def
                    defaults_source = str(home_def)
            except (OSError, json.JSONDecodeError):
                pass

    # 2. Fast file & manifest discovery
    all_files, all_dirs = _discover_inspect_paths(target)
    all_files_set = set(all_files)
    file_names_set = {Path(f).name for f in all_files}
    dir_names_set = {Path(d).name for d in all_dirs}
    source_files = [f for f in all_files if Path(f).suffix.lower() in INSPECT_SOURCE_EXTS]
    source_count = len(source_files)

    cargo_text = _read_bounded_text(target / "Cargo.toml") if (target / "Cargo.toml").is_file() else ""
    pkg_json_text = _read_bounded_text(target / "package.json") if (target / "package.json").is_file() else ""
    pkg_json: dict[str, Any] = {}
    if pkg_json_text:
        try:
            parsed_pj = json.loads(pkg_json_text)
            if isinstance(parsed_pj, dict):
                pkg_json = parsed_pj
        except json.JSONDecodeError:
            pass
    pyproject_text = _read_bounded_text(target / "pyproject.toml") if (target / "pyproject.toml").is_file() else ""
    req_txt = _read_bounded_text(target / "requirements.txt") if (target / "requirements.txt").is_file() else ""
    gomod_text = _read_bounded_text(target / "go.mod") if (target / "go.mod").is_file() else ""
    makefile_text = _read_bounded_text(target / "Makefile") if (target / "Makefile").is_file() else ""
    justfile_text = _read_bounded_text(target / "justfile") if (target / "justfile").is_file() else ""

    # 3. Classify topology
    is_umbrella = (target / ".github" / ".git").exists() and not (target / ".git").exists()
    has_workspace = (
        (target / "pnpm-workspace.yaml").is_file()
        or (target / "nx.json").is_file()
        or (target / "turbo.json").is_file()
        or (target / "go.work").is_file()
        or (target / "lerna.json").is_file()
        or bool(pkg_json.get("workspaces"))
        or bool(re.search(r"(?m)^\s*\[workspace\]\s*$", cargo_text))
    )
    if is_umbrella:
        topology = "multi-repo-umbrella"
    elif has_workspace or source_count > 50:
        topology = "monorepo-or-brownfield"
    elif source_count <= 2:
        topology = "greenfield"
    else:
        topology = "standard"

    # 4. Match stack packs
    valid_pack_ids = [p["id"] for p in manifest.get("packs", [])]
    pack_name_by_id = {p["id"]: p.get("name", p["id"]) for p in manifest.get("packs", [])}
    matched_packs: list[str] = []

    for pentry in manifest.get("packs", []):
        pid = pentry["id"]
        hit = False
        for dpat in pentry.get("detectFiles", []):
            dp = _posix(dpat)
            if "/" not in dp and not _has_glob_meta(dp):
                if (target / dp).exists() or dp in file_names_set:
                    hit = True
                    break
            elif "/" not in dp:
                if any(fnmatch.fnmatch(nm, dp) for nm in file_names_set | dir_names_set):
                    hit = True
                    break
            else:
                if any(_glob_match(f, dp) for f in all_files):
                    hit = True
                    break
        if hit:
            matched_packs.append(pid)

    seen_exts = {Path(f).suffix.lower() for f in source_files}
    for ext in sorted(seen_exts):
        mapped = EXT_TO_PACK_ID.get(ext)
        if mapped and mapped in valid_pack_ids and mapped not in matched_packs:
            matched_packs.append(mapped)

    # 5. Auto-recommend domains + best-matching preset
    valid_domain_ids = {d["id"] for d in manifest.get("domains", [])}
    rec_domains: list[str] = []
    if all_files or matched_packs:
        for base_d in ("testing-architecture", "architecture-health"):
            if base_d in valid_domain_ids:
                rec_domains.append(base_d)

    for user_d in user_defaults.get("defaultDomains", []):
        if isinstance(user_d, str) and user_d in valid_domain_ids:
            rec_domains.append(user_d)

    # Collect manifest texts (root + up to 12 workspace manifests)
    manifest_blobs: list[str] = [cargo_text, pkg_json_text, pyproject_text, req_txt, gomod_text]
    extra_manifests = 0
    for frel in all_files:
        if extra_manifests >= 12:
            break
        if "/" in frel and Path(frel).name.lower() in INSPECT_MANIFEST_NAMES:
            manifest_blobs.append(_read_bounded_text(target / frel, 32768))
            extra_manifests += 1
    combined_manifests = "\n".join(b for b in manifest_blobs if b)

    if seen_exts & {".wgsl", ".glsl", ".slang", ".hlsl", ".cu"}:
        rec_domains.append("systems-and-hardware")
    if seen_exts & {".tf", ".tfvars"} or any(Path(f).name == "Chart.yaml" for f in all_files):
        rec_domains.append("cloud-iac-and-finops")
    if any(
        Path(f).name in ("Dockerfile", "Containerfile", "docker-compose.yml", "compose.yaml")
        or f.startswith(".github/workflows/")
        for f in all_files
    ):
        rec_domains.append("devops-release")
    if any("migrations" in Path(f).parts for f in all_files):
        rec_domains.extend(["data-and-storage", "data-migrations"])

    for sig_re, dom_tuple in _inspect_signal_patterns():
        if sig_re.search(combined_manifests):
            rec_domains.extend(dom_tuple)

    rec_domains = [d for d in _dedup(rec_domains) if d in valid_domain_ids]
    rec_set = set(rec_domains)
    base_domain_set = {"testing-architecture", "architecture-health"}

    best_preset: str | None = None
    best_score = 0.0
    best_spec_hits = 0
    for preset_id, pinfo in manifest.get("presets", {}).items():
        p_set = set(pinfo.get("domains", []))
        if not p_set:
            continue
        shared = rec_set & p_set
        spec_hits = len(shared - base_domain_set)
        if spec_hits < 1:
            continue
        dice = (2.0 * len(shared)) / (len(rec_set) + len(p_set))
        if dice >= 0.6 and (dice > best_score or (dice == best_score and spec_hits > best_spec_hits)):
            best_score = dice
            best_spec_hits = spec_hits
            best_preset = preset_id

    # 6. Extract candidate commands & special traits
    commands: dict[str, str] = {}
    if pkg_json:
        pm = "npm"
        pm_field = str(pkg_json.get("packageManager", "")).lower()
        if (target / "pnpm-lock.yaml").is_file() or (target / "pnpm-workspace.yaml").is_file() or pm_field.startswith("pnpm"):
            pm = "pnpm"
        elif (target / "yarn.lock").is_file() or pm_field.startswith("yarn"):
            pm = "yarn"
        elif (target / "bun.lockb").is_file() or (target / "bun.lock").is_file() or pm_field.startswith("bun"):
            pm = "bun"
        run_pfx = "npm run" if pm == "npm" else pm
        scripts = pkg_json.get("scripts") if isinstance(pkg_json.get("scripts"), dict) else {}
        commands["CMD_INSTALL"] = f"{pm} install"
        if "dev" in scripts:
            commands["CMD_DEV"] = f"{run_pfx} dev"
        elif "start" in scripts:
            commands["CMD_DEV"] = f"{run_pfx} start"
        if "test" in scripts:
            commands["CMD_TEST"] = "npm test" if pm == "npm" else f"{pm} test"
        if "lint" in scripts:
            commands["CMD_LINT"] = f"{run_pfx} lint"
        elif "check" in scripts:
            commands["CMD_LINT"] = f"{run_pfx} check"
        if "typecheck" in scripts:
            commands["CMD_TYPECHECK"] = f"{run_pfx} typecheck"
        elif "type-check" in scripts:
            commands["CMD_TYPECHECK"] = f"{run_pfx} type-check"
        elif (target / "tsconfig.json").is_file():
            commands["CMD_TYPECHECK"] = "npx tsc --noEmit" if pm == "npm" else f"{pm} tsc --noEmit"
        if "build" in scripts:
            commands["CMD_BUILD"] = f"{run_pfx} build"

    if cargo_text:
        commands.setdefault("CMD_INSTALL", "cargo fetch")
        commands.setdefault("CMD_DEV", "cargo check")
        commands.setdefault("CMD_TEST_SINGLE", "cargo test <test_name> -- --nocapture")
        commands.setdefault(
            "CMD_TEST_AFFECTED",
            "cargo test -p <crate_name>" if "[workspace]" in cargo_text else "cargo test --lib",
        )
        commands.setdefault("CMD_TEST", "cargo test --all-targets")
        commands.setdefault("CMD_LINT", "cargo clippy --all-targets -- -D warnings")
        commands.setdefault("CMD_TYPECHECK", "cargo check --all-targets")
        commands.setdefault("CMD_BUILD", "cargo build --release")

    if pyproject_text or req_txt or ("python" in matched_packs and not commands):
        use_uv = (target / "uv.lock").is_file() or "[tool.uv" in pyproject_text
        use_poetry = (target / "poetry.lock").is_file() or "[tool.poetry" in pyproject_text
        runner = "uv run " if use_uv else ("poetry run " if use_poetry else "")
        py_meta = (pyproject_text + "\n" + req_txt).lower()
        has_pytest = "pytest" in py_meta
        has_ruff = "ruff" in py_meta
        has_pyright = "pyright" in py_meta
        has_mypy = "mypy" in py_meta
        commands.setdefault(
            "CMD_INSTALL",
            "uv sync"
            if use_uv
            else ("poetry install" if use_poetry else ("pip install -e ." if pyproject_text else "pip install -r requirements.txt")),
        )
        commands.setdefault(
            "CMD_TEST_SINGLE",
            f"{runner}pytest <path/to/test_file.py> -k <test_name> -v"
            if has_pytest
            else f"{runner}python -m unittest <module.TestCase.test_name>",
        )
        commands.setdefault(
            "CMD_TEST_AFFECTED",
            f"{runner}pytest <path/to/tests/> -v"
            if has_pytest
            else f"{runner}python -m unittest discover -s tests",
        )
        commands.setdefault(
            "CMD_TEST",
            f"{runner}pytest" if has_pytest else f"{runner}python -m unittest discover -s tests -v",
        )
        if has_ruff:
            commands.setdefault("CMD_LINT", f"{runner}ruff check .")
        if has_pyright:
            commands.setdefault("CMD_TYPECHECK", f"{runner}pyright")
        elif has_mypy:
            commands.setdefault("CMD_TYPECHECK", f"{runner}mypy .")
        if "[build-system]" in pyproject_text:
            commands.setdefault("CMD_BUILD", "uv build" if use_uv else f"{runner}python -m build")

    if gomod_text:
        commands.setdefault("CMD_INSTALL", "go mod download")
        commands.setdefault("CMD_DEV", "go run ./...")
        commands.setdefault("CMD_TEST_SINGLE", "go test -race -v -run <TestName> ./<pkg>")
        commands.setdefault("CMD_TEST_AFFECTED", "go test -race ./<pkg>/...")
        commands.setdefault("CMD_TEST", "go test -race ./...")
        commands.setdefault("CMD_LINT", "go vet ./...")
        commands.setdefault("CMD_TYPECHECK", "go build ./...")
        commands.setdefault("CMD_BUILD", "go build ./...")

    for runner_cmd, mk_text in (("just", justfile_text), ("make", makefile_text)):
        if not mk_text:
            continue
        tset = _parse_make_targets(mk_text)
        for slot, cands in (
            ("CMD_INSTALL", ("install", "setup")),
            ("CMD_DEV", ("dev", "serve", "run")),
            ("CMD_TEST", ("test", "check")),
            ("CMD_LINT", ("lint", "fmt")),
            ("CMD_TYPECHECK", ("typecheck",)),
            ("CMD_BUILD", ("build",)),
        ):
            if slot not in commands:
                hit_t = next((c for c in cands if c in tset), None)
                if hit_t:
                    commands[slot] = f"{runner_cmd} {hit_t}"

    # Fallback to first matched stack pack's recommendedCommands
    if matched_packs:
        first_pack = _load_pack(kit_root, manifest, "packs", matched_packs[0])
        rc_map = first_pack.get("recommendedCommands") or {}
        if isinstance(rc_map, dict):
            if "singleTest" in rc_map:
                commands.setdefault("CMD_TEST_SINGLE", str(rc_map["singleTest"]))
            if "affectedTest" in rc_map:
                commands.setdefault("CMD_TEST_AFFECTED", str(rc_map["affectedTest"]))
            if "fullTest" in rc_map:
                commands.setdefault("CMD_TEST", str(rc_map["fullTest"]))
            if "lint" in rc_map:
                commands.setdefault("CMD_LINT", str(rc_map["lint"]))
            if "typecheck" in rc_map:
                commands.setdefault("CMD_TYPECHECK", str(rc_map["typecheck"]))

    for cmd_key in (
        "CMD_INSTALL", "CMD_DEV", "CMD_TEST_SINGLE", "CMD_TEST_AFFECTED",
        "CMD_TEST", "CMD_LINT", "CMD_TYPECHECK", "CMD_BUILD",
    ):
        commands.setdefault(cmd_key, "N/A")

    # Detect special traits (cleanRoomZeroDeps, noStd, forbidUnsafe)
    has_runtime_deps: bool | None = None
    if cargo_text:
        _, cargo_has_deps = _toml_section_has_entries(cargo_text, "dependencies")
        _, ws_has_deps = _toml_section_has_entries(cargo_text, "workspace.dependencies")
        has_runtime_deps = bool(has_runtime_deps) or cargo_has_deps or ws_has_deps
    if pkg_json:
        pj_deps = pkg_json.get("dependencies")
        has_runtime_deps = bool(has_runtime_deps) or (isinstance(pj_deps, dict) and len(pj_deps) > 0)
    if pyproject_text:
        m_dep = re.search(r"(?s)\bdependencies\s*=\s*\[(.*?)\]", pyproject_text)
        py_has_deps = bool(m_dep and m_dep.group(1).strip())
        has_runtime_deps = bool(has_runtime_deps) or py_has_deps
    if req_txt:
        req_entries = [ln.strip() for ln in req_txt.splitlines() if ln.strip() and not ln.strip().startswith("#")]
        has_runtime_deps = bool(has_runtime_deps) or bool(req_entries)
    if gomod_text:
        go_has_deps = bool(re.search(r"(?m)^\s*require\b", gomod_text))
        has_runtime_deps = bool(has_runtime_deps) or go_has_deps

    clean_room_zero_deps = (has_runtime_deps is False) or (has_runtime_deps is None and source_count > 0)

    rs_probe_texts: list[str] = []
    for cand_rs in ("src/lib.rs", "src/main.rs"):
        if cand_rs in all_files_set:
            rs_probe_texts.append(_read_bounded_text(target / cand_rs, 16384))
    for frel in source_files:
        if len(rs_probe_texts) >= 8:
            break
        if frel.endswith(".rs") and frel not in ("src/lib.rs", "src/main.rs"):
            rs_probe_texts.append(_read_bounded_text(target / frel, 16384))
    rs_combined = "\n".join(rs_probe_texts)

    no_std = bool(
        re.search(r"#!\[(?:cfg_attr\([^]]*,\s*)?no_std\b", rs_combined)
        or re.search(r"(?i)\bno[_-]std\b", cargo_text)
    )
    forbid_unsafe = bool(
        re.search(r"#!\[forbid\(\s*unsafe_code\s*\)\]", rs_combined)
        or re.search(r'unsafe_code\s*=\s*"forbid"', cargo_text)
    )
    traits = {
        "cleanRoomZeroDeps": clean_room_zero_deps,
        "noStd": no_std,
        "forbidUnsafe": forbid_unsafe,
    }

    # 7. Suggest up to 3 shardedCandidates & cursorIgnoreCandidates
    bucket_counts: dict[str, int] = {}
    workspace_containers = {"packages", "crates", "apps", "services", "libs", "modules"}
    for sf in source_files:
        parts = Path(sf).parts
        if len(parts) >= 3 and parts[0] in workspace_containers:
            bkey = f"{parts[0]}/{parts[1]}"
            bucket_counts[bkey] = bucket_counts.get(bkey, 0) + 1
        elif len(parts) >= 2 and parts[0] not in ("tests", "test", "docs", ".github"):
            bkey = parts[0]
            bucket_counts[bkey] = bucket_counts.get(bkey, 0) + 1

    # Prefer multi-package workspace subdirs (e.g. crates/foo, packages/bar) when present
    ws_sub_buckets = {k: v for k, v in bucket_counts.items() if "/" in k}
    cand_pool = ws_sub_buckets if ws_sub_buckets else {k: v for k, v in bucket_counts.items() if v >= 3}
    sharded_candidates = [
        k for k, _ in sorted(cand_pool.items(), key=lambda kv: (-kv[1], kv[0]))[:3]
    ]
    cursor_ignore_candidates = [d for d in CURSOR_IGNORE_CANDIDATES if (target / d).exists()]

    # 8. Shims & posture from defaults (omitting copilot automatically if multi-repo-umbrella!)
    valid_shim_ids = {s["id"] for s in manifest.get("shims", [])}
    raw_shims = user_defaults.get("shims", ["claude", "cursor", "copilot"])
    if not isinstance(raw_shims, list):
        raw_shims = ["claude", "cursor", "copilot"]
    shims = [str(s) for s in _dedup([str(x) for x in raw_shims]) if str(s) in valid_shim_ids]
    if is_umbrella:
        shims = [s for s in shims if s != "copilot"]

    posture = str(user_defaults.get("posture", "standard")).strip().lower()
    if posture not in VALID_POSTURES:
        posture = "standard"
    emit_glob = bool(user_defaults.get("emitGlobShims", False))
    multi_agent_default = False if user_defaults.get("multiAgentDefault") is False else True
    emit_commands = bool(user_defaults.get("emitCommands", False))
    emit_agents = bool(user_defaults.get("emitAgents", False))

    # 9. Detect PROJECT_NAME, TECH_STACK, and ready-to-edit varsTemplate
    project_name = target.name or "project"
    if isinstance(pkg_json.get("name"), str) and pkg_json["name"].strip():
        project_name = pkg_json["name"].strip()
    elif cargo_text:
        m_cn = re.search(r'(?m)^\s*name\s*=\s*"([^"]+)"', cargo_text)
        if m_cn:
            project_name = m_cn.group(1).strip()
    elif pyproject_text:
        m_pn = re.search(r'(?m)^\s*name\s*=\s*"([^"]+)"', pyproject_text)
        if m_pn:
            project_name = m_pn.group(1).strip()
    elif gomod_text:
        m_gm = re.search(r"(?m)^\s*module\s+(\S+)", gomod_text)
        if m_gm:
            project_name = m_gm.group(1).rstrip("/").split("/")[-1]

    tech_stack = (
        ", ".join(pack_name_by_id.get(pid, pid) for pid in matched_packs)
        if matched_packs
        else "General / Polyglot"
    )
    invariant_lines: list[str] = []
    if clean_room_zero_deps:
        invariant_lines.append("- Zero external runtime dependencies unless explicitly approved.")
    if no_std:
        invariant_lines.append("- Preserve `#![no_std]` compatibility across core crates.")
    if forbid_unsafe:
        invariant_lines.append("- Preserve `#![forbid(unsafe_code)]` across production crates.")
    if not invariant_lines:
        invariant_lines.append("- Enforce boundaries and verification gates defined in `AGENTS.md` and `.agents/`.")

    vars_template: dict[str, Any] = {
        "preset": best_preset,
        "packs": matched_packs,
        "domains": rec_domains,
        "shims": shims,
        "posture": posture,
        "multiAgentDefault": multi_agent_default,
        "emitGlobShims": emit_glob,
        "emitCommands": emit_commands,
        "emitAgents": emit_agents,
        "placeholders": {
            "PROJECT_NAME": project_name,
            "PROJECT_SUMMARY": "TBD",
            "TECH_STACK": tech_stack,
            "CMD_INSTALL": commands["CMD_INSTALL"],
            "CMD_DEV": commands["CMD_DEV"],
            "CMD_TEST_SINGLE": commands["CMD_TEST_SINGLE"],
            "CMD_TEST_AFFECTED": commands["CMD_TEST_AFFECTED"],
            "CMD_TEST": commands["CMD_TEST"],
            "CMD_LINT": commands["CMD_LINT"],
            "CMD_TYPECHECK": commands["CMD_TYPECHECK"],
            "CMD_BUILD": commands["CMD_BUILD"],
            "CANONICAL_EXAMPLE_ROWS": "| TBD | `TBD` |",
            "LEGACY_QUARANTINE": "TBD",
            "KNOWN_LANDMINES": "- TBD",
            "ARCHITECTURE_OVERVIEW": f"{topology} repository ({tech_stack}).",
            "KEY_INVARIANTS": "\n".join(invariant_lines),
        },
    }

    return {
        "ok": True,
        "target": str(target),
        "topology": topology,
        "sourceFiles": source_count,
        "packs": matched_packs,
        "domains": rec_domains,
        "preset": best_preset,
        "shims": shims,
        "posture": posture,
        "multiAgentDefault": multi_agent_default,
        "emitCommands": emit_commands,
        "emitAgents": emit_agents,
        "commands": commands,
        "traits": traits,
        "shardedCandidates": sharded_candidates,
        "cursorIgnoreCandidates": cursor_ignore_candidates,
        "defaultsSource": defaults_source,
        "varsTemplate": vars_template,
    }


def cmd_inspect(args: argparse.Namespace) -> int:
    target = Path(args.target).resolve()
    kit_root = Path(args.kit_root).resolve()
    defaults_path = Path(args.defaults) if args.defaults else None
    payload = _evaluate_inspect(target, kit_root=kit_root, defaults_path=defaults_path)

    if args.emit_vars:
        out_path = Path(args.emit_vars)
        if not out_path.is_absolute():
            out_path = Path.cwd() / out_path
        _write_text(
            out_path,
            json.dumps(payload["varsTemplate"], indent=2) + "\n",
            _detect_newline(target),
            dry_run=False,
        )
        payload["emittedVarsPath"] = str(out_path.resolve())

    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        print(
            f"interlinked inspect: topology={payload['topology']}, "
            f"sourceFiles={payload['sourceFiles']}, "
            f"packs={payload['packs']}, preset={payload['preset']}, "
            f"domains={len(payload['domains'])}, shims={payload['shims']}"
        )
        if payload.get("emittedVarsPath"):
            print(f"  Wrote vars template: {payload['emittedVarsPath']}")
    return 0


GITHUB_WORKFLOW_TEMPLATE = """name: interlinked

on:
  push:
    branches: [main]
  pull_request:

permissions:
  contents: read

jobs:
  harness-gate:
    name: Harness Health Gate
    runs-on: ubuntu-latest
    timeout-minutes: 5
    steps:
      - name: Checkout repository
        uses: actions/checkout@11d5960a326750d5838078e36cf38b85af677262 # v4

      - name: Run interlinked doctor
        env:
          PYTHONDONTWRITEBYTECODE: "1"
        run: python3 .agents/interlinked.py doctor --target . --strict
"""


def _evaluate_emit_ci(
    target: Path,
    provider: str = "github",
    out_arg: str = ".github/workflows/interlinked.yml",
    dry_run: bool = False,
    force: bool = False,
) -> dict[str, Any]:
    target = target.resolve()
    if provider != "github":
        return {"ok": False, "error": f"Unsupported CI provider: {provider!r} (supported: github)"}

    out_p = Path(out_arg)
    dest = out_p.resolve() if out_p.is_absolute() else (target / out_p).resolve()
    if dest.exists() and not force:
        return {
            "ok": False,
            "target": str(target),
            "provider": provider,
            "path": str(dest),
            "error": f"Workflow file already exists at {dest} (pass --force to overwrite).",
        }

    _write_text(dest, GITHUB_WORKFLOW_TEMPLATE, _detect_newline(target), dry_run=dry_run)
    return {
        "ok": True,
        "target": str(target),
        "provider": provider,
        "path": str(dest),
        "dryRun": bool(dry_run),
        "content": GITHUB_WORKFLOW_TEMPLATE,
    }


def cmd_emit_ci(args: argparse.Namespace) -> int:
    payload = _evaluate_emit_ci(
        Path(args.target),
        provider=args.provider,
        out_arg=args.out,
        dry_run=args.dry_run,
        force=args.force,
    )
    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        if not payload["ok"]:
            print(f"[ERR] {payload['error']}")
        else:
            verb = "WOULD WRITE" if payload["dryRun"] else "WRITE"
            print(f"{verb}: {payload['path']}")
    return 0 if payload["ok"] else 1


# ---------------------------------------------------------------------------
# 7. Deterministic PR Scope & Readiness Gate (pr-check) & Fragment Manager (fragment)
# ---------------------------------------------------------------------------


@functools.lru_cache(maxsize=1)
def _pr_and_fragment_patterns() -> dict[str, re.Pattern[str]]:
    return {
        "sensitive_seg": re.compile(
            r"(?i)(?:^|[_.-])(?:auth|authn|authz|crypto|jwt|oauth|tls|secret|secrets)(?:$|[_.-])"
        ),
        "frag_id": re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,120}$"),
        "slug_non_alnum": re.compile(r"[^a-z0-9]+"),
    }


def _is_lockfile(rel_posix: str) -> bool:
    name_low = Path(_posix(rel_posix)).name.lower()
    return name_low in PR_LOCKFILE_NAMES or name_low.endswith(".lock")


def _is_pr_test_file(rel_posix: str) -> bool:
    rel = _posix(rel_posix)
    p = Path(rel)
    name = p.name.lower()
    stem = p.stem.lower()
    parts_low = [pt.lower() for pt in p.parts[:-1]]
    return (
        "tests" in parts_low
        or "__tests__" in parts_low
        or name.startswith("test_")
        or stem.endswith("_test")
        or ".test." in name
        or ".spec." in name
    )


def _is_sensitive_pr_path(rel_posix: str) -> bool:
    rel = _posix(rel_posix)
    if rel.startswith(".github/workflows/") or _is_migration_file(rel):
        return True
    p = Path(rel)
    parts_low = [pt.lower() for pt in p.parts]
    if "migrations" in parts_low:
        return True
    seg_re = _pr_and_fragment_patterns()["sensitive_seg"]
    return any(seg_re.search(pt) is not None for pt in p.parts)


def _parse_git_numstat_z(stdout: str) -> dict[str, tuple[int, int]]:
    if not stdout:
        return {}
    toks = stdout.split("\x00")
    if toks and toks[-1] == "":
        toks.pop()
    stats: dict[str, tuple[int, int]] = {}
    i, n = 0, len(toks)
    while i < n:
        rec = toks[i]
        parts = rec.split("\t", 2)
        if len(parts) < 3:
            i += 1
            continue
        add_s, del_s, path_s = parts
        adds = int(add_s) if add_s.isdigit() else 0
        dels = int(del_s) if del_s.isdigit() else 0
        if path_s == "" and i + 2 < n:
            new_p = _posix(toks[i + 2])
            stats[new_p] = (adds, dels)
            i += 3
        else:
            stats[_posix(path_s)] = (adds, dels)
            i += 1
    return stats


def _parse_git_porcelain_z(stdout: str) -> tuple[list[str], list[str], list[str]]:
    """Return (staged_files, unstaged_files, untracked_files) from `git status --porcelain -z -uall`."""
    if not stdout:
        return [], [], []
    toks = stdout.split("\x00")
    if toks and toks[-1] == "":
        toks.pop()
    staged: list[str] = []
    unstaged: list[str] = []
    untracked: list[str] = []
    i, n = 0, len(toks)
    while i < n:
        entry = toks[i]
        if len(entry) < 4:
            i += 1
            continue
        x, y = entry[0], entry[1]
        rel = _posix(entry[3:])
        if x in ("R", "C") or y in ("R", "C"):
            i += 2
        else:
            i += 1
        if x == "?" and y == "?":
            untracked.append(rel)
        elif x == "!" and y == "!":
            continue
        else:
            if x != " ":
                staged.append(rel)
            if y != " ":
                unstaged.append(rel)
    return sorted(set(staged)), sorted(set(unstaged)), sorted(set(untracked))


def _resolve_pr_base(target: Path, base: str | None) -> tuple[str | None, str | None]:
    if base is not None and base.strip():
        raw = base.strip()
        probe = raw.split("..", 1)[0] or "HEAD"
        res = _git(target, "rev-parse", "--verify", "--quiet", f"{probe}^{{commit}}")
        if not res or res.returncode != 0:
            return None, f"Unknown or invalid git base ref: {raw!r}"
        return raw, None
    for cand in ("origin/main", "origin/master", "main", "master", "HEAD~1", "HEAD"):
        res = _git(target, "rev-parse", "--verify", "--quiet", f"{cand}^{{commit}}")
        if res and res.returncode == 0:
            return cand, None
    return None, None


def _evaluate_pr_check(
    target: Path,
    base: str | None = None,
    max_loc: int = 400,
    strict: bool = False,
) -> dict[str, Any]:
    target = target.resolve()
    max_loc = max(1, int(max_loc))
    chk = _git(target, "rev-parse", "--is-inside-work-tree")
    if not chk or chk.returncode != 0:
        return {
            "ok": False,
            "target": str(target),
            "base": base,
            "status": "Blocked",
            "ease": "easy",
            "maxLoc": max_loc,
            "error": f"Not a git repository: {target}",
            "filesChanged": 0,
            "insertions": 0,
            "deletions": 0,
            "logicLocChanged": 0,
            "totalLocChanged": 0,
            "lockfilesExcluded": [],
            "sensitiveFiles": [],
            "changedFiles": [],
            "dirtyWorktree": False,
            "stagedFiles": [],
            "unstagedFiles": [],
            "untrackedFiles": [],
            "scopeWarnings": [],
        }

    eff_base, base_err = _resolve_pr_base(target, base)
    if base_err is not None:
        return {
            "ok": False,
            "target": str(target),
            "base": base,
            "status": "Blocked",
            "ease": "easy",
            "maxLoc": max_loc,
            "error": base_err,
            "filesChanged": 0,
            "insertions": 0,
            "deletions": 0,
            "logicLocChanged": 0,
            "totalLocChanged": 0,
            "lockfilesExcluded": [],
            "sensitiveFiles": [],
            "changedFiles": [],
            "dirtyWorktree": False,
            "stagedFiles": [],
            "unstagedFiles": [],
            "untrackedFiles": [],
            "scopeWarnings": [],
        }

    porc_res = _git(target, "status", "--porcelain", "-z", "-uall")
    staged_files, unstaged_files, untracked_files = _parse_git_porcelain_z(
        porc_res.stdout if (porc_res and porc_res.returncode == 0) else ""
    )
    dirty_worktree = bool(unstaged_files or untracked_files)

    file_changes: dict[str, dict[str, Any]] = {}

    def merge_diff_layer(ns_args: tuple[str, ...], num_args: tuple[str, ...], accumulate: bool = False) -> None:
        ns_r = _git(target, *ns_args)
        num_r = _git(target, *num_args)
        ns_items = _parse_git_name_status_z(ns_r.stdout if (ns_r and ns_r.returncode == 0) else "")
        num_map = _parse_git_numstat_z(num_r.stdout if (num_r and num_r.returncode == 0) else "")
        for code, cur_rel, old_rel in ns_items:
            adds, dels = num_map.get(cur_rel, (0, 0))
            if cur_rel not in file_changes:
                file_changes[cur_rel] = {
                    "status": code[0],
                    "rawStatus": code,
                    "oldPath": old_rel,
                    "insertions": adds,
                    "deletions": dels,
                }
            elif accumulate:
                file_changes[cur_rel]["insertions"] += adds
                file_changes[cur_rel]["deletions"] += dels

    if eff_base is not None:
        merge_diff_layer(
            ("diff", "-z", "--name-status", eff_base),
            ("diff", "-z", "--numstat", eff_base),
            accumulate=False,
        )
        is_range = ".." in eff_base
        merge_diff_layer(
            ("diff", "--cached", "-z", "--name-status"),
            ("diff", "--cached", "-z", "--numstat"),
            accumulate=is_range,
        )
        merge_diff_layer(
            ("diff", "-z", "--name-status"),
            ("diff", "-z", "--numstat"),
            accumulate=is_range,
        )
    else:
        merge_diff_layer(
            ("diff", "--cached", "-z", "--name-status"),
            ("diff", "--cached", "-z", "--numstat"),
            accumulate=False,
        )
        merge_diff_layer(
            ("diff", "-z", "--name-status"),
            ("diff", "-z", "--numstat"),
            accumulate=True,
        )

    for urel in untracked_files:
        if urel not in file_changes:
            lines = _read_text_lines_if_text(target / urel)
            u_adds = len(lines) if lines is not None else 0
            file_changes[urel] = {
                "status": "A",
                "rawStatus": "A",
                "oldPath": None,
                "insertions": u_adds,
                "deletions": 0,
            }

    changed_files = sorted(file_changes)
    lockfiles_excluded: list[str] = []
    logic_insertions = 0
    logic_deletions = 0
    total_loc_changed = 0
    logic_file_locs: list[tuple[str, int]] = []

    for rel in changed_files:
        info = file_changes[rel]
        loc = int(info["insertions"]) + int(info["deletions"])
        total_loc_changed += loc
        if _is_lockfile(rel):
            lockfiles_excluded.append(rel)
            continue
        if rel == EMBED_CLI_REL:
            continue
        logic_insertions += int(info["insertions"])
        logic_deletions += int(info["deletions"])
        logic_file_locs.append((rel, loc))

    logic_loc_changed = logic_insertions + logic_deletions
    logic_file_locs.sort(key=lambda kv: (-kv[1], kv[0]))

    scope_warnings: list[dict[str, Any]] = []

    # 1. mixed-ci-workflow
    ci_files = [f for f in changed_files if f.startswith(".github/workflows/")]
    non_ci_files = [f for f in changed_files if not f.startswith(".github/")]
    if ci_files and non_ci_files:
        scope_warnings.append(
            {
                "kind": "mixed-ci-workflow",
                "files": ci_files,
                "message": (
                    f"CI workflow file(s) ({', '.join(ci_files)}) changed alongside non-CI source files "
                    f"({', '.join(non_ci_files[:3])}); isolate CI workflow changes in a dedicated PR."
                ),
            }
        )

    # 2. mixed-test-deletion
    deleted_tests = [
        f for f in changed_files if file_changes[f]["status"] == "D" and _is_pr_test_file(f)
    ]
    non_test_files = [f for f in changed_files if not _is_pr_test_file(f)]
    if deleted_tests and non_test_files:
        scope_warnings.append(
            {
                "kind": "mixed-test-deletion",
                "files": deleted_tests,
                "message": (
                    f"Existing test file(s) deleted ({', '.join(deleted_tests)}) alongside non-test file changes "
                    f"({', '.join(non_test_files[:3])}); isolate test removals/quarantines in a dedicated PR."
                ),
            }
        )

    # 3. modified-committed-migration
    bad_migrations: list[str] = []
    for f in changed_files:
        info = file_changes[f]
        st = info["status"]
        old_p = info.get("oldPath")
        if st in ("M", "D") and _is_migration_file(f):
            bad_migrations.append(f)
        elif st == "R":
            if old_p and _is_migration_file(old_p):
                bad_migrations.append(old_p)
            elif _is_migration_file(f):
                bad_migrations.append(f)
    bad_migrations = _dedup(bad_migrations)
    if bad_migrations:
        scope_warnings.append(
            {
                "kind": "modified-committed-migration",
                "files": bad_migrations,
                "message": (
                    f"Committed migration file(s) ({', '.join(bad_migrations)}) modified or deleted; "
                    "add a new forward migration instead of mutating committed migrations."
                ),
            }
        )

    # 4. oversized-pr
    if logic_loc_changed > max_loc:
        scope_warnings.append(
            {
                "kind": "oversized-pr",
                "files": [f for f, _ in logic_file_locs[:5]],
                "message": (
                    f"Logic LOC changed ({logic_loc_changed}) exceeds --max-loc {max_loc}; "
                    "split into smaller, reviewable PRs."
                ),
            }
        )

    check_res = _evaluate_check(target)
    posture = _load_posture(target)
    if staged_files or posture == "locked":
        guard_res = _evaluate_guard(target, staged=True, allow_main=True)
        guard_res["skipped"] = False
    else:
        guard_res = {
            "ok": True,
            "target": str(target),
            "posture": posture,
            "scannedFiles": 0,
            "violations": [],
            "skipped": True,
        }

    blocking_guard = [
        v
        for v in guard_res.get("violations", [])
        if str(v.get("kind", "")).startswith("secret:")
        or v.get("kind") in ("posture-locked", "blocked-path", "task-lease-conflict")
    ]

    if check_res["errors"] or blocking_guard:
        status = "Blocked"
    elif scope_warnings:
        status = "Needs-Split"
    elif dirty_worktree:
        status = "Dirty-Worktree"
    else:
        status = "Ready-For-Draft-PR"

    files_changed = len(changed_files)
    sensitive_files = [f for f in changed_files if _is_sensitive_pr_path(f)]
    if logic_loc_changed > 300 or files_changed > 10 or bool(sensitive_files):
        ease = "hard"
    elif logic_loc_changed <= 120 and files_changed <= 4 and not sensitive_files:
        ease = "easy"
    else:
        ease = "medium"

    ok = (status == "Ready-For-Draft-PR") if strict else (status != "Blocked")
    return {
        "ok": ok,
        "target": str(target),
        "base": eff_base,
        "status": status,
        "ease": ease,
        "maxLoc": max_loc,
        "filesChanged": files_changed,
        "insertions": logic_insertions,
        "deletions": logic_deletions,
        "logicLocChanged": logic_loc_changed,
        "totalLocChanged": total_loc_changed,
        "lockfilesExcluded": lockfiles_excluded,
        "sensitiveFiles": sensitive_files,
        "changedFiles": changed_files,
        "fileStats": [
            {
                "path": f,
                "status": file_changes[f]["rawStatus"],
                "insertions": file_changes[f]["insertions"],
                "deletions": file_changes[f]["deletions"],
            }
            for f in changed_files
        ],
        "dirtyWorktree": dirty_worktree,
        "stagedFiles": staged_files,
        "unstagedFiles": unstaged_files,
        "untrackedFiles": untracked_files,
        "scopeWarnings": scope_warnings,
        "sensors": {
            "check": {
                "ok": check_res["ok"],
                "errors": check_res["errors"],
                "warnings": check_res["warnings"],
            },
            "guard": {
                "ok": guard_res["ok"],
                "skipped": guard_res.get("skipped", False),
                "violations": guard_res["violations"],
                "blockingViolations": blocking_guard,
            },
        },
    }


def cmd_pr_check(args: argparse.Namespace) -> int:
    payload = _evaluate_pr_check(
        Path(args.target),
        base=args.base,
        max_loc=args.max_loc,
        strict=args.strict,
    )
    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        print(
            f"interlinked pr-check: status={payload['status']}, ease={payload['ease']}, "
            f"base={payload['base'] or 'unborn'}, files={payload['filesChanged']}, "
            f"logicLOC={payload['logicLocChanged']}/{payload['maxLoc']} "
            f"(+{payload['insertions']}/-{payload['deletions']}, "
            f"excludedLockfiles={len(payload['lockfilesExcluded'])})"
        )
        if payload.get("error"):
            print(f"  [ERR] {payload['error']}")
        for err in payload.get("sensors", {}).get("check", {}).get("errors", []):
            print(f"  [CHECK-ERR] {err}")
        for gv in payload.get("sensors", {}).get("guard", {}).get("blockingViolations", []):
            print(f"  [GUARD-ERR] {gv['message']}")
        for sw in payload["scopeWarnings"]:
            print(f"  [SCOPE:{sw['kind']}] {sw['message']}")
        if payload["dirtyWorktree"]:
            dirty_n = len(payload["unstagedFiles"]) + len(payload["untrackedFiles"])
            print(f"  [DIRTY] {dirty_n} unstaged/untracked file(s) in working tree")
    if args.strict:
        return 0 if payload["status"] == "Ready-For-Draft-PR" else 1
    return 1 if payload["status"] == "Blocked" else 0


def _resolve_within_target(target: Path, raw_rel: str) -> Path | None:
    s = raw_rel.strip()
    if not s:
        return None
    p = Path(s)
    if ".." in p.parts:
        return None
    resolved_target = target.resolve()
    cand = p.resolve() if p.is_absolute() else (resolved_target / p).resolve()
    try:
        cand.relative_to(resolved_target)
    except ValueError:
        return None
    return cand


def _slugify_fragment_title(title: str) -> str:
    slug_re = _pr_and_fragment_patterns()["slug_non_alnum"]
    slug = slug_re.sub("-", title.lower()).strip("-")[:48].strip("-")
    return slug or "fragment"


def _parse_fragment_file(fpath: Path, target: Path) -> dict[str, Any]:
    raw = fpath.read_text(encoding="utf-8", errors="ignore").replace("\r\n", "\n").replace("\r", "\n")
    fm = _parse_frontmatter(raw) or {}
    frag_id = fm.get("id", "").strip() or fpath.stem
    kind = fm.get("kind", "").strip().lower() or "changed"
    created = fm.get("created", "").strip() or ""
    title = fm.get("title", "").strip().replace('\\"', '"')

    # Strip frontmatter block to inspect markdown body
    body_text = raw
    lines = raw.splitlines()
    if len(lines) >= 3 and lines[0].strip() == "---":
        for idx in range(1, len(lines)):
            if lines[idx].strip() == "---":
                body_text = "\n".join(lines[idx + 1 :]).strip()
                break

    bullet_line = f"- **[{kind}] {title}**" if title else ""
    extra_body = ""
    if body_text:
        b_lines = body_text.splitlines()
        first = b_lines[0].strip()
        if not title:
            title = first.lstrip("-* ").strip()
            bullet_line = f"- **[{kind}] {title}**"
            rest_lines = [ln.strip() for ln in b_lines[1:] if ln.strip()]
            extra_body = "\n".join(rest_lines)
        elif first == bullet_line or first.startswith("- **["):
            raw_rest = "\n".join(b_lines[1:]).strip("\n")
            dedented = [ln[2:] if ln.startswith("  ") else ln for ln in raw_rest.splitlines()]
            extra_body = "\n".join(dedented).strip()
        else:
            extra_body = body_text

    return {
        "id": frag_id,
        "filename": fpath.name,
        "path": _posix(fpath.relative_to(target)),
        "kind": kind,
        "created": created,
        "title": title,
        "body": extra_body,
    }


def _list_fragment_files(frag_dir: Path) -> list[Path]:
    if not frag_dir.is_dir():
        return []
    return sorted(
        (
            p
            for p in frag_dir.iterdir()
            if p.is_file() and p.suffix.lower() == ".md" and p.name.lower() != "readme.md"
        ),
        key=lambda p: p.name,
    )


def _render_fragments_section(fragments: list[dict[str, Any]], heading: str) -> str:
    hdr = heading.strip()
    if not hdr.startswith("#"):
        hdr = f"## {hdr}"
    by_kind: dict[str, list[dict[str, Any]]] = {}
    for frag in fragments:
        by_kind.setdefault(frag["kind"], []).append(frag)

    ordered_kinds = [k for k in VALID_FRAGMENT_KINDS if k in by_kind] + sorted(
        k for k in by_kind if k not in VALID_FRAGMENT_KINDS
    )
    out_lines: list[str] = [hdr]
    for kind in ordered_kinds:
        out_lines.append("")
        out_lines.append(f"### {kind.capitalize()}")
        for frag in by_kind[kind]:
            out_lines.append(f"- **[{kind}] {frag['title']}**")
            if frag.get("body"):
                for bln in str(frag["body"]).splitlines():
                    out_lines.append(f"  {bln}" if bln.strip() else "")
    return "\n".join(out_lines).rstrip()


def cmd_fragment(args: argparse.Namespace) -> int:
    raw_target = getattr(args, "target", None)
    if not raw_target:
        raise SystemExit("Error: --target is required for 'fragment'")
    target = Path(raw_target).resolve()
    action = args.action
    as_json = bool(getattr(args, "json", False))
    dir_arg = getattr(args, "dir", "docs/fragments") or "docs/fragments"
    newline = _detect_newline(target)

    def emit(payload: dict[str, Any], text_lines: list[str], exit_code: int = 0) -> int:
        if as_json:
            print(json.dumps(payload, indent=2))
        else:
            for ln in text_lines:
                print(ln)
        return exit_code

    frag_dir = _resolve_within_target(target, dir_arg)
    if frag_dir is None:
        msg = f"Invalid fragment directory (path traversal outside target rejected): {dir_arg!r}"
        return emit({"ok": False, "error": msg}, [f"[ERR] {msg}"], 1)

    if action == "new":
        clean_title = " ".join(str(args.title).splitlines()).strip()
        if not clean_title:
            msg = "Fragment --title must be non-empty"
            return emit({"ok": False, "error": msg}, [f"[ERR] {msg}"], 1)
        kind = str(args.kind).strip().lower()
        now_utc = datetime.datetime.now(datetime.timezone.utc)
        created_iso = now_utc.strftime("%Y-%m-%dT%H:%M:%SZ")
        utc_compact = now_utc.strftime("%Y%m%dT%H%M%SZ")

        raw_id = getattr(args, "id", None)
        if raw_id is not None and str(raw_id).strip():
            cand_raw = str(raw_id).strip()
            if "/" in cand_raw or "\\" in cand_raw or ".." in cand_raw:
                msg = f"Invalid fragment --id (path traversal rejected): {cand_raw!r}"
                return emit({"ok": False, "error": msg}, [f"[ERR] {msg}"], 1)
            if cand_raw.lower().endswith(".md"):
                cand_raw = cand_raw[:-3]
            if not _pr_and_fragment_patterns()["frag_id"].match(cand_raw) or cand_raw.lower() == "readme":
                msg = f"Invalid fragment --id {cand_raw!r} (must match [A-Za-z0-9][A-Za-z0-9_-]*)"
                return emit({"ok": False, "error": msg}, [f"[ERR] {msg}"], 1)
            frag_id = cand_raw
            dest = (frag_dir / f"{frag_id}.md").resolve()
            if dest.parent != frag_dir.resolve():
                msg = f"Fragment path escapes fragment directory: {cand_raw!r}"
                return emit({"ok": False, "error": msg}, [f"[ERR] {msg}"], 1)
            if dest.exists():
                msg = f"Fragment already exists and will not be overwritten: {_posix(dest.relative_to(target))}"
                return emit({"ok": False, "error": msg}, [f"[ERR] {msg}"], 1)
        else:
            slug = _slugify_fragment_title(clean_title)
            base_id = f"{utc_compact}_{slug}"
            frag_id = base_id
            suffix_n = 2
            while (frag_dir / f"{frag_id}.md").exists():
                frag_id = f"{base_id}-{suffix_n}"
                suffix_n += 1
            dest = (frag_dir / f"{frag_id}.md").resolve()

        escaped_title = clean_title.replace("\\", "\\\\").replace('"', '\\"')
        doc_lines = [
            "---",
            f"id: {frag_id}",
            f"kind: {kind}",
            f"created: {created_iso}",
            f'title: "{escaped_title}"',
            "---",
            "",
            f"- **[{kind}] {clean_title}**",
        ]
        raw_body = getattr(args, "body", None)
        body_clean = ""
        if raw_body is not None and str(raw_body).strip():
            body_clean = str(raw_body).replace("\r\n", "\n").replace("\r", "\n").strip()
            doc_lines.append("")
            for bln in body_clean.splitlines():
                doc_lines.append(f"  {bln}" if bln.strip() else "")

        rendered = "\n".join(doc_lines) + "\n"
        frag_dir.mkdir(parents=True, exist_ok=True)
        try:
            with dest.open("xb") as fh:
                fh.write(_encode(rendered, newline))
        except FileExistsError:
            msg = f"Fragment already exists and will not be overwritten: {_posix(dest.relative_to(target))}"
            return emit({"ok": False, "error": msg}, [f"[ERR] {msg}"], 1)

        rel_dest = _posix(dest.relative_to(target))
        frag_meta = {
            "id": frag_id,
            "filename": dest.name,
            "path": rel_dest,
            "kind": kind,
            "created": created_iso,
            "title": clean_title,
            "body": body_clean,
        }
        return emit(
            {"ok": True, "action": "new", "fragment": frag_meta},
            [f"WRITE: {rel_dest}"],
        )

    if action == "list":
        files = _list_fragment_files(frag_dir)
        items = [_parse_fragment_file(fp, target) for fp in files]
        lines_out = [f"[{it['kind']}] {it['filename']}: {it['title']}" for it in items]
        if not lines_out:
            lines_out.append("(no pending fragments)")
        return emit(
            {
                "ok": True,
                "action": "list",
                "target": str(target),
                "dir": _posix(frag_dir.relative_to(target)),
                "count": len(items),
                "fragments": items,
            },
            lines_out,
        )

    if action == "preview":
        files = _list_fragment_files(frag_dir)
        items = [_parse_fragment_file(fp, target) for fp in files]
        today_iso = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")
        eff_heading = (getattr(args, "heading", None) or "").strip() or f"## Unreleased ({today_iso})"
        section = _render_fragments_section(items, eff_heading) if items else ""
        grouped: dict[str, list[dict[str, Any]]] = {}
        for it in items:
            grouped.setdefault(it["kind"], []).append(it)
        return emit(
            {
                "ok": True,
                "action": "preview",
                "target": str(target),
                "dir": _posix(frag_dir.relative_to(target)),
                "heading": eff_heading,
                "count": len(items),
                "byKind": grouped,
                "section": section,
            },
            section.splitlines() if section else ["(no pending fragments)"],
        )

    if action == "rollup":
        into_raw = str(args.into)
        into_path = _resolve_within_target(target, into_raw)
        if into_path is None:
            msg = f"Invalid --into path (path traversal outside target rejected): {into_raw!r}"
            return emit({"ok": False, "error": msg}, [f"[ERR] {msg}"], 1)

        files = _list_fragment_files(frag_dir)
        into_rel = _posix(into_path.relative_to(target))
        today_iso = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")
        eff_heading = (args.heading or "").strip() or f"## Unreleased ({today_iso})"
        dry_run = bool(args.dry_run)
        keep = bool(args.keep)

        if not files:
            return emit(
                {
                    "ok": True,
                    "action": "rollup",
                    "into": into_rel,
                    "heading": eff_heading,
                    "rolledUp": 0,
                    "deleted": [],
                    "kept": keep,
                    "dryRun": dry_run,
                    "section": "",
                },
                [f"interlinked fragment rollup: 0 pending fragments in {_posix(frag_dir.relative_to(target))}"],
            )

        items = [_parse_fragment_file(fp, target) for fp in files]
        section = _render_fragments_section(items, eff_heading)

        if into_path.is_file():
            existing_norm = (
                into_path.read_text(encoding="utf-8", errors="ignore")
                .replace("\r\n", "\n")
                .replace("\r", "\n")
            )
            mpos = existing_norm.find(FRAGMENT_MARKER)
            if mpos != -1:
                after_pos = mpos + len(FRAGMENT_MARKER)
                eol = existing_norm.find("\n", after_pos)
                if eol == -1:
                    prefix = existing_norm
                    suffix = ""
                else:
                    prefix = existing_norm[:eol]
                    suffix = existing_norm[eol + 1 :].lstrip("\n")
                if suffix.strip():
                    updated_doc = f"{prefix}\n\n{section}\n\n{suffix.rstrip()}\n"
                else:
                    updated_doc = f"{prefix}\n\n{section}\n"
            else:
                base_doc = existing_norm.rstrip()
                updated_doc = f"{base_doc}\n\n{section}\n" if base_doc else f"{section}\n"
        else:
            updated_doc = f"{section}\n"

        _write_text(into_path, updated_doc, newline, dry_run=dry_run)
        deleted_rels: list[str] = []
        if not keep:
            for fp in files:
                deleted_rels.append(_posix(fp.relative_to(target)))
                if not dry_run:
                    fp.unlink()

        verb = "WOULD ROLLUP" if dry_run else "ROLLUP"
        return emit(
            {
                "ok": True,
                "action": "rollup",
                "into": into_rel,
                "heading": eff_heading,
                "rolledUp": len(items),
                "fragments": [it["path"] for it in items],
                "deleted": deleted_rels,
                "kept": keep,
                "dryRun": dry_run,
                "section": section,
            },
            [
                f"{verb}: {len(items)} fragment(s) -> {into_rel} "
                f"({'kept' if keep else ('would delete' if dry_run else 'deleted')} source fragments)"
            ],
        )

    raise SystemExit(f"Error: unknown fragment action '{action}'")


# ---------------------------------------------------------------------------
# 8. Zero-JSON One-Command Bootstrap (init) & Global Defaults Saver
# ---------------------------------------------------------------------------


def _scrub_placeholder_tokens(text: str) -> str:
    return PLACEHOLDER_RE.sub(lambda m: m.group(0).strip("{}"), text)


def _extract_project_summary(target: Path) -> str:
    fallback = "Repository governed by interlinked engineering baseline."
    for rname in ("README.md", "readme.md", "Readme.md"):
        rp = target / rname
        if not rp.is_file():
            continue
        raw = _read_bounded_text(rp, 16384)
        if not raw:
            continue
        cleaned = FENCE_RE.sub("", raw)
        cleaned = re.sub(r"<!--.*?-->", "", cleaned, flags=re.S)
        paragraphs: list[list[str]] = []
        quote_paragraphs: list[list[str]] = []
        cur: list[str] = []
        cur_q: list[str] = []
        for raw_ln in cleaned.splitlines():
            s = raw_ln.strip()
            if not s:
                if cur:
                    paragraphs.append(cur)
                    cur = []
                if cur_q:
                    quote_paragraphs.append(cur_q)
                    cur_q = []
                continue
            if s.startswith(("#", "|", "---", "***", "===", "<p", "</p", "<div", "</div", "<img", "<a ", "![", "[![")):
                if cur:
                    paragraphs.append(cur)
                    cur = []
                continue
            if re.fullmatch(r"(?:\[!\[[^\]]*\]\([^)]*\)\]\([^)]*\)|!\[[^\]]*\]\([^)]*\)|\s)+", s):
                continue
            if s.startswith(">"):
                q_body = s.lstrip(">").strip()
                if q_body and not q_body.startswith("[!"):
                    cur_q.append(q_body)
                continue
            if s.startswith(("- ", "* ")) and len(cur) == 0:
                continue
            cur.append(s)
        if cur:
            paragraphs.append(cur)
        if cur_q:
            quote_paragraphs.append(cur_q)

        for cand_list in (paragraphs, quote_paragraphs):
            for para in cand_list:
                joined = " ".join(para)
                joined = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", joined)
                joined = " ".join(joined.split()).strip()
                joined = _scrub_placeholder_tokens(joined)
                if len(joined) >= 12:
                    return (joined[:217].rstrip() + "...") if len(joined) > 220 else joined

    pkg_path = target / "package.json"
    if pkg_path.is_file():
        try:
            pj = json.loads(_read_bounded_text(pkg_path, 32768))
            if isinstance(pj, dict) and isinstance(pj.get("description"), str) and pj["description"].strip():
                desc = _scrub_placeholder_tokens(" ".join(pj["description"].split()))
                if desc:
                    return desc[:220]
        except json.JSONDecodeError:
            pass

    for toml_name in ("Cargo.toml", "pyproject.toml"):
        tp = target / toml_name
        if tp.is_file():
            txt = _read_bounded_text(tp, 32768)
            m = re.search(r'(?m)^\s*description\s*=\s*"([^"\r\n]+)"', txt)
            if m and m.group(1).strip():
                desc = _scrub_placeholder_tokens(" ".join(m.group(1).split()))
                if desc:
                    return desc[:220]

    return fallback


def _build_canonical_example_rows(target: Path) -> str:
    all_files, _ = _discover_inspect_paths(target)
    src_files = [
        f
        for f in all_files
        if Path(f).suffix.lower() in INSPECT_SOURCE_EXTS
        and not _is_governance_companion_path(f)
    ]
    if not src_files:
        return "| Core Module | `src/` (populate as first module lands) |"

    non_tests = [f for f in src_files if not _is_test_file(f)]
    tests = [f for f in src_files if _is_test_file(f)]

    def _rank_source(rel: str) -> tuple[int, int, str]:
        parts = Path(rel).parts
        preferred_top = 0 if (parts and parts[0] in ("src", "crates", "packages", "lib", "app", "pkg")) else 1
        return (preferred_top, len(parts), rel)

    non_tests.sort(key=_rank_source)
    tests.sort(key=lambda r: (len(Path(r).parts), r))

    rows: list[str] = []
    if non_tests:
        f0 = non_tests[0]
        stem0 = Path(f0).stem.lower()
        lbl0 = "Entrypoint" if stem0 in ("main", "lib", "mod", "index", "app", "cli") else "Core Module"
        rows.append(f"| {lbl0} | `{f0}` |")
    if tests:
        rows.append(f"| Test Suite | `{tests[0]}` |")
    elif len(non_tests) >= 2:
        f1 = non_tests[1]
        stem1 = _scrub_placeholder_tokens(Path(f1).stem.replace("_", " ").replace("-", " ").title()) or "Module"
        rows.append(f"| {stem1} | `{f1}` |")

    return "\n".join(rows) if rows else "| Core Module | `src/` (populate as first module lands) |"


def _evaluate_init(
    target: Path,
    kit_root: Path,
    *,
    preset_override: str | None = None,
    packs_override: list[str] | None = None,
    domains_override: list[str] | None = None,
    shims_override: list[str] | None = None,
    posture_override: str | None = None,
    single_agent: bool = False,
    multi_agent_override: bool | None = None,
    emit_commands: bool = False,
    emit_agents: bool = False,
    no_emit_agents: bool = False,
    emit_glob_shims: bool = False,
    stealth: bool = False,
    save_defaults: bool = False,
    defaults_path: Path | None = None,
    dry_run: bool = False,
    force: bool = False,
    quiet: bool = False,
) -> tuple[int, dict[str, Any]]:
    target = target.resolve()
    kit_root = kit_root.resolve()
    manifest = _load_manifest(kit_root)

    inspect_defaults: Path | None = None
    if defaults_path is not None:
        dp = defaults_path.expanduser().resolve()
        if dp.is_file():
            inspect_defaults = dp
        elif not save_defaults:
            raise SystemExit(f"Error: defaults file not found: {dp}")

    ins = _evaluate_inspect(target, kit_root=kit_root, defaults_path=inspect_defaults)
    vtpl = dict(ins["varsTemplate"])
    placeholders = dict(vtpl["placeholders"])

    valid_packs = [p["id"] for p in manifest.get("packs", [])]
    valid_domains = [d["id"] for d in manifest.get("domains", [])]
    valid_presets = manifest.get("presets", {})
    valid_shims = [s["id"] for s in manifest.get("shims", [])]
    pack_name_by_id = {p["id"]: p.get("name", p["id"]) for p in manifest.get("packs", [])}

    preset_name = preset_override if preset_override is not None else vtpl.get("preset")
    if preset_name:
        if preset_name not in valid_presets:
            hint = _did_you_mean(preset_name, valid_presets.keys())
            raise SystemExit(f"Error: unknown preset '{preset_name}'{hint}")

    if packs_override is not None:
        for pid in packs_override:
            if pid not in valid_packs:
                hint = _did_you_mean(pid, valid_packs)
                raise SystemExit(f"Error: unknown pack '{pid}' in manifest.json{hint}")
        packs = _dedup(list(packs_override))
        placeholders["TECH_STACK"] = (
            ", ".join(pack_name_by_id.get(pid, pid) for pid in packs) if packs else "General / Polyglot"
        )
    else:
        packs = list(vtpl.get("packs", []))

    if domains_override is not None:
        for did in domains_override:
            if did not in valid_domains:
                hint = _did_you_mean(did, valid_domains)
                raise SystemExit(f"Error: unknown domain '{did}' in manifest.json{hint}")
        domains = _dedup(list(domains_override))
    else:
        domains = list(vtpl.get("domains", []))

    if preset_name:
        domains = _dedup(list(valid_presets[preset_name].get("domains", [])) + domains)

    if shims_override is not None:
        for sid in shims_override:
            if sid not in valid_shims:
                hint = _did_you_mean(sid, valid_shims)
                raise SystemExit(f"Error: unknown shim '{sid}' in manifest.json{hint}")
        shims = _dedup(list(shims_override))
    else:
        shims = list(vtpl.get("shims", ["claude", "cursor", "copilot"]))

    posture = (posture_override or vtpl.get("posture") or "standard").strip().lower()
    if posture not in VALID_POSTURES:
        raise SystemExit(f"Error: invalid posture '{posture}' (expected one of {', '.join(VALID_POSTURES)})")

    if single_agent:
        multi_agent = False
    elif multi_agent_override is not None:
        multi_agent = bool(multi_agent_override)
    else:
        multi_agent = bool(vtpl.get("multiAgentDefault", True))

    eff_emit_commands = bool(emit_commands or vtpl.get("emitCommands", False))
    if no_emit_agents:
        eff_emit_agents = False
    elif emit_agents:
        eff_emit_agents = True
    else:
        eff_emit_agents = bool(vtpl.get("emitAgents", False))
    eff_emit_glob = bool(emit_glob_shims or vtpl.get("emitGlobShims", False))
    eff_stealth = bool(stealth or vtpl.get("stealth", False))

    placeholders["PROJECT_NAME"] = _scrub_placeholder_tokens(str(placeholders.get("PROJECT_NAME") or target.name or "project"))
    placeholders["PROJECT_SUMMARY"] = _extract_project_summary(target)
    placeholders["CANONICAL_EXAMPLE_ROWS"] = _build_canonical_example_rows(target)

    legacy_dirs = [d for d in ("legacy", "deprecated", "old", "archive") if (target / d).is_dir()]
    if legacy_dirs:
        placeholders["LEGACY_QUARANTINE"] = (
            ", ".join(f"`{d}/`" for d in legacy_dirs) + " — legacy surface; do not imitate in new modules."
        )
    else:
        placeholders["LEGACY_QUARANTINE"] = "None (greenfield / no quarantined legacy directories)."

    landmines: list[str] = []
    traits = ins.get("traits", {})
    if traits.get("noStd"):
        landmines.append("- Core crates enforce `#![no_std]`; avoid `std` imports in core paths.")
    if traits.get("forbidUnsafe"):
        landmines.append("- Production code enforces `#![forbid(unsafe_code)]`.")
    if ins.get("topology") == "multi-repo-umbrella":
        landmines.append("- `.github/` is a separate git repository; keep root commits outside `.github/`.")
    landmines.append("- Keep `AGENTS.md` under 100 lines; register new rules and skills in `.agents/INDEX.md`.")
    placeholders["KNOWN_LANDMINES"] = "\n".join(landmines)

    for ph_k, ph_v in list(placeholders.items()):
        placeholders[ph_k] = _scrub_placeholder_tokens(str(ph_v))

    cfg: dict[str, Any] = {
        "preset": preset_name,
        "packs": packs,
        "domains": domains,
        "shims": shims,
        "posture": posture,
        "multiAgentDefault": multi_agent,
        "emitCommands": eff_emit_commands,
        "emitAgents": eff_emit_agents,
        "emitGlobShims": eff_emit_glob,
        "stealth": eff_stealth,
        "placeholders": placeholders,
    }

    saved_defaults_str: str | None = None
    if save_defaults:
        save_p = (
            defaults_path.expanduser().resolve()
            if defaults_path is not None
            else (Path.home() / ".interlinked.json")
        )
        existing_def: dict[str, Any] = {}
        if save_p.is_file():
            try:
                loaded_d = json.loads(save_p.read_text(encoding="utf-8"))
                if isinstance(loaded_d, dict):
                    existing_def = loaded_d
            except (OSError, json.JSONDecodeError):
                pass
        existing_def.update(
            {
                "shims": shims,
                "posture": posture,
                "multiAgentDefault": multi_agent,
                "emitCommands": eff_emit_commands,
                "emitAgents": eff_emit_agents,
                "emitGlobShims": eff_emit_glob,
                "defaultDomains": domains,
            }
        )
        _write_text(save_p, json.dumps(existing_def, indent=2) + "\n", _detect_newline(target), dry_run=dry_run)
        saved_defaults_str = str(save_p)
        if not quiet:
            print(f"{'WOULD WRITE' if dry_run else 'WRITE'}: {save_p}")

    rc, apply_res = _apply_from_config(
        kit_root,
        target,
        cfg,
        posture_arg=posture,
        stealth_arg=eff_stealth,
        dry_run=dry_run,
        emit_glob_arg=eff_emit_glob,
        single_agent_arg=not multi_agent,
        emit_commands_arg=eff_emit_commands,
        emit_agents_arg=eff_emit_agents,
        no_emit_agents_arg=not eff_emit_agents,
        force_arg=force,
        quiet=quiet,
    )
    summary_payload: dict[str, Any] = {
        "ok": rc == 0,
        "target": str(target),
        "topology": ins["topology"],
        "preset": preset_name,
        "packs": packs,
        "domains": domains,
        "shims": shims,
        "posture": posture,
        "multiAgentDefault": multi_agent,
        "emitCommands": eff_emit_commands,
        "emitAgents": eff_emit_agents,
        "emitGlobShims": eff_emit_glob,
        "stealth": eff_stealth,
        "dryRun": dry_run,
        "savedDefaultsPath": saved_defaults_str,
        "placeholders": placeholders,
        "writtenFiles": apply_res.get("writtenFiles", []),
    }
    return rc, summary_payload


def cmd_init(args: argparse.Namespace) -> int:
    packs_ov = [x.strip() for x in args.packs.split(",") if x.strip()] if args.packs is not None else None
    domains_ov = [x.strip() for x in args.domains.split(",") if x.strip()] if args.domains is not None else None
    shims_ov = [x.strip() for x in args.shims.split(",") if x.strip()] if args.shims is not None else None
    def_path = Path(args.defaults_path) if args.defaults_path else None
    rc, payload = _evaluate_init(
        Path(args.target),
        Path(args.kit_root),
        preset_override=args.preset,
        packs_override=packs_ov,
        domains_override=domains_ov,
        shims_override=shims_ov,
        posture_override=args.posture,
        single_agent=bool(args.single_agent),
        emit_commands=bool(args.emit_commands),
        emit_agents=bool(args.emit_agents),
        no_emit_agents=bool(args.no_emit_agents),
        emit_glob_shims=bool(args.emit_glob_shims),
        stealth=bool(args.stealth),
        save_defaults=bool(args.save_defaults),
        defaults_path=def_path,
        dry_run=bool(args.dry_run),
        force=bool(args.force),
        quiet=bool(args.json),
    )
    if args.json:
        print(json.dumps(payload, indent=2))
    return rc


# ---------------------------------------------------------------------------
# 9. Deterministic Multi-Agent Orchestrator (orchestrate plan | verify | status)
# ---------------------------------------------------------------------------

CONTRACT_EXTS = {".h", ".hpp", ".hh", ".proto", ".graphql", ".gql", ".avsc", ".fbs", ".capnp"}
CONTRACT_STEMS = {
    "types", "type", "schema", "schemas", "contract", "contracts",
    "interface", "interfaces", "protocol", "protocols", "openapi",
}


def _is_contract_or_schema_file(rel_posix: str) -> bool:
    rel = _posix(rel_posix)
    name_low = Path(rel).name.lower()
    if name_low.endswith(".d.ts"):
        return True
    p = Path(name_low)
    if p.suffix in CONTRACT_EXTS:
        return True
    stem = p.stem
    if stem in CONTRACT_STEMS:
        return True
    return stem.endswith(("_types", "_schema", "_schemas", "_contract", "_contracts", ".schema", ".types"))


def _mine_cochange_couplings(
    target: Path,
    min_commits: int = 2,
    min_confidence: float = 0.6,
    max_commits: int = 200,
) -> list[dict[str, Any]]:
    chk = _git(target, "rev-parse", "--is-inside-work-tree")
    if not chk or chk.returncode != 0:
        return []
    log_res = _git(
        target,
        "log",
        "-n",
        str(max_commits),
        "--name-only",
        "--pretty=format:---COMMIT---",
        timeout=15,
    )
    if not log_res or log_res.returncode != 0:
        return []

    file_counts: dict[str, int] = {}
    co_counts: dict[tuple[str, str], int] = {}
    for block in log_res.stdout.split("---COMMIT---"):
        files = sorted(set(_posix(ln.strip()) for ln in block.splitlines() if ln.strip()))
        if not files or len(files) > 30:
            continue
        for f in files:
            file_counts[f] = file_counts.get(f, 0) + 1
        for i, a in enumerate(files):
            for b in files[i + 1 :]:
                co_counts[(a, b)] = co_counts.get((a, b), 0) + 1

    couplings: list[dict[str, Any]] = []
    for (a, b), co in sorted(co_counts.items()):
        if co < min_commits:
            continue
        ca, cb = file_counts.get(a, 0), file_counts.get(b, 0)
        if ca == 0 or cb == 0:
            continue
        conf_a = co / ca
        conf_b = co / cb
        max_conf = max(conf_a, conf_b)
        if max_conf < min_confidence:
            continue
        if not (target / a).is_file() or not (target / b).is_file():
            continue
        if _is_governance_companion_path(a) or _is_governance_companion_path(b):
            continue
        couplings.append(
            {
                "fileA": a,
                "fileB": b,
                "coChanges": co,
                "confidence": round(max_conf, 3),
                "confidenceAtoB": round(conf_a, 3),
                "confidenceBtoA": round(conf_b, 3),
            }
        )
    couplings.sort(key=lambda c: (-c["confidence"], -c["coChanges"], c["fileA"], c["fileB"]))
    return couplings


def _parse_shards_spec(
    target: Path, shards_spec: str
) -> tuple[list[tuple[str, list[str]]], list[dict[str, Any]], str | None]:
    entries = [seg.strip() for seg in shards_spec.split(";") if seg.strip()]
    if not entries:
        return [], [], "Empty --shards specification."

    shards: list[tuple[str, list[str]]] = []
    seen_ids: set[str] = set()
    for idx, seg in enumerate(entries, start=1):
        if ":" in seg:
            raw_id, raw_globs = seg.split(":", 1)
            wid = raw_id.strip()
        else:
            wid = f"worker-{idx}"
            raw_globs = seg
        if not wid:
            return [], [], f"Empty worker ID in --shards segment {seg!r}."
        if wid in seen_ids:
            return [], [], f"Duplicate worker ID '{wid}' in --shards."
        globs = _dedup([_posix(g.strip()) for g in raw_globs.split(",") if g.strip()])
        if not globs:
            return [], [], f"Worker '{wid}' in --shards has no file globs."
        seen_ids.add(wid)
        shards.append((wid, globs))

    overlaps: list[dict[str, Any]] = []
    for i in range(len(shards)):
        w1, globs1 = shards[i]
        for j in range(i + 1, len(shards)):
            w2, globs2 = shards[j]
            for g1 in globs1:
                for g2 in globs2:
                    if _globs_overlap(target, g1, g2):
                        overlaps.append(
                            {"workerA": w1, "globA": g1, "workerB": w2, "globB": g2}
                        )
    if overlaps:
        ov0 = overlaps[0]
        err = (
            f"Overlapping shard globs rejected: {ov0['workerA']} ('{ov0['globA']}') overlaps "
            f"{ov0['workerB']} ('{ov0['globB']}'). Worker file leases must be provably disjoint."
        )
        return shards, overlaps, err
    return shards, [], None


def _module_bucket_for_file(rel_posix: str) -> str:
    parts = Path(_posix(rel_posix)).parts
    if len(parts) >= 3 and parts[0] in ("crates", "packages", "apps", "services", "libs", "modules", "src", "pkg", "lib"):
        return f"{parts[0]}/{parts[1]}"
    if len(parts) >= 2:
        return parts[0]
    return _posix(rel_posix)


def _auto_partition_shards(
    target: Path,
    candidate_files: list[str],
    couplings: list[dict[str, Any]],
    out_edges: dict[str, dict[str, float]],
    workers: int,
    all_repo_files: list[str],
) -> list[tuple[str, list[str], list[str]]]:
    cands = sorted({f for f in candidate_files if f and not _is_governance_companion_path(f)})
    cand_set = set(cands)
    # Pull in high-confidence co-change partners so coupled files are kept together in the same shard!
    added_partners = True
    while added_partners:
        added_partners = False
        for cp in couplings:
            a, b = cp["fileA"], cp["fileB"]
            if a in cand_set and b not in cand_set:
                cand_set.add(b)
                added_partners = True
            elif b in cand_set and a not in cand_set:
                cand_set.add(a)
                added_partners = True
    cands = sorted(cand_set)

    if not cands:
        default_glob = ["src/**"] if not (target / "lib").is_dir() else ["lib/**"]
        return [("worker-1", default_glob, [])]

    parent: dict[str, str] = {f: f for f in cands}

    def find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a: str, b: str) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            if ra < rb:
                parent[rb] = ra
            else:
                parent[ra] = rb

    # 1. Hard constraint: historically co-change coupled files (>= 0.6) MUST stay in the same shard.
    for cp in couplings:
        a, b = cp["fileA"], cp["fileB"]
        if a in parent and b in parent:
            union(a, b)

    # 2. Keep dedicated unit tests with their corresponding source module when both are in scope.
    non_tests = [f for f in cands if not _is_test_file(f)]
    tests = [f for f in cands if _is_test_file(f)]
    for sf in non_tests:
        st = _extract_target_stem(sf)
        if not st:
            continue
        for tf in tests:
            if _test_matches_stem(tf, st):
                union(sf, tf)

    def current_groups() -> list[list[str]]:
        buckets: dict[str, list[str]] = {}
        for f in cands:
            buckets.setdefault(find(f), []).append(f)
        return [sorted(v) for _, v in sorted(buckets.items(), key=lambda kv: kv[0])]

    groups = current_groups()

    # 3. If more groups than requested workers, merge groups sharing module directory first, then balance sizes.
    if len(groups) > workers:
        by_mod: dict[str, list[str]] = {}
        for g in groups:
            mods = {_module_bucket_for_file(f) for f in g}
            if len(mods) == 1:
                mod = next(iter(mods))
                by_mod.setdefault(mod, []).append(g[0])
        for _, reps in sorted(by_mod.items()):
            for r in reps[1:]:
                if len(current_groups()) <= workers:
                    break
                union(reps[0], r)
        groups = current_groups()

    while len(groups) > workers:
        groups.sort(key=lambda g: (len(g), g[0]))
        smallest = groups[0]
        best_idx = 1
        best_affinity = -1.0
        for idx in range(1, len(groups)):
            other = groups[idx]
            aff = 0.0
            for u in smallest:
                for v in other:
                    aff += out_edges.get(u, {}).get(v, 0.0) + out_edges.get(v, {}).get(u, 0.0)
            if _module_bucket_for_file(smallest[0]) == _module_bucket_for_file(other[0]):
                aff += 5.0
            # Prefer higher affinity, then smaller target group for balanced load
            score = aff * 100.0 - len(other)
            if idx == 1 or score > best_affinity:
                best_affinity = score
                best_idx = idx
        union(smallest[0], groups[best_idx][0])
        groups = current_groups()

    # Order groups deterministically (largest / primary first)
    groups.sort(key=lambda g: (-len(g), g[0]))

    # 4. Compress each group's file list into compact, provably disjoint globs
    non_gov_repo = [f for f in all_repo_files if not _is_governance_companion_path(f)]
    assigned_union = set(cands)
    unassigned_repo = [f for f in non_gov_repo if f not in assigned_union]

    result_shards: list[tuple[str, list[str], list[str]]] = []
    for idx, gfiles in enumerate(groups, start=1):
        wid = f"worker-{idx}"
        gset = set(gfiles)
        other_assigned = assigned_union - gset

        # Try clean directory prefixes owned exclusively by this worker
        cand_dirs: set[str] = set()
        for f in gfiles:
            parts = Path(f).parts
            for depth in range(1, len(parts)):
                d_str = "/".join(parts[:depth])
                cand_dirs.add(d_str)

        chosen_dirs: list[str] = []
        # Sort shallower directories first so `src/core/**` subsumes `src/core/sub/**`
        for d_str in sorted(cand_dirs, key=lambda s: (s.count("/"), s)):
            pfx = d_str + "/"
            if any(d_str.startswith(prev + "/") for prev in chosen_dirs):
                continue
            if any(of.startswith(pfx) for of in other_assigned):
                continue
            if any(uf.startswith(pfx) for uf in unassigned_repo):
                continue
            owned_in_dir = [f for f in gfiles if f.startswith(pfx)]
            if owned_in_dir:
                chosen_dirs.append(d_str)

        globs: list[str] = [f"{d}/**" for d in chosen_dirs]
        for f in gfiles:
            if not any(f.startswith(d + "/") for d in chosen_dirs):
                globs.append(f)
        result_shards.append((wid, _dedup(globs), gfiles))

    # Final mathematical disjointness guard across all emitted worker globs
    has_overlap = False
    for i in range(len(result_shards)):
        for j in range(i + 1, len(result_shards)):
            for g1 in result_shards[i][1]:
                for g2 in result_shards[j][1]:
                    if _globs_overlap(target, g1, g2):
                        has_overlap = True
                        break
    if has_overlap:
        result_shards = [(wid, list(gfiles), gfiles) for wid, _, gfiles in result_shards]

    return result_shards


def _detect_default_test_cmd(target: Path) -> str:
    if (target / "Cargo.toml").is_file():
        return "cargo test"
    if (target / "package.json").is_file():
        return "npm test"
    if (target / "go.mod").is_file():
        return "go test ./..."
    if (target / "pyproject.toml").is_file() or (target / "pytest.ini").is_file():
        txt = _read_bounded_text(target / "pyproject.toml", 16384) if (target / "pyproject.toml").is_file() else ""
        if "pytest" in txt.lower() or (target / "pytest.ini").is_file():
            return "pytest -q"
    return "python -m unittest discover -s tests -v"


def _git_worktree_changed_files(target: Path) -> list[str]:
    """Return sorted repo-relative uncommitted/staged/untracked files without HEAD~1 fallback."""
    target = target.resolve()
    chk = _git(target, "rev-parse", "--is-inside-work-tree")
    if not chk or chk.returncode != 0:
        return []
    found: set[str] = set()
    untracked = _git(target, "ls-files", "--others", "--exclude-standard")
    if untracked and untracked.returncode == 0:
        found.update(_posix(ln.strip()) for ln in untracked.stdout.splitlines() if ln.strip())
    for gargs in (("diff", "--name-only"), ("diff", "--cached", "--name-only")):
        res = _git(target, *gargs)
        if res and res.returncode == 0:
            found.update(_posix(ln.strip()) for ln in res.stdout.splitlines() if ln.strip())
    return sorted(found)


def _evaluate_orchestrate_plan(
    target: Path,
    goal: str,
    files_override: list[str] | None = None,
    shards_spec: str | None = None,
    workers: int = 3,
    write_tasks: bool = False,
) -> dict[str, Any]:
    target = target.resolve()
    clean_goal = " ".join(str(goal or "").splitlines()).strip()
    if not clean_goal:
        return {"ok": False, "target": str(target), "error": "Orchestration --goal must be non-empty."}
    if workers < 1 or workers > 8:
        return {
            "ok": False,
            "target": str(target),
            "error": f"--workers must be between 1 and 8 (got {workers}).",
        }

    all_repo_files, _ = _discover_inspect_paths(target)
    source_pairs = _discover_source_files(target)
    source_rels = [rel for rel, _ in source_pairs]
    all_known_files = sorted(set(all_repo_files) | set(source_rels))
    repo_module_files = sorted(
        f
        for f in all_known_files
        if Path(f).suffix.lower() in INSPECT_SOURCE_EXTS and not _is_governance_companion_path(f)
    )
    nodes, _, out_edges = _build_repo_graph(target)
    couplings = _mine_cochange_couplings(target, min_commits=2, min_confidence=0.6)

    shards_data: list[tuple[str, list[str], list[str]]] = []
    if shards_spec is not None and str(shards_spec).strip():
        parsed_shards, overlaps, err_msg = _parse_shards_spec(target, str(shards_spec))
        if err_msg is not None:
            return {
                "ok": False,
                "target": str(target),
                "goal": clean_goal,
                "error": err_msg,
                "overlaps": overlaps,
            }
        for wid, globs in parsed_shards:
            matched = sorted(
                f
                for f in all_known_files
                if not _is_governance_companion_path(f)
                and any(_lease_matches_file(f, g, target) for g in globs)
            )
            shards_data.append((wid, globs, matched))
    else:
        cand_files: list[str] = []
        if files_override:
            for raw_f in files_override:
                pat = _posix(raw_f.strip())
                if not pat:
                    continue
                if _has_glob_meta(pat) or (target / pat).is_dir():
                    norm_g = _norm_lease_glob(target, pat)
                    hits = [f for f in all_known_files if _lease_matches_file(f, norm_g, target)]
                    cand_files.extend(hits)
                else:
                    cand_files.append(pat)
        else:
            wt_chg = [
                f for f in _git_worktree_changed_files(target) if not _is_governance_companion_path(f)
            ]
            cand_files = wt_chg if wt_chg else (repo_module_files or list(source_rels))

        shards_data = _auto_partition_shards(
            target,
            cand_files,
            couplings,
            out_edges,
            workers=workers,
            all_repo_files=all_known_files,
        )

    # Map every matched file to its owning worker shard
    file_to_owner: dict[str, str] = {}
    for wid, globs, matched in shards_data:
        for mf in matched:
            file_to_owner[mf] = wid

    def _owner_of(rel_f: str) -> str | None:
        if rel_f in file_to_owner:
            return file_to_owner[rel_f]
        for wid, globs, _ in shards_data:
            if any(_lease_matches_file(rel_f, g, target) for g in globs):
                return wid
        return None

    # Co-change coupling warnings (e.g. when explicit --shards splits coupled files across workers)
    coupling_warnings: list[dict[str, Any]] = []
    for cp in couplings:
        a, b = cp["fileA"], cp["fileB"]
        oa, ob = _owner_of(a), _owner_of(b)
        if oa is None and ob is None:
            continue
        if oa != ob:
            pct = int(round(cp["confidence"] * 100))
            coupling_warnings.append(
                {
                    "fileA": a,
                    "ownerA": oa,
                    "fileB": b,
                    "ownerB": ob,
                    "coChanges": cp["coChanges"],
                    "confidence": cp["confidence"],
                    "message": (
                        f"Co-change coupling ({pct}%, {cp['coChanges']} commits): '{a}' ({oa or 'unleased'}) "
                        f"and '{b}' ({ob or 'unleased'}) are not in the same worker shard."
                    ),
                }
            )

    # Detect shared boundary / Wave 0 contract candidates:
    # (1) files imported by >= 2 distinct worker shards, OR (2) header/schema/types files in scope
    importers_by_target: dict[str, set[str]] = {}
    scoped_files: set[str] = set()
    for wid, _, matched in shards_data:
        for u in matched:
            scoped_files.add(u)
            for v in out_edges.get(u, {}):
                scoped_files.add(v)
                importers_by_target.setdefault(v, set()).add(wid)

    wave0_set: set[str] = set()
    for v, imp_workers in importers_by_target.items():
        if len(imp_workers) >= 2:
            wave0_set.add(v)
    for f in scoped_files:
        if _is_contract_or_schema_file(f):
            wave0_set.add(f)
    wave0_files = sorted(f for f in wave0_set if not _is_governance_companion_path(f))

    # Build <25-line Worker Briefs & Fresh-Context Two-Stage Gatekeeper Verifier Brief
    base_test_cmd = _detect_default_test_cmd(target)
    worker_briefs: list[dict[str, Any]] = []
    shards_summary_out: list[dict[str, Any]] = []

    for idx, (wid, globs, matched) in enumerate(shards_data, start=1):
        tid = f"O-W{idx}"
        impact_res = _evaluate_impact(target, files_override=matched[:25]) if matched else {"affectedTests": []}
        aff_tests = list(impact_res.get("affectedTests", []))
        if aff_tests and "pytest" in base_test_cmd:
            test_cmd = f"pytest -q {' '.join(aff_tests[:3])}"
        elif aff_tests and "unittest" in base_test_cmd:
            test_cmd = f"python -m unittest {' '.join(aff_tests[:3])}"
        else:
            test_cmd = base_test_cmd

        sibling_globs = [
            g for other_id, oglobs, _ in shards_data if other_id != wid for g in oglobs
        ]
        forb_parts = ["`AGENTS.md`", "`.agents/**`"] + [f"`{sg}`" for sg in sibling_globs[:6]]
        if len(sibling_globs) > 6:
            forb_parts.append(f"(+{len(sibling_globs) - 6} sibling globs)")
        lease_fmt = ", ".join(f"`{g}`" for g in globs)
        w0_note = (
            f"- **Wave 0 Frozen Contracts (Read-Only):** {', '.join(f'`{w}`' for w in wave0_files[:4])}\n"
            if wave0_files
            else ""
        )
        wbrief = (
            f"# Worker Brief: {wid} ({tid})\n\n"
            f"- **Goal:** {clean_goal}\n"
            f"- **Exclusive File Lease:** {lease_fmt}\n"
            f"- **Forbidden Paths:** {', '.join(forb_parts)}\n"
            f"{w0_note}\n"
            "## Execution Steps\n"
            "1. Read `AGENTS.md` and `.agents/INDEX.md`; edit strictly inside your Exclusive File Lease.\n"
            "2. Execute all leased subtasks continuously without pausing to ask between steps; for reversible ambiguities, isolate a recommended `[ASSUMPTION]` default and keep going.\n"
            f"3. Run targeted verification: `python .agents/interlinked.py run --target . -- {test_cmd}`\n"
            f"4. Verify lease hygiene: `python .agents/interlinked.py guard --target . --staged --owner {wid}`\n"
            f'5. Record completion: `python .agents/interlinked.py tasks --target . done --id {tid} --evidence "<cmd + pass>"`\n\n'
            "## Return Summary\n"
            "Report modified files, exact test command executed, observed pass/fail output, any `[ASSUMPTION]` defaults open to user override, and residual risks."
        )
        worker_briefs.append(
            {
                "workerId": wid,
                "taskId": tid,
                "files": globs,
                "matchedFiles": matched,
                "affectedTests": aff_tests,
                "brief": wbrief,
            }
        )
        shards_summary_out.append(
            {
                "workerId": wid,
                "taskId": tid,
                "files": globs,
                "matchedFiles": matched,
                "affectedTests": aff_tests,
            }
        )

    shards_inline = "; ".join(f"{wb['workerId']} ({', '.join(wb['files'])})" for wb in worker_briefs)
    verifier_brief = (
        "# Fresh-Context Two-Stage Gatekeeper Brief (O-VERIFY)\n\n"
        f"- **Goal Under Audit:** {clean_goal}\n"
        "- **Role:** Read-only Fresh-Context Gatekeeper (NEVER edit source files; zero builder confirmation bias).\n"
        f"- **Worker Shards:** {shards_inline}\n\n"
        "## Stage 1 — Binary Spec Compliance (PASS / FAIL)\n"
        "1. Inspect `git diff` and test assertions against every requirement of the Goal.\n"
        "2. Grade each requirement strictly `PASS` or `FAIL` with `file:line` evidence; reject tautological tests.\n\n"
        "## Stage 2 — Security, Architecture, Fitness & Test Oracle Quality\n"
        "1. Execute deterministic fan-in gate: `python .agents/interlinked.py orchestrate verify --target .`\n"
        "2. Audit trust boundaries, `.agents/fitness.json` invariants, co-change completeness, and negative/edge-case tests.\n\n"
        "## Verdict Output\n"
        "Return `VERIFIED_PASS` or `FAN_IN_BLOCKED` with Stage 1 table, Stage 2 findings, and worker-attributed remediations."
    )

    wave0_brief: str | None = None
    if wave0_files:
        w0_list = ", ".join(f"`{f}`" for f in wave0_files)
        wave0_brief = (
            "# Wave 0 Contract-Freeze Brief (O-0)\n\n"
            f"- **Goal:** {clean_goal}\n"
            f"- **Shared Contract Files:** {w0_list}\n"
            "1. Freeze public types, traits, schemas, and error contracts before parallel Wave 1 workers start.\n"
            "2. Land atomic contract definitions and close `O-0` via `python .agents/interlinked.py tasks --target . done --id O-0`."
        )

    tasks_written = False
    seeded_task_ids: list[str] = []
    if write_tasks:
        tpath = _tasks_path(target, None)
        try:
            doc = _load_tasks_doc(tpath)
        except (OSError, ValueError, json.JSONDecodeError):
            doc = {"schemaVersion": "1.0.0", "tasks": []}
        utc_now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

        preserved = [
            t
            for t in doc.get("tasks", [])
            if isinstance(t, dict)
            and str(t.get("id", "")) not in ("O-0", "O-VERIFY")
            and not re.fullmatch(r"O-W\d+", str(t.get("id", "")))
        ]
        new_orch_tasks: list[dict[str, Any]] = []
        if wave0_files:
            new_orch_tasks.append(
                {
                    "id": "O-0",
                    "title": f"Wave 0 (Contract Freeze): {clean_goal}",
                    "status": "open",
                    "priority": 1,
                    "depends": [],
                    "files": wave0_files,
                    "role": "architect",
                    "wave": 0,
                    "owner": "architect",
                    "spec": None,
                    "evidence": None,
                    "blockReason": None,
                    "createdAt": utc_now,
                    "updatedAt": utc_now,
                    "completedAt": None,
                }
            )
            seeded_task_ids.append("O-0")

        worker_deps = ["O-0"] if wave0_files else []
        worker_init_status = "open" if wave0_files else "in_progress"
        worker_ids_list: list[str] = []
        for wb in worker_briefs:
            wtid = wb["taskId"]
            worker_ids_list.append(wtid)
            seeded_task_ids.append(wtid)
            new_orch_tasks.append(
                {
                    "id": wtid,
                    "title": f"Wave 1 ({wb['workerId']}): {clean_goal}",
                    "status": worker_init_status,
                    "priority": 1,
                    "depends": list(worker_deps),
                    "files": list(wb["files"]),
                    "role": wb["workerId"],
                    "wave": 1,
                    "owner": wb["workerId"],
                    "spec": None,
                    "evidence": None,
                    "blockReason": None,
                    "createdAt": utc_now,
                    "updatedAt": utc_now,
                    "completedAt": None,
                }
            )

        new_orch_tasks.append(
            {
                "id": "O-VERIFY",
                "title": f"Wave 2 (Gatekeeper Verifier): {clean_goal}",
                "status": "open",
                "priority": 1,
                "depends": worker_ids_list,
                "files": [],
                "role": "verifier",
                "wave": 2,
                "owner": "verifier",
                "spec": None,
                "evidence": None,
                "blockReason": None,
                "createdAt": utc_now,
                "updatedAt": utc_now,
                "completedAt": None,
            }
        )
        seeded_task_ids.append("O-VERIFY")
        doc["tasks"] = preserved + new_orch_tasks
        _save_tasks_doc(tpath, doc, target)
        tasks_written = True

    return {
        "ok": True,
        "target": str(target),
        "goal": clean_goal,
        "workerCount": len(shards_summary_out),
        "shards": shards_summary_out,
        "wave0ContractFiles": wave0_files,
        "couplingWarnings": coupling_warnings,
        "tasksWritten": tasks_written,
        "seededTaskIds": seeded_task_ids,
        "briefs": {
            "wave0Brief": wave0_brief,
            "workerBriefs": worker_briefs,
            "verifierBrief": verifier_brief,
        },
        "workerBriefs": worker_briefs,
        "verifierBrief": verifier_brief,
    }


def _is_worker_task(t: dict[str, Any]) -> bool:
    tid = str(t.get("id", ""))
    role = str(t.get("role", ""))
    if tid.startswith("O-W") or role.startswith("worker") or t.get("wave") == 1:
        return True
    files = t.get("files")
    if isinstance(files, list) and files and role not in ("architect", "verifier") and tid not in ("O-0", "O-VERIFY"):
        return True
    return False


def _evaluate_orchestrate_verify(
    target: Path,
    base: str | None = None,
    strict: bool = False,
) -> dict[str, Any]:
    target = target.resolve()
    tpath = _tasks_path(target, None)
    tasks_list: list[dict[str, Any]] = []
    task_dag_errors: list[str] = []
    if tpath.is_file():
        try:
            doc = _load_tasks_doc(tpath)
            tasks_list = [t for t in doc.get("tasks", []) if isinstance(t, dict)]
            for cyc in _find_task_cycles(tasks_list):
                task_dag_errors.append(f"Task DAG dependency cycle: {' -> '.join(cyc)}")
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            task_dag_errors.append(f"Invalid {TASKS_REL}: {exc}")

    worker_tasks = [t for t in tasks_list if _is_worker_task(t)]
    wave0_tasks = [t for t in tasks_list if str(t.get("id", "")) == "O-0" or t.get("wave") == 0 or t.get("role") == "architect"]

    incomplete_workers: list[dict[str, Any]] = []
    for wt in wave0_tasks + worker_tasks:
        st = str(wt.get("status", "open"))
        if st != "done":
            incomplete_workers.append(
                {
                    "id": str(wt.get("id", "")),
                    "owner": wt.get("owner") or wt.get("role") or "unassigned",
                    "status": st,
                    "files": list(wt.get("files") or []),
                    "blockReason": wt.get("blockReason"),
                }
            )

    active_or_done_leases: list[tuple[str, list[str]]] = []
    all_worker_leases: list[tuple[str, list[str]]] = []
    for t in tasks_list:
        raw_fl = [str(g).strip() for g in (t.get("files") or []) if isinstance(g, str) and g.strip()]
        if not raw_fl:
            continue
        who = str(t.get("owner") or t.get("role") or t.get("id") or "worker")
        all_worker_leases.append((who, raw_fl))
        if t.get("status") in ("in_progress", "done"):
            active_or_done_leases.append((who, raw_fl))

    changed_files = _git_changed_files(target, base=base)
    constitution_edits: list[str] = []
    lease_escapes: list[str] = []

    has_any_leased_tasks = bool(all_worker_leases)
    for cf in changed_files:
        if cf == TASKS_REL or cf.startswith("docs/fragments/"):
            continue
        if _is_constitution_path(cf):
            constitution_edits.append(cf)
            continue
        if has_any_leased_tasks:
            covered = any(
                _lease_matches_file(cf, g, target)
                for _, globs in active_or_done_leases
                for g in globs
            )
            if not covered:
                lease_escapes.append(cf)

    def attribute_worker(rel_f: str) -> str:
        for who, globs in active_or_done_leases + all_worker_leases:
            if any(_lease_matches_file(rel_f, g, target) for g in globs):
                return who
        return "coordinator"

    verify_res = _evaluate_verify(target, changed=True, base=base)
    cochange_res = _evaluate_cochange(target, base=base)
    pr_res = _evaluate_pr_check(target, base=base)

    remediations: list[dict[str, Any]] = []
    for iw in incomplete_workers:
        reason_sfx = f" ({iw['blockReason']})" if iw.get("blockReason") else ""
        remediations.append(
            {
                "worker": str(iw["owner"]),
                "severity": "BLOCKING",
                "category": "incomplete-task",
                "file": TASKS_REL,
                "action": f"Complete task {iw['id']} (current status='{iw['status']}'{reason_sfx}) and record test evidence.",
            }
        )
    for ce in constitution_edits:
        remediations.append(
            {
                "worker": "coordinator",
                "severity": "BLOCKING",
                "category": "constitution-edit",
                "file": ce,
                "action": f"Unapproved constitution edit '{ce}' detected during worker fan-in; revert or isolate in an approved governance commit.",
            }
        )
    for le in lease_escapes:
        remediations.append(
            {
                "worker": attribute_worker(le),
                "severity": "BLOCKING",
                "category": "lease-escape",
                "file": le,
                "action": f"Modified file '{le}' falls outside active/completed worker file leases.",
            }
        )
    for derr in task_dag_errors:
        remediations.append(
            {
                "worker": "coordinator",
                "severity": "BLOCKING",
                "category": "task-dag",
                "file": TASKS_REL,
                "action": derr,
            }
        )
    for verr in verify_res.get("errors", []):
        remediations.append(
            {
                "worker": "coordinator",
                "severity": "BLOCKING",
                "category": "verify-error",
                "file": "AGENTS.md",
                "action": verr,
            }
        )
    for fv in verify_res.get("fitnessViolations", []):
        f_rel = str(fv.get("file", ""))
        remediations.append(
            {
                "worker": attribute_worker(f_rel),
                "severity": "BLOCKING",
                "category": "fitness",
                "file": f_rel,
                "action": fv.get("message", "Fitness violation"),
            }
        )
    for gv in pr_res.get("sensors", {}).get("guard", {}).get("blockingViolations", []):
        g_rel = str(gv.get("file", ""))
        remediations.append(
            {
                "worker": attribute_worker(g_rel),
                "severity": "BLOCKING",
                "category": "guard",
                "file": g_rel,
                "action": gv.get("message", "Guard violation"),
            }
        )
    for cw in cochange_res.get("warnings", []):
        cf_rel = str(cw.get("changedFile", ""))
        pct = int(round(float(cw.get("confidence", 0.0)) * 100))
        remediations.append(
            {
                "worker": attribute_worker(cf_rel),
                "severity": "WARNING",
                "category": "cochange",
                "file": cf_rel,
                "action": f"Missing historical co-change partner '{cw.get('partnerFile')}' for '{cf_rel}' ({pct}% confidence).",
            }
        )
    for sw in pr_res.get("scopeWarnings", []):
        s_files = sw.get("files") or []
        f0 = str(s_files[0]) if s_files else ""
        remediations.append(
            {
                "worker": attribute_worker(f0) if f0 else "coordinator",
                "severity": "WARNING",
                "category": f"pr-scope:{sw.get('kind', 'warning')}",
                "file": f0,
                "action": sw.get("message", "PR scope warning"),
            }
        )

    has_blocking = bool(
        incomplete_workers
        or lease_escapes
        or constitution_edits
        or task_dag_errors
        or not verify_res.get("ok", False)
        or pr_res.get("status") == "Blocked"
    )
    has_warnings = bool(
        cochange_res.get("warnings")
        or pr_res.get("scopeWarnings")
        or verify_res.get("warnings")
    )

    if has_blocking:
        verdict = "FAN_IN_BLOCKED"
    elif has_warnings:
        verdict = "NEEDS_VERIFIER_REVIEW"
    else:
        verdict = "VERIFIED_PASS"

    ok = (verdict == "VERIFIED_PASS") if strict else (verdict != "FAN_IN_BLOCKED")
    return {
        "ok": ok,
        "target": str(target),
        "base": base,
        "strict": strict,
        "verdict": verdict,
        "changedFiles": changed_files,
        "incompleteWorkers": incomplete_workers,
        "leaseEscapes": lease_escapes,
        "constitutionEdits": constitution_edits,
        "remediations": remediations,
        "sensors": {
            "verify": verify_res,
            "cochange": cochange_res,
            "prCheck": pr_res,
        },
    }


def _evaluate_orchestrate_status(target: Path) -> dict[str, Any]:
    target = target.resolve()
    lock_path = target / LOCK_REL
    lock: dict[str, Any] = {}
    if lock_path.is_file():
        try:
            loaded = json.loads(lock_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                lock = loaded
        except (OSError, json.JSONDecodeError):
            pass

    installed = (target / "AGENTS.md").is_file() or lock_path.is_file()
    multi_agent = False if lock.get("multiAgentDefault") is False else True
    posture = _load_posture(target)

    tasks_info = _evaluate_tasks_read(target)
    tasks_all = list(tasks_info.get("tasks", [])) if tasks_info.get("ok", False) or "tasks" in tasks_info else []

    waves: dict[str, list[dict[str, Any]]] = {"wave0": [], "wave1": [], "wave2": [], "other": []}
    active_leases: list[dict[str, Any]] = []
    leases_by_owner: dict[str, list[str]] = {}

    for t in tasks_all:
        tid = str(t.get("id", ""))
        role = str(t.get("role", ""))
        w_num = t.get("wave")
        if w_num == 0 or tid == "O-0" or role == "architect":
            waves["wave0"].append(t)
        elif w_num == 2 or tid == "O-VERIFY" or role == "verifier":
            waves["wave2"].append(t)
        elif _is_worker_task(t):
            waves["wave1"].append(t)
        else:
            waves["other"].append(t)

        t_files = [str(g).strip() for g in (t.get("files") or []) if isinstance(g, str) and g.strip()]
        st = str(t.get("status", "open"))
        if t_files and st in ("in_progress", "open"):
            owner = str(t.get("owner") or role or tid)
            active_leases.append({"taskId": tid, "owner": owner, "status": st, "files": t_files})
            if st == "in_progress":
                leases_by_owner[owner] = _dedup(leases_by_owner.get(owner, []) + t_files)

    counts = tasks_info.get("counts", {st: 0 for st in VALID_TASK_STATUSES})
    if not tasks_all:
        readiness = "idle"
    elif tasks_info.get("cycles") or counts.get("blocked", 0) > 0:
        readiness = "blocked"
    elif any(t.get("status") != "done" for t in waves["wave0"]):
        readiness = "wave-0-contracts"
    elif waves["wave1"] and any(t.get("status") != "done" for t in waves["wave1"]):
        readiness = "wave-1-workers"
    elif waves["wave2"] and any(t.get("status") != "done" for t in waves["wave2"]):
        readiness = "ready-for-verifier"
    elif all(t.get("status") == "done" for t in tasks_all):
        readiness = "complete"
    else:
        readiness = "active"

    return {
        "ok": bool(tasks_info.get("ok", True)),
        "target": str(target),
        "installed": installed,
        "multiAgentDefault": multi_agent,
        "posture": posture,
        "readiness": readiness,
        "counts": counts,
        "waves": {
            k: [
                {
                    "id": t.get("id"),
                    "title": t.get("title"),
                    "status": t.get("status"),
                    "owner": t.get("owner"),
                    "role": t.get("role"),
                    "files": t.get("files", []),
                    "depends": t.get("depends", []),
                    "evidence": t.get("evidence"),
                }
                for t in v
            ]
            for k, v in waves.items()
        },
        "activeLeases": active_leases,
        "leasesByOwner": leases_by_owner,
    }


def cmd_orchestrate(args: argparse.Namespace) -> int:
    target = Path(getattr(args, "target", ".") or ".").resolve()
    action = args.action
    as_json = bool(getattr(args, "json", False))

    if action == "plan":
        files_ov = [f.strip() for f in args.files.split(",") if f.strip()] if getattr(args, "files", None) else None
        payload = _evaluate_orchestrate_plan(
            target,
            goal=args.goal,
            files_override=files_ov,
            shards_spec=getattr(args, "shards", None),
            workers=int(getattr(args, "workers", 3)),
            write_tasks=bool(getattr(args, "write_tasks", False)),
        )
        if as_json:
            print(json.dumps(payload, indent=2))
        elif not payload["ok"]:
            print(f"[ERR] {payload.get('error', 'orchestrate plan failed')}")
        else:
            print(
                f"interlinked orchestrate plan: workers={payload['workerCount']}, "
                f"wave0Contracts={len(payload['wave0ContractFiles'])}, "
                f"couplingWarnings={len(payload['couplingWarnings'])}, "
                f"tasksWritten={payload['tasksWritten']}"
            )
            if payload["wave0ContractFiles"]:
                print(f"  [WAVE-0] Freeze contracts: {', '.join(payload['wave0ContractFiles'])}")
            for sh in payload["shards"]:
                print(f"  [SHARD] {sh['workerId']} ({sh['taskId']}): {', '.join(sh['files'])}")
            for cw in payload["couplingWarnings"]:
                print(f"  [COUPLING-WARN] {cw['message']}")
        return 0 if payload["ok"] else 1

    if action == "verify":
        payload = _evaluate_orchestrate_verify(
            target,
            base=getattr(args, "base", None),
            strict=bool(getattr(args, "strict", False)),
        )
        if as_json:
            print(json.dumps(payload, indent=2))
        else:
            print(
                f"interlinked orchestrate verify: verdict={payload['verdict']} "
                f"(incompleteWorkers={len(payload['incompleteWorkers'])}, "
                f"leaseEscapes={len(payload['leaseEscapes'])}, "
                f"remediations={len(payload['remediations'])})"
            )
            for rem in payload["remediations"]:
                print(f"  [{rem['severity']}:{rem['worker']}:{rem['category']}] {rem['action']}")
        return 0 if payload["ok"] else 1

    if action == "status":
        payload = _evaluate_orchestrate_status(target)
        if as_json:
            print(json.dumps(payload, indent=2))
        else:
            c = payload["counts"]
            print(
                f"interlinked orchestrate status: multiAgentDefault={'ON' if payload['multiAgentDefault'] else 'OFF'}, "
                f"posture={payload['posture']}, readiness={payload['readiness']}, "
                f"tasks={c.get('total', 0)} (open={c.get('open', 0)}, in_progress={c.get('in_progress', 0)}, "
                f"done={c.get('done', 0)}, blocked={c.get('blocked', 0)})"
            )
            for al in payload["activeLeases"]:
                print(f"  [LEASE:{al['status']}] {al['owner']} ({al['taskId']}): {', '.join(al['files'])}")
        return 0 if payload["ok"] else 1

    raise SystemExit(f"Error: unknown orchestrate action '{action}'")


# ---------------------------------------------------------------------------
# 10. Zero-Argument Smart Contextual TUI Wizard (run_tui)
# ---------------------------------------------------------------------------


def _resolve_cli_version(kit_root: Path, target: Path) -> str:
    lock_p = target / LOCK_REL
    if lock_p.is_file():
        try:
            ld = json.loads(lock_p.read_text(encoding="utf-8"))
            if isinstance(ld, dict) and isinstance(ld.get("interlinkedVersion"), str) and ld["interlinkedVersion"]:
                return ld["interlinkedVersion"]
        except (OSError, json.JSONDecodeError):
            pass
    mp = kit_root / "manifest.json"
    if mp.is_file():
        try:
            md = json.loads(mp.read_text(encoding="utf-8"))
            if isinstance(md, dict) and isinstance(md.get("version"), str) and md["version"]:
                return md["version"]
        except (OSError, json.JSONDecodeError):
            pass
    return CLI_FALLBACK_VERSION


def _estimate_inspect_token_floor(kit_root: Path, inspect_res: dict[str, Any]) -> int:
    mp = kit_root / "manifest.json"
    if not mp.is_file():
        return 1150
    try:
        manifest = json.loads(mp.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return 1150
    total_bytes = 0
    agents_tpl = kit_root / "templates/core/AGENTS.md"
    if agents_tpl.is_file():
        total_bytes += agents_tpl.stat().st_size
    shims_sel = set(inspect_res.get("shims", []))
    for s in manifest.get("shims", []):
        if s.get("id") in shims_sel:
            sp = kit_root / s.get("source", "")
            if sp.is_file():
                total_bytes += sp.stat().st_size
    # Estimate core + matched domain SKILL.md frontmatter tax (~135B per skill)
    core_skills = sum(1 for c in manifest.get("core", []) if str(c.get("target", "")).endswith("/SKILL.md"))
    dom_skills = len(inspect_res.get("domains", []))
    total_bytes += (core_skills + dom_skills) * 135
    return max(400, _estimate_tokens(total_bytes))


def _tui_select_choice(
    options: list[tuple[str, str]],
    in_stream: TextIO,
    out_stream: TextIO,
) -> str | None:
    is_tty = bool(
        getattr(in_stream, "isatty", lambda: False)()
        and in_stream is sys.stdin
        and getattr(out_stream, "isatty", lambda: False)()
    )
    valid_keys = [k for k, _ in options]
    key_hint = "/".join(valid_keys)

    if not is_tty:
        for k, label in options:
            out_stream.write(f"  [{k}] {label}\n")
        out_stream.write(f"Select [{key_hint}]: ")
        out_stream.flush()
        while True:
            raw = in_stream.readline()
            if raw == "":
                return None
            choice = raw.strip().lower()
            if choice == "":
                return valid_keys[0]
            if choice in ("quit", "exit"):
                choice = "q"
            if choice in valid_keys:
                return choice
            out_stream.write(f"Invalid option {choice!r}. Choose [{key_hint}]: ")
            out_stream.flush()

    # Interactive TTY arrow-key / hotkey menu
    idx = 0

    def render_menu(first: bool = False) -> None:
        if not first:
            out_stream.write(f"\x1b[{len(options)}A")
        for i, (k, label) in enumerate(options):
            cursor = ">" if i == idx else " "
            out_stream.write(f"\r\x1b[2K  {cursor} [{k}] {label}\n")
        out_stream.flush()

    render_menu(first=True)
    try:
        if os.name == "nt":
            import msvcrt  # type: ignore[import-not-found]

            while True:
                ch = msvcrt.getwch()
                if ch in ("\x00", "\xe0"):
                    ch2 = msvcrt.getwch()
                    if ch2 == "H":  # Up
                        idx = (idx - 1) % len(options)
                        render_menu()
                    elif ch2 == "P":  # Down
                        idx = (idx + 1) % len(options)
                        render_menu()
                elif ch in ("\r", "\n"):
                    return options[idx][0]
                elif ch == "\x03":
                    return "q"
                elif ch.lower() in ("k",):
                    idx = (idx - 1) % len(options)
                    render_menu()
                elif ch.lower() in ("j",):
                    idx = (idx + 1) % len(options)
                    render_menu()
                elif ch.lower() in valid_keys:
                    return ch.lower()
        else:
            import termios
            import tty

            fd = in_stream.fileno()
            old_settings = termios.tcgetattr(fd)
            try:
                tty.setraw(fd)
                while True:
                    ch = in_stream.read(1)
                    if not ch:
                        return None
                    if ch == "\x1b":
                        seq = in_stream.read(2)
                        if seq == "[A":
                            idx = (idx - 1) % len(options)
                            render_menu()
                        elif seq == "[B":
                            idx = (idx + 1) % len(options)
                            render_menu()
                    elif ch in ("\r", "\n"):
                        return options[idx][0]
                    elif ch == "\x03":
                        return "q"
                    elif ch.lower() == "k":
                        idx = (idx - 1) % len(options)
                        render_menu()
                    elif ch.lower() == "j":
                        idx = (idx + 1) % len(options)
                        render_menu()
                    elif ch.lower() in valid_keys:
                        return ch.lower()
            finally:
                termios.tcsetattr(fd, termios.TCSADRAIN, old_settings)
    except Exception:
        raw_line = in_stream.readline()
        if not raw_line:
            return None
        c = raw_line.strip().lower()
        return c if c in valid_keys else valid_keys[0]


def run_tui(
    kit_root: Path,
    target: Path,
    in_stream: TextIO | None = None,
    out_stream: TextIO | None = None,
    defaults_path: Path | None = None,
) -> int:
    kit_root = kit_root.resolve()
    target = target.resolve()
    inp = in_stream if in_stream is not None else sys.stdin
    out = out_stream if out_stream is not None else sys.stdout

    if not (target / "AGENTS.md").is_file():
        ins = _evaluate_inspect(target, kit_root=kit_root, defaults_path=defaults_path if (defaults_path and defaults_path.is_file()) else None)
        ver = _resolve_cli_version(kit_root, target)
        est_tok = _estimate_inspect_token_floor(kit_root, ins)
        packs_s = ", ".join(ins["packs"]) if ins["packs"] else "polyglot / greenfield"
        doms_s = ", ".join(ins["domains"][:4]) + (f" (+{len(ins['domains']) - 4} more)" if len(ins["domains"]) > 4 else "")
        if not doms_s:
            doms_s = "core baseline"

        out.write(
            f"interlinked v{ver} · Smart Bootstrap ({target.name})\n"
            f"  Detected Stacks:  {packs_s} ({ins['topology']})\n"
            f"  Matched Domains:  {doms_s}\n"
            f"  Context Floor:    ~{est_tok} tok · Multi-Agent: ON\n"
        )
        choice = _tui_select_choice(
            [
                ("1", "Apply recommended setup (Multi-Agent ON)"),
                ("2", "Apply in Stealth Mode (.git/info/exclude, zero git diff)"),
                ("3", "Apply + save as my global default (~/.interlinked.json)"),
                ("q", "Quit without changes"),
            ],
            inp,
            out,
        )
        if choice in (None, "q"):
            out.write("Exited without changes.\n")
            out.flush()
            return 0
        rc, res = _evaluate_init(
            target,
            kit_root,
            stealth=(choice == "2"),
            save_defaults=(choice == "3"),
            defaults_path=defaults_path,
            quiet=True,
        )
        mode_lbl = "Stealth Mode" if choice == "2" else ("Saved Global Defaults" if choice == "3" else "Standard Mode")
        out.write(
            f"[{'PASS' if rc == 0 else 'FAIL'}] Bootstrapped {target.name} ({mode_lbl}, "
            f"Multi-Agent={'ON' if res['multiAgentDefault'] else 'OFF'}, files={len(res['writtenFiles'])}).\n"
        )
        out.flush()
        return rc

    # Context 2: Target repository IS already bootstrapped
    while True:
        ver = _resolve_cli_version(kit_root, target)
        ost = _evaluate_orchestrate_status(target)
        posture = ost["posture"]
        ma_str = "ON" if ost["multiAgentDefault"] else "OFF"
        out.write(f"interlinked v{ver} · Posture: {posture} · Multi-Agent: {ma_str}\n")
        choice = _tui_select_choice(
            [
                ("1", "Doctor Health Dashboard (doctor)"),
                ("2", "Multi-Agent Orchestration Status (orchestrate status)"),
                ("3", "Pre-PR Readiness Check (pr-check)"),
                ("4", "Cycle Security Posture (standard -> raised -> locked)"),
                ("5", "Check Upstream Updates (check-update)"),
                ("q", "Quit"),
            ],
            inp,
            out,
        )
        if choice in (None, "q"):
            out.flush()
            return 0
        if choice == "1":
            kp = kit_root if (kit_root / "manifest.json").is_file() else None
            doc = _evaluate_doctor(target, kit_root=kp)
            out.write(f"Doctor: Score {doc['score']}/100 (Grade {doc['grade']}) — {'PASS' if doc['ok'] else 'FAIL'}\n")
            for rem in doc["remediations"][:5]:
                out.write(f"  [P{rem['priority']}:{rem['category']}] {rem['action']}\n")
        elif choice == "2":
            st = _evaluate_orchestrate_status(target)
            c = st["counts"]
            out.write(
                f"Orchestrate: Multi-Agent={'ON' if st['multiAgentDefault'] else 'OFF'}, "
                f"readiness={st['readiness']}, tasks={c.get('total', 0)} "
                f"(in_progress={c.get('in_progress', 0)}, done={c.get('done', 0)})\n"
            )
        elif choice == "3":
            pr = _evaluate_pr_check(target)
            out.write(
                f"PR Check: status={pr['status']}, ease={pr['ease']}, "
                f"logicLOC={pr['logicLocChanged']}/{pr['maxLoc']}\n"
            )
        elif choice == "4":
            cycle_order = list(VALID_POSTURES)
            cur_idx = cycle_order.index(posture) if posture in cycle_order else 0
            nxt_p = cycle_order[(cur_idx + 1) % len(cycle_order)]
            lock_path = target / LOCK_REL
            lock_obj: dict[str, Any] = {}
            if lock_path.is_file():
                try:
                    loaded_l = json.loads(lock_path.read_text(encoding="utf-8"))
                    if isinstance(loaded_l, dict):
                        lock_obj = loaded_l
                except (OSError, json.JSONDecodeError):
                    pass
            else:
                lock_obj = {"interlinkedVersion": ver, "multiAgentDefault": True}
            lock_obj["posture"] = nxt_p
            _write_text(lock_path, json.dumps(lock_obj, indent=2) + "\n", _detect_newline(target), dry_run=False)
            out.write(f"Posture cycled: {posture} -> {nxt_p}\n")
        elif choice == "5":
            kp = kit_root if (kit_root / "manifest.json").is_file() else None
            cu = _evaluate_check_update(target, kit_root=kp)
            out.write(
                f"Check-Update: {cu['status']} (installed={cu.get('installedVersion')}, "
                f"upstream={cu.get('upstreamVersion')})\n"
            )
        out.flush()


# ---------------------------------------------------------------------------
# 11. Local Zero-Dep Visual Control Center (interlinked.py ui)
# ---------------------------------------------------------------------------


def _is_loopback_host(host: str) -> bool:
    return host.strip().lower() in ("127.0.0.1", "localhost", "::1", "[::1]")


def _load_catalog_safe(kit_root: Path, lock: dict[str, Any]) -> dict[str, Any]:
    mp = kit_root / "manifest.json"
    if mp.is_file():
        m = _load_manifest(kit_root)
        return {
            "version": m.get("version", CLI_FALLBACK_VERSION),
            "packs": [{"id": p["id"], "name": p.get("name", p["id"]), "detectFiles": p.get("detectFiles", [])} for p in m.get("packs", [])],
            "domains": [{"id": d["id"], "name": d.get("name", d["id"])} for d in m.get("domains", [])],
            "presets": m.get("presets", {}),
            "shims": [{"id": s["id"], "agent": s.get("agent", s["id"]), "target": s.get("target", "")} for s in m.get("shims", [])],
        }
    return {
        "version": lock.get("interlinkedVersion", CLI_FALLBACK_VERSION),
        "packs": [{"id": p, "name": p, "detectFiles": []} for p in lock.get("packs", [])],
        "domains": [{"id": d, "name": d} for d in lock.get("domains", [])],
        "presets": {},
        "shims": [{"id": s, "agent": s, "target": ""} for s in lock.get("shims", [])],
    }


def _ui_update_packs_mode2(
    kit_root: Path,
    target: Path,
    new_packs: list[str],
    new_domains: list[str],
) -> tuple[int, dict[str, Any]]:
    lock_path = target / LOCK_REL
    if not lock_path.is_file():
        return 400, {"ok": False, "error": f"Lockfile not found at {LOCK_REL}; bootstrap repository first."}
    if not (kit_root / "manifest.json").is_file():
        return 400, {"ok": False, "error": f"Kit manifest.json not found in {kit_root}; pass --kit-root."}

    lock = json.loads(lock_path.read_text(encoding="utf-8"))
    overlay_root = _resolve_overlay_dir(None, lock.get("overlay"))
    if overlay_root is not None and not (overlay_root / "manifest.json").is_file():
        overlay_root = None
    manifest = _merge_overlay_manifest(kit_root, _load_manifest(kit_root), overlay_root)

    valid_packs = [p["id"] for p in manifest.get("packs", [])]
    valid_domains = [d["id"] for d in manifest.get("domains", [])]
    clean_packs = _dedup([str(p).strip() for p in new_packs if str(p).strip()])
    clean_domains = _dedup([str(d).strip() for d in new_domains if str(d).strip()])
    for pid in clean_packs:
        if pid not in valid_packs:
            return 400, {"ok": False, "error": f"Unknown pack '{pid}'{_did_you_mean(pid, valid_packs)}"}
    for did in clean_domains:
        if did not in valid_domains:
            return 400, {"ok": False, "error": f"Unknown domain '{did}'{_did_you_mean(did, valid_domains)}"}

    newline = _detect_newline(target)
    skip_github = (target / ".github" / ".git").exists() and not (target / ".git").exists()
    skip_patterns = list(lock.get("skipPaths", []))
    shims = list(lock.get("shims", []))
    emit_glob = bool(lock.get("emitGlobShims", False))
    emit_commands = bool(lock.get("emitCommands", False))
    emit_agents = bool(lock.get("emitAgents", False))
    seed_fitness = bool(lock.get("seedFitness", True))

    spokes, index_entries, _ = _collect_spokes(
        kit_root,
        manifest,
        clean_packs,
        clean_domains,
        shims,
        emit_glob,
        skip_patterns,
        skip_github,
        seed_fitness=False,
        emit_commands=emit_commands,
        emit_agents=emit_agents,
    )

    managed: dict[str, dict[str, str]] = dict(lock.get("managedFiles", {}))
    added: list[str] = []
    removed: list[str] = []
    skipped_customized: list[str] = []

    # Remove deselected unmodified pack files cleanly while preserving customized files!
    removed_rel_links: set[str] = set()
    for old_rel, meta in list(managed.items()):
        if old_rel == EMBED_CLI_REL or old_rel == FITNESS_REL or old_rel in spokes:
            continue
        dest_old = target / old_rel
        if not dest_old.is_file():
            managed.pop(old_rel, None)
            if old_rel.startswith(".agents/"):
                removed_rel_links.add("./" + old_rel[len(".agents/") :])
            continue
        cur_sha = _sha256(dest_old.read_bytes())
        if cur_sha == meta.get("sha256"):
            dest_old.unlink()
            managed.pop(old_rel, None)
            removed.append(old_rel)
            if old_rel.startswith(".agents/"):
                removed_rel_links.add("./" + old_rel[len(".agents/") :])
        else:
            skipped_customized.append(old_rel)

    # Add newly selected pack files without overwriting customized files
    for rel, (src_id, content) in sorted(spokes.items()):
        if rel == FITNESS_REL:
            continue
        dest = target / rel
        new_bytes = _encode(content, newline)
        new_sha = _sha256(new_bytes)
        if not dest.is_file():
            _write_text(dest, content, newline, dry_run=False)
            managed[rel] = {"source": src_id, "sha256": new_sha}
            added.append(rel)
        else:
            cur_sha = _sha256(dest.read_bytes())
            prev_meta = managed.get(rel)
            if prev_meta is not None and cur_sha == prev_meta.get("sha256"):
                if cur_sha != new_sha:
                    _write_text(dest, content, newline, dry_run=False)
                managed[rel] = {"source": src_id, "sha256": new_sha}
            elif cur_sha == new_sha:
                managed[rel] = {"source": src_id, "sha256": new_sha}
            else:
                skipped_customized.append(rel)

    # Update .agents/INDEX.md (prune links to cleanly removed pack files, merge new indexEntries)
    idx_path = target / INDEX_REL
    if idx_path.is_file():
        old_idx = idx_path.read_text(encoding="utf-8")
        if removed_rel_links:
            kept_lines = [
                ln
                for ln in old_idx.splitlines()
                if not any(f"]({rl})" in ln for rl in removed_rel_links)
            ]
            pruned_idx = "\n".join(kept_lines) + "\n"
        else:
            pruned_idx = old_idx
        updated_idx = _merge_index(pruned_idx, index_entries)
        if updated_idx != old_idx:
            _write_text(idx_path, updated_idx, newline, dry_run=False)

    # Seed .agents/fitness.json non-destructively (preserving all existing rules)
    fit_path = target / FITNESS_REL
    if seed_fitness and fit_path.is_file():
        pack_defs = [_load_pack(kit_root, manifest, "packs", p) for p in clean_packs] + [
            _load_pack(kit_root, manifest, "domains", d) for d in clean_domains
        ]
        cur_fit = fit_path.read_text(encoding="utf-8")
        seeded_fit = _seed_fitness_json(cur_fit, pack_defs)
        if seeded_fit != cur_fit:
            fit_data = _write_text(fit_path, seeded_fit, newline, dry_run=False)
            if FITNESS_REL in managed:
                managed[FITNESS_REL]["sha256"] = _sha256(fit_data)

    lock["packs"] = clean_packs
    lock["domains"] = clean_domains
    lock["managedFiles"] = dict(sorted(managed.items()))
    if lock.get("stealth"):
        active = ["AGENTS.md"] + list(managed.keys())
        for p in PROTECTED_FILES:
            if (target / p).is_file():
                active.append(p)
        _update_stealth_exclude(target, _collect_stealth_entries(target, active), newline, dry_run=False)

    _write_text(lock_path, json.dumps(lock, indent=2) + "\n", newline, dry_run=False)
    return 200, {
        "ok": True,
        "packs": clean_packs,
        "domains": clean_domains,
        "added": added,
        "removed": removed,
        "skippedCustomized": sorted(set(skipped_customized)),
    }


def _ui_handle_api(
    kit_root: Path,
    target: Path,
    method: str,
    path: str,
    payload: dict[str, Any],
) -> tuple[int, dict[str, Any]]:
    kit_root = kit_root.resolve()
    target = target.resolve()
    clean_path = path.split("?", 1)[0].rstrip("/") or "/"
    method_up = method.strip().upper()

    if method_up == "GET" and clean_path == "/api/state":
        lock_path = target / LOCK_REL
        lock: dict[str, Any] = {}
        if lock_path.is_file():
            try:
                ld = json.loads(lock_path.read_text(encoding="utf-8"))
                if isinstance(ld, dict):
                    lock = ld
            except (OSError, json.JSONDecodeError):
                pass
        installed = (target / "AGENTS.md").is_file() or lock_path.is_file()
        catalog = _load_catalog_safe(kit_root, lock)
        kp = kit_root if (kit_root / "manifest.json").is_file() else None
        doctor_res = _evaluate_doctor(target, kit_root=kp) if installed else None
        inspect_res = _evaluate_inspect(target, kit_root=kit_root) if (not installed and kp is not None) else None
        budget_res = _evaluate_budget(target)
        orch_res = _evaluate_orchestrate_status(target)
        auto_res = _evaluate_autonomy_show(target)
        receipt_res = _evaluate_receipt(target)
        return 200, {
            "ok": True,
            "installed": installed,
            "target": str(target),
            "manifest": catalog,
            "lock": {
                "posture": _load_posture(target),
                "multiAgentDefault": False if lock.get("multiAgentDefault") is False else True,
                "emitCommands": bool(lock.get("emitCommands", False)),
                "emitAgents": bool(lock.get("emitAgents", False)),
                "emitGlobShims": bool(lock.get("emitGlobShims", False)),
                "stealth": bool(lock.get("stealth", False)),
                "preset": lock.get("preset"),
                "packs": lock.get("packs", []),
                "domains": lock.get("domains", []),
                "shims": lock.get("shims", []),
                "interlinkedVersion": lock.get("interlinkedVersion", catalog["version"]),
            },
            "doctor": doctor_res,
            "inspect": inspect_res,
            "budget": budget_res,
            "orchestrate": orch_res,
            "autonomy": auto_res,
            "receipt": receipt_res,
        }

    if method_up == "POST" and clean_path == "/api/init":
        if not (kit_root / "manifest.json").is_file():
            return 400, {"ok": False, "error": f"Kit manifest.json not found in {kit_root}"}
        try:
            packs_arg = payload.get("packs") if isinstance(payload.get("packs"), list) else None
            domains_arg = payload.get("domains") if isinstance(payload.get("domains"), list) else None
            shims_arg = payload.get("shims") if isinstance(payload.get("shims"), list) else None
            ma_raw = payload.get("multiAgentDefault")
            ma_ov = bool(ma_raw) if isinstance(ma_raw, bool) else None
            rc, res = _evaluate_init(
                target,
                kit_root,
                preset_override=payload.get("preset"),
                packs_override=[str(x) for x in packs_arg] if packs_arg is not None else None,
                domains_override=[str(x) for x in domains_arg] if domains_arg is not None else None,
                shims_override=[str(x) for x in shims_arg] if shims_arg is not None else None,
                posture_override=payload.get("posture"),
                multi_agent_override=ma_ov,
                emit_commands=bool(payload.get("emitCommands", False)),
                emit_agents=bool(payload.get("emitAgents", False)),
                emit_glob_shims=bool(payload.get("emitGlobShims", False)),
                stealth=bool(payload.get("stealth", False)),
                force=bool(payload.get("force", False)),
                quiet=True,
            )
            return (200 if rc == 0 else 400), res
        except SystemExit as exc:
            return 400, {"ok": False, "error": str(exc)}

    if method_up == "POST" and clean_path == "/api/posture":
        new_p = str(payload.get("posture", "")).strip().lower()
        if new_p not in VALID_POSTURES:
            return 400, {"ok": False, "error": f"Invalid posture {new_p!r} (expected {', '.join(VALID_POSTURES)})"}
        lock_path = target / LOCK_REL
        if not lock_path.is_file():
            return 400, {"ok": False, "error": f"Lockfile not found at {LOCK_REL}; bootstrap repository first."}
        lock = json.loads(lock_path.read_text(encoding="utf-8"))
        prev = lock.get("posture", "standard")
        lock["posture"] = new_p
        _write_text(lock_path, json.dumps(lock, indent=2) + "\n", _detect_newline(target), dry_run=False)
        return 200, {"ok": True, "previous": prev, "posture": new_p}

    if method_up == "POST" and clean_path == "/api/multi-agent":
        if "multiAgentDefault" not in payload or not isinstance(payload.get("multiAgentDefault"), bool):
            return 400, {"ok": False, "error": "Field 'multiAgentDefault' (boolean) is required."}
        lock_path = target / LOCK_REL
        if not lock_path.is_file():
            return 400, {"ok": False, "error": f"Lockfile not found at {LOCK_REL}; bootstrap repository first."}
        lock = json.loads(lock_path.read_text(encoding="utf-8"))
        val = bool(payload["multiAgentDefault"])
        lock["multiAgentDefault"] = val
        _write_text(lock_path, json.dumps(lock, indent=2) + "\n", _detect_newline(target), dry_run=False)
        return 200, {"ok": True, "multiAgentDefault": val}

    if method_up == "POST" and clean_path == "/api/packs":
        lock_path = target / LOCK_REL
        if not lock_path.is_file():
            return 400, {"ok": False, "error": f"Lockfile not found at {LOCK_REL}; bootstrap repository first."}
        cur_lock = json.loads(lock_path.read_text(encoding="utf-8"))
        raw_packs = payload.get("packs", cur_lock.get("packs", []))
        raw_domains = payload.get("domains", cur_lock.get("domains", []))
        if not isinstance(raw_packs, list) or not isinstance(raw_domains, list):
            return 400, {"ok": False, "error": "Fields 'packs' and 'domains' must be lists."}
        return _ui_update_packs_mode2(kit_root, target, [str(x) for x in raw_packs], [str(x) for x in raw_domains])

    if method_up == "POST" and clean_path == "/api/autonomy":
        cfg = _load_autonomy_config(target)
        if "level" in payload:
            raw_lvl = str(payload["level"]).strip().lower()
            if raw_lvl not in AUTONOMY_NAME_TO_LEVEL:
                return 400, {"ok": False, "error": f"Invalid autonomy level {payload['level']!r} (expected 0-4)"}
            cfg["level"] = AUTONOMY_NAME_TO_LEVEL[raw_lvl]
            cfg["profile"] = AUTONOMY_PROFILES[cfg["level"]]
        if "stopGate" in payload:
            sg = str(payload["stopGate"]).strip().lower()
            if sg not in ("off", "warn", "enforce"):
                return 400, {"ok": False, "error": f"Invalid stopGate {sg!r} (expected off, warn, or enforce)"}
            cfg["stopGate"] = sg
        if payload.get("allowCommand"):
            fam, _ = _normalize_command_family(str(payload["allowCommand"]))
            norm = (fam or str(payload["allowCommand"])).strip().lower()
            cfg["deny"] = [x for x in cfg["deny"] if x != norm]
            if norm and norm not in cfg["allow"]:
                cfg["allow"].append(norm)
        if payload.get("denyCommand"):
            fam, _ = _normalize_command_family(str(payload["denyCommand"]))
            norm = (fam or str(payload["denyCommand"])).strip().lower()
            cfg["allow"] = [x for x in cfg["allow"] if x != norm]
            if norm and norm not in cfg["deny"]:
                cfg["deny"].append(norm)
        if payload.get("removeCommand"):
            fam, _ = _normalize_command_family(str(payload["removeCommand"]))
            norm = (fam or str(payload["removeCommand"])).strip().lower()
            cfg["allow"] = [x for x in cfg["allow"] if x != norm]
            cfg["deny"] = [x for x in cfg["deny"] if x != norm]
        _save_autonomy_config(target, cfg)
        return 200, _evaluate_autonomy_show(target)

    if method_up == "POST" and clean_path == "/api/hooks":
        agent = str(payload.get("agent", "git")).strip().lower()
        uninstall = bool(payload.get("uninstall", False))
        script_path = kit_root / "interlinked.py"
        if not script_path.is_file():
            script_path = Path(__file__).resolve()
        try:
            agents = _resolve_hook_agents(agent)
            actions = _install_hooks_for_agents(target, script_path, agents, dry_run=False, uninstall=uninstall)
        except SystemExit as exc:
            return 400, {"ok": False, "error": str(exc)}
        return 200, {"ok": True, "agent": agent, "uninstall": uninstall, "actions": actions}

    if method_up == "POST" and clean_path == "/api/orchestrate":
        comp_id = str(payload.get("completeTaskId", "") or "").strip()
        if comp_id:
            tpath = _tasks_path(target, None)
            try:
                doc = _load_tasks_doc(tpath)
            except (OSError, ValueError, json.JSONDecodeError) as exc:
                return 400, {"ok": False, "error": str(exc)}
            by_id = {str(t.get("id")): t for t in doc.get("tasks", []) if isinstance(t, dict)}
            task = by_id.get(comp_id)
            if task is None:
                return 404, {"ok": False, "error": f"Task not found: {comp_id}"}
            utc_now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            task["status"] = "done"
            if payload.get("evidence") is not None:
                task["evidence"] = str(payload["evidence"])
            task["completedAt"] = utc_now
            task["updatedAt"] = utc_now
            _save_tasks_doc(tpath, doc, target)
            return 200, {"ok": True, "action": "done", "task": task, "orchestrate": _evaluate_orchestrate_status(target)}

        goal = str(payload.get("goal", "") or "").strip()
        workers = int(payload.get("workers", 3))
        write_tasks = bool(payload.get("writeTasks", True))
        raw_files = payload.get("files")
        files_ov: list[str] | None = None
        if isinstance(raw_files, str):
            files_ov = [f.strip() for f in raw_files.split(",") if f.strip()]
        elif isinstance(raw_files, list):
            files_ov = [str(f).strip() for f in raw_files if str(f).strip()]
        plan_res = _evaluate_orchestrate_plan(
            target,
            goal=goal,
            files_override=files_ov,
            shards_spec=payload.get("shards"),
            workers=workers,
            write_tasks=write_tasks,
        )
        plan_res["status"] = _evaluate_orchestrate_status(target)
        return (200 if plan_res.get("ok") else 400), plan_res

    return 404, {"ok": False, "error": f"Unknown API endpoint: {method_up} {clean_path}"}


def _render_ui_html(csrf_token: str) -> str:
    tok_json = json.dumps(csrf_token)
    return f"""<!DOCTYPE html>
<html lang="en" data-theme="dark">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>interlinked · Visual Control Center</title>
<style>
:root {{
  --bg: #0b0f17; --panel: #131a26; --panel-2: #1b2434; --border: #28344a;
  --text: #e6edf7; --muted: #93a3bc; --accent: #4f9cf9; --ok: #2dd4bf;
  --warn: #fbbf24; --err: #f87171; --radius: 10px;
}}
html[data-theme="light"] {{
  --bg: #f4f7fb; --panel: #ffffff; --panel-2: #edf2f9; --border: #d4deec;
  --text: #111827; --muted: #52627a; --accent: #2563eb; --ok: #0d9488;
  --warn: #d97706; --err: #dc2626;
}}
* {{ box-sizing: border-box; }}
body {{
  margin: 0; font-family: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
  background: var(--bg); color: var(--text); line-height: 1.45;
}}
header {{
  display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between;
  gap: 12px; padding: 14px 22px; background: var(--panel); border-bottom: 1px solid var(--border);
}}
.brand {{ display: flex; align-items: center; gap: 10px; font-weight: 700; font-size: 1.05rem; }}
.badge {{
  font-size: 0.76rem; padding: 2px 8px; border-radius: 999px;
  background: var(--panel-2); border: 1px solid var(--border); color: var(--muted);
}}
main {{ max-width: 1240px; margin: 0 auto; padding: 20px; display: grid; gap: 18px; }}
.grid-top {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(290px, 1fr)); gap: 16px; }}
.card {{
  background: var(--panel); border: 1px solid var(--border); border-radius: var(--radius); padding: 16px;
}}
.card h2 {{ margin: 0 0 12px; font-size: 0.96rem; letter-spacing: 0.01em; }}
.gauge-wrap {{ display: flex; align-items: center; gap: 16px; }}
.bar-track {{
  height: 10px; background: var(--panel-2); border-radius: 999px; overflow: hidden; margin: 8px 0;
}}
.bar-fill {{ height: 100%; background: var(--accent); transition: width 0.25s ease; }}
.seg {{ display: inline-flex; border: 1px solid var(--border); border-radius: 8px; overflow: hidden; }}
.seg button {{
  border: 0; background: transparent; color: var(--muted); padding: 6px 12px; cursor: pointer; font-weight: 600;
}}
.seg button.active {{ background: var(--accent); color: #fff; }}
button.btn {{
  background: var(--accent); color: #fff; border: 0; border-radius: 8px;
  padding: 7px 13px; font-weight: 600; cursor: pointer;
}}
button.btn.secondary {{ background: var(--panel-2); color: var(--text); border: 1px solid var(--border); }}
button:focus-visible, input:focus-visible {{ outline: 2px solid var(--accent); outline-offset: 2px; }}
input[type="text"], input[type="number"] {{
  background: var(--panel-2); color: var(--text); border: 1px solid var(--border);
  border-radius: 7px; padding: 7px 10px;
}}
.packs-grid {{
  display: grid; grid-template-columns: repeat(auto-fill, minmax(210px, 1fr));
  gap: 8px; max-height: 260px; overflow-y: auto; margin-top: 10px;
}}
.pack-pill {{
  display: flex; align-items: center; gap: 8px; padding: 7px 10px;
  background: var(--panel-2); border: 1px solid var(--border); border-radius: 7px; font-size: 0.85rem;
}}
.waves {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 12px; margin-top: 12px; }}
.task-item {{
  background: var(--panel-2); border: 1px solid var(--border); border-radius: 8px;
  padding: 9px 11px; margin-bottom: 8px; font-size: 0.85rem;
}}
pre.brief {{
  white-space: pre-wrap; background: var(--bg); border: 1px solid var(--border);
  border-radius: 7px; padding: 10px; font-size: 0.78rem; max-height: 210px; overflow-y: auto;
}}
#toast {{ font-size: 0.84rem; color: var(--ok); min-height: 1.2em; }}
</style>
</head>
<body>
<header>
  <div class="brand">
    <span>interlinked Control Center</span>
    <span class="badge" id="verBadge">v16.0.0</span>
    <span class="badge" id="targetBadge">.</span>
  </div>
  <div style="display:flex;align-items:center;gap:10px;">
    <span id="toast" role="status" aria-live="polite"></span>
    <button class="btn secondary" id="themeBtn" type="button" aria-label="Toggle color theme">Theme</button>
  </div>
</header>
<main>
  <section class="card" id="bootstrapBanner" hidden>
    <h2>One-Click Zero-JSON Bootstrap</h2>
    <p style="margin:0 0 10px;color:var(--muted);font-size:0.9rem;" id="inspectSummary"></p>
    <div style="display:flex;gap:10px;flex-wrap:wrap;">
      <button class="btn" type="button" onclick="runInit(false)">Bootstrap Recommended (Multi-Agent ON)</button>
      <button class="btn secondary" type="button" onclick="runInit(true)">Bootstrap Stealth (.git/info/exclude)</button>
    </div>
  </section>

  <div class="grid-top">
    <section class="card" aria-label="Harness Health Score">
      <h2>Harness Health Gauge</h2>
      <div class="gauge-wrap">
        <svg width="88" height="88" viewBox="0 0 88 88" aria-hidden="true">
          <circle cx="44" cy="44" r="36" fill="none" stroke="var(--panel-2)" stroke-width="8"/>
          <circle id="gaugeArc" cx="44" cy="44" r="36" fill="none" stroke="var(--ok)" stroke-width="8"
            stroke-linecap="round" transform="rotate(-90 44 44)" stroke-dasharray="0 226.2"/>
          <text id="gaugeText" x="44" y="49" text-anchor="middle" fill="var(--text)" font-size="18" font-weight="700">--</text>
        </svg>
        <div>
          <div id="gradeLabel" style="font-weight:700;font-size:1.05rem;">Not Installed</div>
          <div id="remSummary" style="color:var(--muted);font-size:0.84rem;margin-top:4px;"></div>
        </div>
      </div>
    </section>

    <section class="card" aria-label="Context Token Rent">
      <h2>Always-Loaded Token Rent</h2>
      <div style="display:flex;justify-content:space-between;font-size:0.86rem;">
        <span id="tokFloor">0 tok</span>
        <span style="color:var(--muted);">Budget &le; 2,500 tok</span>
      </div>
      <div class="bar-track"><div class="bar-fill" id="tokBar" style="width:0%"></div></div>
      <div id="tokBreakdown" style="color:var(--muted);font-size:0.82rem;"></div>
    </section>

    <section class="card" aria-label="Posture, Multi-Agent, and Hooks">
      <h2>Posture, Multi-Agent &amp; Hooks</h2>
      <div style="margin-bottom:10px;">
        <div style="font-size:0.8rem;color:var(--muted);margin-bottom:4px;">Security Posture</div>
        <div class="seg" role="group" aria-label="Security Posture">
          <button type="button" data-posture="standard" onclick="setPosture('standard')">standard</button>
          <button type="button" data-posture="raised" onclick="setPosture('raised')">raised</button>
          <button type="button" data-posture="locked" onclick="setPosture('locked')">locked</button>
        </div>
      </div>
      <div style="margin-bottom:10px;display:flex;align-items:center;justify-content:space-between;">
        <span style="font-size:0.84rem;">Default Multi-Agent</span>
        <div class="seg" role="group" aria-label="Multi-Agent Default">
          <button type="button" id="maOn" onclick="setMultiAgent(true)">ON</button>
          <button type="button" id="maOff" onclick="setMultiAgent(false)">OFF</button>
        </div>
      </div>
      <div style="display:flex;gap:6px;flex-wrap:wrap;">
        <button class="btn" type="button" onclick="setHooks('agents', false)">Install All 8 Agent Hooks</button>
        <button class="btn secondary" type="button" onclick="setHooks('antigravity', false)">Antigravity</button>
        <button class="btn secondary" type="button" onclick="setHooks('claude', false)">Claude</button>
        <button class="btn secondary" type="button" onclick="setHooks('cursor', false)">Cursor</button>
        <button class="btn secondary" type="button" onclick="setHooks('opencode', false)">OpenCode</button>
        <button class="btn secondary" type="button" onclick="setHooks('gemini', false)">Gemini CLI</button>
        <button class="btn secondary" type="button" onclick="setHooks('codex', false)">Codex</button>
        <button class="btn secondary" type="button" onclick="setHooks('copilot', false)">Copilot</button>
        <button class="btn secondary" type="button" onclick="setHooks('windsurf', false)">Windsurf</button>
        <button class="btn secondary" type="button" onclick="setHooks('git', false)">Git</button>
      </div>
    </section>
  </div>

  <section class="card" aria-label="Per-Repo Autonomy and Proof-of-Use Telemetry">
    <h2>Per-Repo Autonomy Level (L0–L4) &amp; Proof-of-Use Receipt</h2>
    <div style="display:flex;gap:12px;flex-wrap:wrap;align-items:center;justify-content:space-between;margin-bottom:10px;">
      <div class="seg" role="group" aria-label="Autonomy Level">
        <button type="button" data-auto="0" onclick="setAutonomy(0)">L0 Supervised</button>
        <button type="button" data-auto="1" onclick="setAutonomy(1)">L1 Verify</button>
        <button type="button" data-auto="2" onclick="setAutonomy(2)">L2 Standard</button>
        <button type="button" data-auto="3" onclick="setAutonomy(3)">L3 Branch</button>
        <button type="button" data-auto="4" onclick="setAutonomy(4)">L4 Full</button>
      </div>
      <div style="display:flex;gap:8px;align-items:center;">
        <input type="text" id="allowCmdInput" placeholder="Command family (e.g. git merge)" aria-label="Allow command family">
        <button class="btn secondary" type="button" onclick="addAllowCmd()">Always Allow Family</button>
      </div>
    </div>
    <div id="autonomySummary" style="font-size:0.84rem;color:var(--muted);margin-bottom:6px;"></div>
    <div id="receiptFooter" style="font-family:monospace;font-size:0.82rem;background:var(--panel-2);padding:8px 10px;border-radius:8px;"></div>
  </section>

  <section class="card" aria-label="Multi-Agent Orchestration Board">
    <h2>Multi-Agent Orchestration Wave &amp; Task DAG</h2>
    <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;">
      <input type="text" id="goalInput" placeholder="Goal (e.g. Implement OAuth token refresh + tests)" style="flex:1;min-width:240px;" aria-label="Orchestration Goal">
      <input type="number" id="workersInput" min="1" max="8" value="3" style="width:74px;" aria-label="Worker Count">
      <button class="btn" type="button" onclick="planOrchestration()">Plan &amp; Seed Disjoint Shards</button>
    </div>
    <div class="waves" id="wavesBoard"></div>
    <div id="briefsBox" style="margin-top:10px;"></div>
  </section>

  <section class="card" aria-label="Stack and Domain Packs">
    <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;">
      <h2 style="margin:0;">Stack &amp; Domain Packs (Live Mode 2 Sync)</h2>
      <div style="display:flex;gap:8px;">
        <input type="text" id="packFilter" placeholder="Filter 40 packs..." oninput="renderPacks()" aria-label="Filter packs">
        <button class="btn" type="button" onclick="savePacks()">Apply Packs</button>
      </div>
    </div>
    <div class="packs-grid" id="packsGrid"></div>
  </section>
</main>
<script>
const CSRF_TOKEN = {tok_json};
let APP_STATE = null;
let SELECTED_PACKS = new Set();
let SELECTED_DOMAINS = new Set();

async function api(method, path, body) {{
  const opts = {{ method, headers: {{ "X-Interlinked-Token": CSRF_TOKEN }} }};
  if (body !== undefined) {{
    opts.headers["Content-Type"] = "application/json";
    opts.body = JSON.stringify(body);
  }}
  const res = await fetch(path, opts);
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || ("HTTP " + res.status));
  return data;
}}

function toast(msg) {{
  const el = document.getElementById("toast");
  el.textContent = msg;
}}

function renderPacks() {{
  if (!APP_STATE) return;
  const q = (document.getElementById("packFilter").value || "").toLowerCase();
  const grid = document.getElementById("packsGrid");
  grid.innerHTML = "";
  const items = [
    ...(APP_STATE.manifest.packs || []).map(p => ({{ ...p, group: "pack" }})),
    ...(APP_STATE.manifest.domains || []).map(d => ({{ ...d, group: "domain" }}))
  ].filter(it => !q || it.id.toLowerCase().includes(q) || (it.name || "").toLowerCase().includes(q));
  for (const it of items) {{
    const lbl = document.createElement("label");
    lbl.className = "pack-pill";
    const cb = document.createElement("input");
    cb.type = "checkbox";
    cb.checked = it.group === "pack" ? SELECTED_PACKS.has(it.id) : SELECTED_DOMAINS.has(it.id);
    cb.onchange = () => {{
      const set = it.group === "pack" ? SELECTED_PACKS : SELECTED_DOMAINS;
      if (cb.checked) set.add(it.id); else set.delete(it.id);
    }};
    const txt = document.createElement("span");
    txt.textContent = (it.group === "pack" ? "[stack] " : "[domain] ") + it.id;
    lbl.append(cb, txt);
    grid.appendChild(lbl);
  }}
}}

function renderWaves(orch) {{
  const board = document.getElementById("wavesBoard");
  board.innerHTML = "";
  if (!orch) return;
  const cols = [
    ["Wave 0 · Contracts", orch.waves.wave0 || []],
    ["Wave 1 · Parallel Workers", orch.waves.wave1 || []],
    ["Wave 2 · Blind Verifier", orch.waves.wave2 || []]
  ];
  for (const [title, list] of cols) {{
    const col = document.createElement("div");
    const h = document.createElement("div");
    h.style.cssText = "font-weight:700;font-size:0.84rem;margin-bottom:8px;color:var(--muted);";
    h.textContent = title + " (" + list.length + ")";
    col.appendChild(h);
    for (const t of list) {{
      const card = document.createElement("div");
      card.className = "task-item";
      const top = document.createElement("div");
      top.textContent = "[" + t.status + "] " + t.id + (t.owner ? " @" + t.owner : "");
      top.style.fontWeight = "600";
      const sub = document.createElement("div");
      sub.style.color = "var(--muted)";
      sub.textContent = (t.files && t.files.length) ? ("Lease: " + t.files.join(", ")) : t.title;
      card.append(top, sub);
      if (t.status !== "done") {{
        const b = document.createElement("button");
        b.className = "btn secondary";
        b.style.marginTop = "6px";
        b.textContent = "Mark Done";
        b.onclick = () => completeTask(t.id);
        card.appendChild(b);
      }}
      col.appendChild(card);
    }}
    board.appendChild(col);
  }}
}}

async function refresh() {{
  const st = await api("GET", "/api/state");
  APP_STATE = st;
  document.getElementById("verBadge").textContent = "v" + (st.lock.interlinkedVersion || st.manifest.version);
  document.getElementById("targetBadge").textContent = st.target;
  document.getElementById("bootstrapBanner").hidden = st.installed;
  if (!st.installed && st.inspect) {{
    document.getElementById("inspectSummary").textContent =
      "Detected stacks: " + (st.inspect.packs.join(", ") || "greenfield") +
      " | Domains: " + (st.inspect.domains.join(", ") || "core");
  }}
  SELECTED_PACKS = new Set(st.installed ? st.lock.packs : (st.inspect ? st.inspect.packs : []));
  SELECTED_DOMAINS = new Set(st.installed ? st.lock.domains : (st.inspect ? st.inspect.domains : []));

  const circ = 226.2;
  const score = st.doctor ? st.doctor.score : 0;
  document.getElementById("gaugeArc").setAttribute("stroke-dasharray", ((score / 100) * circ).toFixed(1) + " " + circ);
  document.getElementById("gaugeText").textContent = st.doctor ? String(score) : "--";
  document.getElementById("gradeLabel").textContent = st.doctor ? ("Grade " + st.doctor.grade + " (" + score + "/100)") : "Unbootstrapped";
  document.getElementById("remSummary").textContent = st.doctor
    ? (st.doctor.remediations.length ? st.doctor.remediations[0].action : "Zero remediations — 100% healthy.")
    : "Bootstrap to activate deterministic sensors.";

  const floor = st.budget.summary.alwaysLoadedFloor.estimatedTokens;
  document.getElementById("tokFloor").textContent = "~" + floor + " tok";
  document.getElementById("tokBar").style.width = Math.min(100, (floor / 2500) * 100).toFixed(1) + "%";
  document.getElementById("tokBreakdown").textContent =
    "Conditional: ~" + st.budget.summary.conditionalAndSharded.estimatedTokens + " tok · " +
    "Rules: ~" + st.budget.summary.onDemandRules.estimatedTokens + " tok · " +
    "Skills: ~" + st.budget.summary.onDemandSkillBodies.estimatedTokens + " tok";

  document.querySelectorAll("[data-posture]").forEach(b => {{
    b.classList.toggle("active", b.dataset.posture === st.lock.posture);
  }});
  document.querySelectorAll("[data-auto]").forEach(b => {{
    b.classList.toggle("active", st.autonomy && String(st.autonomy.level) === b.dataset.auto);
  }});
  if (st.autonomy) {{
    document.getElementById("autonomySummary").textContent =
      "Profile: L" + st.autonomy.level + " (" + st.autonomy.profile + ") · Custom Allow: " +
      (st.autonomy.customAllow.join(", ") || "none") + " · Custom Deny: " + (st.autonomy.customDeny.join(", ") || "none");
  }}
  if (st.receipt) {{
    document.getElementById("receiptFooter").textContent =
      "[" + st.receipt.status + " · " + st.receipt.totalInvocations + " runs] " + st.receipt.footer;
  }}
  document.getElementById("maOn").classList.toggle("active", !!st.lock.multiAgentDefault);
  document.getElementById("maOff").classList.toggle("active", !st.lock.multiAgentDefault);
  renderPacks();
  renderWaves(st.orchestrate);
}}

async function setAutonomy(level) {{
  await api("POST", "/api/autonomy", {{ level }});
  toast("Autonomy -> L" + level);
  await refresh();
}}
async function addAllowCmd() {{
  const cmd = document.getElementById("allowCmdInput").value.trim();
  if (!cmd) return;
  await api("POST", "/api/autonomy", {{ allowCommand: cmd }});
  document.getElementById("allowCmdInput").value = "";
  toast("Always allowed family: " + cmd);
  await refresh();
}}

async function runInit(stealth) {{
  await api("POST", "/api/init", {{ stealth, multiAgentDefault: true }});
  toast("Bootstrapped repository");
  await refresh();
}}
async function setPosture(posture) {{
  await api("POST", "/api/posture", {{ posture }});
  toast("Posture -> " + posture);
  await refresh();
}}
async function setMultiAgent(val) {{
  await api("POST", "/api/multi-agent", {{ multiAgentDefault: val }});
  toast("Multi-Agent -> " + (val ? "ON" : "OFF"));
  await refresh();
}}
async function savePacks() {{
  const r = await api("POST", "/api/packs", {{ packs: [...SELECTED_PACKS], domains: [...SELECTED_DOMAINS] }});
  toast("Synced packs (+" + r.added.length + "/-" + r.removed.length + ")");
  await refresh();
}}
async function setHooks(agent, uninstall) {{
  await api("POST", "/api/hooks", {{ agent, uninstall }});
  toast("Installed " + agent + " hooks");
}}
async function planOrchestration() {{
  const goal = document.getElementById("goalInput").value.trim();
  const workers = parseInt(document.getElementById("workersInput").value || "3", 10);
  if (!goal) {{ toast("Enter a goal first"); return; }}
  const res = await api("POST", "/api/orchestrate", {{ goal, workers, writeTasks: true }});
  const box = document.getElementById("briefsBox");
  box.innerHTML = "";
  for (const wb of (res.workerBriefs || [])) {{
    const pre = document.createElement("pre");
    pre.className = "brief";
    pre.textContent = wb.brief;
    box.appendChild(pre);
  }}
  if (res.verifierBrief) {{
    const vpre = document.createElement("pre");
    vpre.className = "brief";
    vpre.textContent = res.verifierBrief;
    box.appendChild(vpre);
  }}
  toast("Seeded " + res.workerCount + " disjoint worker shards");
  await refresh();
}}
async function completeTask(id) {{
  await api("POST", "/api/orchestrate", {{ completeTaskId: id, evidence: "Completed via Control Center" }});
  toast("Marked " + id + " done");
  await refresh();
}}
document.getElementById("themeBtn").onclick = () => {{
  const root = document.documentElement;
  root.dataset.theme = root.dataset.theme === "dark" ? "light" : "dark";
}};
refresh().catch(e => toast(e.message));
</script>
</body>
</html>
"""


def _create_ui_server(
    kit_root: Path,
    target: Path,
    host: str = "127.0.0.1",
    port: int = 8765,
    allow_remote: bool = False,
    csrf_token: str | None = None,
) -> tuple[http.server.ThreadingHTTPServer, str]:
    if not _is_loopback_host(host) and not allow_remote:
        raise ValueError(
            f"Refusing to bind non-loopback host {host!r} without --allow-remote."
        )
    kit_root_res = kit_root.resolve()
    target_res = target.resolve()
    token = csrf_token or secrets.token_urlsafe(24)
    html_bytes = _render_ui_html(token).encode("utf-8")

    class _Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A003
            return

        def _send_bytes(self, code: int, content_type: str, body: bytes) -> None:
            self.send_response(code)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'self'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src 'self' data:",
            )
            self.end_headers()
            self.wfile.write(body)

        def _send_json(self, code: int, obj: dict[str, Any]) -> None:
            self._send_bytes(code, "application/json; charset=utf-8", json.dumps(obj).encode("utf-8"))

        def do_GET(self) -> None:  # noqa: N802
            clean_p = self.path.split("?", 1)[0]
            if clean_p in ("/", "/index.html"):
                self._send_bytes(200, "text/html; charset=utf-8", html_bytes)
                return
            if clean_p.startswith("/api/"):
                code, res = _ui_handle_api(kit_root_res, target_res, "GET", clean_p, {})
                self._send_json(code, res)
                return
            self._send_json(404, {"ok": False, "error": "Not found"})

        def do_POST(self) -> None:  # noqa: N802
            clean_p = self.path.split("?", 1)[0]
            if not clean_p.startswith("/api/"):
                self._send_json(404, {"ok": False, "error": "Not found"})
                return
            provided = self.headers.get("X-Interlinked-Token", "")
            if not provided or not secrets.compare_digest(provided, token):
                self._send_json(
                    403,
                    {"ok": False, "error": "Forbidden: missing or invalid X-Interlinked-Token CSRF header."},
                )
                return
            raw_len = self.headers.get("Content-Length", "0")
            try:
                length = int(raw_len)
            except ValueError:
                self._send_json(400, {"ok": False, "error": "Invalid Content-Length"})
                return
            if length < 0 or length > 1_048_576:
                self._send_json(413, {"ok": False, "error": "Request payload too large"})
                return
            raw_body = self.rfile.read(length) if length > 0 else b"{}"
            try:
                payload = json.loads(raw_body.decode("utf-8")) if raw_body.strip() else {}
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                self._send_json(400, {"ok": False, "error": f"Invalid JSON body: {exc}"})
                return
            if not isinstance(payload, dict):
                self._send_json(400, {"ok": False, "error": "JSON payload must be an object"})
                return
            code, res = _ui_handle_api(kit_root_res, target_res, "POST", clean_p, payload)
            self._send_json(code, res)

    bind_host = "::1" if host.strip() in ("::1", "[::1]") else host.strip()
    if ":" in bind_host:
        class _V6Server(http.server.ThreadingHTTPServer):
            address_family = socket.AF_INET6

        srv: http.server.ThreadingHTTPServer = _V6Server((bind_host, int(port)), _Handler)
    else:
        srv = http.server.ThreadingHTTPServer((bind_host, int(port)), _Handler)
    return srv, token


def cmd_ui(args: argparse.Namespace) -> int:
    host = str(args.host).strip()
    if not _is_loopback_host(host) and not args.allow_remote:
        print(f"[ERR] Refusing to bind non-loopback host '{host}' without --allow-remote.")
        return 1
    srv, _ = _create_ui_server(
        Path(args.kit_root),
        Path(args.target),
        host=host,
        port=int(args.port),
        allow_remote=bool(args.allow_remote),
    )
    actual_port = srv.server_address[1]
    disp_host = f"[{host}]" if (":" in host and not host.startswith("[")) else host
    url = f"http://{disp_host}:{actual_port}"
    print(f"interlinked Visual Control Center listening at {url} (Ctrl+C to stop)")
    if not args.no_open:
        try:
            threading.Timer(0.15, lambda: webbrowser.open(url)).start()
        except Exception:
            pass
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
    return 0


JSON_SCHEMA_DRAFT_2020_12 = "https://json-schema.org/draft/2020-12/schema"


def _command_json_schemas() -> dict[str, dict[str, Any]]:
    return {
        "doctor": {
            "$schema": JSON_SCHEMA_DRAFT_2020_12,
            "$id": "https://github.com/SamKeightley/interlinked/schemas/doctor.json",
            "title": "interlinked doctor --json output",
            "type": "object",
            "required": ["ok", "target", "score", "grade", "strict", "deductions", "remediations", "sensors"],
            "properties": {
                "ok": {"type": "boolean"},
                "target": {"type": "string"},
                "score": {"type": "integer", "minimum": 0, "maximum": 100},
                "grade": {"type": "string", "enum": ["A", "B", "C", "D", "F"]},
                "strict": {"type": "boolean"},
                "deductions": {"type": "array", "items": {"type": "object"}},
                "remediations": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "required": ["priority", "category", "action"],
                        "properties": {
                            "priority": {"type": "integer"},
                            "category": {"type": "string"},
                            "action": {"type": "string"},
                        },
                    },
                },
                "sensors": {"type": "object"},
            },
        },
        "autonomy": {
            "$schema": JSON_SCHEMA_DRAFT_2020_12,
            "$id": "https://github.com/SamKeightley/interlinked/schemas/autonomy.json",
            "title": "interlinked autonomy (test/simulate/show) --json output",
            "type": "object",
            "required": ["ok", "level", "profile"],
            "properties": {
                "ok": {"type": "boolean"},
                "decision": {"type": "string", "enum": ["allow", "ask", "deny"]},
                "reason": {"type": "string"},
                "level": {"type": "integer", "minimum": 0, "maximum": 4},
                "profile": {"type": "string"},
                "families": {"type": "array", "items": {"type": "string"}},
                "matchedRule": {"type": ["string", "null"]},
                "homographWarning": {"type": ["string", "null"]},
                "configError": {"type": ["string", "null"]},
                "simulated": {"type": "boolean"},
                "command": {"type": "string"},
                "permissionOverrides": {"type": "array", "items": {"type": "string"}},
            },
        },
        "receipt": {
            "$schema": JSON_SCHEMA_DRAFT_2020_12,
            "$id": "https://github.com/SamKeightley/interlinked/schemas/receipt.json",
            "title": "interlinked receipt --json output",
            "type": "object",
            "required": ["ok", "target", "version", "posture", "autonomy", "hooks", "status", "totalInvocations", "footer"],
            "properties": {
                "ok": {"type": "boolean"},
                "target": {"type": "string"},
                "version": {"type": "string"},
                "posture": {"type": "string", "enum": list(VALID_POSTURES)},
                "autonomy": {"type": "object"},
                "hooks": {"type": "object"},
                "mcpConfigured": {"type": "boolean"},
                "status": {"type": "string", "enum": ["ACTIVE", "UNUSED"]},
                "totalInvocations": {"type": "integer", "minimum": 0},
                "distinctCommands": {"type": "array", "items": {"type": "string"}},
                "lastVerifiedAt": {"type": ["string", "null"]},
                "lastGuardAt": {"type": ["string", "null"]},
                "recentEntries": {"type": "array", "items": {"type": "object"}},
                "footer": {"type": "string"},
            },
        },
        "tasks": {
            "$schema": JSON_SCHEMA_DRAFT_2020_12,
            "$id": "https://github.com/SamKeightley/interlinked/schemas/tasks.json",
            "title": "interlinked tasks --json output",
            "type": "object",
            "required": ["ok"],
            "properties": {
                "ok": {"type": "boolean"},
                "action": {"type": "string"},
                "target": {"type": "string"},
                "file": {"type": "string"},
                "exists": {"type": "boolean"},
                "counts": {"type": "object"},
                "cycles": {"type": "array", "items": {"type": "array", "items": {"type": "string"}}},
                "staleLeases": {"type": "array", "items": {"type": "object"}},
                "reclaimedLeases": {"type": "array", "items": {"type": "object"}},
                "ready": {"type": "array", "items": {"type": "object"}},
                "tasks": {"type": "array", "items": {"type": "object"}},
                "task": {"type": "object"},
                "tree": {"type": "string"},
            },
        },
        "check": {
            "$schema": JSON_SCHEMA_DRAFT_2020_12,
            "$id": "https://github.com/SamKeightley/interlinked/schemas/check.json",
            "title": "interlinked check --json output",
            "type": "object",
            "required": ["ok", "target", "errors", "warnings", "stats"],
            "properties": {
                "ok": {"type": "boolean"},
                "target": {"type": "string"},
                "errors": {"type": "array", "items": {"type": "string"}},
                "warnings": {"type": "array", "items": {"type": "string"}},
                "stats": {
                    "type": "object",
                    "required": ["agentsLines", "rules", "skills", "shims", "posture"],
                    "properties": {
                        "agentsLines": {"type": "integer", "minimum": 0},
                        "rules": {"type": "integer", "minimum": 0},
                        "skills": {"type": "integer", "minimum": 0},
                        "shims": {"type": "integer", "minimum": 0},
                        "checkedMarkdownFiles": {"type": "integer", "minimum": 0},
                        "posture": {"type": "string"},
                        "retireTags": {"type": "integer", "minimum": 0},
                        "expiredRetireTags": {"type": "integer", "minimum": 0},
                        "managedBlocks": {"type": "integer", "minimum": 0},
                    },
                },
            },
        },
        "scan-skills": {
            "$schema": JSON_SCHEMA_DRAFT_2020_12,
            "$id": "https://github.com/SamKeightley/interlinked/schemas/scan-skills.json",
            "title": "interlinked scan-skills --json output",
            "type": "object",
            "required": ["ok", "target", "scannedFiles", "counts", "skills", "findings"],
            "properties": {
                "ok": {"type": "boolean"},
                "target": {"type": "string"},
                "scannedFiles": {"type": "integer", "minimum": 0},
                "counts": {
                    "type": "object",
                    "required": ["critical", "high", "total"],
                    "properties": {
                        "critical": {"type": "integer", "minimum": 0},
                        "high": {"type": "integer", "minimum": 0},
                        "total": {"type": "integer", "minimum": 0},
                    },
                },
                "skills": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "required": ["file", "name", "disableModelInvocation", "userInvocable", "valid"],
                        "properties": {
                            "file": {"type": "string"},
                            "name": {"type": "string"},
                            "disableModelInvocation": {"type": ["boolean", "null"]},
                            "userInvocable": {"type": ["boolean", "null"]},
                            "valid": {"type": "boolean"},
                        },
                    },
                },
                "findings": {"type": "array", "items": {"type": "object"}},
            },
        },
    }


def cmd_schema(args: argparse.Namespace) -> int:
    schemas = _command_json_schemas()
    cmd_name = getattr(args, "command_name", None)
    if cmd_name:
        key = str(cmd_name).strip().lower()
        if key not in schemas:
            hint = _did_you_mean(key, sorted(schemas.keys()))
            msg = f"Unknown schema command '{cmd_name}' (supported: {', '.join(sorted(schemas.keys()))}){hint}"
            print(json.dumps({"ok": False, "error": msg}, indent=2))
            return 1
        print(json.dumps(schemas[key], indent=2))
        return 0
    bundle = {
        "$schema": JSON_SCHEMA_DRAFT_2020_12,
        "$id": "https://github.com/SamKeightley/interlinked/schemas/all.json",
        "title": "interlinked CLI JSON Output Schemas",
        "version": CLI_FALLBACK_VERSION,
        "commands": sorted(schemas.keys()),
        "$defs": {k: {dk: dv for dk, dv in v.items() if dk != "$schema"} for k, v in schemas.items()},
    }
    print(json.dumps(bundle, indent=2))
    return 0


def main(argv: list[str] | None = None) -> int:
    default_kit = str(Path(__file__).resolve().parent)
    p = argparse.ArgumentParser(
        prog="interlinked",
        description=(
            "interlinked zero-arg TUI wizard, init, apply, inspect, orchestrate, autonomy, hook, receipt, "
            "emit-mcp, schema, ui, check, check-update, verify, budget, guard, pr-check, fragment, posture, "
            "install-hooks, cochange, impact, validate-pack, run, scan-skills, map, tasks, doctor, emit-ci, "
            "upgrade, and 18-tool read-only MCP CLI"
        ),
    )
    sub = p.add_subparsers(dest="command", required=False)

    pinit = sub.add_parser("init", help="Zero-JSON one-command repository bootstrap with automatic discovery")
    pinit.add_argument("--target", default=".")
    pinit.add_argument("--kit-root", default=default_kit)
    pinit.add_argument("-y", "--yes", action="store_true", help="Non-interactive confirmation flag")
    pinit.add_argument("--preset", default=None, help="Optional domain preset ID override")
    pinit.add_argument("--packs", default=None, help="Optional comma-separated stack pack IDs override")
    pinit.add_argument("--domains", default=None, help="Optional comma-separated domain pack IDs override")
    pinit.add_argument("--shims", default=None, help="Optional comma-separated agent shim IDs override")
    pinit.add_argument("--posture", choices=VALID_POSTURES, default=None, help="Security posture tier: standard, raised, or locked")
    pinit.add_argument("--single-agent", action="store_true", help="Set multiAgentDefault=false in lockfile")
    pinit.add_argument("--emit-commands", action="store_true", help="Emit / slash-command shims for Claude, Windsurf, and Copilot")
    pinit.add_argument("--emit-agents", action="store_true", help="Emit native subagent role shims (.claude/agents/*.md)")
    pinit.add_argument("--no-emit-agents", action="store_true", help="Disable emitting native subagent role shims")
    pinit.add_argument("--emit-glob-shims", action="store_true", help="Emit path-scoped glob rule shims")
    pinit.add_argument("--stealth", action="store_true", help="Mode 4 Stealth: exclude managed paths via .git/info/exclude")
    pinit.add_argument("--save-defaults", action="store_true", help="Save flags as personal global defaults (~/.interlinked.json)")
    pinit.add_argument("--defaults-path", default=None, help="Custom personal defaults file path (default: ~/.interlinked.json)")
    pinit.add_argument("--dry-run", action="store_true")
    pinit.add_argument("--force", action="store_true")
    pinit.add_argument("--json", action="store_true")
    pinit.set_defaults(func=cmd_init)

    pa = sub.add_parser("apply", help="Apply core templates, shims, packs, overlays, and lockfile")
    pa.add_argument("--vars", required=True)
    pa.add_argument("--target", required=True)
    pa.add_argument("--kit-root", default=default_kit)
    pa.add_argument("--overlay", default=None, help="Optional organization overlay directory containing manifest.json")
    pa.add_argument("--posture", choices=VALID_POSTURES, default=None, help="Security posture tier: standard, raised, or locked")
    pa.add_argument("--stealth", action="store_true", help="Mode 4 Stealth: exclude managed paths via .git/info/exclude without touching .gitignore")
    pa.add_argument("--dry-run", action="store_true")
    pa.add_argument("--single-agent", action="store_true", help="Set multiAgentDefault=false in lockfile")
    pa.add_argument("--emit-commands", action="store_true", help="Emit / slash-command shims for Claude, Windsurf, and Copilot")
    pa.add_argument("--emit-agents", action="store_true", help="Emit native subagent role shims (.claude/agents/*.md)")
    pa.add_argument("--no-emit-agents", action="store_true", help="Disable emitting native subagent role shims")
    pa.add_argument("--emit-glob-shims", action="store_true")
    pa.add_argument("--no-embed-cli", action="store_true", help="Do not vendor interlinked.py into .agents/interlinked.py")
    pa.add_argument("--no-seed-fitness", action="store_true", help="Do not seed pack fitnessDefaults into .agents/fitness.json")
    pa.add_argument("--force", action="store_true")
    pa.set_defaults(func=cmd_apply)

    porch = sub.add_parser("orchestrate", help="Deterministic multi-agent sharding, brief generator, and fan-in gatekeeper")
    porch.add_argument("--target", default=".")
    osub = porch.add_subparsers(dest="action", required=True)

    def _add_orch_common(sp: argparse.ArgumentParser) -> None:
        sp.add_argument("--target", default=argparse.SUPPRESS)
        sp.add_argument("--json", action="store_true")

    po_plan = osub.add_parser("plan", help="Partition work into provably disjoint worker shards + Wave 0/1/2 briefs")
    _add_orch_common(po_plan)
    po_plan.add_argument("--goal", required=True, help="Engineering goal to partition across parallel workers")
    po_plan.add_argument("--files", default=None, help="Optional comma-separated repo-relative files or globs to shard")
    po_plan.add_argument("--shards", default=None, help="Optional explicit disjoint shard spec (e.g. 'worker-1:src/core/**;worker-2:src/api/**')")
    po_plan.add_argument("--workers", type=int, default=3, help="Maximum parallel worker shards (1-8, default: 3)")
    po_plan.add_argument("--write-tasks", action="store_true", help="Write/merge Wave 0/1/2 tasks and leases into .agents/tasks.json")

    po_verify = osub.add_parser("verify", help="Post-worker deterministic fan-in gatekeeper (leases, tasks, verify, cochange, pr-check)")
    _add_orch_common(po_verify)
    po_verify.add_argument("--base", default=None, help="Optional git base ref to diff against")
    po_verify.add_argument("--strict", action="store_true", help="Exit 1 unless verdict is VERIFIED_PASS")

    po_status = osub.add_parser("status", help="Summarize multiAgentDefault, active waves, file leases, and readiness")
    _add_orch_common(po_status)

    porch.set_defaults(func=cmd_orchestrate)

    pui = sub.add_parser("ui", help="Launch local zero-dependency Visual Control Center dashboard")
    pui.add_argument("--target", default=".")
    pui.add_argument("--kit-root", default=default_kit)
    pui.add_argument("--host", default="127.0.0.1", help="Bind address (loopback-only unless --allow-remote)")
    pui.add_argument("--port", type=int, default=8765, help="Bind port (default: 8765; 0 for ephemeral)")
    pui.add_argument("--no-open", action="store_true", help="Do not automatically open the URL in a browser")
    pui.add_argument("--allow-remote", action="store_true", help="Explicitly permit binding a non-loopback host")
    pui.set_defaults(func=cmd_ui)

    pins = sub.add_parser("inspect", help="Deterministically auto-inspect a repository and emit a ready-to-edit vars.json template")
    pins.add_argument("--target", required=True)
    pins.add_argument("--kit-root", default=default_kit)
    pins.add_argument("--defaults", default=None, help="Optional personal defaults JSON path (defaults to ~/.interlinked.json if present)")
    pins.add_argument("--emit-vars", default=None, help="Optional output path to write generated vars.json template")
    pins.add_argument("--json", action="store_true")
    pins.set_defaults(func=cmd_inspect)

    pc = sub.add_parser("check", help="Deterministically validate an interlinked repository")
    pc.add_argument("--target", required=True)
    pc.add_argument("--strict-ledger", action="store_true")
    pc.add_argument("--json", action="store_true")
    pc.set_defaults(func=lambda a: run_check(Path(a.target), a.strict_ledger, a.json))

    pv = sub.add_parser("verify", help="Run check assertions plus declarative .agents/fitness.json rules")
    pv.add_argument("--target", required=True)
    pv.add_argument("--config", default=FITNESS_REL, help="Path to fitness.json (default: .agents/fitness.json)")
    pv.add_argument("--strict-ledger", action="store_true")
    pv.add_argument("--changed", action="store_true", help="Evaluate fitness rules only on git-changed files")
    pv.add_argument("--base", default=None, help="Optional git ref to diff against when --changed is active")
    pv.add_argument("--json", action="store_true")
    pv.set_defaults(func=cmd_verify)

    pb = sub.add_parser("budget", help="Measure always-loaded vs. on-demand context token rent")
    pb.add_argument("--target", required=True)
    pb.add_argument("--max-always-tokens", type=int, default=2500)
    pb.add_argument("--max-skill-desc-chars", type=int, default=300)
    pb.add_argument("--strict", action="store_true", help="Exit non-zero if any context budget threshold is exceeded")
    pb.add_argument("--json", action="store_true")
    pb.set_defaults(func=cmd_budget)

    pg = sub.add_parser("guard", help="Deterministic secret, blocked-file, AI-trailer, and posture gate")
    pg.add_argument("--target", required=True)
    pg.add_argument("--staged", action="store_true", help="Scan staged git diff, branch, stealth paths, and secrets")
    pg.add_argument("--commit-msg", default=None, help="Path to commit message file to verify (blocks AI attribution trailers)")
    pg.add_argument("--scan-paths", default=None, help="Comma-separated repo-relative file paths to scan for secrets")
    pg.add_argument("--redact-stdin", action="store_true", help="Read stdin and output secret-redacted text to stdout")
    pg.add_argument("--claude-hook", action="store_true", help="Process Claude Code PreToolUse hook JSON on stdin (exit 2 blocks)")
    pg.add_argument("--allow-main", action="store_true", help="Allow direct commits on main/master")
    pg.add_argument("--allow-ai-trailers", action="store_true", help="Allow AI attribution trailers in commit messages")
    pg.add_argument("--allow-constitution-edit", action="store_true", help="Allow staging AGENTS.md/.agents/ alongside application code")
    pg.add_argument("--allow-migration-edit", action="store_true", help="Allow modifying or deleting existing committed migration files")
    pg.add_argument("--owner", default=None, help="Active agent owner ID for task file-lease conflict detection (falls back to INTERLINKED_OWNER)")
    pg.add_argument("--json", action="store_true")
    pg.set_defaults(func=cmd_guard)

    ppr = sub.add_parser("pr-check", help="Deterministic PR scope-isolation, non-lockfile LOC budget, and readiness gate")
    ppr.add_argument("--target", default=".")
    ppr.add_argument("--base", default=None, help="Git base ref to diff against (auto-resolves origin/main, origin/master, main, master, HEAD~1, HEAD)")
    ppr.add_argument("--max-loc", type=int, default=400, help="Maximum non-lockfile logic LOC changed before flagging oversized-pr (default: 400)")
    ppr.add_argument("--strict", action="store_true", help="Exit 1 unless status is Ready-For-Draft-PR")
    ppr.add_argument("--json", action="store_true")
    ppr.set_defaults(func=cmd_pr_check)

    pfrag = sub.add_parser("fragment", help="Conflict-free append-only Markdown fragment manager")
    pfrag.add_argument("--target", default=None)
    fsub = pfrag.add_subparsers(dest="action", required=True)

    def _add_frag_common(sp: argparse.ArgumentParser) -> None:
        sp.add_argument("--target", default=argparse.SUPPRESS)
        sp.add_argument("--dir", default="docs/fragments", help="Fragment directory relative to target (default: docs/fragments)")
        sp.add_argument("--json", action="store_true")

    pf_new = fsub.add_parser("new", help="Create a conflict-free append-only Markdown fragment")
    _add_frag_common(pf_new)
    pf_new.add_argument("--title", required=True)
    pf_new.add_argument("--kind", choices=VALID_FRAGMENT_KINDS, default="changed")
    pf_new.add_argument("--id", default=None, help="Optional explicit fragment slug (rejects path traversal and existing files)")
    pf_new.add_argument("--body", default=None, help="Optional extra Markdown body under the summary bullet")

    pf_list = fsub.add_parser("list", help="List pending Markdown fragments sorted deterministically by filename")
    _add_frag_common(pf_list)

    pf_preview = fsub.add_parser("preview", help="Preview pending Markdown fragments grouped by kind without modifying files")
    _add_frag_common(pf_preview)
    pf_preview.add_argument("--heading", default=None, help="Optional heading override (default: '## Unreleased (<YYYY-MM-DD>)')")

    pf_rollup = fsub.add_parser("rollup", help="Roll up pending fragments into a target Markdown document")
    _add_frag_common(pf_rollup)
    pf_rollup.add_argument("--into", required=True, help="Target Markdown document relative to target (e.g. CHANGELOG.md)")
    pf_rollup.add_argument("--heading", default=None, help="Optional heading override (default: '## Unreleased (<YYYY-MM-DD>)')")
    pf_rollup.add_argument("--keep", action="store_true", help="Keep rolled-up fragment files on disk")
    pf_rollup.add_argument("--dry-run", action="store_true", help="Preview rolled-up section without writing or deleting")

    pfrag.set_defaults(func=cmd_fragment)

    pp = sub.add_parser("posture", help="Inspect or switch defensive security posture (standard|raised|locked)")
    pp.add_argument("--target", required=True)
    pp.add_argument("--set", dest="set_posture", choices=VALID_POSTURES, default=None)
    pp.add_argument("--json", action="store_true")
    pp.set_defaults(func=cmd_posture)

    pih = sub.add_parser(
        "install-hooks",
        help="Non-destructive installation of native lifecycle hooks (antigravity, claude, cursor, opencode, gemini, codex, copilot, windsurf, git, agents, all)",
    )
    pih.add_argument("--target", required=True)
    pih.add_argument(
        "--agent",
        default="git",
        help="Target runtime(s): git, antigravity, claude, cursor, opencode, gemini, codex, copilot, windsurf, agents (all 8 CLIs), all (9 incl. git), or CSV",
    )
    pih.add_argument("--kit-root", default=default_kit)
    pih.add_argument("--dry-run", action="store_true")
    pih.add_argument("--uninstall", action="store_true")
    pih.set_defaults(func=cmd_install_hooks)

    paut = sub.add_parser("autonomy", help="Configure per-repo autonomy level (0-4) and command-family allowlist/denylist")
    paut.add_argument("--target", default=".")
    asub = paut.add_subparsers(dest="action", required=True)

    def _add_auto_common(sp: argparse.ArgumentParser) -> None:
        sp.add_argument("--target", default=argparse.SUPPRESS)
        sp.add_argument("--json", action="store_true")

    pa_show = asub.add_parser("show", help="Display current autonomy level, allow/deny command families, and hook status")
    _add_auto_common(pa_show)

    pa_set = asub.add_parser("set", help="Set repo autonomy level (0-4 or supervised|readonly-verify|standard|branch-autonomous|full-autonomous)")
    _add_auto_common(pa_set)
    pa_set.add_argument("level", help="Autonomy level 0-4 or profile name")
    pa_set.add_argument("--stop-gate", choices=("off", "warn", "enforce"), default=None)

    pa_allow = asub.add_parser("allow", help="Always allow a command family in this repo (e.g. 'git pull', 'git merge')")
    _add_auto_common(pa_allow)
    pa_allow.add_argument("command", help="Command or command family to normalize and allow")

    pa_deny = asub.add_parser("deny", help="Always deny a command family in this repo")
    _add_auto_common(pa_deny)
    pa_deny.add_argument("command", help="Command or command family to normalize and deny")

    pa_rem = asub.add_parser("remove", help="Remove a command family from custom allow/deny lists")
    _add_auto_common(pa_rem)
    pa_rem.add_argument("command", help="Command or command family to remove")

    pa_test = asub.add_parser("test", help="Dry-run evaluate a command string against this repo's autonomy policy")
    _add_auto_common(pa_test)
    pa_test.add_argument("command", help="Exact shell command line to test")

    pa_sim = asub.add_parser("simulate", help="Pure dry-run policy simulation (no state mutation or receipt recording)")
    _add_auto_common(pa_sim)
    pa_sim.add_argument("command", help="Exact shell command line to simulate")

    pa_exp = asub.add_parser("export", help="Export command-family allowlists to host permission configs (.claude/settings.json, Antigravity)")
    _add_auto_common(pa_exp)
    pa_exp.add_argument("--agent", choices=("claude", "antigravity", "all"), default="all")
    pa_exp.add_argument("--write", action="store_true", help="Write exported configs to disk")

    paut.set_defaults(func=cmd_autonomy)

    phk = sub.add_parser("hook", help="Universal native lifecycle hook dispatcher for all 8 major coding agent CLIs")
    phk.add_argument("--runtime", choices=HOOK_RUNTIMES, default="antigravity")
    phk.add_argument("--event", choices=("session-start", "pre-tool", "post-tool", "stop"), required=True)
    phk.add_argument("--target", default=".")
    phk.set_defaults(func=cmd_hook)

    prec = sub.add_parser("receipt", help="Inspect or reset Proof-of-Use telemetry (.agents/.receipt.json)")
    prec.add_argument("--target", default=".")
    prec.add_argument("--reset", action="store_true", help="Clear recorded session receipt entries")
    prec.add_argument("--json", action="store_true")
    prec.set_defaults(func=cmd_receipt)

    pem = sub.add_parser("emit-mcp", help="Emit repo-local .mcp.json and Antigravity mcp_config.json snippet for interlinked MCP tools")
    pem.add_argument("--target", default=".")
    pem.add_argument("--out", default=MCP_REL)
    pem.add_argument("--dry-run", action="store_true")
    pem.add_argument("--json", action="store_true")
    pem.set_defaults(func=cmd_emit_mcp)

    psch = sub.add_parser("schema", help="Emit self-describing JSON Schema (Draft 2020-12) for structured CLI --json outputs")
    psch.add_argument("--command", dest="command_name", default=None, help="Optional command name (doctor|autonomy|receipt|tasks|check|scan-skills)")
    psch.add_argument("--json", action="store_true", help="Output JSON (always JSON)")
    psch.set_defaults(func=cmd_schema)

    pco = sub.add_parser("cochange", help="Temporal co-change radar flagging missing historically coupled files")
    pco.add_argument("--target", required=True)
    pco.add_argument("--base", default=None, help="Git ref to diff against (defaults to working-tree changes if dirty, else HEAD~1)")
    pco.add_argument("--min-commits", type=int, default=2)
    pco.add_argument("--min-confidence", type=float, default=0.6)
    pco.add_argument("--max-commits", type=int, default=200)
    pco.add_argument("--files", default=None, help="Comma-separated changed files override")
    pco.add_argument("--strict", action="store_true", help="Exit non-zero if missing co-change partners are detected")
    pco.add_argument("--json", action="store_true")
    pco.set_defaults(func=cmd_cochange)

    pvp = sub.add_parser("validate-pack", help="Validate a Ring 1 or Ring 2 pack.json manifest and its files")
    pvp.add_argument("--pack", required=True)
    pvp.add_argument("--kit-root", default=default_kit)
    pvp.add_argument("--json", action="store_true")
    pvp.set_defaults(func=cmd_validate_pack)

    prun = sub.add_parser("run", help="Context-efficient backpressure runner with stuck-loop circuit breaker")
    prun.add_argument("--target", required=True)
    prun.add_argument("--max-lines", type=int, default=80)
    prun.add_argument("--label", default=None)
    prun.add_argument("--reset-loop", action="store_true")
    prun.add_argument("--json", action="store_true")
    prun.add_argument("cmd", nargs=argparse.REMAINDER, help="Command to execute (prefix with --)")
    prun.set_defaults(func=cmd_run)

    pss = sub.add_parser("scan-skills", help="Supply-chain security scanner for rules, skills, shims, and skill scripts")
    pss.add_argument("--target", required=True, help="Repository directory, pack directory, or pack.json path")
    pss.add_argument("--kit-root", default=default_kit)
    pss.add_argument("--json", action="store_true")
    pss.set_defaults(func=cmd_scan_skills)

    pmap = sub.add_parser("map", help="Zero-dependency Personalized PageRank structural repo map")
    pmap.add_argument("--target", required=True)
    pmap.add_argument("--max-tokens", type=int, default=1500)
    pmap.add_argument("--focus", default=None, help="Comma-separated file paths or globs to boost 5x in PageRank")
    pmap.add_argument("--changed", action="store_true", help="Automatically boost git-changed files 5x in PageRank")
    pmap.add_argument("--base", default=None, help="Optional git ref to diff against when --changed is active")
    pmap.add_argument("--json", action="store_true")
    pmap.set_defaults(func=cmd_map)

    pimp = sub.add_parser("impact", help="Deterministic blast-radius and test-impact analyzer")
    pimp.add_argument("--target", required=True)
    pimp.add_argument("--files", default=None, help="Comma-separated target files override (defaults to git-changed files)")
    pimp.add_argument("--base", default=None, help="Optional git ref to diff against when --files is omitted")
    pimp.add_argument("--depth", type=int, default=2, help="Maximum reverse-dependency traversal depth (default: 2)")
    pimp.add_argument("--json", action="store_true")
    pimp.set_defaults(func=cmd_impact)

    ptasks = sub.add_parser("tasks", help="Dependency-aware task DAG tracker (.agents/tasks.json)")
    ptasks.add_argument("--target", default=None)
    ptasks.add_argument("--file", default=None, help="Task DAG path relative to target (default: .agents/tasks.json)")
    tsub = ptasks.add_subparsers(dest="action", required=True)

    def _add_task_common(sp: argparse.ArgumentParser) -> None:
        sp.add_argument("--target", default=argparse.SUPPRESS)
        sp.add_argument("--file", default=argparse.SUPPRESS)
        sp.add_argument("--json", action="store_true")

    pt_init = tsub.add_parser("init", help="Create empty task DAG file if missing")
    _add_task_common(pt_init)

    pt_add = tsub.add_parser("add", help="Add a task node with optional dependencies")
    _add_task_common(pt_add)
    pt_add.add_argument("--title", required=True)
    pt_add.add_argument("--id", default=None)
    pt_add.add_argument("--depends", default=None, help="Comma-separated prerequisite task IDs")
    pt_add.add_argument("--priority", type=int, default=2)
    pt_add.add_argument("--spec", default=None)

    pt_ready = tsub.add_parser("ready", help="List open tasks whose dependencies are all done")
    _add_task_common(pt_ready)

    pt_claim = tsub.add_parser("claim", help="Claim a task as in_progress")
    _add_task_common(pt_claim)
    pt_claim.add_argument("--id", required=True)
    pt_claim.add_argument("--owner", required=True)
    pt_claim.add_argument("--owner-pid", type=int, default=None, help="Optional worker process PID for liveness-coupled lease reclamation")
    pt_claim.add_argument("--files", default=None, help="Comma-separated file paths or globs leased by this task")
    pt_claim.add_argument("--force", action="store_true")

    pt_done = tsub.add_parser("done", help="Mark a task as done with optional evidence")
    _add_task_common(pt_done)
    pt_done.add_argument("--id", required=True)
    pt_done.add_argument("--evidence", default=None)

    pt_block = tsub.add_parser("block", help="Mark a task as blocked with a reason")
    _add_task_common(pt_block)
    pt_block.add_argument("--id", required=True)
    pt_block.add_argument("--reason", required=True)

    pt_list = tsub.add_parser("list", help="List tasks optionally filtered by status")
    _add_task_common(pt_list)
    pt_list.add_argument("--status", choices=VALID_TASK_STATUSES, default=None)

    pt_tree = tsub.add_parser("tree", help="Render ASCII dependency tree")
    _add_task_common(pt_tree)

    ptasks.set_defaults(func=cmd_tasks)

    pdoc = sub.add_parser("doctor", help="Unified harness health dashboard with 0-100 score and remediation plan")
    pdoc.add_argument("--target", default=".")
    pdoc.add_argument("--config", default=FITNESS_REL, help="Path to fitness.json (default: .agents/fitness.json)")
    pdoc.add_argument("--check-update", action="store_true")
    pdoc.add_argument("--kit-root", default=None)
    pdoc.add_argument("--strict", action="store_true", help="Exit non-zero if score < 100")
    pdoc.add_argument("--json", action="store_true")
    pdoc.set_defaults(func=cmd_doctor)

    peci = sub.add_parser("emit-ci", help="Generate a minimal SHA-pinned CI harness health gate workflow")
    peci.add_argument("--target", required=True)
    peci.add_argument("--provider", choices=("github",), default="github")
    peci.add_argument("--out", default=".github/workflows/interlinked.yml")
    peci.add_argument("--dry-run", action="store_true")
    peci.add_argument("--force", action="store_true")
    peci.add_argument("--json", action="store_true")
    peci.set_defaults(func=cmd_emit_ci)

    pmcp = sub.add_parser("mcp", help="Run strictly read-only JSON-RPC 2.0 MCP server over stdio")
    pmcp.add_argument("--kit-root", default=default_kit)
    pmcp.add_argument("--target", default=".")
    pmcp.set_defaults(func=cmd_mcp)

    pu = sub.add_parser("upgrade", help="Non-destructively upgrade managed spoke files from kit")
    pu.add_argument("--target", default=".")
    pu.add_argument("--kit-root", default=default_kit)
    pu.add_argument("--overlay", default=None)
    pu.add_argument("--dry-run", action="store_true")
    pu.set_defaults(func=cmd_upgrade)

    pcu = sub.add_parser("check-update", help="Compare installed interlinked version against upstream manifest.json")
    pcu.add_argument("--target", required=True)
    pcu.add_argument("--upstream-url", default=None, help="Optional upstream manifest.json HTTPS URL")
    pcu.add_argument("--kit-root", default=None, help="Optional local upstream kit directory (offline comparison)")
    pcu.add_argument("--timeout", type=float, default=3.0, help="HTTP timeout in seconds (default 3.0)")
    pcu.add_argument("--strict", action="store_true", help="Exit non-zero if behind upstream or offline")
    pcu.add_argument("--json", action="store_true")
    pcu.set_defaults(func=cmd_check_update)

    eff_argv = list(sys.argv[1:] if argv is None else argv)
    known_cmds = set(sub.choices.keys())
    if eff_argv and not eff_argv[0].startswith("-"):
        first_cmd = eff_argv[0]
        if first_cmd in SUBCOMMAND_ALIASES:
            eff_argv[0] = SUBCOMMAND_ALIASES[first_cmd]
        elif first_cmd not in known_cmds:
            hint = _did_you_mean(first_cmd, sorted(known_cmds | set(SUBCOMMAND_ALIASES.keys())))
            msg = f"Error: unknown subcommand '{first_cmd}'{hint}"
            print(msg)
            raise SystemExit(msg)

    ns = p.parse_args(eff_argv)
    if ns.command is None:
        return run_tui(Path(default_kit), Path.cwd(), in_stream=sys.stdin, out_stream=sys.stdout)
    rc = int(ns.func(ns))
    if (
        ns.command in {
            "check",
            "verify",
            "guard",
            "doctor",
            "budget",
            "map",
            "impact",
            "orchestrate",
            "run",
            "pr-check",
            "tasks",
            "autonomy",
        }
        and not getattr(ns, "dry_run", False)
        and not (ns.command == "autonomy" and getattr(ns, "action", None) == "simulate")
    ):
        raw_t = getattr(ns, "target", None)
        if raw_t:
            _record_receipt(Path(raw_t), str(ns.command), ok=(rc == 0), source="cli")
    return rc


if __name__ == "__main__":
    sys.exit(main())
