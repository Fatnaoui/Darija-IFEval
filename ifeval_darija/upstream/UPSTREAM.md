# Vendored upstream: IFEval checkers

- Repository: https://github.com/google-research/google-research
- Commit SHA: d1d2e9096da38ad36aab507a1e6ed249c61773c7
- Files (all under `instruction_following_eval/`):
  - https://raw.githubusercontent.com/google-research/google-research/d1d2e9096da38ad36aab507a1e6ed249c61773c7/instruction_following_eval/instructions.py
  - https://raw.githubusercontent.com/google-research/google-research/d1d2e9096da38ad36aab507a1e6ed249c61773c7/instruction_following_eval/instructions_util.py
  - https://raw.githubusercontent.com/google-research/google-research/d1d2e9096da38ad36aab507a1e6ed249c61773c7/instruction_following_eval/instructions_registry.py
  - https://raw.githubusercontent.com/google-research/google-research/d1d2e9096da38ad36aab507a1e6ed249c61773c7/instruction_following_eval/evaluation_lib.py
- Licence: Apache License 2.0, Copyright Google LLC

The files are byte-identical to the pinned commit except for the import lines below.

## Edited lines

`instructions.py` line 27:
- before: `from instruction_following_eval import instructions_util`
- after:  `from . import instructions_util`

`instructions_registry.py` line 17:
- before: `from instruction_following_eval import instructions`
- after:  `from . import instructions`

`instructions_util.py`: no edits.

`evaluation_lib.py`:
- before: `from instruction_following_eval import instructions_registry`
- after: `from . import instructions_registry`

The wrapper seeds langdetect at 0 and aggregates the original functions. Checker bodies and loose response variants are unchanged.

## Standalone packaging

These modules are vendored under `ifeval_darija.upstream`. Their existing
relative imports are unchanged. Darija overrides live in `ifeval_darija.checkers`;
they do not modify this upstream registry.
