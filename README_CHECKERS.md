# Darija IFEval checker review notes

These notes record behavior inspected during manual review of Darija IFEval v1.
They describe the current implementation, including limitations; passing a checker
is not evidence of translation quality or factual correctness. This is a growing
review log, not a declaration that every IFEval instruction is suitable for Darija.

Implementation: [Darija scorer](ifeval_darija/checkers.py),
[upstream checkers](ifeval_darija/upstream/instructions.py), and
[counting utilities](ifeval_darija/upstream/instructions_util.py).

## Summary of reviewed checkers

| Instruction ID | Current Darija behavior | Implementation |
|---|---|---|
| `punctuation:no_comma` | Rejects both `,` and `،`. | Darija override |
| `length_constraints:number_words` | Counts Unicode letter/digit/underscore runs; works mechanically with Arabic and Arabizi. | Upstream unchanged |
| `combination:two_responses` | Requires two nonempty, textually different parts split by `******`; extra asterisks can be accepted. | Upstream unchanged |
| `keywords:letter_frequency` | Counts one literal character, including Arabic letters, digits and symbols; no random defaults. | Darija override |
| `keywords:existence` | Searches for every configured keyword without word boundaries. | Upstream unchanged |
| `keywords:frequency` | Counts regex matches without word boundaries, then compares the count with the threshold. | Upstream unchanged |
| `detectable_format:number_bullet_lists` | Requires exactly N bullet items beginning with `-` or `*`; works with Darija text. | Upstream unchanged |
| `detectable_format:number_highlighted_sections` | Requires at least N nonempty pieces of text wrapped in `*...*` or `**...**`; works with Darija text. | Upstream unchanged |
| `length_constraints:number_paragraphs` | Counts parts separated by `***`, not ordinary blank lines. | Upstream unchanged |
| `detectable_content:number_placeholders` | Requires at least N square-bracket matches such as `[الاسم]`. | Upstream unchanged |
| `change_case:english_capital` | Uses `isupper()` only; requires cased text but does not detect language. | Darija override |
| `change_case:english_lowercase` | Uses `islower()` only; requires cased text but does not detect language. | Darija override |

## No commas: `punctuation:no_comma`

The Darija override passes only when neither the English comma `,` nor the Arabic
comma `،` occurs anywhere in the response. `سلام كيف داير` passes;
`سلام، كيف داير` and `سلام, كيف داير` fail. Other punctuation is not prohibited by
this instruction. This behavior matches the intended no-comma requirement for
both scripts.

## Word count: `length_constraints:number_words`

The upstream function tokenizes with `nltk.tokenize.RegexpTokenizer(r"\w+")` and
counts the resulting tokens. Consecutive Unicode letters, digits and underscores
form a token. Spaces and punctuation, including both comma forms, separate tokens.

Examples:

- `مشيت للسوق وشريت الخبز.` → 4 tokens.
- `سلام،كيف داير؟` → 3 tokens, even without a space after the comma.
- `nla3bo 9ach9ach` → 2 tokens; digits inside Arabizi do not split the token.
- `ماعرفتش` → 1 token; `ما عرفتش` → 2 tokens.

This supports Arabic and Arabizi text mechanically, but is not linguistic Darija
word segmentation: attached conjunctions/articles remain part of a token, numbers
also count, and spelling/spacing affects results. Arabic vowel marks can split
words: `سَلَام` counts as 3 tokens while `سلام` counts as 1.

Arguments: `num_words` and `relation`. `less than: 300` means fewer than 300;
`at least: 300` means 300 or more. To express at most 300, use less than 301.

## Two responses: `combination:two_responses`

There are no arguments. The response is split using `value.split("******")`.
Exactly two nonempty parts must remain, and their stripped text must differ.
Empty leading/trailing parts are tolerated; an empty internal part causes failure.
The checker compares text, not meaning or answer quality.

Expected format:

```text
الجواب الأول.
******
الجواب الثاني.
```

The separator is six asterisks, not two. Because splitting matches a substring,
7–11 consecutive asterisks between two nonempty answers can also pass: six form
the separator and the remaining stars become part of the second answer. Twelve
consecutive asterisks between the answers create an empty internal part and fail.
This is an observed limitation, not a change to the checker. Translated prompts
should explicitly request the intended six-asterisk separator.

## Character frequency: `keywords:letter_frequency`

The Darija override added on 2026-12-06 replaces the original Latin-only character
configuration. The editor calls it **Character frequency**, but the instruction ID
and argument names remain unchanged:

```json
{"letter": "ح", "let_frequency": 2, "let_relation": "at least"}
```

`حنا فرحانين` contains two occurrences of `ح`, so it passes this configuration.
`letter: "#"` with a threshold of 4 counts literal `#` characters; `####` passes.
Digits also work: `9ach9ach` contains two occurrences of `9`.

Rules:

- `letter` must be one printable, non-whitespace Unicode code point, not a word.
- Matching is literal, without regex interpretation; `.`, `*` and `#` are supported.
- ASCII Latin matching ignores case: `a` counts `a` and `A`.
- Other characters match exactly: `ا`, `أ`, `إ` and `آ` remain distinct, as do `ه`
  and `ة`. No Arabic spelling or Unicode normalization is applied.
- `let_frequency` is a nonnegative integer. `let_relation` accepts `at least`
  (count >= threshold) or `less than` (count < threshold).
- Invalid configuration raises an error instead of selecting random defaults.

Correction to terminology: `let_relation` itself was not replaced; the override
is for the entire `keywords:letter_frequency` checker. Previously, the upstream
builder replaced unsupported characters such as `#` or Arabic letters with a
random Latin letter. The English benchmark keeps that upstream implementation.

The app's pinned engine was updated explicitly. Saved records, notes, flags,
exclusions and review statuses were preserved. Scores may change under the new
engine; identify the engine version when comparing results. Existing unsupported
flags/exclusions are not automatically cleared and need manual review.

## Required keywords and keyword frequency

Both checkers already handle Arabic and Arabizi strings; neither was changed.

- `keywords:existence` uses `re.search(keyword, response, flags=re.IGNORECASE)`
  and requires a match for every entry in `keywords`.
- `keywords:frequency` uses
  `len(re.findall(keyword, response, flags=re.IGNORECASE))`. Matches are
  non-overlapping. Arguments are `keyword`, `frequency`, and `relation` (`less than`
  or `at least`).

### Required keywords: `keywords:existence`

This checker supports Darija in Arabic script and Arabizi. Every configured
keyword must occur at least once; one missing keyword makes the check fail.
It checks presence, not a required frequency, and does not require the keywords
to appear in any particular order.

For example:

```json
{"keywords": ["حرب", "سلام"]}
```

`من بعد الحرب جا السلام.` passes: `حرب` matches inside `الحرب`, and `سلام`
matches inside `السلام`. `بغينا السلام.` fails because `حرب` is missing.

The implementation is:

```python
for keyword in self._keywords:
    if not re.search(keyword, value, flags=re.IGNORECASE):
        return False
return True
```

Latin matching ignores case. There is no Arabic–Arabizi conversion or spelling
normalization: `حرب` does not match `7arb`. Keywords are regex patterns rather
than escaped literal strings. Use `keywords:frequency` when the requirement
specifies how many occurrences are needed.

### Shared substring-matching behavior

Neither adds word boundaries. With keyword `حرب`, each of `حرب`, `الحرب` and
`بالحرب` contributes one match. With keyword `7arb`, `bil7arb` contributes one
match. Keyword `حرب` does not match `bil7arb`: there is no Arabic–Arabizi conversion.

The absence of boundaries makes attached Darija forms match, but also permits
incidental substrings inside unrelated words. This is substring/regex matching,
not morphological understanding. Different spellings and synonyms are not
normalized. Regex metacharacters in keywords have special meanings because the
upstream code does not escape them.

## Bullet points: `detectable_format:number_bullet_lists`

This checker is not overridden for Darija. It counts individual bullet items,
not separate lists, and requires exactly `num_bullets`. Its formatting patterns
work with Arabic-script Darija, Arabizi and English content alike.

For example, with `{"num_bullets": 3}`, this passes:

```text
- التعليم مهم.
- الصحة ضرورية.
- البيئة خاصنا نحافظو عليها.
```

The implementation is:

```python
bullet_lists = re.findall(r"^\s*\*[^\*].*$", value, flags=re.MULTILINE)
bullet_lists_2 = re.findall(r"^\s*-.*$", value, flags=re.MULTILINE)
num_bullet_lists = len(bullet_lists) + len(bullet_lists_2)
return num_bullet_lists == self._num_bullets
```

Observed behavior and limitations:

- Lines beginning with `-` or a single `*` can count, with optional indentation;
  both styles can be mixed. The asterisk pattern requires a following character
  other than another asterisk.
- Numbered items such as `1.`, plus signs (`+`) and bullet symbols (`•`) are not
  recognized by themselves.
- Nested bullets also count; indentation is not treated as a separate list level.
- A space after the marker is not required: `-التعليم` counts.
- A dash-only line or divider such as `---` can incorrectly count as a bullet.
- This is regex matching rather than a full Markdown parser, and does not judge
  the meaning or quality of the items.

Review the translated prompt for exactly N bullet points using the supported
markers; this differs from checkers that require at least N occurrences.

## Highlighted sections: `detectable_format:number_highlighted_sections`

This checker is not overridden for Darija. It uses the upstream implementation,
which checks asterisk formatting regardless of the language of the enclosed text.
The argument `num_highlights` is a minimum, not an exact count.

For example, with `{"num_highlights": 2}`, this passes:

```text
خاصنا نهتمو بـ *التعليم* وكذلك بـ *الصحة*.
```

Both single-asterisk `*نص مميز*` and double-asterisk `**نص مميز**` formats
are recognized. The implementation finds candidate matches with:

```python
highlights = re.findall(r"\*[^\n\*]*\*", value)
double_highlights = re.findall(r"\*\*[^\n\*]*\*\*", value)
```

It counts candidates whose contents are nonempty after removing the wrapping
asterisks and whitespace, then returns `num_highlights >= self._num_highlights`.
This is regex matching rather than a full Markdown parser.

Limitations observed during review:

- `*التعليم والصحة*` is one highlighted section, not two.
- Empty or whitespace-only markers do not count.
- A highlighted match cannot span a newline or contain an internal asterisk.
- Underscore emphasis (`_text_`, `__text__`) and headings such as `## عنوان`
  are not recognized as highlights by themselves.
- A single highlighted word can count as a section. The checker does not verify
  meaningful section structure, title quality or translation quality.

When reviewing the Darija prompt, ensure it requests at least the configured
number of highlights and makes the asterisk format clear.

## Paragraph count: `length_constraints:number_paragraphs`

This checker splits on `***` and requires exactly `num_paragraphs` parts, with
special handling for empty edge parts. Blank lines alone do not separate parts:
two visually distinct paragraphs without `***` are counted as one. Ensure the
translated prompt specifies the separator.

Do not confuse this with `length_constraints:nth_paragraph_first_word`, which
uses double newlines and also checks the first word of a specified paragraph.

## Placeholders: `detectable_content:number_placeholders`

Counts `re.findall(r"\[.*?\]", response)` and passes when the count is at least
`num_placeholders`. Arabic, English and Arabizi labels work inside brackets.
Repeated placeholders and empty `[]` count; parentheses and braces do not.
A match cannot span a newline. The checker does not assess the placeholder's
meaning or usefulness. State the square-bracket format in the translated prompt.

## Uppercase, lowercase and unsupported flags

Since 2026-12-13, Darija-specific overrides use:

```python
# change_case:english_capital
return response.isupper()

# change_case:english_lowercase
return response.islower()
```

Neither performs language detection. This avoids false failures observed when
`FAREINSIGHT` was detected as German and an uppercase English company-name list
was detected as Vietnamese. The original English benchmark still requires its
language-detection condition; `language:response_language` is unchanged.

Both checks require at least one cased letter. Arabic-only, empty, numeric-only
and punctuation-only responses fail both. `مرحبا HELLO` passes uppercase;
`مرحبا hello` passes lowercase. Digits and punctuation do not invalidate otherwise
correct casing. Unicode cased scripts other than Latin can also pass. These
checks establish casing, not English language, despite their retained legacy IDs.
No lowercase/uppercase distinction exists for Arabic letters themselves.

The updated engine does not rewrite saved samples, review statuses, exclusions
or unsupported flags. Review existing flags manually and identify the engine
version when comparing scores with previous evaluations.

`unsupported_instruction_ids` and `_qa_flags` are inherited review metadata.
They are advisory and do not automatically disable a checker. If a flag is
inappropriate, clear it manually, for example:

```json
{"unsupported_instruction_ids": [], "_qa_flags": []}
```

Configuration checks validate checker setup, not whether the translation and
arguments express the same requirement. Review that agreement manually before
marking a sample corrected.

## Sentence count: `length_constraints:number_sentences`

The Darija override normalizes Arabic question marks (`؟` to `?`), selected quote
characters, and spacing after question marks before calling the upstream English
Punkt sentence tokenizer. Arguments are `num_sentences` and `relation`: `less than`
is strict `<`; `at least` is inclusive `>=`. This is a heuristic count, not a
Darija-trained linguistic sentence segmenter.

Formatting can affect the result. In reviewed model answers, standalone list
markers `1.`, `2.`, etc. counted separately from the list-item text, and a trailing
Markdown/signature block counted as an additional sentence. Prompts 1535 and 2266
now request plain prose to avoid those artifacts; the checker itself is unchanged.

## Loose transformations

Every checker uses the same eight response variants: the original; the original
with `*` removed; versions dropping the first line, last line, or both; and those
three trimmed versions with `*` removed. Empty variants cannot pass. The variants
are independent of the instruction type and language, and each instruction can
pass a different variant. They do not translate or normalize Darija spelling.

Removing a line can remove meaningful content, including a violation. For example,
a mixed-case company name on the final line can make uppercase fail strictly but
pass loosely when that line is dropped. Report strict and loose results together;
a loose pass does not prove the complete original response satisfied the prompt.

## Forbidden words: `keywords:forbidden_words` (scorer 1.4.10)

The checker rejects only listed literal forms at Unicode word boundaries, ignoring
case. It does not expand prefixes, suffixes, plurals, inflections, synonyms, or
Arabic/Arabizi spellings. Punctuation such as `،` or `.` separates words; letters,
digits, and underscores remain word characters. Listed phrases retain their exact
internal spacing.

```python
pattern = re.compile(r"\b" + re.escape(word) + r"\b", re.IGNORECASE)
```

With `forbidden_words: ["حرب"]`, `حرب` and `حرب،` fail; `الحرب`, `بالحرب`, and
`حربي` pass. List those forms explicitly if they must also be prohibited. With
`["مات"]`, `مات` fails and `كلمات` passes. With `["war"]`, `WAR` fails while
`wars` and `warfare` pass. The whole-word/case policy follows English IFEval; regex
metacharacters remain literal through escaping, unlike upstream's raw patterns.

This replaces the pre-1.4.10 affix heuristic, which could interpret unrelated
`كلمات` as `ك` + `ل` + `مات`. The change intentionally allows unlisted attached
forms as well as removing that false positive. It is a matching-policy change,
not a general morphological understanding of Darija. Data and prompts are unchanged;
saved responses must be rescored under the new scorer identity.
