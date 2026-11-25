import pytest

from gitskills_quality.nlp_text import (
    chunk_document,
    indicators,
    language_screen,
    preprocess,
    readability,
)


def test_extracts_source_ranges_and_retains_instruction_context():
    text = """\ufeff---
name: sample
description: >-
  Check the input
  before running tests.
...
# Setup

1. Open the [guide](https://example.org/hidden) and read ``a`b``.
   - Keep `input.csv`.
2. Review the results.

> Read the note.

~~~python
example = "hidden fence"
~~~

    hidden indented code

<table>
<tr><td>hidden html</td></tr>
</table>

| Field | Value |
| --- | --- |
| hidden cell | data |

Read this <script>hidden inline script</script> safely.
"""
    document = preprocess(text.replace("\n", "\r\n"))
    assert document.frontmatter_status == "delimited"
    assert document.description == "Check the input before running tests."
    heading, first, nested, second, quote, last = document.blocks
    assert (heading.kind, heading.text, heading.start_line) == ("heading", "Setup", 7)
    assert (first.start_line, first.end_line, first.list_depth) == (9, 9, 1)
    assert first.text == "Open the guide and read ."
    assert first.inline_code == ("a`b",)
    assert nested.list_depth == 2
    assert nested.list_context == (first.model_text,)
    assert second.model_text.startswith("2. ")
    assert quote.kind == "quote"
    assert last.text == "Read this safely."
    assert document.excluded_counts == {
        "fence": 1,
        "code_block": 1,
        "html_block": 1,
        "table_open": 1,
    }
    assert "Setup" not in document.prose
    assert "hidden" not in document.prose


@pytest.mark.parametrize(
    ("raw", "status", "prose"),
    [
        ("\n---\n\nContent.", "absent", "Content."),
        ("---\ndescription: [bad\n---\nContent.", "malformed", "Content."),
        ("---\ndescription: a\ndescription: b\n---\nBody.", "malformed", "Body."),
        ("---\ndescription: hidden\nBody.", "unclosed", ""),
        ("---\nname: known\n---\nContent.", "delimited", "Content."),
    ],
)
def test_frontmatter_fails_without_leaking_header(raw, status, prose):
    document = preprocess(raw)
    assert (document.frontmatter_status, document.description) == (status, None)
    assert document.prose == prose


def test_chunking_repeats_context_and_reports_oversize_blocks():
    document = preprocess(
        "# Build\n\nOne two three.\n\n"
        "1. Run the checks.\n   - Save the output.\n\n"
        "This block is intentionally much too long to fit.\n"
    )
    result = chunk_document(document, max_words=7)
    first, second = result.chunks
    assert (first.index, second.index) == (1, 2)
    assert (first.words, second.words) == (7, 7)
    assert second.text == "# Build\n1. Run the checks.\n   - Save the output."
    assert tuple(block.start_line for block in result.oversize_blocks) == (8,)
    assert result == chunk_document(document, max_words=7)
    assert {block.start_line for chunk in result.chunks for block in chunk.blocks} == {
        1,
        3,
        5,
        6,
    }
    measured = chunk_document(preprocess("Alpha.\n\nBeta."), max_words=7, measure=len)
    assert [chunk.measured_size for chunk in measured.chunks] == [6, 5]
    with pytest.raises(ValueError, match="positive"):
        chunk_document(document, max_words=0)


def test_language_screen_marks_short_non_english_and_conflicting_documents():
    english = (
        "This practical guide describes how to review the changes and write a short "
        "summary of their purpose and results. "
    )
    french = (
        "Ce guide explique comment vérifier les changements et préparer un compte rendu "
        "des résultats dans un document partagé. "
    )
    assert language_screen("Keep it short.").status == "unknown_short"
    assert language_screen(english * 3).status == "eligible"
    assert language_screen(french * 3).status == "non_english"
    mixed = language_screen(english * 20 + french * 20)
    assert (mixed.status, mixed.language) == ("mixed_or_conflicting", None)
    assert (mixed.first[0], mixed.last[0]) == ("en", "fr")
    assert mixed == language_screen(english * 20 + french * 20)


def test_readability_uses_complete_prose_and_exposes_components():
    document = preprocess(
        "# Review draft\n\nWrite a test. Read a book. Set the flag.\n\n"
        "- Review the draft\n"
    )
    score = readability(document, min_words=1, min_sentences=3)
    assert (score.words, score.sentences, score.syllables, score.prose_words) == (
        9,
        3,
        9,
        12,
    )
    assert score.words_per_sentence == 3
    assert score.syllables_per_word == 1
    assert score.fallback_words == 0
    assert score.flesch == pytest.approx(119.19)
    assert readability(document).reason == "insufficient_complete_prose"
    skipped = readability(document, language="fr")
    assert skipped.reason == "english_required"
    assert (
        skipped.words,
        skipped.sentences,
        skipped.syllables,
        skipped.fallback_words,
    ) == (None,) * 4
    text = "Ask Dr. Lee. Save flurddle."
    score = readability(text, min_words=1, min_sentences=1)
    assert score.sentences == 2
    assert score.fallback_words == 1


def test_action_and_specificity_flags_have_independent_denominators():
    document = preprocess(
        "# Run the test\n\n"
        "- If needed, read `input.csv`.\n"
        "- Keep it easy.\n"
        "- Set the timeout to 30 ms.\n"
        "- Verify the exit code.\n"
        "- Run it.\n"
        "- Resume if appropriate.\n"
    )
    result = indicators(document)
    assert result.action_units == 4
    assert result.action_target_units == 3
    assert result.ambiguity_hits == 2
    assert result.ambiguity_per_100_words == 200 / result.prose_words
    assert result.action_target_rate == 0.75
    assert (
        result.condition_rate,
        result.named_detail_rate,
        result.numeric_detail_rate,
        result.output_cue_rate,
    ) == (0.25, 0.25, 0.25, 0.25)
    assert indicators(document, language=None).ambiguity_hits is None
    no_actions = indicators(preprocess("Everything is properly organized."))
    assert (no_actions.action_units, no_actions.action_target_rate) == (0, None)
    assert no_actions.ambiguity_hits == 1
    assert indicators(preprocess("~~~\nx = 1\n~~~")).reason == "no_prose"
