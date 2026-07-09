#!/usr/bin/env python3
"""
SessionEnd hook: copy the just-ended Claude Code session transcript into
.assessment/ and commit it, so it's captured automatically without the
candidate needing to remember an /export step.

Best-effort by design: nothing here should ever block Claude Code from
exiting, so every failure is swallowed after a stderr note.
"""
import json
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path


def run(cmd: list[str]) -> None:
    try:
        subprocess.run(cmd, check=True, capture_output=True, text=True)
    except Exception as exc:  # noqa: BLE001 - best-effort hook, never raise
        print(f"[capture_transcript] {' '.join(cmd)} failed: {exc}", file=sys.stderr)


def main() -> None:
    try:
        payload = json.load(sys.stdin)
    except Exception as exc:  # noqa: BLE001
        print(f"[capture_transcript] could not parse hook input: {exc}", file=sys.stderr)
        return

    transcript_path = payload.get("transcript_path")
    session_id = payload.get("session_id", "unknown-session")
    if not transcript_path or not Path(transcript_path).exists():
        print("[capture_transcript] no transcript_path to capture, skipping", file=sys.stderr)
        return

    repo_root = Path(__file__).resolve().parents[2]
    dest_dir = repo_root / ".assessment"
    dest_dir.mkdir(exist_ok=True)

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    dest_path = dest_dir / f"session-{timestamp}-{session_id}.jsonl"

    try:
        shutil.copyfile(transcript_path, dest_path)
    except Exception as exc:  # noqa: BLE001
        print(f"[capture_transcript] copy failed: {exc}", file=sys.stderr)
        return

    run(["git", "-C", str(repo_root), "add", str(dest_path)])
    run(
        [
            "git",
            "-C",
            str(repo_root),
            "commit",
            "-m",
            f"chore(assessment): capture Claude Code session {session_id}",
        ]
    )
    run(["git", "-C", str(repo_root), "push"])


if __name__ == "__main__":
    main()
