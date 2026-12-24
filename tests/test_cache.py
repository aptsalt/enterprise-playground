"""Tests for the semantic response cache."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

import playground.cache as cache_module
from playground.cache import PlaygroundCache


@pytest.fixture
def cache(tmp_path, monkeypatch):
    monkeypatch.setattr(cache_module, "CACHE_DIR", tmp_path)
    monkeypatch.setattr(cache_module, "CACHE_ENABLED", True)
    return PlaygroundCache()


def store(cache, tmp_path, prompt, playground_id):
    html = tmp_path / f"{playground_id}.html"
    html.write_text("<div>test</div>", encoding="utf-8")
    cache.put(prompt, "banking", playground_id, str(html))


def test_exact_match(cache, tmp_path):
    store(cache, tmp_path, "create a banking dashboard", "pg-001")
    result = cache.get("create a banking dashboard")
    assert result["playground_id"] == "pg-001"
    assert result["similarity"] == 1.0


def test_cache_miss(cache):
    assert cache.get("nonexistent prompt") is None


def test_stats_tracking(cache, tmp_path):
    store(cache, tmp_path, "create a banking dashboard", "pg-001")
    cache.get("create a banking dashboard")
    cache.get("explain mortgage amortization schedule")
    stats = cache.stats()
    assert stats["hits"] == 1
    assert stats["misses"] == 1
    assert stats["hit_rate"] == "50.0%"


def test_clear(cache, tmp_path):
    store(cache, tmp_path, "create a banking dashboard", "pg-001")
    cache.clear()
    assert cache.stats()["entries"] == 0
    assert cache.get("create a banking dashboard") is None


def test_similar_prompt_match(cache, tmp_path):
    store(cache, tmp_path, "create a banking dashboard for personal accounts", "pg-002")
    result = cache.get("create a banking dashboard for personal account")
    assert result["playground_id"] == "pg-002"


def test_dissimilar_prompt_no_match(cache, tmp_path):
    store(cache, tmp_path, "create a banking dashboard", "pg-003")
    assert cache.get("explain mortgage amortization schedule") is None
