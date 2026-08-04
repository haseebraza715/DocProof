from agent_doc_eval.suggestions import DEFAULT_SUGGESTION, build_recommended_fixes


def test_build_recommended_fixes_shapes_output() -> None:
    fixes = build_recommended_fixes(
        [
            {"check": "owner_people_shape", "count": 4},
            {"check": "unknown_check_xyz", "count": 1},
        ]
    )
    assert fixes[0]["check"] == "owner_people_shape"
    assert fixes[0]["count"] == 4
    assert "people" in fixes[0]["suggestion"].lower()
    assert fixes[1]["suggestion"] == DEFAULT_SUGGESTION
