"""Tests for the local dashboard using only fake workload data."""

from __future__ import annotations

import json
from pathlib import Path

import dashboard
from runai_client import RunaiError
from workloads import WorkloadsResult

FIXTURE = Path(__file__).parent / "fixtures" / "workloads_fake.json"


def _fake_result(monkeypatch, *, truncated=False):
    workloads = json.loads(FIXTURE.read_text(encoding="utf-8"))["workloads"]
    monkeypatch.setattr(dashboard.RunaiConfig, "from_env", lambda: object())
    monkeypatch.setattr(dashboard, "RunaiClient", lambda config: object())
    monkeypatch.setattr(
        dashboard,
        "fetch_all_workloads",
        lambda client: WorkloadsResult(workloads=workloads, pages_fetched=1, truncated=truncated),
    )
    return workloads


def test_dashboard_shows_aggregate_activity_without_identifiers(monkeypatch):
    workloads = _fake_result(monkeypatch)

    status, page = dashboard.render_dashboard()

    assert status == 200
    assert "<h1>The Cal Poly AI Factory at a glance</h1>" in page
    assert 'class="brand"' not in page
    assert "<h2>Running</h2>" in page and '<p class="number">3</p>' in page
    assert "<h2>Waiting</h2>" in page and '<p class="number">2</p>' in page
    assert "Pending status" in page
    assert '<span class="type-name">Workspace</span>' in page
    assert '<span class="type-name">Training</span>' in page
    assert '<span class="type-name">Inference</span>' in page
    assert page.count('<span class="type-count">1</span>') == 3
    assert "Unique people, last 24 hours" in page
    assert "GPU capacity reserved" in page
    assert page.count(">Unavailable</p>") == 2
    for workload in workloads:
        for key in ("id", "name", "submittedBy", "projectName"):
            assert workload[key] not in page


def test_dashboard_hides_counts_when_pagination_is_incomplete(monkeypatch):
    _fake_result(monkeypatch, truncated=True)

    status, page = dashboard.render_dashboard()

    assert status == 503
    assert "Incomplete data" in page
    assert "Counts are unavailable" in page
    assert '<p class="number">3</p>' not in page
    assert '<span class="type-name">Workspace</span>' not in page


def test_type_bars_scale_with_running_counts(monkeypatch):
    _fake_result(monkeypatch)
    monkeypatch.setattr(
        dashboard,
        "fetch_all_workloads",
        lambda client: WorkloadsResult(
            workloads=[
                {"phase": "Running", "type": "Workspace"},
                {"phase": "Running", "type": "Workspace"},
                {"phase": "Running", "type": "Training"},
                {"phase": "Pending", "type": "Training"},
            ],
            pages_fetched=1,
        ),
    )

    status, page = dashboard.render_dashboard()

    assert status == 200
    workspace = page.split('<span class="type-name">Workspace</span>', 1)[1].split("</li>", 1)[0]
    training = page.split('<span class="type-name">Training</span>', 1)[1].split("</li>", 1)[0]
    assert 'style="width: 100.00%"' in workspace
    assert '<span class="type-count">2</span>' in workspace
    assert 'style="width: 50.00%"' in training
    assert '<span class="type-count">1</span>' in training


def test_dashboard_shows_safe_error_when_api_fails(monkeypatch, capsys):
    _fake_result(monkeypatch)

    def fail(client):
        raise RunaiError("fake-secret at fake-internal-host")

    monkeypatch.setattr(dashboard, "fetch_all_workloads", fail)
    status, page = dashboard.render_dashboard()
    captured = capsys.readouterr()

    assert status == 503
    assert "Could not retrieve Run:ai activity" in page
    assert "fake-secret" not in page + captured.err
    assert "fake-internal-host" not in page + captured.err


def test_dashboard_marks_unclassified_statuses(monkeypatch):
    _fake_result(monkeypatch)
    monkeypatch.setattr(
        dashboard,
        "fetch_all_workloads",
        lambda client: WorkloadsResult(
            workloads=[{}, {"phase": "new-status"}, {"phase": "Unknown"}], pages_fetched=1
        ),
    )

    status, page = dashboard.render_dashboard()

    assert status == 200
    assert "1 workload(s) have missing status and 2 have unknown status" in page


def test_dashboard_shows_safe_error_when_configuration_fails(monkeypatch, capsys):
    def fail():
        raise RuntimeError("fake-secret in local settings")

    monkeypatch.setattr(dashboard.RunaiConfig, "from_env", fail)
    status, page = dashboard.render_dashboard()
    captured = capsys.readouterr()

    assert status == 503
    assert "Configuration error" in page
    assert "fake-secret" not in page + captured.err
