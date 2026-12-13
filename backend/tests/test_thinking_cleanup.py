from app.services.llm import clean_model_output


def test_qwen_reasoning_with_closing_tag_only():
    response = "Okay, let me think.\nThe correct policy is 21 days.\n</think>\n21 working days per leave year [1]"
    assert clean_model_output(response) == "21 working days per leave year [1]"


def test_complete_think_block():
    assert clean_model_output("<think>hidden reasoning</think>Final answer [1]") == "Final answer [1]"


def test_plain_answer_unchanged():
    assert clean_model_output("21 working days [1]") == "21 working days [1]"


def test_open_think_block_is_not_rendered():
    assert clean_model_output("<think>unfinished reasoning") == ""
