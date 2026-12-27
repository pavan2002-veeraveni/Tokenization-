"""Repository secret-hygiene scanner (stdlib only, zero network calls)."""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

SKIP_DIRS = {
    ".git",
    ".venv",
    "node_modules",
    "dist",
    "__pycache__",
    ".pytest_cache",
    ".vite",
}

SKIP_FILES = {
    "package-lock.json",
    "secret_scan.py",
}

SCAN_EXTENSIONS = {
    ".py",
    ".ts",
    ".tsx",
    ".js",
    ".jsx",
    ".json",
    ".yml",
    ".yaml",
    ".toml",
    ".ini",
    ".env",
    ".md",
    ".txt",
    ".html",
    ".css",
    ".mako",
}

PATTERNS = [
    ("openai_live_key", re.compile(r"\bsk-(?!test-fake|proj-123456)[A-Za-z0-9_-]{20,}\b")),
    ("github_pat", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b")),
    ("aws_access_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("private_key_block", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
    ("bearer_literal_secret", re.compile(r"\bBearer\s+(?!supersecretvalue12345\b)[A-Za-z0-9._\-+/=]{24,}\b")),
]

# Test fixtures intentionally contain obvious synthetic strings to verify redaction.
ALLOWLIST_FILES = {
    "backend/tests/test_provider_adapter.py",
}


def main() -> int:
    findings: list[str] = []
    scanned_count = 0

    for path in ROOT.rglob("*"):
        if not path.is_file():
            continue
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        if path.name in SKIP_FILES:
            continue
        if path.suffix.lower() not in SCAN_EXTENSIONS and not path.name.startswith(".env"):
            continue

        rel = path.relative_to(ROOT).as_posix()
        if rel in ALLOWLIST_FILES:
            continue

        try:
            content = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue

        scanned_count += 1
        for line_no, line in enumerate(content.splitlines(), start=1):
            for name, pattern in PATTERNS:
                if pattern.search(line):
                    findings.append(f"{rel}:{line_no} [{name}] potential secret pattern detected")

    print(f"Scanned {scanned_count} text/source files across repository.")
    if findings:
        print(f"FAILED: Found {len(findings)} potential secret(s):")
        for f in findings:
            print(f"  - {f}")
        return 1

    print("PASS: No real secret patterns detected.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
