"""Planification du calcul journalier des statistiques (ADR-003)."""

from unittest.mock import AsyncMock, patch

from worker.main import WorkerSettings
from worker.tasks import stats


def _first_run(job_name: str) -> tuple[int, int]:
    """Renvoie (heure, minute) du premier déclenchement quotidien d'un cron arq."""
    job = next(j for j in WorkerSettings.cron_jobs if j.name.endswith(job_name))
    as_set = lambda v: v if isinstance(v, (set, frozenset)) else {v}  # noqa: E731
    return min(as_set(job.hour)), min(as_set(job.minute))


def test_daily_stats_runs_before_monthly_stats():
    assert _first_run("aggregate_daily_stats_all_tenants") < _first_run("aggregate_monthly_stats")


async def test_all_tenants_are_aggregated_and_failures_are_isolated():
    calls = []

    async def fake_daily(ctx, slug, date=None):
        calls.append(slug)
        if slug == "broken":
            raise RuntimeError("boom")

    with patch.object(stats, "_get_all_tenant_slugs", AsyncMock(return_value=["a", "broken", "b"])), \
         patch.object(stats, "aggregate_daily_stats", side_effect=fake_daily):
        result = await stats.aggregate_daily_stats_all_tenants({})

    assert calls == ["a", "broken", "b"]
    assert result == {"succeeded": 2, "failed": 1}
