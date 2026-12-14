"""Regression tests for the current structured Ollama adapter API.

This replaces a legacy test that imported the removed ``ollama_chat`` helper.
No Ollama server or real network is needed.
"""
import json
from unittest.mock import patch

import pytest

from app.services import llm


class FakeHTTP:
    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def _invoke(raw: str):
    """Mock Ollama's HTTP response and inspect the actual outgoing payload."""
    captured = {}

    def fake_open(request, timeout):
        captured.update(json.loads(request.data))
        return FakeHTTP()

    with patch.object(llm, 'urlopen', side_effect=fake_open), patch.object(
        llm.json, 'load', return_value={'message': {'content': raw}}
    ):
        result = llm.generate(
            'How much leave after 3 years?',
            [{'filename': 'policy.pdf', 'page': 2, 'snippet': 'Less than five years: 21 working days.'}],
        )
    return result, captured


def test_generation_disables_reasoning_and_streaming():
    result, request = _invoke(
        '{"answer":"21 working days","citations":[1],"supported":true}'
    )
    assert request['think'] is False
    assert request['stream'] is False
    assert result.text == '21 working days'
    assert result.citations == [1]


def test_reasoning_like_answer_is_rejected():
    with pytest.raises(llm.ModelOutputError):
        _invoke(
            '{"answer":"Okay, let me tackle this question",'
            '"citations":[1],"supported":true}'
        )


def test_invalid_citation_is_rejected():
    with pytest.raises(llm.ModelOutputError):
        _invoke('{"answer":"21 working days","citations":[42],"supported":true}')
