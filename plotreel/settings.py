"""Settings: the defaults here, then plotreel.json in the current folder, then the command line."""
import json
from pathlib import Path

DEFAULTS = {
    'seconds': 60,                   # length of one episode
    'episodes': 1,
    'complexity': 'standard',        # simple, standard or layered (see writer/forms.py)
    'taste': '',                     # free text the writer follows: tone, genres, things to avoid
    'provider': 'ollama',            # ollama, openai (any OpenAI-compatible server) or handoff (answer by hand)
    'model': 'qwen3:8b',
    'url': '',                       # server address, if it is not the usual one
    'key_env': 'PLOTREEL_API_KEY',   # name of the environment variable that holds the key; never the key itself
    'narrator': {'voice': 'af_heart', 'speed': 1.15},
    'blender': '', 'width': 1080, 'fps': 24, 'samples': 16, 'copies_rooms': 3, 'copies_town': 2,
    'music': .6, 'effects': .17,
    'captions': {'font': 'Lilita One', 'y': 1485, 'size': 98, 'color': '2CF247'},
}


def settings(folder='.', **given):
    out = json.loads(json.dumps(DEFAULTS))
    for p in (Path(folder) / 'plotreel.json', Path(folder) / 'plotreel.local.json'):
        if p.is_file():
            for k, v in json.loads(p.read_text('utf8')).items():
                if k not in DEFAULTS:
                    raise SystemExit(f'{p}: unknown setting "{k}". Known settings: {", ".join(DEFAULTS)}')
                out[k] = {**out[k], **v} if isinstance(v, dict) else v
    out.update({k: v for k, v in given.items() if v is not None})
    return out
