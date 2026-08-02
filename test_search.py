import pytest

from lumina.ai import GeminiService
from lumina.prompts import build_edit_prompt, normalize_instruction, preset_prompt


def test_parse_plain_json():
    payload = '{"title":"Coast","tags":["Beach"]}'
    assert GeminiService._parse_json(payload)["title"] == "Coast"


def test_clean_list_normalizes_and_deduplicates():
    assert GeminiService._clean_list([" Beach ", "beach", "Sunset"], 10) == ["beach", "sunset"]


def test_custom_prompt_is_normalized_and_wrapped():
    prompt = build_edit_prompt("  Remove   the cup on the left. ")
    assert "Remove the cup on the left." in prompt
    assert "Change only what the instruction explicitly requests." in prompt


def test_preset_prompt_uses_same_preservation_contract():
    prompt = preset_prompt("Golden hour")
    assert "warm low-angle sunlight" in prompt
    assert "canonical composition" in prompt


def test_empty_instruction_is_rejected():
    with pytest.raises(ValueError):
        normalize_instruction("   ")
