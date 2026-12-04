"""Fail CI when a change adds Ruff, Black, or strict mypy findings."""

import argparse
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

SOURCE = ("app", "migrations", "scripts")
Finding = tuple[str, str, str]


def run(root: Path, *arguments: str) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(
        [sys.executable, "-m", *arguments], cwd=root, capture_output=True, encoding="utf-8"
    )
    if result.returncode not in (0, 1) or result.stderr.strip():
        raise SystemExit(f"{arguments[0]} failed in {root}:\n{result.stderr}{result.stdout}")
    return result


def black_findings(root: Path, diff: str) -> Counter[Finding]:
    findings: Counter[Finding] = Counter()
    path = ""
    for line in diff.splitlines():
        if line.startswith("--- "):
            source = Path(line[4:].split("\t", 1)[0])
            path = (root / source).relative_to(root).as_posix()
        elif line.startswith(("+", "-")) and not line.startswith("+++ "):
            findings[path, "Black", line] += 1
    return findings


def diagnostics(root: Path, config: Path, tool: str) -> Counter[Finding]:
    if not (root / "app").is_dir():
        raise SystemExit(f"Missing application source in {root}")
    sources = [path for path in SOURCE if (root / path).is_dir()]
    if tool == "black":
        # Parallel diff writers can interleave headers on Windows and attribute
        # unchanged lines to the wrong file. Keep comparison output deterministic.
        result = run(
            root,
            tool,
            "--config",
            str(config),
            "--check",
            "--diff",
            "--quiet",
            "--workers",
            "1",
            *sources,
        )
        findings = black_findings(root, result.stdout)
    elif tool == "ruff":
        result = run(
            root,
            tool,
            "check",
            "--config",
            str(config),
            "--no-cache",
            "--no-respect-gitignore",
            "--output-format",
            "json",
            *sources,
        )
        findings = Counter(
            (Path(item["filename"]).relative_to(root).as_posix(), item["code"], item["message"])
            for item in json.loads(result.stdout)
        )
    else:
        result = run(
            root, tool, "--config-file", str(config), "--no-incremental", "--output=json", "app"
        )
        findings = Counter()
        for line in result.stdout.splitlines():
            item = json.loads(line)
            if item["severity"] == "error":
                findings[
                    Path(item["file"]).as_posix(), item["code"] or "error", item["message"]
                ] += 1
    if (result.returncode == 1) != bool(findings):
        raise SystemExit(f"Unexpected {tool} output in {root}:\n{result.stdout}")
    return findings


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "reference", type=Path, help="Extracted source from the CI comparison commit"
    )
    args = parser.parse_args()
    current = Path(__file__).resolve().parent.parent
    config = current / "pyproject.toml"
    failed = False
    for tool in ("ruff", "black", "mypy"):
        before = diagnostics(args.reference.resolve(), config, tool)
        after = diagnostics(current, config, tool)
        additions = after - before
        print(
            f"{tool}: {before.total()} reference, {after.total()} current, {additions.total()} new"
        )
        for (path, code, message), count in sorted(additions.items()):
            print(f"  {path} [{code}] {message} ({count})")
        failed |= bool(additions)
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
