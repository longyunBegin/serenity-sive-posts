#!/usr/bin/env python3
"""Push local commits to GitHub through the Git Database API.

Same byte-for-byte replication + SHA verification pattern as
~/workspace/botmemory-sync/api_push.py (which was adapted from the
custom.legacy-github api_push.py). Git protocol to github.com is broken in
this VM (surrogate auth only works for api.github.com), so pushes go through
the Git Database API: create blobs -> tree -> commit -> update ref, verifying
every SHA against the local objects before the ref moves.

Also handles the initial push to an empty repo: if the remote branch ref does
not exist yet, the local HEAD commit is replicated with no parents and the
ref is created (POST /git/refs) instead of updated.

Only talks to api.github.com. The credential travels as an authd surrogate;
the real token never appears here. Never print or save the token.

Usage: gh_push.py [repo_path] [branch]   (defaults: this repo, main)
"""
from __future__ import annotations

import base64
import datetime
import json
import subprocess
import sys
import urllib.error
import urllib.request

sys.path.insert(0, "/opt/muse/skills/custom-connector-setup/bin")
from dynamic_credentials import (
    DynamicCredentialError,
    add_surrogate_to_request,
    read_json_response,
)

API = "https://api.github.com"
ALLOWED = ["api.github.com"]
CREDENTIAL = "custom.github"


def sh(*args: str, cwd: str, input_bytes: bytes | None = None) -> bytes:
    return subprocess.run(
        list(args), cwd=cwd, input=input_bytes, capture_output=True, check=True
    ).stdout


def api(method: str, path: str, payload: dict | None = None) -> dict:
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(API + path, data=data, method=method)
    if data:
        req.add_header("Content-Type", "application/json")
    req.add_header("Accept", "application/vnd.github+json")
    add_surrogate_to_request(
        req, CREDENTIAL, entry_name="access_token", allowed_hosts=ALLOWED
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return read_json_response(resp)


def parse_commit(repo: str, sha: str) -> dict:
    raw = sh("git", "cat-file", "-p", sha, cwd=repo)
    headers_raw, _, message = raw.partition(b"\n\n")
    headers = {}
    for line in headers_raw.decode("utf-8").splitlines():
        key, _, value = line.partition(" ")
        headers.setdefault(key, []).append(value)

    def ident(s: str) -> dict:
        # "Name <email> 1790391842 +0800"
        name_email, _, ts_tz = s.rpartition("> ")
        ts, _, tz = ts_tz.partition(" ")
        dt = datetime.datetime.fromtimestamp(
            int(ts),
            tz=datetime.timezone(
                datetime.timedelta(
                    hours=int(tz[1:3]), minutes=int(tz[3:5])
                )
                * (1 if tz[0] == "+" else -1)
            ),
        )
        return {
            "name": name_email.rpartition(" <")[0],
            "email": name_email.rpartition("<")[2],
            "date": dt.isoformat(),
        }

    return {
        "tree": headers["tree"][0],
        "parents": headers.get("parent", []),
        "author": ident(headers["author"][0]),
        "committer": ident(headers["committer"][0]),
        "message": message.decode("utf-8"),
    }


def changed_files(repo: str, sha: str) -> list[tuple[str, str, str | None]]:
    """[(mode, path, blob_sha)] for files changed in sha vs its parent.

    Root commits (no parent) use `git diff-tree --root`. Deletions (D)
    return blob_sha None; the caller turns them into a sha-null tree entry,
    which the GitHub create-tree API treats as a delete.
    """
    c = parse_commit(repo, sha)
    args = ["git", "diff-tree", "--no-commit-id", "-r"]
    if not c["parents"]:
        args.append("--root")
    args.append(sha)
    out = []
    for line in sh(*args, cwd=repo).decode("utf-8").splitlines():
        meta, _, path = line.partition("\t")
        parts = meta.split()
        if parts[4] not in ("M", "A", "D"):
            raise RuntimeError(f"unsupported change type in {sha}: {line}")
        out.append((parts[0].lstrip(":"), parts[4], path))
    entries = {}
    for line in (
        sh("git", "ls-tree", "-r", sha, cwd=repo).decode("utf-8").splitlines()
    ):
        meta, _, path = line.partition("\t")
        mode, typ, obj = meta.split()
        entries[path] = (mode, obj)
    result = []
    for _, typ, p in out:
        if typ == "D":
            result.append(("100644", p, None))
        else:
            result.append((entries[p][0], p, entries[p][1]))
    return result


def replicate_commit(repo: str, owner_repo: str, sha: str, tip: str | None) -> str:
    """Replicate one local commit onto the remote; return the new tip SHA."""
    c = parse_commit(repo, sha)
    expected_parents = [tip] if tip else []
    if c["parents"] != expected_parents:
        raise RuntimeError(
            f"{sha[:7]}: parent mismatch (expected "
            f"{[p[:7] for p in expected_parents]}, "
            f"got {[p[:7] for p in c['parents']]}) -- rebase first"
        )
    tree_entries = []
    for mode, path, local_blob in changed_files(repo, sha):
        if local_blob is None:
            tree_entries.append(
                {"path": path, "mode": mode, "type": "blob", "sha": None}
            )
            continue
        content = sh("git", "show", f"{sha}:{path}", cwd=repo)
        blob = api(
            "POST",
            f"/repos/{owner_repo}/git/blobs",
            {"content": base64.b64encode(content).decode(), "encoding": "base64"},
        )
        if blob["sha"] != local_blob:
            raise RuntimeError(f"{path}: blob SHA mismatch, aborting")
        tree_entries.append(
            {"path": path, "mode": mode, "type": "blob", "sha": blob["sha"]}
        )
    tree_payload: dict = {"tree": tree_entries}
    if c["parents"]:
        tree_payload["base_tree"] = parse_commit(repo, c["parents"][0])["tree"]
    tree = api("POST", f"/repos/{owner_repo}/git/trees", tree_payload)
    if tree["sha"] != c["tree"]:
        raise RuntimeError(f"{sha[:7]}: tree SHA mismatch, aborting")
    commit = api(
        "POST",
        f"/repos/{owner_repo}/git/commits",
        {
            "message": c["message"],
            "tree": tree["sha"],
            "parents": c["parents"],
            "author": c["author"],
            "committer": c["committer"],
        },
    )
    if commit["sha"] != sha:
        raise RuntimeError(
            f"commit SHA mismatch (got {commit['sha'][:7]}, want {sha[:7]}), aborting"
        )
    print(f"  replicated {sha[:7]} {c['message'].splitlines()[0][:60]}")
    return commit["sha"]


def main() -> int:
    repo = sys.argv[1] if len(sys.argv) > 1 else "/home/hatch/workspace/serenity-sive-posts-repo"
    branch = sys.argv[2] if len(sys.argv) > 2 else "main"
    remote_url = sh("git", "remote", "get-url", "origin", cwd=repo).decode().strip()
    # https://github.com/<owner>/<repo>.git
    owner_repo = remote_url.rstrip("/").removesuffix(".git").rsplit("github.com/", 1)[1]

    try:
        ref = api("GET", f"/repos/{owner_repo}/git/refs/heads/{branch}")
        remote_sha = ref["object"]["sha"]
    except urllib.error.HTTPError as e:
        # 404: ref does not exist; 409: "Git Repository is empty" — both
        # mean an empty repo with no ref yet.
        if e.code not in (404, 409):
            raise
        remote_sha = None  # empty repo: no ref yet
    if remote_sha is None:
        commits = sh("git", "rev-list", "--reverse", "HEAD", cwd=repo).decode().split()
        print(f"initial push: replicating {len(commits)} commit(s) onto new {branch}")
        tip = None
        for sha in commits:
            tip = replicate_commit(repo, owner_repo, sha, tip)
        created = api(
            "POST",
            f"/repos/{owner_repo}/git/refs",
            {"ref": f"refs/heads/{branch}", "sha": tip},
        )
        print(f"ref {branch} created: {created['object']['sha'][:7]}")
        return 0

    commits = (
        sh("git", "rev-list", "--reverse", f"{remote_sha}..HEAD", cwd=repo)
        .decode()
        .split()
    )
    if not commits:
        print("nothing to push: local branch is already in sync")
        return 0
    print(f"replicating {len(commits)} commit(s) onto {branch} ({remote_sha[:7]})")

    tip = remote_sha
    for sha in commits:
        tip = replicate_commit(repo, owner_repo, sha, tip)

    updated = api(
        "PATCH",
        f"/repos/{owner_repo}/git/refs/heads/{branch}",
        {"sha": tip},
    )
    print(f"ref {branch}: {remote_sha[:7]} -> {updated['object']['sha'][:7]}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except DynamicCredentialError as exc:
        print(f"credential error: {exc}", file=sys.stderr)
        sys.exit(2)
    except (RuntimeError, subprocess.CalledProcessError) as exc:
        print(f"push aborted: {exc}", file=sys.stderr)
        sys.exit(1)
