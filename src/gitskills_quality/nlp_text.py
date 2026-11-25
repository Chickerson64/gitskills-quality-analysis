"""Versioned Markdown extraction and explainable English text indicators."""

import re
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache

import cmudict
import yaml
from langdetect import DetectorFactory, LangDetectException, detect_langs
from markdown_it import MarkdownIt
from markdown_it.token import Token
from yaml.nodes import MappingNode, ScalarNode

PREPROCESSING_VERSION = "commonmark-en-v1"
_MARKDOWN = MarkdownIt("commonmark").enable("table")
_WORD = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)*")
_URL = re.compile(r"\b(?:https?://|mailto:)[^\s<>]+", re.IGNORECASE)
_ABBREVIATION = re.compile(
    r"\b(?:e\.g|i\.e|etc|vs|Mr|Mrs|Ms|Dr|Prof)\.|\b(?:[A-Za-z]\.){2,}",
    re.IGNORECASE,
)
_SENTENCE_END = re.compile(r"""([.!?]+)["”’')\]]*(?=\s|$)""")
_EXCLUDED = {"fence", "code_block", "html_block", "table_open", "hr"}
_YAML_STRING = "tag:yaml.org,2002:str"
_INLINE_MARKER = "\ue001"
_AMBIGUITY_CUE = re.compile(
    r"\b(?:as (?:appropriate|needed|necessary|required)|and so on|etc\.?|"
    r"if (?:appropriate|needed|necessary)|where possible|where applicable|"
    r"somehow|something|properly|sufficiently|reasonable|quickly)\b",
    re.IGNORECASE,
)
_ACTION = re.compile(
    r"^(?:(?:if|unless|when)\b[^,]+,\s+)?(?:then\s+)?"
    r"(?:always\s+|never\s+|do not\s+|don't\s+)?"
    r"(?P<verb>add|allow|apply|ask|build|check|choose|compare|confirm|copy|"
    r"create|delete|download|edit|enable|ensure|execute|fetch|filter|find|"
    r"follow|generate|get|include|install|load|make|move|open|pass|read|"
    r"record|remove|replace|report|return|run|save|select|send|set|skip|"
    r"start|stop|test|update|use|validate|verify|write)\b(?P<rest>.*)$",
    re.IGNORECASE,
)
_TARGET = re.compile(
    r"^(?:(?:a|an|the|this|that|these|those|your)\s+)?(?:"
    + _INLINE_MARKER
    + r"|(?!(?:a|an|the|it|them|this|that|these|those|your|something|if|"
    r"when|unless|as|and|or|then|again|after|before|in|on|to|with|without)\b)"
    r"[a-z][a-z0-9_'’-]*)",
    re.IGNORECASE,
)
_CONDITION = re.compile(r"\b(?:if|unless|when|otherwise)\b", re.IGNORECASE)
_NAMED_DETAIL = re.compile(
    r"(?<!\w)(?:--[\w-]+|(?:[.~]?/)[\w.-]+(?:/[\w.-]+)*|"
    r"[\w.-]+\.(?:csv|json|md|pdf|py|toml|txt|xml|ya?ml))\b",
    re.IGNORECASE,
)
_NUMBER_UNIT = re.compile(
    r"(?<!\w)\d+(?:\.\d+)?\s*(?:%|"
    r"(?:ms|s|sec(?:onds?)?|minutes?|hours?|days?|bytes?|kib|mib|gib|"
    r"kb|mb|gb|lines?|files?|rows?|items?|words?|tokens?)\b)",
    re.IGNORECASE,
)
_OUTPUT = re.compile(
    r"\b(?:exit (?:code|status)|expected (?:output|result)|output (?:contains|is)|"
    r"returns?|produces?|prints?|success message|error message)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class ProseBlock:
    text: str
    inline_code: tuple[str, ...]
    start_line: int
    end_line: int
    kind: str
    section: tuple[str, ...]
    list_depth: int
    model_text: str
    list_context: tuple[str, ...]
    cue_text: str


@dataclass(frozen=True)
class Document:
    blocks: tuple[ProseBlock, ...]
    excluded_counts: dict[str, int]
    frontmatter_status: str
    description: str | None

    @property
    def prose(self) -> str:
        return "\n\n".join(
            block.text for block in self.blocks if block.kind != "heading"
        )


@dataclass(frozen=True)
class Chunk:
    index: int
    text: str
    words: int
    measured_size: int
    blocks: tuple[ProseBlock, ...]


@dataclass(frozen=True)
class Chunking:
    chunks: tuple[Chunk, ...]
    oversize_blocks: tuple[ProseBlock, ...]


@dataclass(frozen=True)
class LanguageScreen:
    status: str
    language: str | None
    first: tuple[str, float] | None = None
    last: tuple[str, float] | None = None


@dataclass(frozen=True)
class Readability:
    words: int | None
    sentences: int | None
    syllables: int | None
    fallback_words: int | None
    prose_words: int
    words_per_sentence: float | None
    syllables_per_word: float | None
    flesch: float | None
    reason: str | None


@dataclass(frozen=True)
class Indicators:
    prose_words: int
    action_units: int | None
    ambiguity_hits: int | None
    ambiguity_per_100_words: float | None
    action_target_units: int | None
    action_target_rate: float | None
    condition_units: int | None
    condition_rate: float | None
    named_detail_units: int | None
    named_detail_rate: float | None
    numeric_detail_units: int | None
    numeric_detail_rate: float | None
    output_cue_units: int | None
    output_cue_rate: float | None
    reason: str | None


def _yaml_description(lines: list[str]) -> tuple[str, str | None]:
    try:
        mapping = yaml.compose("\n".join(lines), Loader=yaml.SafeLoader)
    except (yaml.YAMLError, RecursionError):
        return "malformed", None
    if not isinstance(mapping, MappingNode):
        return "malformed", None

    description = None
    seen = set()
    for key, value in mapping.value:
        if not isinstance(key, ScalarNode) or key.tag != _YAML_STRING:
            return "malformed", None
        if key.value in seen:
            return "malformed", None
        seen.add(key.value)
        if key.value == "description":
            if not isinstance(value, ScalarNode) or value.tag != _YAML_STRING:
                return "malformed", None
            description = value.value.strip() or None
    return "delimited", description


def _frontmatter(raw: str) -> tuple[str, int, str, str | None]:
    raw = raw.removeprefix("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    lines = raw.split("\n")
    if lines[0].rstrip() != "---":
        return raw, 0, "absent", None
    for index, line in enumerate(lines[1:], 1):
        if line.rstrip() in {"---", "..."}:
            status, description = _yaml_description(lines[1:index])
            return "\n".join(lines[index + 1 :]), index + 1, status, description
    # An unclosed prefix provides no reliable prose boundary.
    return "", 0, "unclosed", None


def _replace_url(match: re.Match) -> str:
    return match[0][len(match[0].rstrip(".,!?;:)]")) :]


def _inline(tokens: list[Token]) -> tuple[str, tuple[str, ...], str, str]:
    cues = []
    code = []
    model = []
    verbatim_element = None
    for token in tokens:
        if token.type == "html_inline":
            opening = re.match(r"<(script|style)\b", token.content, re.IGNORECASE)
            closing = re.match(r"</(script|style)\s*>", token.content, re.IGNORECASE)
            if opening:
                verbatim_element = opening[1].lower()
            elif closing and closing[1].lower() == verbatim_element:
                verbatim_element = None
            continue
        if verbatim_element:
            continue
        if token.type == "text":
            cleaned = _URL.sub(_replace_url, token.content)
            cues.append(cleaned.replace(_INLINE_MARKER, " "))
            model.append(cleaned)
        elif token.type in {"softbreak", "hardbreak"}:
            cues.append(" ")
            model.append(" ")
        elif token.type == "code_inline":
            code.append(token.content)
            cues.append(_INLINE_MARKER)
            ticks = "`" * max(
                (len(run) + 1 for run in re.findall(r"`+", token.content)), default=1
            )
            padding = (
                " "
                if token.content.startswith("`") or token.content.endswith("`")
                else ""
            )
            model.append(f"{ticks}{padding}{token.content}{padding}{ticks}")
    cue_text = "".join(cues)
    prose = " ".join(cue_text.replace(_INLINE_MARKER, " ").split())
    return prose, tuple(code), "".join(model).strip(), " ".join(cue_text.split())


def preprocess(raw: str) -> Document:
    """Read inert Markdown tokens and preserve human-readable source boundaries."""
    body, removed_lines, status, description = _frontmatter(raw)
    blocks = []
    excluded: Counter[str] = Counter()
    headings: list[tuple[int, str]] = []
    containers: list[Token] = []
    list_headers: dict[int, str] = {}
    table_depth = 0
    for token in _MARKDOWN.parse(body):
        if token.type == "table_open":
            excluded[token.type] += 1
            table_depth += 1
            continue
        if token.type == "table_close":
            table_depth -= 1
            continue
        if table_depth:
            continue
        if token.type in _EXCLUDED:
            excluded[token.type] += 1
            continue
        if token.nesting == 1:
            containers.append(token)
        elif token.nesting == -1:
            containers.pop()
        if token.type != "inline" or token.map is None:
            continue
        prose, code, markup, cues = _inline(token.children or [])
        if not markup:
            continue
        list_items = [item for item in containers if item.type == "list_item_open"]
        list_depth = len(list_items)
        prefix = "> " * sum(item.type == "blockquote_open" for item in containers)
        if containers and containers[-1].type == "heading_open":
            level = int(containers[-1].tag[1])
            while headings and headings[-1][0] >= level:
                headings.pop()
            headings.append((level, markup))
            kind = "heading"
            prefix += "#" * level + " "
        elif list_depth:
            kind = "list"
            list_item = list_items[-1]
            marker = f"{list_item.info}{list_item.markup} "
            prefix += "   " * (list_depth - 1)
            prefix += marker if list_item.map[0] == token.map[0] else " " * len(marker)
        elif prefix:
            kind = "quote"
        else:
            kind = "paragraph"
        start, end = token.map
        list_context = tuple(
            list_headers[id(item)] for item in list_items if id(item) in list_headers
        )
        model_text = prefix + markup
        if list_items and id(list_items[-1]) not in list_headers:
            list_headers[id(list_items[-1])] = model_text
        blocks.append(
            ProseBlock(
                prose,
                code,
                start + 1 + removed_lines,
                end + removed_lines,
                kind,
                tuple(text for _, text in headings),
                list_depth,
                model_text,
                list_context,
                cues,
            )
        )
    return Document(tuple(blocks), dict(excluded), status, description)


def _chunk_text(blocks: list[ProseBlock]) -> str:
    context = blocks[0].section
    if blocks[0].kind == "heading":
        context = context[:-1]
    prefix = [f"{'#' * level} {heading}" for level, heading in enumerate(context, 1)]
    return "\n".join(
        prefix + list(blocks[0].list_context) + [block.model_text for block in blocks]
    )


def chunk_document(
    document: Document,
    max_words: int = 200,
    *,
    measure: Callable[[str], int] | None = None,
) -> Chunking:
    """Pack whole blocks with section context and report blocks exceeding budget."""
    if max_words < 1:
        raise ValueError("The chunk budget must be positive.")

    def size(text: str) -> int:
        return measure(text) if measure is not None else len(_WORD.findall(text))

    chunks = []
    oversize = []
    pending: list[ProseBlock] = []

    def emit(blocks: list[ProseBlock]) -> None:
        text = _chunk_text(blocks)
        chunks.append(
            Chunk(
                len(chunks) + 1,
                text,
                len(_WORD.findall(text)),
                size(text),
                tuple(blocks),
            )
        )

    for block in document.blocks:
        candidate = [*pending, block]
        if size(_chunk_text(candidate)) <= max_words:
            pending = candidate
            continue
        if pending:
            emit(pending)
        if size(_chunk_text([block])) <= max_words:
            pending = [block]
        else:
            oversize.append(block)
            pending = []
    if pending:
        emit(pending)
    return Chunking(tuple(chunks), tuple(oversize))


def language_screen(text: str) -> LanguageScreen:
    """Classify first and last prose spans with the seeded Phase 1 detector."""
    if sum(character.isalpha() for character in text) < 200:
        return LanguageScreen("unknown_short", None)
    DetectorFactory.seed = 0
    try:
        first = detect_langs(text[:2000])[0]
        last = detect_langs(text[-2000:])[0] if len(text) > 2000 else first
    except (LangDetectException, IndexError):
        return LanguageScreen("unknown_detector", None)
    scores = (first.lang, first.prob), (last.lang, last.prob)
    if min(first.prob, last.prob) < 0.90:
        return LanguageScreen("unknown_low_score", None, *scores)
    if first.lang != last.lang:
        return LanguageScreen("mixed_or_conflicting", None, *scores)
    status = "eligible" if first.lang == "en" else "non_english"
    return LanguageScreen(status, first.lang, *scores)


def _sentences(text: str) -> list[str]:
    protected = _ABBREVIATION.sub(lambda item: item[0].replace(".", "\ue000"), text)
    sentences = []
    start = 0
    for end in _SENTENCE_END.finditer(protected):
        sentences.append(text[start : end.end()].strip())
        start = end.end()
    return [sentence for sentence in sentences if _WORD.search(sentence)]


@lru_cache(maxsize=1)
def _pronunciations() -> dict[str, list[list[str]]]:
    return cmudict.dict()


@lru_cache(maxsize=8192)
def _syllables(word: str) -> tuple[int, bool]:
    word = word.lower().replace("’", "'")
    variants = _pronunciations().get(word)
    if variants:
        return sum(phoneme[-1].isdigit() for phoneme in variants[0]), False
    # Count spelling-based vowel runs for technical or out-of-vocabulary words.
    vowel_runs = len(re.findall(r"[aeiouy]+", word))
    silent_e = word.endswith("e") and not re.search(r"[^aeiouy]le$", word)
    return max(1, vowel_runs - silent_e), True


def readability(
    text: str | Document,
    *,
    language: str | None = "en",
    min_words: int = 100,
    min_sentences: int = 3,
) -> Readability:
    """Flesch Reading Ease on complete English spans, with raw components."""
    if min_words < 1 or min_sentences < 1:
        raise ValueError("Readability eligibility requires positive minima.")
    prose = text.prose if isinstance(text, Document) else text
    prose_words = len(_WORD.findall(prose))
    if language != "en":
        return Readability(
            None, None, None, None, prose_words, None, None, None, "english_required"
        )
    sentences = [
        sentence for block in prose.split("\n\n") for sentence in _sentences(block)
    ]
    words = [word for sentence in sentences for word in _WORD.findall(sentence)]
    components = [_syllables(word) for word in words]
    syllables = sum(count for count, _ in components)
    fallback_words = sum(fallback for _, fallback in components)
    words_per_sentence = len(words) / len(sentences) if sentences else None
    syllables_per_word = syllables / len(words) if words else None
    flesch = None
    reason = "insufficient_complete_prose"
    if len(words) >= min_words and len(sentences) >= min_sentences:
        flesch = 206.835 - 1.015 * words_per_sentence - 84.6 * syllables_per_word
        reason = None
    return Readability(
        len(words),
        len(sentences),
        syllables,
        fallback_words,
        prose_words,
        words_per_sentence,
        syllables_per_word,
        flesch,
        reason,
    )


def indicators(document: Document, *, language: str | None = "en") -> Indicators:
    """Count lexical flags and leading-verb action blocks separately."""
    prose_words = len(_WORD.findall(document.prose))
    if language != "en" or not prose_words:
        return Indicators(
            prose_words,
            None,
            None,
            None,
            None,
            None,
            None,
            None,
            None,
            None,
            None,
            None,
            None,
            None,
            "english_required" if language != "en" else "no_prose",
        )
    actions = 0
    targets = 0
    conditions = 0
    names = 0
    numbers = 0
    outputs = 0
    ambiguity_hits = 0
    for block in document.blocks:
        if block.kind == "heading":
            continue
        ambiguity_hits += len(_AMBIGUITY_CUE.findall(block.text))
        identified = _ACTION.match(block.text)
        if not identified:
            continue
        actions += 1
        cue_action = _ACTION.match(block.cue_text)
        targets += bool(cue_action and _TARGET.match(cue_action["rest"].strip()))
        conditions += bool(_CONDITION.search(block.text))
        names += bool(block.inline_code or _NAMED_DETAIL.search(block.text))
        numbers += bool(_NUMBER_UNIT.search(block.text))
        outputs += bool(_OUTPUT.search(block.text))

    return Indicators(
        prose_words=prose_words,
        action_units=actions,
        ambiguity_hits=ambiguity_hits,
        ambiguity_per_100_words=100 * ambiguity_hits / prose_words,
        action_target_units=targets,
        action_target_rate=targets / actions if actions else None,
        condition_units=conditions,
        condition_rate=conditions / actions if actions else None,
        named_detail_units=names,
        named_detail_rate=names / actions if actions else None,
        numeric_detail_units=numbers,
        numeric_detail_rate=numbers / actions if actions else None,
        output_cue_units=outputs,
        output_cue_rate=outputs / actions if actions else None,
        reason=None if actions else "no_detected_action_units",
    )
