"""Offline model adapter contract tests; they do not exercise real Ollama."""
import json
from unittest.mock import patch

import pytest
from app.services import llm


class FakeHTTP:
    def __init__(self, data):
        self.data = data

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False


def fake_transport(response, seen):
    def send(request, timeout):
        seen.update(json.loads(request.data))
        return FakeHTTP(response)
    return send


def run_response(result):
    sent = {}
    with patch.object(llm, 'urlopen', fake_transport(result, sent)), \
         patch.object(llm.json, 'load', return_value={'message': {'content': result}}):
        output = llm.generate('How many leave days?', [
            {'filename':'test.pdf', 'page':2,'snippet':'Three-year employees have 21 working days.'}
        ])
    return output, sent


def test_valid_answer_and_citations():
    output, request = run_response('{"answer":"21 working days","citations":[1],"supported":true}')
    assert output.text == '21 working days'
    assert output.citations == [1]
    assert request['think'] is False
    assert request['stream'] is False
    assert request['format']['required'] == ['answer', 'citations', 'supported']


def test_refusal_is_not_presented_as_a_supported_fact():
    output, _ = run_response('{"answer":"Not found in supplied documents","citations":[],"supported":false}')
    assert output.supported is False
    assert output.citations == []


@pytest.mark.parametrize('raw', [
    '{"answer":"Okay, let me tackle this question","citations":[1],"supported":true}',
    '{"answer":"21 days","citations":[99],"supported":true}',
    '{"answer":"21 days","citations":[],"supported":true}',
    'I need to check the excerpts',
])
def test_bad_model_output_never_becomes_a_grounded_answer(raw):
    with pytest.raises(llm.ModelOutputError):
        run_response(raw)


def test_follow_up_rewrite_requires_reference_to_context():
    history = [{'role':'user','content':'How many annual leave days?'}, {'role':'assistant','content':'21 days'}]
    assert llm.rewrite_question('Can it be carried over?', history).startswith('Can it be carried over?\nContext')
    assert llm.rewrite_question('What is the procurement threshold?', history) == 'What is the procurement threshold?'


def test_tagged_thinking_cleanup():
    assert llm.clean_model_output('<think>secret</think>21 days') == '21 days'
