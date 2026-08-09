from agent_doc_eval.suggestions import DEFAULT_SUGGESTION, SUGGESTIONS_BY_CHECK, build_recommended_fixes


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


def test_custom_map_overrides_default_suggestions() -> None:
    fixes = build_recommended_fixes(
        [{"check": "owner_people_shape", "count": 2}],
        custom_map={"owner_people_shape": "custom advice"},
    )
    assert fixes[0]["suggestion"] == "custom advice"


def test_custom_map_does_not_replace_other_defaults() -> None:
    fixes = build_recommended_fixes(
        [
            {"check": "owner_people_shape", "count": 2},
            {"check": "name_title_shape", "count": 1},
        ],
        custom_map={"owner_people_shape": "custom advice"},
    )
    assert fixes[1]["suggestion"] == SUGGESTIONS_BY_CHECK["name_title_shape"]


def test_limit_slices_top_failures() -> None:
    failures = [{"check": f"c{i}", "count": i} for i in range(10)]
    fixes = build_recommended_fixes(failures, limit=2)
    assert len(fixes) == 2
    assert fixes[0]["check"] == "c0"


def test_empty_failures_yield_no_fixes() -> None:
    assert build_recommended_fixes([]) == []


def test_missing_count_defaults_to_zero() -> None:
    fixes = build_recommended_fixes([{"check": "some_check"}])
    assert fixes[0]["count"] == 0


def test_missing_check_name_uses_default_suggestion() -> None:
    fixes = build_recommended_fixes([{"count": 3}])
    assert fixes[0]["check"] == ""
    assert fixes[0]["suggestion"] == DEFAULT_SUGGESTION
