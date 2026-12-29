from datetime import datetime, timezone

import pytest

from app.analytics import dashboard
from app.source import evidence, parse_commit, parse_head


def sample_snapshot():
    return {
        "observed_at": "2026-12-24T12:00:00+00:00",
        "heads": [
            {
                "stream": "stable",
                "architecture": "x86_64",
                "version": "41.20261215.3.0",
                "modified_at": "2026-12-20T18:00:00+00:00",
                "url": "https://builds.coreos.fedoraproject.org/streams/stable.json",
            }
        ],
        "commits": [
            {
                "sha": "a" * 40,
                "subject": "Roll out stable 41.20261215.3.0",
                "committed_at": "2026-12-23T15:00:00+00:00",
                "stream": "stable",
                "version": "41.20261215.3.0",
                "url": "https://github.com/coreos/fedora-coreos-streams/commit/" + "a" * 40,
            }
        ],
    }


def test_parse_head_requires_x86_64():
    payload = {
        "stream": "stable",
        "metadata": {"last-modified": "2026-12-20T18:00:00+00:00"},
        "architectures": {
            "aarch64": {"artifacts": {"metal": {"release": "41.20261215.3.0"}}}
        },
    }
    with pytest.raises(ValueError, match="x86_64"):
        parse_head("stable", payload)


def test_parse_commit_extracts_rollout_stream_and_version():
    payload = {
        "sha": "b" * 40,
        "commit": {
            "message": "Roll out testing 41.20261220.2.0\n\nDetails",
            "committer": {"date": "2026-12-22T10:00:00+00:00"},
        },
    }
    parsed = parse_commit(payload)
    assert parsed["stream"] == "testing"
    assert parsed["version"] == "41.20261220.2.0"


def test_evidence_ids_are_deterministic():
    snap = sample_snapshot()
    first = evidence(snap)
    second = evidence(snap)
    assert len(first) == 4  # 2 guides + 1 stream metadata + 1 commit
    assert [row["id"] for row in first] == [row["id"] for row in second]


def test_dashboard_buckets_and_staleness():
    snap = sample_snapshot()
    now = datetime(2026, 12, 24, 12, 30, tzinfo=timezone.utc)
    result = dashboard(snap, days=7, now=now)
    assert len(result["series"]) == 7
    assert result["stale"] is False
    assert result["series"][-2]["stable"] == 1
    assert len(result["events"]) == 1