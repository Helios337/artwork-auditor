import io

import docx

from app.core.validation import DOCX_TYPE
from app.ingestion import rulebook_doc


def _docx(text: str) -> bytes:
    document = docx.Document()
    for line in text.splitlines():
        if line.strip():
            document.add_paragraph(line)
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


class FakeLLM:
    available = True
    model = "fake-model"

    def __init__(self, rules):
        self._rules = rules

    def propose_rules(self, _text):
        return self._rules


def test_freeform_document_uses_llm(monkeypatch):
    proposed = [
        {
            "code": "LLM-001",
            "category": "mandatory_declaration",
            "requirement": "Net quantity must be declared.",
            "source_document": "Uploaded memo",
            "source_page": "p1",
            "severity": "high",
            "validation_method": "deterministic",
            "validator": "net_quantity_qualifier",
            "params": {},
        }
    ]
    monkeypatch.setattr(
        "app.extraction.llm_service.get_llm", lambda: FakeLLM(proposed)
    )

    rules, method = rulebook_doc.ingest(
        _docx("This memo says the net quantity must be declared."),
        DOCX_TYPE,
        jurisdiction="US",
        product_category="food",
    )

    assert method == "llm"
    assert len(rules) == 1
    assert rules[0]["code"] == "LLM-001"
    # The validator is moved into params so the engine can find it.
    assert rules[0]["params"]["validator"] == "net_quantity_qualifier"


def test_freeform_without_llm_returns_none(monkeypatch):
    monkeypatch.setattr(
        "app.extraction.llm_service.get_llm", lambda: FakeLLM([])
    )
    rules, method = rulebook_doc.ingest(
        _docx("Free text with no rule blocks."),
        DOCX_TYPE,
        jurisdiction="US",
        product_category="food",
    )
    assert rules == []
    assert method == "none"
