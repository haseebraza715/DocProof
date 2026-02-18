from src.suggestions import DEFAULT_SUGGESTION, build_recommended_fixes, suggestion_for_check


def test_suggestion_mapping_known_check() -> None:
    suggestion = suggestion_for_check("status_uses_select_shape")
    assert "status" in suggestion.lower()
    assert "select" in suggestion.lower()


def test_suggestion_mapping_unknown_check() -> None:
    assert suggestion_for_check("unknown_check_xyz") == DEFAULT_SUGGESTION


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
