"""Run with: python -m pytest tests/test_structured_ollama.py -q"""
import json
from unittest.mock import patch

import pytest
from app.services import llm


class FakeResponse:
    def __init__(self, body):
        self.body = body

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def read(self, *args):
        return self.body


def fake_urlopen(content, captured):
    def run(request, timeout=0):
        captured.update(json.loads(request.data))
        return FakeResponse(json.dumps({"message": {"content": content}}).encode())
    return run


def test_answers_are_structured_and_thinking_is_disabled():
    payload = {}
    with patch.object(llm, 'urlopen', fake_urlopen('{"answer":"21 working days [1]"}', payload)):
        actual = llm.answer('How much leave?', [{"filename":"policy.pdf", "page":2,"snippet":"21 working days."}], [])
    assert actual == '21 working days [1]'
    assert payload['think'] is False
    assert payload['format']['required'] == ['answer']
    assert payload['options']['temperature'] == 0


def test_reasoning_is_never_displayed():
    payload = {}
    raw = json.dumps({"answer": "Okay, let me tackle this query. The user is asking..."})
    with patch.object(llm, 'urlopen', fake_urlopen(raw, payload)):
        with pytest.raises(RuntimeError, match='reasoning'):
            llm.answer('Question?', [{"filename":"a.pdf", "page":1,"snippet":"x"}], [])


def test_malformed_response_is_never_displayed():
    payload = {}
    with patch.object(llm, 'urlopen', fake_urlopen('Okay, let me think', payload)):
        with pytest.raises(RuntimeError, match='invalid structured'):
            llm.answer('Question?', [{"filename":"a.pdf", "page":1,"snippet":"x"}], [])


def test_rewriting_ignores_assistant_reasoning_history():
    payload = {}
    history = [
        {"role":"user", "content":"How many days of annual leave?"},
        {"role":"assistant", "content":"Okay, let me tackle this query. Long internal analysis"},
    ]
    with patch.object(llm, 'urlopen', fake_urlopen('{"query":"Can annual leave carry over?"}', payload)):
        assert llm.rewrite_question('Can it carry over?', history) == 'Can annual leave carry over?'
    serialized = json.dumps(payload)
    assert 'Long internal analysis' not in serialized
