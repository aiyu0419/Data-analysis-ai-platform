import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

import httpx


STREAMS = ("stable", "testing", "next")
STREAM_ROOT = "https://builds.coreos.fedoraproject.org/streams"
REPO = "https://github.com/coreos/fedora-coreos-streams"
COMMITS_URL = "https://api.github.com/repos/coreos/fedora-coreos-streams/commits"
DOC_ROOT = "https://github.com/coreos/fedora-coreos-docs/blob/main/modules/ROOT/pages"
SNAPSHOT = Path(__file__).resolve().parent.parent / "data" / "snapshot.json"
BUILD = re.compile(r"\d+\.\d{8}\.\d+\.\d+")
ROLLOUT = re.compile(r"Roll out (stable|testing|next) (\d+\.\d{8}\.\d+\.\d+)\Z", re.I)
GUIDES = (
    ("update-streams", "Choosing an update stream",
     "Fedora CoreOS publishes stable, testing, and next. Stable is the usual choice for production. "
     "Testing gets releases ahead of stable. Next is used to try upcoming changes such as Fedora major "
     "version rebases. The update stream determines which releases a node follows."),
    ("auto-updates", "Automatic updates and reboots",
     "Zincati manages automatic Fedora CoreOS updates. The update graph determines eligible transitions. "
     "Zincati can stage an update and use a configured strategy to control when the host reboots. "
     "A published image version does not establish an upgrade path or fleet rollout status."),
)


def parse_head(stream:str, payload:dict) -> list[dict]:
    if payload["stream"] != stream:
        raise ValueError("Unexpected stream name")
    modified = payload["metadata"]["last-modified"]
    if datetime.fromisoformat(modified).tzinfo is None:
        raise ValueError("Stream metadata timestamp needs a time zone")
    heads = []
    for arch, info in sorted(payload["architectures"].items()):
        artifact = info.get("artifacts", {}).get("metal")
        if artifact is None:
            continue
        version = artifact["release"]
        if not BUILD.fullmatch(version):
            raise ValueError("Unexpected build version")
        heads.append(dict(stream=stream, architecture=arch, version=version,
                          modified_at=modified, url=f"{STREAM_ROOT}/{stream}.json"))
    if not any(head["architecture"] == "x86_64" for head in heads):
        raise ValueError("Missing x86_64 metal stream head")
    return heads


def parse_commit(payload:dict) -> dict:
    sha = payload["sha"]
    if not re.fullmatch(r"[0-9a-f]{40}", sha):
        raise ValueError("Invalid GitHub commit SHA")
    commit = payload["commit"]
    subject = commit["message"].split("\n", 1)[0].strip()[:300]
    committed_at = commit["committer"]["date"]
    if datetime.fromisoformat(committed_at).tzinfo is None:
        raise ValueError("Commit timestamp needs a time zone")
    match = ROLLOUT.fullmatch(subject)
    return dict(sha=sha, subject=subject, committed_at=committed_at,
                stream=match[1].lower() if match else None,
                version=match[2] if match else None, url=f"{REPO}/commit/{sha}")


def fetch_snapshot(client: httpx.Client, token=None) -> dict:
    heads = []
    for stream in STREAMS:
        response = client.get(f"{STREAM_ROOT}/{stream}.json")
        response.raise_for_status()
        heads.extend(parse_head(stream, response.json()))
    headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2026-03-10"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    response = client.get(COMMITS_URL, params={"sha": "main", "per_page": 100}, headers=headers)
    response.raise_for_status()
    commits = {row["sha"]: parse_commit(row) for row in response.json()}
    if not commits:
        raise ValueError("Empty commit feed")
    return {"observed_at": datetime.now(timezone.utc).isoformat(),
            "heads": heads, "commits": list(commits.values())}


def digest(text:str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def evidence(snapshot:dict) -> list:
    items = []
    for slug, title, summary in GUIDES:
        items.append(dict(kind="guide", title=title, url=f"{DOC_ROOT}/{slug}.adoc", text=summary))
    for stream in STREAMS:
        heads = [head for head in snapshot["heads"] if head["stream"] == stream]
        if heads:
            head = heads[0]
            builds = ", ".join(f'{row["architecture"]} {row["version"]}' for row in heads)
            items.append(dict(kind="metadata", title=f"Fedora CoreOS {stream} image metadata",
                              url=head["url"], text=f'{stream} metal image builds: {builds}. '
                              f'Upstream metadata modified at {head["modified_at"]}.'))
    for commit in snapshot["commits"]:
        if commit["version"]:
            context = f'Rollout commit for the {commit["stream"]} stream and build {commit["version"]}. '
        else:
            context = "Fedora CoreOS stream repository development commit. "
        items.append(dict(kind="commit", title=commit["subject"] or "CoreOS repository commit",
                          url=commit["url"], text=f'{context}{commit["subject"]} '
                          f'Committed at {commit["committed_at"]}.'))
    return [dict(item, id=digest(item["url"] + "\n" + item["text"])) for item in items]


def local_snapshot() -> dict:
    return json.loads(SNAPSHOT.read_text())
