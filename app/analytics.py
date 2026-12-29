from collections import Counter
from datetime import date, datetime, timedelta, timezone

from .source import STREAMS


def dashboard(snapshot: dict, days: int = 30, now: datetime | None = None) -> dict:
    observed = datetime.fromisoformat(snapshot["observed_at"])
    end = observed.astimezone(timezone.utc).date()
    start = end - timedelta(days=days - 1)

    stamped = [
        (date.fromisoformat(row["committed_at"][:10]), row)
        for row in snapshot["commits"]
    ]
    rows = [(day, row) for day, row in stamped if start <= day <= end]
    counts = Counter((day, row["stream"]) for day, row in rows if row["stream"])

    series = []
    for offset in range(days):
        day = start + timedelta(days=offset)
        series.append({
            "day": day.isoformat(),
            **{stream: counts[day, stream] for stream in STREAMS},
        })

    age = max(0, int(((now or datetime.now(timezone.utc)) - observed).total_seconds()))
    return {
        "observed_at": snapshot["observed_at"],
        "age_seconds": age,
        "stale": age > 3600,
        "heads": snapshot["heads"],
        "days": days,
        "series": series,
        "commit_sample_size": len(stamped),
        "sample_oldest_day": min((day.isoformat() for day, _ in stamped), default=None),
        "sample_truncated": len(stamped) >= 100,
        "events": [
            row
            for _, row in sorted(rows, key=lambda item: item[1]["committed_at"], reverse=True)
            if row["stream"]
        ],
    }