"""Regression tests for the CURRENT structured Ollama contract (offline)."""
import json
from unittest.mock import patch

import pytest
from app.services import llm


class FakeResponse:
    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False


def fake_urlopen(content: str, captured: dict):
    def run(request, timeout=0):
        captured.update(json.loads(request.data))
        return FakeResponse()
    return run


def call_model(content: str, captured: dict):
    with patch.object(llm, 'urlopen', fake_urlopen(content, captured)), \
         patch.object(llm.json, 'load', return_value={'message': {'content': content}}):
        return llm.generate('How much leave?', [
            {'filename': 'policy.pdf', 'page': 2, 'snippet': '21 working days.'}
        ])


def test_answers_are_structured_and_thinking_is_disabled():
    captured = {}
    output = call_model('{"answer":"21 working days [1]","citations":[1],"supported":true}', captured)
    assert output.text == '21 working days'
    assert output.citations == [1]
    assert output.supported is True
    assert captured['think'] is False
    assert captured['stream'] is False
    assert captured['format']['required'] == ['answer', 'citations', 'supported']
    assert captured['options']['temperature'] == 0


def test_reasoning_is_never_displayed():
    with pytest.raises(llm.ModelOutputError):
        call_model(json.dumps({
            'answer': 'Okay, let me tackle this query. The user is asking...',
            'citations': [1], 'supported': True,
        }), {})


def test_malformed_response_is_never_displayed():
    with pytest.raises(llm.ModelOutputError):
        call_model('Okay, let me think', {})


def test_rewriting_ignores_assistant_reasoning_history():
    history = [
        {'role': 'user', 'content': 'How many days of annual leave?'},
        {'role': 'assistant', 'content': 'Okay, let me tackle this query. Long internal analysis'},
    ]
    rewritten = llm.rewrite_question('Can it carry over?', history)
    assert rewritten.startswith('Can it carry over?')
    assert 'How many days of annual leave?' in rewritten
    assert 'Long internal analysis' not in rewritten
