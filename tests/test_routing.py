from types import SimpleNamespace

import pytest

from routers import main_graph


class FakeClassifier:
    def __init__(self, reply):
        self.reply = reply

    def invoke(self, prompt):
        return SimpleNamespace(content=self.reply)


def classify(monkeypatch, reply, last=None):
    monkeypatch.setattr(main_graph, "classifier_llm", FakeClassifier(reply))
    state = {"user_input": "hi", "chat_history": [], "last_chatbot": last}
    return main_graph.classify_query(state)["last_chatbot"]


@pytest.mark.parametrize("reply", ["UNITS", "RAG", " RAG \n"])
def test_valid_classification_is_used(monkeypatch, reply):
    assert classify(monkeypatch, reply, last="UNITS") == reply.strip()


def test_malformed_output_keeps_the_previous_route(monkeypatch):
    assert classify(monkeypatch, "I think this is about RAG.", last="RAG") == "RAG"


def test_malformed_first_message_defaults_to_units(monkeypatch):
    assert classify(monkeypatch, "???", last=None) == "UNITS"


def test_router_sends_each_label_to_its_adapter():
    route = main_graph.route_based_on_classification
    assert route({"last_chatbot": "UNITS"}) == "units_adapter"
    assert route({"last_chatbot": "RAG"}) == "rag_adapter"


def adapter_state(text):
    return {"user_input": text, "chat_history": [], "rag_chat_history": [], "units_chat_history": []}


def test_arabic_input_is_detected():
    assert main_graph.units_adapter(adapter_state("شقة في القاهرة"))["lang"] == "ar"
    assert main_graph.rag_adapter(adapter_state("ما هي الشروط؟"))["lang"] == "ar"


def test_english_input_is_detected():
    assert main_graph.units_adapter(adapter_state("an apartment"))["lang"] == "en"


def test_output_adapters_tag_the_route_and_carry_extracted_info():
    units = main_graph.units_output_adapter({"bot_response": "ok", "extracted_info": {"a": 1}})
    assert units == {"bot_response": "ok", "extracted_info": {"a": 1}, "last_chatbot": "UNITS"}
    rag = main_graph.rag_output_adapter({"bot_response": "answer"})
    assert rag["last_chatbot"] == "RAG" and rag["extracted_info"] is None
