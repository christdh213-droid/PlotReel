"""Command line. Try: python -m plotreel doctor"""
import argparse, importlib.util, json, os, re, sys, urllib.request
from pathlib import Path
from . import __version__
from .common import HERE, blender, ffmpeg
from . import models
from .film import Stop, load, make
from .settings import DEFAULTS, settings

ABOUT = """plotreel: from an idea to a finished animated video, on your own computer.

  python -m plotreel make "a lift that stops at a floor nobody built" --episodes 2 --seconds 90
  python -m plotreel new "..."        write and review the story only
  python -m plotreel write stories/x  continue writing a project that was stopped
  python -m plotreel film stories/x   animate every episode (or one story file)
  python -m plotreel film x.json --stills   a few frames per shot, for a quick look
  python -m plotreel check x.json     find problems in a story file
  python -m plotreel list             places, things, actions, feelings and voices a story can use
  python -m plotreel doctor           check local film requirements (add --writer for AI)
  python -m plotreel smoke            render and verify the small demo with one Blender process
"""


def films(target, opts, stills):
    target = Path(target)
    files = sorted(target.glob('episode-*.json'), key=lambda p: int(re.sub(r'\D', '', p.stem) or 0)) if target.is_dir() else [target]
    if not files:
        raise Stop(f'{target} has no finished episodes yet. Run: python -m plotreel write {target}')
    for f in files:                                                # find problems in every file before rendering the first
        load(f)
    for f in files:
        print(make(f, opts, stills=stills))


def doctor(opts, writer=False):
    good = True

    def line(ok, what, fix=''):
        nonlocal good
        good &= bool(ok)
        print(('  ok       ' if ok else '  MISSING  ') + what + ('' if ok else '\n           ' + fix))
    exe = blender(opts['blender'])
    line(exe, f'Blender {"at " + exe if exe else ""}', 'Install Blender 5 from https://www.blender.org/download/ or set "blender" in plotreel.json.')
    try:
        binary = ffmpeg()
    except (OSError, RuntimeError):
        binary = None
    line(binary, 'ffmpeg', 'Install imageio-ffmpeg from requirements.txt.')
    for m in ('numpy', 'PIL', 'jsonschema', 'onnx', 'onnxruntime', 'kokoro_onnx', 'espeakng_loader'):
        line(importlib.util.find_spec(m), f'Python package {m}', 'pip install -r requirements.txt')
    for path, sha in models.FILES.items():
        try:
            ok = models.valid(path, sha)
        except OSError:
            ok = False
        line(ok, f'{path.name} SHA-256', 'Check file permissions and run python -m plotreel.models')
    if not writer:
        print('Local film requirements found.' if good else 'Fix the missing film requirements above.')
        print('Optional story writer skipped. Use doctor --writer to check its configuration.')
        return 0 if good else 1
    print(f'  Story writing uses: {opts["provider"]}, {opts["model"]}')
    if opts['provider'] == 'ollama':
        try:
            with urllib.request.urlopen((opts['url'] or 'http://localhost:11434').rstrip('/') + '/api/tags', timeout=4) as r:
                have = [m['name'] for m in json.loads(r.read())['models']]
            line(any(h == opts['model'] or h.split(':')[0] == opts['model'] for h in have), f'Ollama model {opts["model"]}', f'ollama pull {opts["model"]}   (only needed for writing; finished story files can be filmed without it)')
        except (OSError, ValueError, KeyError, TypeError):
            line(False, 'Ollama', 'Start Ollama, or set "provider" to openai or handoff. Finished story files can be filmed without any AI.')
    elif opts['provider'] == 'openai' and not opts['url']:
        line(os.environ.get(opts['key_env']), f'API key in the environment variable {opts["key_env"]}', 'Set it in your shell. Never put keys in a project file.')
    print('Configuration checks passed. No story was generated.' if good else 'Fix the points above and run doctor again.')
    return 0 if good else 1


def listing():
    from .director import vocabulary as v
    for title, rows in (('Places', {k: p['about'] for k, p in v.PLACES.items()}), ('Light', v.LIGHTS), ('Things', {k: t['kind'] + (', can show text' if t['text'] else '') for k, t in v.THINGS.items()}),
                        ('Actions', {k: a['means'] for k, a in v.VERBS.items()}), ('Effects', v.EFFECTS), ('Shots', v.SHOTS), ('Voices', v.VOICES)):
        print(f'\n{title}')
        for k, t in rows.items():
            print(f'  {k:<13}{t}')
    for title, names in (('Feelings', v.FEELINGS), ('Hair', v.HAIR), ('Outfits', v.OUTFITS), ('Extras to wear', v.WEAR), ('Heights', v.HEIGHTS), ('Music', v.MUSIC)):
        print(f'\n{title}\n  ' + ', '.join(names))


def main(argv=None):
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding='utf8', errors='replace', line_buffering=True)
    p = argparse.ArgumentParser(prog='plotreel', description=ABOUT, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('command', choices=['make', 'new', 'write', 'film', 'check', 'list', 'doctor', 'smoke'])
    p.add_argument('--writer', action='store_true', help='include optional AI configuration in doctor')
    p.add_argument('target', nargs='?', default='', help='an idea, a project folder or a story file')
    p.add_argument('--name', help='folder name for a new project')
    p.add_argument('--seconds', type=int, help=f'length of one episode (default {DEFAULTS["seconds"]})')
    p.add_argument('--episodes', type=int)
    p.add_argument('--complexity', choices=['simple', 'standard', 'layered'])
    p.add_argument('--provider', choices=['ollama', 'openai', 'handoff'])
    p.add_argument('--model')
    p.add_argument('--width', type=int, help='360 for a fast draft, 1080 for the final video')
    p.add_argument('--stills', action='store_true')
    p.add_argument('--anyway', action='store_true', help='animate even if the reviewer was not satisfied')
    p.add_argument('--version', action='version', version=__version__)
    a = p.parse_args(argv)
    opts = settings('.', seconds=a.seconds, episodes=a.episodes, complexity=a.complexity, provider=a.provider, model=a.model, width=a.width)
    try:
        if a.command == 'doctor':
            return doctor(opts, a.writer)
        if a.command == 'smoke':
            demo = HERE.parent / 'examples' / 'quick' / 'episode-1.json'
            quick = dict(DEFAULTS, blender=opts['blender'], width=360, samples=4, copies_rooms=1, copies_town=1)
            if doctor(quick):
                return 1
            movie = make(demo, quick)
            print(f'Smoke test passed. Verified {movie}')
            return 0
        if a.command == 'list':
            return listing()
        if a.command in ('write', 'film', 'check') and not a.target:
            raise Stop(f'Say which story: python -m plotreel {a.command} stories/name')
        if a.command == 'check':
            print(f'{load(a.target)["title"]}: ready to film.')
        elif a.command == 'film':
            films(a.target, opts, a.stills)
        else:
            from .writer import build
            folder = Path(a.target)
            if a.command != 'write':
                folder = Path('stories') / (a.name or build.slug(a.target))
                build.start(folder, a.target, opts)
            done = build.write(folder, opts)
            print('Written: ' + ', '.join(str(e) for e in done['episodes']))
            if a.command == 'make':
                if done['below_bar'] and not a.anyway:
                    raise Stop(f'Not animated, because the review was not passed. Read {folder / "review.json"}, or run: python -m plotreel film {folder}')
                films(folder, opts, a.stills)
    except Stop as e:
        print(e, file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
