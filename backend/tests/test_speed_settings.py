"""Verify performance settings affect Ollama request payloads without network access."""
import json
from unittest.mock import patch
from app.services import llm

class FakeResponse:
    def __enter__(self):
        return self
    def __exit__(self, *_):
        return False

def test_document_question_uses_shorter_budget():
    seen = {}
    def fake_open(request, timeout):
        seen.update(json.loads(request.data))
        return FakeResponse()
    response = {'message': {'content': '{"answer":"21 working days","citations":[1],"supported":true}'}}
    with patch.object(llm, 'urlopen', side_effect=fake_open), patch.object(llm.json, 'load', return_value=response):
        answer = llm.generate('Leave days?', [{'filename':'test.pdf','page':1,'snippet':'21 days'}])
    assert answer.text == '21 working days'
    assert seen['options']['num_predict'] == llm.get_settings().ollama_question_tokens
    assert seen['think'] is False

def test_summary_gets_larger_budget():
    seen = {}
    def fake_open(request, timeout):
        seen.update(json.loads(request.data))
        return FakeResponse()
    response = {'message': {'content': '{"answer":"Summary","citations":[1],"supported":true}'}}
    with patch.object(llm, 'urlopen', side_effect=fake_open), patch.object(llm.json, 'load', return_value=response):
        llm.generate('Summarize', [{'filename':'test.pdf','page':1,'snippet':'Policy'}],task='summary')
    assert seen['options']['num_predict'] == llm.get_settings().ollama_summary_tokens

def test_general_chat_uses_shorter_context():
    seen = {}
    def fake_open(request, timeout):
        seen.update(json.loads(request.data))
        return FakeResponse()
    response = {'message': {'content': '{"answer":"Hello!"}'}}
    with patch.object(llm, 'urlopen', side_effect=fake_open), patch.object(llm.json, 'load', return_value=response):
        assert llm.general_chat('Hi!', []) == 'Hello!'
    assert seen['options']['num_ctx'] == llm.get_settings().ollama_general_context
    assert seen['options']['num_predict'] == llm.get_settings().ollama_general_tokens
