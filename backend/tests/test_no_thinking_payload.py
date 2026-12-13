import json
from unittest.mock import patch

from app.services.llm import clean_model_output, ollama_chat


class FakeResponse:
    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def test_ollama_request_explicitly_disables_thinking():
    sent = {}

    def fake_urlopen(request, timeout):
        sent.update(json.loads(request.data))
        return FakeResponse()

    with patch('app.services.llm.urlopen', fake_urlopen), patch('app.services.llm.json.load', return_value={'message': {'content': '21 working days [1]'}}):
        output = ollama_chat('Grounded assistant', 'Answer the question', 100)

    assert output == '21 working days [1]'
    assert sent['think'] is False
    assert '/no_think' in sent['messages'][0]['content']
    assert sent['options']['num_predict'] == 100


def test_tagged_reasoning_is_removed():
    assert clean_model_output('<think>analysis</think>21 working days [1]') == '21 working days [1]'
