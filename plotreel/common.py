"""Small helpers shared by every stage: files, fingerprints, folders and the programs plotreel calls."""
import hashlib, json, os, shutil, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CACHE = Path(os.environ.get('PLOTREEL_CACHE') or Path.home() / '.cache' / 'plotreel')


def digest(*parts):
    h = hashlib.sha256()
    for p in parts:
        h.update(p.read_bytes() if isinstance(p, Path) else json.dumps(p, sort_keys=True).encode())
        h.update(b'\0')
    return h.hexdigest()[:20]


def save(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_text(json.dumps(data, indent=1, ensure_ascii=False), 'utf8')
    tmp.replace(path)


def read(path):
    return json.loads(Path(path).read_text('utf8'))


def blender(setting=''):
    """Where Blender is: the setting, then BLENDER, then PATH, then the usual install folders."""
    tries = [setting, os.environ.get('BLENDER'), shutil.which('blender')]
    if sys.platform == 'win32':
        tries += sorted(Path(os.environ.get('PROGRAMFILES', r'C:\Program Files')).glob('Blender Foundation/Blender */blender.exe'), reverse=True)
    elif sys.platform == 'darwin':
        tries.append('/Applications/Blender.app/Contents/MacOS/Blender')
    return next((str(t) for t in tries if t and Path(t).is_file()), None)


def ffmpeg():
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError:
        return shutil.which('ffmpeg')
