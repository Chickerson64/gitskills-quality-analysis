from gitskills_quality.nlp_sensitivity import cases, read_answer, summarize


def test_frozen_case_schedule_and_normalized_inputs():
    rows = list(cases())
    assert len(rows) == 180
    assert len({row["pair"] for row in rows if row["split"] == "frozen_check"}) == 6
    inputs = {(row["pair"], row["side"], row["variant"]): row["text"] for row in rows}
    assert (
        sum(
            text != inputs[pair, side, "normalized"]
            for (pair, side, variant), text in inputs.items()
            if variant == "concrete"
        )
        == 24
    )


def test_response_reverses_semantic_order_and_rejects_bad_probability_vector():
    response = {
        "answers": {
            "clarity": {
                "type": "choice",
                "choice": "A",
                "probabilities": {"A": 0.6, "B": 0.3, "C": 0.1},
            }
        }
    }
    answer = read_answer(response, "clarity", reverse=True)
    assert answer["choice"] == 2
    assert answer["probabilities"] == [0.1, 0.3, 0.6]
    response["answers"]["clarity"]["probabilities"]["A"] = 0.1
    assert "probabilities" not in read_answer(response, "clarity", reverse=False)
    assert summarize([])["original"]["development"]["paired"] == 0


def test_malformed_choice_responses_are_rejected():
    import pytest

    for response in (
        {"answers": []},
        {"answers": {"clarity": []}},
        {"answers": {"clarity": {"type": "choice", "choice": "AB"}}},
    ):
        with pytest.raises(ValueError):
            read_answer(response, "clarity", reverse=False)
