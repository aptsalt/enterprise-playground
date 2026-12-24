"""RAG store round trip against a real ChromaDB collection with fake embeddings."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import playground.rag as rag_module


def test_ingest_query_clear(tmp_path, monkeypatch):
    workflows = tmp_path / "workflows"
    workflows.mkdir()
    workflow = {"workflow_id": "w1", "name": "Accounts", "category": "accounts", "description": "Chequing accounts"}
    (workflows / "workflow_accounts.json").write_text(json.dumps(workflow), encoding="utf-8")
    monkeypatch.setattr(rag_module, "CHROMA_DIR", tmp_path / "chroma")
    monkeypatch.setattr(rag_module, "STRUCTURED_DIR", workflows)
    monkeypatch.setattr(rag_module, "RAG_ENABLED", True)
    store = rag_module.RAGStore()
    store._embed_fn = lambda texts: [[1.0, 0.0, 0.0] for _ in texts]

    store.ingest_workflows()

    assert store.stats()["total_chunks"] > 0
    assert store.query("chequing accounts")
    store.clear()
