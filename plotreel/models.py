"""Install the two pinned speech files, or check them without network access."""
import argparse
import hashlib
import os
from pathlib import Path
import shutil
import tempfile
from urllib.request import urlopen

from .common import HERE

BASE = 'https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0'
MODELS = Path(os.environ.get('PLOTREEL_MODELS') or HERE.parent / 'models')
MODEL = MODELS / 'kokoro-v1.0.int8.onnx'
VOICES = MODELS / 'voices-v1.0.bin'
FILES = {
    MODEL: '6e742170d309016e5891a994e1ce1559c702a2ccd0075e67ef7157974f6406cb',
    VOICES: 'bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d',
}


def valid(path, expected):
    if not path.is_file():
        return False
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest() == expected


def install(path, expected):
    if valid(path, expected):
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=path.parent) as folder:
        tmp = Path(folder) / path.name
        print(f'Downloading {path.name}')
        with urlopen(f'{BASE}/{path.name}', timeout=90) as src, tmp.open('wb') as dst:
            shutil.copyfileobj(src, dst)
        if not valid(tmp, expected):
            raise ValueError(f'SHA-256 mismatch for {path.name}. Download discarded.')
        tmp.replace(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='verify local files only')
    args = parser.parse_args()
    for path, expected in FILES.items():
        try:
            if args.check:
                if not valid(path, expected):
                    raise ValueError(f'Missing or incorrect file {path}. Run python -m plotreel.models')
            else:
                install(path, expected)
        except (OSError, ValueError) as exc:
            raise SystemExit(f'{path.name} failed verification or installation. {exc}') from exc
        print(f'SHA-256 OK  {path.name}')


if __name__ == '__main__':
    main()
