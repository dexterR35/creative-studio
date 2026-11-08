"""Download the pinned official LTX VAEs without loading or interrupting GPU models.

Uses HF_TOKEN for this process or an existing Hugging Face login. Never saves tokens.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
from app.model_catalog import install_model


if __name__ == '__main__':
    def report(**values):
        if values.get('stage'):
            print(values['stage'], flush=True)
    try:
        result = install_model('ltx25', report, lambda: None)
        print(f"LTX files installed and SHA-256 verified. Downloaded {result['downloaded_bytes']} bytes.", flush=True)
    except Exception as error:
        # Credentials are never included in messages or logs.
        print(f'{type(error).__name__}: {error}', file=sys.stderr)
        sys.exit(1)
