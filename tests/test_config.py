import pytest
from eka.config import Config, ConfigError


def test_defaults_are_valid_and_hybrid_rerank_top5():
    c = Config.load(None, env=False)
    r = c.retrieval
    assert (r.use_vector, r.use_bm25, r.use_reranker, r.top_k, r.candidate_k) == (True, True, True, 5, 50)


def test_yaml_file_is_loaded():
    c = Config.load("config.yaml", env=False)
    assert c.retrieval.rrf_k == 60 and c.generation.model


def test_overrides_switch_components():
    c = Config.load(None, env=False).with_overrides(retrieval={"use_bm25": False, "use_reranker": False, "top_k": 3})
    assert not c.retrieval.use_bm25 and not c.retrieval.use_reranker and c.retrieval.top_k == 3


def test_env_vars_override(monkeypatch):
    monkeypatch.setenv("EKA_RETRIEVAL__USE_BM25", "false")
    monkeypatch.setenv("EKA_RETRIEVAL__TOP_K", "7")
    c = Config.load(None)
    assert c.retrieval.use_bm25 is False and c.retrieval.top_k == 7


def test_with_overrides_does_not_mutate_original():
    c = Config.load(None, env=False); c.with_overrides(retrieval={"top_k": 9})
    assert c.retrieval.top_k == 5


@pytest.mark.parametrize("bad, msg", [
    ({"retrieval": {"use_vector": False, "use_bm25": False}}, "at least one"),
    ({"retrieval": {"top_k": 0}}, "top_k"),
    ({"retrieval": {"top_k": 10, "candidate_k": 5}}, "candidate_k"),
    ({"retrieval": {"vector_weight": -1}}, "weights"),
    ({"retrieval": {"nope": 1}}, "unknown key"),
    ({"nosuch": {}}, "unknown config section"),
    ({"retrieval": {"top_k": "abc"}}, "invalid value"),
    ({"retrieval": {"use_bm25": "maybe"}}, "invalid value"),
])
def test_invalid_config_rejected(bad, msg):
    with pytest.raises(ConfigError, match=msg):
        Config.from_dict(bad)


def test_vector_only_and_bm25_only_are_valid():
    Config.from_dict({"retrieval": {"use_vector": False}})
    Config.from_dict({"retrieval": {"use_bm25": False}})
