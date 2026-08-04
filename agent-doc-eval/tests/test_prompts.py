from agent_doc_eval.prompts import build_opt_prompt, build_raw_prompt


def test_notion_prompts_use_real_newlines() -> None:
    for prompt in (build_raw_prompt("task", "doc"), build_opt_prompt("task", {"x": 1})):
        assert "\n" in prompt
        assert "\\n" not in prompt
