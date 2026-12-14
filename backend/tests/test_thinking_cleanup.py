"""Compatibility tests for cleanup of explicitly delimited reasoning.

Untagged / malformed reasoning cannot be reconstructed reliably. The
structured model response validator rejects it instead of displaying it.
"""
from app.services.llm import clean_model_output


def test_complete_think_block():
    assert clean_model_output('<think>hidden reasoning</think>Final answer [1]') == 'Final answer [1]'


def test_plain_answer_unchanged():
    assert clean_model_output('21 working days [1]') == '21 working days [1]'


def test_unmatched_closing_tag_is_not_silently_treated_as_clean_output():
    raw = 'prelude</think>21 working days [1]'
    assert clean_model_output(raw) == raw


def test_unclosed_think_block_is_not_silently_treated_as_clean_output():
    raw = '<think>unfinished reasoning'
    assert clean_model_output(raw) == raw
