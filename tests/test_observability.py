"""Tests for the SQLite-backed agent tracer and metrics collector.

Both stores feed the Agent and ML Metrics dashboard tabs. Each test runs
against a throwaway database in pytest's tmp_path, never the real cache.
"""

import pytest

from playground import agent_tracer, metrics


@pytest.fixture
def tracer(tmp_path, monkeypatch):
    monkeypatch.setattr(agent_tracer, "METRICS_ENABLED", True)
    monkeypatch.setattr(agent_tracer, "AGENT_DB", tmp_path / "agent_traces.db")
    return agent_tracer.AgentTracer()


@pytest.fixture
def collector(tmp_path, monkeypatch):
    monkeypatch.setattr(metrics, "METRICS_ENABLED", True)
    monkeypatch.setattr(metrics, "METRICS_DB", tmp_path / "metrics.db")
    return metrics.MetricsCollector()


def _finish(tracer, trace_id, **overrides):
    summary = {
        "total_latency_ms": 100.0,
        "total_steps": 1,
        "final_model": "qwen2.5-coder:14b",
        "task_type": "generate",
        "router_method": "keyword",
        "router_confidence": 0.9,
    }
    summary.update(overrides)
    tracer.end_trace(trace_id, **summary)


class TestAgentTracer:
    def test_empty_database_reports_zeroed_stats(self, tracer):
        stats = tracer.get_agent_stats()

        assert stats["enabled"] is True
        assert stats["total_traces"] == 0
        assert stats["cache_hit_rate"] == "0%"
        assert stats["token_economy"] == {"total_input": 0, "total_output": 0, "total_saved": 0}
        assert tracer.get_recent_traces() == []

    def test_trace_round_trip_keeps_steps_in_order_with_metadata(self, tracer):
        trace_id = tracer.start_trace("build a login form")
        tracer.add_step(trace_id, "generate", 2, 9000.0, output_tokens=800)
        tracer.add_step(trace_id, "route", 1, 12.345, method="keyword", confidence=0.9)
        _finish(tracer, trace_id, total_latency_ms=9012.3, total_steps=2, rag_chunks=3)

        trace = tracer.get_trace(trace_id)

        assert trace["prompt"] == "build a login form"
        assert trace["total_steps"] == 2
        assert trace["rag_chunks"] == 3
        assert trace["cache_hit"] is False
        assert [s["step_name"] for s in trace["steps"]] == ["route", "generate"]
        assert trace["steps"][0]["latency_ms"] == 12.35
        assert trace["steps"][0]["metadata"] == {"method": "keyword", "confidence": 0.9}

    def test_prompt_is_truncated_to_500_characters(self, tracer):
        trace_id = tracer.start_trace("x" * 2000)

        assert len(tracer.get_trace(trace_id)["prompt"]) == 500

    def test_unknown_trace_returns_none(self, tracer):
        assert tracer.get_trace("trace-does-not-exist") is None

    def test_stats_aggregate_only_finished_traces(self, tracer):
        first = tracer.start_trace("build a dashboard")
        tracer.add_step(first, "generate", 1, 8000.0)
        _finish(tracer, first, total_latency_ms=8000.0, tokens_input=400, tokens_output=900)

        second = tracer.start_trace("build a dashboard")
        tracer.add_step(second, "cache_check", 1, 2.0)
        _finish(
            tracer, second, total_latency_ms=2.0, final_model="cache",
            cache_hit=True, tokens_saved=1300,
        )

        tracer.start_trace("still running")  # never ended

        stats = tracer.get_agent_stats()

        assert stats["total_traces"] == 2
        assert stats["cache_hits"] == 1
        assert stats["cache_hit_rate"] == "50.0%"
        assert stats["avg_latency_ms"] == 4001.0
        assert stats["model_distribution"] == {"qwen2.5-coder:14b": 1, "cache": 1}
        assert stats["router_methods"] == {"keyword": 2}
        assert stats["token_economy"] == {"total_input": 400, "total_output": 900, "total_saved": 1300}
        assert stats["step_avg_latencies"]["generate"] == {"avg_ms": 8000.0, "count": 1}
        assert stats["last_24h_traces"] == 3

    def test_disabled_tracer_is_a_no_op(self, tmp_path, monkeypatch):
        db_path = tmp_path / "agent_traces.db"
        monkeypatch.setattr(agent_tracer, "METRICS_ENABLED", False)
        monkeypatch.setattr(agent_tracer, "AGENT_DB", db_path)
        tracer = agent_tracer.AgentTracer()

        trace_id = tracer.start_trace("anything")
        tracer.add_step(trace_id, "route", 1, 1.0)
        tracer.end_trace(trace_id, 1.0, 1)

        assert trace_id == ""
        assert tracer.get_agent_stats() == {"enabled": False}
        assert tracer.get_recent_traces() == []
        assert not db_path.exists()


class TestMetricsCollector:
    def test_empty_database_reports_zeroed_stats(self, collector):
        stats = collector.get_dashboard_stats()

        assert stats["total_generations"] == 0
        assert stats["cache_hit_rate"] == "0%"
        assert stats["avg_latency_ms"] == 0
        assert stats["vram"] is None
        assert stats["recent"] == []

    def test_cache_hits_are_excluded_from_average_latency(self, collector):
        collector.record_generation(
            "build a form", "qwen2.5-coder:14b", "generate", 10000.0,
            rag_chunks_used=4, rag_enabled=True, input_tokens=300, output_tokens=700,
        )
        collector.record_generation(
            "build a table", "qwen2.5-coder:14b", "generate", 20000.0,
            input_tokens=200, output_tokens=500,
        )
        collector.record_generation("build a form", "cache", "generate", 1.0, cache_hit=True)

        stats = collector.get_dashboard_stats()

        assert stats["total_generations"] == 3
        assert stats["cache_hits"] == 1
        assert stats["cache_hit_rate"] == "33.3%"
        assert stats["avg_latency_ms"] == 15000.0
        assert stats["total_input_tokens"] == 500
        assert stats["total_output_tokens"] == 1200
        assert stats["rag_generations"] == 1
        assert stats["avg_rag_chunks"] == 4.0
        assert stats["model_breakdown"]["qwen2.5-coder:14b"] == {"count": 2, "avg_latency_ms": 15000.0}
        assert stats["last_24h_generations"] == 3

    def test_recent_list_is_newest_first(self, collector):
        collector.record_generation("first", "qwen2.5:3b", "chat", 500.0)
        collector.record_generation("second", "qwen2.5:3b", "chat", 600.0)

        recent = collector.get_dashboard_stats()["recent"]

        assert [r["prompt"] for r in recent] == ["second", "first"]
        assert recent[0]["cache_hit"] is False

    def test_disabled_collector_records_nothing(self, tmp_path, monkeypatch):
        db_path = tmp_path / "metrics.db"
        monkeypatch.setattr(metrics, "METRICS_ENABLED", False)
        monkeypatch.setattr(metrics, "METRICS_DB", db_path)
        collector = metrics.MetricsCollector()

        collector.record_generation("anything", "qwen2.5:3b", "chat", 1.0)

        assert collector.get_dashboard_stats() == {"enabled": False}
        assert not db_path.exists()
