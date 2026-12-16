"""Darija-aware IFEval registry with seven overrides.

Character frequency accepts one printable, non-whitespace Unicode code point,
including Arabic letters, digits and symbols. ASCII Latin matching ignores case;
other characters match exactly, without Arabic spelling normalization. Invalid
configuration raises ValueError instead of selecting random defaults.
"""
import re

from .upstream import instructions as up
from .upstream import instructions_util
from .upstream.instructions_registry import INSTRUCTION_DICT as _UPSTREAM


def normalize_question_marks(text: str) -> str:
    """Make Arabic sentence ends visible to the English Punkt tokenizer."""
    # Punkt treats '"' as a closing quote after '?' or '.', but not '»' (or '«'), so map both to '"'.
    text = text.replace("«", '"').replace("»", '"')
    # Space after a question mark of either form when an Arabic LETTER follows (U+0621-063A,
    # U+0641-064A, U+0671-06D3). Arabic punctuation and digits do not count. U+061F is not a
    # letter, so runs like "؟؟" get no inner space.
    text = re.sub(r"([?؟])(?=[ء-غف-يٱ-ۓ])", r"\1 ", text)
    return text.replace("؟", "?")


def count_sentences(text: str) -> int:
    """Upstream sentence count, applied after normalising Arabic question marks."""
    return instructions_util.count_sentences(normalize_question_marks(text))


class DarijaNumberOfSentences(up.NumberOfSentences):
    """NumberOfSentences that also counts sentences ending in '؟'."""

    def check_following(self, value):
        return super().check_following(normalize_question_marks(value))


_FIRST_WORD_PUNCTUATION = str.maketrans({
    "،": ",",  # Arabic comma
    "؛": ",",  # Arabic semicolon; upstream cuts the first word at ","
    "؟": "?",  # Arabic question mark
    "«": '"',  # left guillemet
    "»": '"',  # right guillemet
})


def normalize_first_word_punctuation(text: str) -> str:
    """Map Arabic punctuation to ASCII forms that upstream's first-word check strips."""
    return text.translate(_FIRST_WORD_PUNCTUATION)


class DarijaParagraphFirstWordCheck(up.ParagraphFirstWordCheck):
    """ParagraphFirstWordCheck that ignores Arabic punctuation after the first word."""

    def check_following(self, value):
        return super().check_following(normalize_first_word_punctuation(value))


class DarijaCommaChecker(up.CommaChecker):
    """CommaChecker that also rejects the Arabic comma '،'."""

    def check_following(self, value):
        return super().check_following(value) and "،" not in value


ARABIC = re.compile(r"[؀-ۿ]")
PREFIX = r"(?:[وف])?(?:[بلكد])?(?:ال|ل)?"          # conjunction, preposition, article (لل = ل + ال)
SUFFIX = r"(?:هوم|هم|ها|كم|نا|ني|ه|ك|ي)?"          # attached pronouns only, not plurals; longest first


def forbidden_word_pattern(word):
    """Pattern for one forbidden word. Arabic words also match attached affixes."""
    if not ARABIC.search(word):
        return re.compile(r"\b" + re.escape(word) + r"\b", re.IGNORECASE)
    stem = word[2:] if word.startswith("ال") and len(word) > 3 else word
    return re.compile(rf"(?<!\w){PREFIX}{re.escape(stem)}{SUFFIX}(?!\w)", re.IGNORECASE)


class DarijaForbiddenWords(up.ForbiddenWords):
    """ForbiddenWords that also catches Darija forms with attached affixes."""

    def check_following(self, value):
        return not any(forbidden_word_pattern(w).search(value) for w in self._forbidden_words)


class DarijaCharacterFrequencyChecker(up.LetterFrequencyChecker):
    """Count a literal Unicode character; fold ASCII Latin case only."""

    def build_description(self, *, letter=None, let_frequency=None, let_relation=None):
        if not isinstance(letter, str) or len(letter) != 1 or not letter.isprintable() or letter.isspace():
            raise ValueError("letter must be one printable, non-whitespace Unicode character.")
        if type(let_frequency) is not int or let_frequency < 0:
            raise ValueError("let_frequency must be a nonnegative integer.")
        if let_relation not in ("less than", "at least"):
            raise ValueError("let_relation must be 'less than' or 'at least'.")
        self._letter = letter.lower() if letter.isascii() else letter
        self._frequency = let_frequency
        self._comparison_relation = let_relation
        return (f"In your response, the character {letter} should appear "
                f"{let_relation} {let_frequency} times.")

    def check_following(self, value):
        # ASCII-only folding avoids expanding unrelated Unicode characters.
        if "a" <= self._letter <= "z":
            value = value.translate(str.maketrans("ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz"))
        count = value.count(self._letter)
        return count < self._frequency if self._comparison_relation == "less than" else count >= self._frequency


class DarijaUppercaseChecker(up.CapitalLettersEnglishChecker):
    """Require uppercase cased letters without detecting the response language."""

    def build_description(self):
        return "All cased letters in your response must be uppercase; at least one cased letter is required."

    def check_following(self, value):
        return value.isupper()


class DarijaLowercaseChecker(up.LowercaseLettersEnglishChecker):
    """Require lowercase cased letters without detecting the response language."""

    def build_description(self):
        return "All cased letters in your response must be lowercase; at least one cased letter is required."

    def check_following(self, value):
        return value.islower()


INSTRUCTION_DICT = dict(_UPSTREAM)
INSTRUCTION_DICT["change_case:english_capital"] = DarijaUppercaseChecker
INSTRUCTION_DICT["change_case:english_lowercase"] = DarijaLowercaseChecker
INSTRUCTION_DICT["keywords:letter_frequency"] = DarijaCharacterFrequencyChecker
INSTRUCTION_DICT["length_constraints:number_sentences"] = DarijaNumberOfSentences
INSTRUCTION_DICT["length_constraints:nth_paragraph_first_word"] = DarijaParagraphFirstWordCheck
INSTRUCTION_DICT["punctuation:no_comma"] = DarijaCommaChecker
INSTRUCTION_DICT["keywords:forbidden_words"] = DarijaForbiddenWords

DARIJA_OVERRIDES = (
    "change_case:english_capital",
    "change_case:english_lowercase",
    "keywords:letter_frequency",
    "length_constraints:number_sentences",
    "length_constraints:nth_paragraph_first_word",
    "punctuation:no_comma",
    "keywords:forbidden_words",
)

