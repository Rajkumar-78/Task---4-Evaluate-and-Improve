import pytest
from eka.config import Config
from eka.ingest import ingest
from eka.retriever import Retriever


@pytest.fixture(scope="module")
def r(tmp_path_factory):
    c = Config.load(None, env=False, overrides={"ingest": {"db_path": str(tmp_path_factory.mktemp("i") / "i.sqlite")},
                                                "embedding": {"backend": "hashing"}, "retrieval": {"reranker_backend": "lexical"}})
    ingest(c); return Retriever(c)


Q = "What is the hotel cap per night in London?"


def test_switches_change_the_pipeline(r):
    vec = r.retrieve(Q, use_bm25=False, use_reranker=False)
    assert all(h.vector_rank and h.bm25_rank is None and h.rerank_score is None for h in vec.hits)
    bm = r.retrieve(Q, use_vector=False, use_reranker=False)
    assert all(h.bm25_rank and h.vector_rank is None for h in bm.hits)
    full = r.retrieve(Q)
    assert all(h.rerank_score is not None for h in full.hits) and "rerank" in full.timings_ms


def test_top_k_and_candidate_k_are_respected(r):
    assert len(r.retrieve(Q, top_k=3).hits) == 3
    assert len(r.retrieve(Q, top_k=8, use_reranker=False).hits) == 8


def test_reranker_sees_up_to_candidate_k(r):
    res = r.retrieve(Q, candidate_k=50, top_k=5)
    assert len(res.hits) == 5 and res.hits[0].rerank_score >= res.hits[-1].rerank_score


def test_hybrid_finds_travel_policy(r):
    assert any(h.chunk["file"] == "pdf/travel_policy.pdf" for h in r.retrieve(Q).hits)


def test_query_rewrite_is_optional_and_expands(r):
    off = r.retrieve("PTO days?")
    on = r.retrieve("PTO days?", use_query_rewrite=True)
    assert off.effective_query == "PTO days?" and "annual leave" in on.effective_query


def test_invalid_override_rejected(r):
    from eka.config import ConfigError
    with pytest.raises(ConfigError):
        r.retrieve(Q, use_vector=False, use_bm25=False)
