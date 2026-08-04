from __future__ import annotations

from typing import Dict, List, Mapping


SUGGESTIONS_BY_CHECK: Dict[str, str] = {
    "status_uses_status_shape_exactly": "Docs/spec must state Notion Status property uses {'status': {'name': ...}} and include a concrete example.",
    "status_does_not_use_select_shape": "Clarify that Status is not select; explicitly forbid {'select': ...} for this field.",
    "status_uses_select_shape": "Docs/spec must state Notion Status property uses {'status': {'name': ...}} not select.",
    "tags_multi_select_shape": "Include exact multi_select schema as a list of {name} objects and a full payload example.",
    "owner_people_shape": "Clarify people property requires a list of user objects with id field, e.g. {'people': [{'id': '<USER_ID>'}]}",
    "payload_extracted": "Ensure agent outputs raw code only; add instruction to avoid markdown fences and prose.",
    "headers_content_type_json": "Specify Content-Type: application/json explicitly or note that requests json= should be used.",
    "notes_rich_text_shape": "Provide exact rich_text array object shape under Notes with text.content.",
    "name_title_shape": "Provide exact title array object shape for Name with text.content.",
    "parent_database_id_exists": "State parent must include database_id and show it in the canonical payload.",
}


DEFAULT_SUGGESTION = "Add explicit schema-level JSON shapes and a canonical full payload example for this failing check."


def suggestion_for_check(check_name: str) -> str:
    return SUGGESTIONS_BY_CHECK.get(check_name, DEFAULT_SUGGESTION)


def build_recommended_fixes(
    top_failures: List[dict],
    limit: int = 5,
    custom_map: Mapping[str, str] | None = None,
) -> List[dict]:
    fixes: List[dict] = []
    merged_map: Dict[str, str] = dict(SUGGESTIONS_BY_CHECK)
    if custom_map:
        merged_map.update({str(k): str(v) for k, v in custom_map.items()})
    for item in top_failures[:limit]:
        check_name = item.get("check", "")
        fixes.append(
            {
                "check": check_name,
                "count": int(item.get("count", 0)),
                "suggestion": merged_map.get(check_name, DEFAULT_SUGGESTION),
            }
        )
    return fixes
