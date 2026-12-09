"""6+ API tests with a MOCKED LLM (no network, no API key needed)."""
import re
import pytest
from fastapi.testclient import TestClient

from eka.api import create_app
from eka.config import Config
from eka.generation import Answerer
from eka.ingest import ingest
from eka.llm import LLMError, LLMTimeout
from eka.retriever import Retriever

KEY = "test-key"; H = {"X-API-Key": KEY}


class FakeLLM:
    """Cites the first context block it is given (so the citation is genuinely valid)."""
    name = "fake"; calls = 0
    def generate(self, system, user, timeout):
        FakeLLM.calls += 1
        first = re.search(r"### (\[[^\]]+\])", user).group(1)
        return f"Employees receive 24 days of paid annual leave per year. {first}"


class HallucinatingLLM:
    name = "halluc"
    def generate(self, system, user, timeout): return "Everyone gets 99 days. [made_up.pdf, p.7]"


class BrokenLLM:
    name = "broken"
    def generate(self, system, user, timeout): raise LLMError("upstream 500")


class SlowLLM:
    name = "slow"
    def generate(self, system, user, timeout): raise LLMTimeout("timed out")


@pytest.fixture(scope="module")
def cfg(tmp_path_factory):
    d = tmp_path_factory.mktemp("idx")
    c = Config.load(None, env=False, overrides={"ingest": {"db_path": str(d / "i.sqlite")}, "embedding": {"backend": "hashing"},
                                                "retrieval": {"reranker_backend": "lexical"}, "generation": {"backend": "extractive", "timeout_s": 5}})
    ingest(c); return c


@pytest.fixture(scope="module")
def retriever(cfg): return Retriever(cfg)


@pytest.fixture(autouse=True)
def _key(monkeypatch): monkeypatch.setenv("EKA_API_KEY", KEY)


def client(cfg, retriever, llm): return TestClient(create_app(cfg, Answerer(cfg, retriever, llm)))
Q = {"question": "How many days of annual leave do I get per year?"}


def test_1_health_is_open_and_reports_index(cfg, retriever):
    r = client(cfg, retriever, FakeLLM()).get("/health")
    assert r.status_code == 200 and r.json()["status"] == "ok" and r.json()["chunks"] > 300


def test_2_ask_requires_valid_api_key(cfg, retriever):
    c = client(cfg, retriever, FakeLLM())
    assert c.post("/ask", json=Q).status_code == 401
    r = c.post("/ask", json=Q, headers={"X-API-Key": "wrong"})
    assert r.status_code == 401 and r.json()["error"] == "unauthorized"


def test_3_happy_path_returns_answer_sources_confidence(cfg, retriever):
    r = client(cfg, retriever, FakeLLM()).post("/ask", json=Q, headers=H)
    d = r.json()
    assert r.status_code == 200 and not d["fallback"]
    assert re.search(r"\[[\w.]+\.(pdf|docx|csv), (p\.\d+|row \d+)\]", d["answer"])
    assert d["sources"] and {"file", "page", "snippet"} <= d["sources"][0].keys()
    assert 0 < d["confidence"] <= 1


def test_4_hallucinated_citation_triggers_fallback(cfg, retriever):
    d = client(cfg, retriever, HallucinatingLLM()).post("/ask", json=Q, headers=H).json()
    assert d["fallback"] and d["answer"] == cfg.generation.fallback_message and d["sources"] == [] and d["confidence"] == 0


def test_5_no_relevant_results_gives_fallback_without_calling_llm(cfg, retriever):
    FakeLLM.calls = 0
    r = client(cfg, retriever, FakeLLM()).post("/ask", json={"question": "zzqx plorf wibble quux?"}, headers=H)
    d = r.json()
    assert r.status_code == 200 and d["fallback"] and d["sources"] == [] and FakeLLM.calls == 0


def test_6_llm_failure_and_timeout_return_clear_errors(cfg, retriever):
    r = client(cfg, retriever, BrokenLLM()).post("/ask", json=Q, headers=H)
    assert r.status_code == 502 and r.json()["error"] == "llm_error" and "unavailable" in r.json()["message"]
    r = client(cfg, retriever, SlowLLM()).post("/ask", json=Q, headers=H)
    assert r.status_code == 504 and r.json()["error"] == "llm_timeout"


def test_7_invalid_question_is_rejected(cfg, retriever):
    r = client(cfg, retriever, FakeLLM()).post("/ask", json={"question": "hi"}, headers=H)
    assert r.status_code == 422 and r.json()["error"] == "invalid_request"


def test_8_missing_server_key_is_reported(cfg, retriever, monkeypatch):
    monkeypatch.delenv("EKA_API_KEY")
    r = client(cfg, retriever, FakeLLM()).post("/ask", json=Q, headers=H)
    assert r.status_code == 503 and r.json()["error"] == "server_misconfigured"
