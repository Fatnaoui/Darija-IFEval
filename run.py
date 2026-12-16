#!/usr/bin/env python3
"""Run this project using its local environment, config and .env."""
import os
from pathlib import Path
import sys


def main():
    root = Path(__file__).resolve().parent
    environment = root / '.venv'
    interpreter = environment / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
    if interpreter.is_file() and Path(sys.prefix).resolve() != environment.resolve():
        os.execv(str(interpreter), [str(interpreter), str(Path(__file__).resolve()), *sys.argv[1:]])
    resources = environment / 'nltk_data'
    if resources.is_dir():
        os.environ.setdefault('NLTK_DATA', str(resources))
    try:
        from ifeval_darija.cli import main as cli_main
    except ModuleNotFoundError as exc:
        print(f'Missing dependency: {exc.name}. Set up the project environment first:\n'
              '  python3 -m venv .venv\n'
              '  .venv/bin/python -m pip install .\n'
              '  .venv/bin/python -m nltk.downloader -d .venv/nltk_data punkt', file=sys.stderr)
        return 1
    options = sys.argv[1:]
    if not any(arg == '--config' or arg.startswith('--config=') for arg in options):
        options += ['--config', str(root / 'config/config.json')]
    sys.argv = [sys.argv[0], 'run', *options]
    return cli_main()


if __name__ == '__main__':
    raise SystemExit(main())
