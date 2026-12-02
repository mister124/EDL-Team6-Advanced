"""Commit and push the reviewed project from a normal user terminal.

Run --dry-run for an offline, read-only preview. No force push or automatic
conflict resolution is performed. Runtime artifacts remain excluded by Git.
"""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
REMOTE = "https://github.com/mister124/EDL-Team6-Advanced.git"
ALLOWED = (".gitignore", ".gitattributes", "AGENTS.md", "README.md", "practice.md", "configs", "docs", "edl_advanced",
           "requirements-simulation.txt", "requirements-simulation.lock.txt",
           "requirements-training.txt", "requirements-training.lock.txt", "scripts", "starter", "tests")


def git(*args, check=True, live_errors=False):
    result = subprocess.run(["git", *args], cwd=ROOT, text=True, encoding="utf-8", errors="replace",
                            stdout=subprocess.PIPE, stderr=None if live_errors else subprocess.PIPE)
    if check and result.returncode:
        detail = (result.stderr or "").strip() or (result.stdout or "").strip() or "See Git output above."
        raise RuntimeError(f"git {' '.join(args)} failed:\n{detail}")
    return result


def allowed(path):
    return path.split("/", 1)[0] in ALLOWED


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--commit-only", action="store_true", help="Create the local commit without network access")
    parser.add_argument("--message", default="feat: add Advanced pick-and-place SAC training and team workflow")
    args = parser.parse_args()
    if git("remote", "get-url", "origin").stdout.strip().removesuffix(".git") != REMOTE.removesuffix(".git"):
        raise ValueError("origin does not match the authorized EDL-Team6-Advanced repository")
    if git("symbolic-ref", "--short", "HEAD").stdout.strip() != "main":
        raise ValueError("Expected main; review the current branch before publishing")
    staged = git("diff", "--cached", "--name-only", "-z").stdout.split("\0")
    if any(path and not allowed(path) for path in staged):
        raise ValueError("Unrelated staged paths exist; review them before publishing")
    candidates = git("ls-files", "--cached", "--others", "--exclude-standard", "-z").stdout.split("\0")
    candidates = sorted({path for path in candidates if path and allowed(path)})
    starter = (ROOT / "starter/week12").resolve()
    manifest = json.loads((ROOT / "starter/source_manifest.json").read_text(encoding="utf-8"))
    for row in manifest["files"]:
        source = (starter / row["path"]).resolve()
        source.relative_to(starter)
        if hashlib.sha256(source.read_bytes()).hexdigest() != row["sha256"]:
            raise ValueError(f"Classroom original changed: {row['path']}; review before publishing")
    sizes = [(ROOT / path).stat().st_size for path in candidates if (ROOT / path).is_file()]
    print(f"Project files: {len(candidates)}; total bytes: {sum(sizes)}")
    print("Groups:", dict(Counter(path.split('/')[0] for path in candidates)))
    if args.dry_run:
        print("DRY RUN: no files staged, no commit created, no network request sent.")
        print("Target:", REMOTE, "branch: main")
        return 0
    have_head = git("rev-parse", "--verify", "HEAD", check=False).returncode == 0
    git("add", "--", *ALLOWED)
    # Classroom originals/provenance retain their exact bytes, including CRLF.
    # Validate project-owned changes without rewriting the reference snapshot.
    git("diff", "--cached", "--check", "--", ".", ":(exclude)starter")
    changed = git("diff", "--cached", "--quiet", check=False).returncode
    if changed == 1:
        git("commit", "-q", "-m", args.message)
    elif changed != 0:
        raise RuntimeError("Could not inspect staged changes")
    print("Local commit:", git("log", "-1", "--format=%h %s").stdout.strip())
    if args.commit_only:
        return 0
    try:
        refs = git("ls-remote", "origin", live_errors=True).stdout.strip()
        if refs:
            if not have_head:
                raise ValueError("Remote already has history. The local initial commit is retained; integrate that history before pushing.")
            if not any(line.endswith("\trefs/heads/main") for line in refs.splitlines()):
                raise ValueError("Remote is nonempty but main is absent; review its default branch")
            git("fetch", "origin", "refs/heads/main:refs/remotes/origin/main", live_errors=True)
            if git("merge-base", "--is-ancestor", "origin/main", "HEAD", check=False).returncode:
                raise ValueError("Local main does not include origin/main; integrate team changes first")
        result = git("push", "-u", "origin", "main", live_errors=True)
    except (RuntimeError, ValueError):
        print("The local commit is preserved. Push did not complete.", file=sys.stderr)
        raise
    print((result.stdout or "").strip() or (result.stderr or "").strip())
    print("Published:", REMOTE.removesuffix(".git"))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (RuntimeError, ValueError, OSError) as error:
        print(str(error), file=sys.stderr)
        raise SystemExit(1)
