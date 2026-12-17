"""From a checked story file to a finished video: voice, staging, rendering, sound, captions."""
import json, re, shutil, subprocess as sp, tempfile, time
from collections import defaultdict
from pathlib import Path
from .common import HERE, blender, digest, ffmpeg, read, save
from .director import story as rules
from .director.direct import direct, room_numbers
from .director.vocabulary import PLACES, THINGS


class Stop(Exception):
    """A problem the user can fix; shown without a traceback."""


def load(path):
    try:
        data = read(path)
    except FileNotFoundError:
        raise Stop(f'There is no file {path}.')
    except json.JSONDecodeError as e:
        raise Stop(f'{path} is not valid JSON: {e.msg} at line {e.lineno}.')
    problems = rules.check(data)
    if problems:
        raise Stop(f'{path} needs {len(problems)} fix(es):\n  - ' + '\n  - '.join(problems))
    return data


def stage(data, timeline, fps):
    """Shots plus everything Blender has to build for them."""
    jobs = direct(data, timeline, fps)
    specs = {}
    for name, t in data.get('things', {}).items():
        texts = [t.get('text', '')] + [b['text'] for s in data['scenes'] for b in s['beats'] if b.get('thing') == name and b.get('text')]
        texts = list(dict.fromkeys(texts))
        specs[name] = {'is': t['is'], 'color': t.get('color', THINGS[t['is']]['color']), 'texts': texts if any(texts) else [], 'of': t.get('of')}
    for j in jobs:
        for k in j['stage']['props']:
            if k.startswith('_'):
                specs[k] = {'is': 'table', 'color': 'B27B4C', 'texts': []} if k == '_table' else {'is': 'seat', 'color': '4C7A94', 'texts': []}
    return jobs, specs


def torn(folder):
    """Deletes frames that were cut off while being written, so a stopped render can continue. Returns how many good ones remain."""
    good = 0
    for f in folder.glob('*/*.png'):
        with open(f, 'rb') as h:
            h.seek(max(0, f.stat().st_size - 12))
            whole = h.read()[4:8] == b'IEND'
        good += whole
        if not whole:
            f.unlink()
    return good


def render(data, jobs, things, out, opts, log, stills=None):
    """Run Blender once per world (rooms, town by day, town by night), several copies side by side."""
    exe = blender(opts.get('blender', ''))
    if not exe:
        raise Stop('Blender was not found. Install it from blender.org, or put its path in plotreel.json as "blender".')
    worlds = defaultdict(list)
    for j in jobs:
        worlds[j['set']].append(j)
    numbers = room_numbers([data])
    width = opts['width']
    for kind, part in worlds.items():
        used = {k for j in part for k in j['stage']['props']}
        seen = {n for j in part for n in j['stage']['actors']}
        plan = dict(looks=data['cast'], set=kind, jobs=part, cast={n: c for n, c in data['cast'].items() if n in seen}, things={k: v for k, v in things.items() if k in used}, signs=data.get('signs', {}),
                    places={k: dict(PLACES[k], index=n) for k, n in numbers.items()}, width=width, height=round(width * 16 / 9 / 2) * 2, fps=opts['fps'], samples=opts['samples'], out=str(out), stills=stills)
        copies = max(1, opts['copies_rooms' if kind == 'rooms' else 'copies_town'])
        if stills:
            copies = min(copies, 2)
        total = sum(len(j['cuts']) for j in part) * len(stills) if stills else sum(j['count'] for j in part)
        running = []
        for k in range(copies):
            q = out / f'plan-{kind}-{k}.json'
            save(q, dict(plan, part=[k, copies]))
            f = open(out / f'render-{kind}-{k}.log', 'w', encoding='utf8')
            running.append((sp.Popen([exe, '-b', '--factory-startup', '--python-exit-code', '1', '--python', str(HERE / 'stage/film.py'), '--', str(q)], stdout=f, stderr=sp.STDOUT), f))
        last = 0
        try:
            while any(p.poll() is None for p, _ in running) and not any(p.poll() for p, _ in running):
                time.sleep(1)
                if time.monotonic() - last > 15:
                    last = time.monotonic()
                    done = sum(len(list((out / j['name']).glob('*.png'))) for j in part)
                    log(f'  {kind}: {done} of {total} frames')
        finally:                                                    # one copy failed or the user pressed Ctrl+C: stop the others too
            for p, _ in running:
                if p.poll() is None:
                    p.kill()
                    p.wait()
        for _, f in running:
            f.close()
        for p, f in sorted(running, key=lambda r: 'Error' not in Path(r[1].name).read_text('utf8', errors='replace')):
            if p.returncode:
                tail = '\n'.join(Path(f.name).read_text('utf8', errors='replace').splitlines()[-18:])
                raise Stop(f'Blender stopped. The full log is {f.name}. Last lines:\n{tail}')


def make(path, opts, log=print, stills=False):
    """Returns the finished video, or the folder of still frames."""
    from .models import FILES
    if any(not p.is_file() for p in FILES):
        raise Stop('Missing speech files. Run python -m plotreel.models and python -m plotreel doctor.')
    from .sound import captions, track
    t0 = time.monotonic()
    path, fps = Path(path).resolve(), opts['fps']
    data = load(path)
    work = path.parent / 'work' / path.stem
    work.mkdir(parents=True, exist_ok=True)
    log(f'{data["title"]}: speaking {sum(len(s["beats"]) for s in data["scenes"])} lines')
    timeline = track.speak(data, fps)
    jobs, things = stage(data, timeline, fps)
    length = sum(j['count'] for j in jobs) / fps
    log(f'  {length:.0f} seconds, {len(jobs)} beats, {sum(len(j["cuts"]) for j in jobs)} shots')
    code = [p.stat().st_mtime for p in sorted((HERE / 'stage').glob('*.py'))]
    out = work / ('stills' if stills else 'frames-' + digest(jobs, things, data['cast'], data.get('signs', {}), opts['width'], opts['samples'], code))
    for old in work.glob('stills' if stills else 'frames-*'):      # frames of an earlier version of this story
        if stills or old != out:
            shutil.rmtree(old, ignore_errors=True)
    out.mkdir(parents=True, exist_ok=True)
    if torn(out):
        log('  continuing a render that was stopped')
    render(data, jobs, things, out, opts, log, [.2, .75] if stills else None)
    if stills:
        return out
    moods, n, now = [], 0, 'calm'
    for s in data['scenes']:
        now = s.get('music', now)
        moods.append((n, now))
        n += len(s['beats'])
    joined = [m for i, m in enumerate(moods) if not i or m[1] != moods[i - 1][1]]
    track.mix(timeline, [j['sounds'] for j in jobs], joined, fps, work / 'mix.wav', opts['music'], opts['effects'])
    captions.write(timeline, fps, work / 'captions.ass', opts['captions'])
    target = path.parent / f'{path.stem}.mp4'
    verification = assemble(work, out, jobs, fps, target, opts['width'])
    save(work / 'report.json', dict(title=data['title'], seconds=round(length, 2), beats=len(jobs), verification=verification,
                                    minutes=round((time.monotonic() - t0) / 60, 2), timing=[read(p) for p in sorted(out.glob('timing-*.json'))]))
    log(f'{target} is ready: {length:.0f} seconds of video, made in {(time.monotonic() - t0) / 60:.1f} minutes')
    return target


def verify(movie, expected, fps, width):
    """Decode both tracks. A successful encode alone does not guarantee a complete film."""
    import numpy as np
    height = round(width * 16 / 9 / 2) * 2
    cmd = [ffmpeg(), '-hide_banner', '-nostats', '-xerror', '-threads', '2', '-i', str(movie),
           '-progress', 'pipe:2', '-map', '0:v:0', '-fps_mode', 'passthrough', '-f', 'null', '-',
           '-map', '0:a:0', '-ac', '1', '-ar', '24000', '-f', 'f32le', 'pipe:1']
    result = sp.run(cmd, capture_output=True)
    log = result.stderr.decode('utf8', errors='replace')
    if result.returncode:
        raise Stop(f'Cannot decode both video and audio.\n{log[-800:]}')
    streams = log.split('Stream mapping:', 1)[0].splitlines()
    video = next((s for s in streams if 'Video:' in s), '')
    audio = next((s for s in streams if 'Audio:' in s), '')
    if not ('h264' in video and 'yuv420p' in video and re.search(rf'\b{width}x{height}\b', video)
            and re.search(rf'\b{fps}(?:\.0+)? fps\b', video)):
        raise Stop(f'Expected H.264 yuv420p at {width}x{height} and {fps} fps. Found {video}')
    if not all(s in audio for s in ('aac', '48000 Hz', 'stereo')):
        raise Stop(f'Expected stereo AAC at 48 kHz. Found {audio}')
    counts = re.findall(r'(?m)^frame=\s*(\d+)', log)
    frames = int(counts[-1]) if counts else 0
    if frames != expected or not frames:
        raise Stop(f'Decoded {frames} frames, expected {expected}.')
    pcm = np.frombuffer(result.stdout, dtype='<f4')
    if not len(pcm) or not np.all(np.isfinite(pcm)):
        raise Stop('Audio is missing or invalid.')
    delta = abs(len(pcm) / 24000 - frames / fps)
    if delta >= .05:
        raise Stop(f'Audio and video durations differ by {delta * 1000:.1f} ms.')
    return dict(frames=frames, fps=fps, width=width, height=height, audio_seconds=round(len(pcm) / 24000, 4),
                av_end_difference_ms=round(delta * 1000, 2))


def assemble(work, frames, jobs, fps, target, width):
    """Runs inside the work folder with relative names, because ffmpeg filters dislike drive letters and spaces."""
    font = work / 'fonts'
    font.mkdir(exist_ok=True)
    for f in (HERE / 'assets').glob('*.ttf'):
        shutil.copy(f, font / f.name)
    lines = [f"file '{(frames / j['name'] / f'{i + 1:04d}.png').relative_to(work).as_posix()}'\n" for j in jobs for i in range(j['count'])]
    (work / 'frames.txt').write_text(''.join(lines), 'utf8')
    # One image per input tick, independent of the PNG demuxer's default 25 fps.
    try:
        with tempfile.TemporaryDirectory(dir=target.parent, prefix='.plotreel-') as folder:
            tmp = Path(folder).resolve() / 'film.mp4'
            sp.run([ffmpeg(), '-v', 'error', '-xerror', '-nostdin', '-f', 'concat', '-safe', '0', '-r', str(fps), '-i', 'frames.txt', '-i', 'mix.wav',
                    '-vf', 'format=rgb24,ass=captions.ass:fontsdir=fonts,scale=out_color_matrix=bt709,format=yuv420p', '-c:v', 'libx264', '-crf', '17', '-preset', 'fast',
                    '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-af', 'loudnorm=I=-16:TP=-1.5:LRA=9', '-c:a', 'aac', '-ar', '48000', '-b:a', '192k',
                    '-movflags', '+faststart', str(tmp)], cwd=work, check=True)
            report = verify(tmp, len(lines), fps, width)
            tmp.replace(target)
            return report
    except (sp.CalledProcessError, OSError) as exc:
        raise Stop(f'Could not finish {target}. {exc}') from exc
