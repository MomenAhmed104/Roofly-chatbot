import pytest
from fastapi.testclient import TestClient

import main

AUTH = {"app-api-key": "test-key"}
DOCX = b"PK\x03\x04" + b"0" * 100


@pytest.fixture
def client():
    # Not used as a context manager, so the startup hook (index loading) does not run.
    return TestClient(main.app)


def test_missing_key_is_rejected(client):
    assert client.get("/vector_store_info").status_code == 422


def test_wrong_key_is_rejected(client):
    assert client.get("/vector_store_info", headers={"app-api-key": "nope"}).status_code == 403


def test_vector_store_info(client, monkeypatch):
    async def fake():
        return 2, ["A", "B"]

    monkeypatch.setattr(main.global_rag_chatbot, "get_vector_store_file_info", fake)
    r = client.get("/vector_store_info", headers=AUTH)
    assert r.json() == {"num_files": 2, "filenames": ["A", "B"]}


def test_chat_returns_reply_and_extracted_info(client, monkeypatch):
    async def fake(text, user_id, history):
        return {"text": f"echo: {text}", "extracted_info": {"success": True}}

    monkeypatch.setattr(main, "chatbot_interface", fake)
    r = client.post("/chat", headers=AUTH, json={"user_id": "u-api-1", "input": "hello"})
    assert r.status_code == 200
    body = r.json()
    assert body["text"] == "echo: hello"
    assert body["extracted_info"] == {"success": True}


def test_chat_rejects_empty_input(client):
    r = client.post("/chat", headers=AUTH, json={"user_id": "u", "input": ""})
    assert r.status_code == 400


def test_chat_surfaces_backend_failure_as_500(client, monkeypatch):
    async def boom(*args):
        raise RuntimeError("model down")

    monkeypatch.setattr(main, "chatbot_interface", boom)
    r = client.post("/chat", headers=AUTH, json={"user_id": "u-api-2", "input": "hi"})
    assert r.status_code == 500 and "model down" in r.json()["detail"]


def test_upload_rejects_non_docx_extension(client):
    r = client.post("/upload", headers=AUTH, files={"file": ("notes.txt", DOCX)})
    assert r.status_code == 400


def test_upload_rejects_wrong_file_signature(client):
    r = client.post("/upload", headers=AUTH, files={"file": ("a.docx", b"not a zip")})
    assert r.status_code == 400


def test_upload_rejects_oversized_file(client):
    big = b"PK\x03\x04" + b"0" * (main.MAX_UPLOAD_BYTES + 1)
    r = client.post("/upload", headers=AUTH, files={"file": ("a.docx", big)})
    assert r.status_code == 413


def test_upload_valid_docx_updates_index_and_cleans_up(client, monkeypatch, tmp_path):
    seen = []

    async def fake(path):
        seen.append(path)

    monkeypatch.setattr(main.global_rag_chatbot, "update_vector_store_with_docx", fake)
    r = client.post("/upload", headers=AUTH, files={"file": ("guide.docx", DOCX)})
    assert r.status_code == 200
    assert seen and seen[0].endswith("guide.docx")
    import os
    assert not os.path.exists(seen[0])


def test_drive_import_rejects_invalid_credentials_json(client):
    r = client.post(
        "/create_vector_store_from_drive",
        headers=AUTH,
        data={"drive_link": "https://drive.google.com/drive/folders/abc"},
        files={"credentials_file": ("c.json", b"not json")},
    )
    assert r.status_code == 400


def test_search_failure_is_reported_not_crashed(client, monkeypatch):
    async def boom(query):
        raise RuntimeError("quota")

    monkeypatch.setattr(main.chain, "gen_extracted_info", boom)
    r = client.post("/search", headers=AUTH, json={"query": "villa"})
    assert r.status_code == 500 and "quota" in r.json()["detail"]
