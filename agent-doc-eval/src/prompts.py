from __future__ import annotations

import json


def build_raw_prompt(task_text: str, raw_doc_text: str) -> str:
    return (
        "You are a careful API implementation assistant.\\n"
        "Write clean Python using requests and satisfy the task requirements exactly.\\n"
        "Output ONLY code (no markdown or explanation).\\n\\n"
        f"TASK:\\n{task_text.strip()}\\n\\n"
        "RAW DOC EXCERPT:\\n"
        f"{raw_doc_text.strip()}\\n"
    )


def build_opt_prompt(task_text: str, opt_doc_data: dict) -> str:
    spec = json.dumps(opt_doc_data, indent=2)
    return (
        "You are a careful API implementation assistant.\\n"
        "Use ONLY the provided OPT spec. Do not invent fields. Follow the exact property shapes.\\n"
        "Output ONLY code (no markdown or explanation).\\n\\n"
        f"TASK:\\n{task_text.strip()}\\n\\n"
        "OPT SPEC (JSON):\\n"
        f"{spec}\\n"
    )
