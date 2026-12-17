"""The sound track: every line spoken and timed, then music and effects around it."""
import math, subprocess as sp, wave
import numpy as np
from ..common import ffmpeg
from . import articulation, audio
from .audio import RATE
from .speech import LocalVoice

GAINS = dict(knock=1.34, rise=.87, chime=.53, creak=.66, feet=.55, bass=.87, pop=.67, tick=.62, ding=.72, clunk=1.5, whoosh=1.3, smack=2.6, boom=3.4, crash=2.1, clink=1.0, hush=1.5)


def retime(x, factor):
    """Faster or slower speech at the same pitch."""
    if abs(factor - 1) < 1e-3:
        return x
    count = round(len(x) / factor)
    filters = f'apad=pad_len=2400,atempo={factor:.10g},apad,atrim=end_sample={count}'
    raw = sp.run([ffmpeg(), '-v', 'error', '-f', 'f32le', '-ar', str(RATE), '-ac', '1', '-i', 'pipe:0', '-af', filters, '-f', 's16le', 'pipe:1'],
                 input=x.astype('<f4').tobytes(), stdout=sp.PIPE, check=True).stdout
    return np.frombuffer(raw, '<i2').astype('f') / 32768


def speak(story, fps, log=lambda text: None):
    """One entry per beat: frame offset and count, samples, word times, mouth shapes, pause after the line."""
    voice, tick, cursor, out = LocalVoice(), RATE // fps, 0, []
    told = story.get('narrator', {})
    for scene in story['scenes']:
        for beat in scene['beats']:
            who, text = beat.get('speaker'), beat['say'].strip()
            x, words, fast = np.zeros(0, 'f'), [], told.get('speed', 1.15)
            if text:
                name = story['cast'][who].get('voice', 'am_puck') if who else told.get('voice', 'af_heart')
                raw, cues = voice.speak(text, name, 1.0, 'en-gb' if name[0] == 'b' else 'en-us')
                live = np.flatnonzero(abs(raw) > .004)
                a, b = max(0, live[0] - 900), min(len(raw), live[-1] + 1500)
                x = raw[a:b].astype('f').copy()
                x *= min(.105 / max(1e-4, np.std(x)), .84 / max(1e-4, np.max(abs(x))))       # every voice equally loud
                x = retime(x, fast)
                words = [[max(0, s - a / RATE) / fast, max(.02, e - a / RATE) / fast, t] for s, e, t in cues]
            seconds = len(x) / RATE + (.22 if text else 0) + beat.get('pause', 0) + (.4 if beat is scene['beats'][-1] else 0)
            shown = beat.get('text') or beat['does'] in ('reads', 'shows') and story['things'][beat['thing']].get('text')
            if shown:                                          # time to read what the thing says
                seconds = max(seconds, 2.0 + .30 * len((beat.get('text') or shown).split()))
            count = math.ceil(max(seconds, 1.15) * RATE / tick)
            track = np.zeros(count * tick, 'f')
            track[:len(x)] = x[:len(track)]
            row = dict(offset=cursor, count=count, voice=track, words=[[round(s + cursor / fps, 4), round(min(e, count / fps) + cursor / fps, 4), t] for s, e, t in words])
            row['shapes'] = articulation.shapes(row, fps) if text else []
            out.append(row)
            cursor += count
            log(text)
    return out


def mix(timeline, sounds, moods, fps, path, music=.6, effects=.17):
    """timeline: from speak(). sounds: per beat [{"name", "at"}]. moods: [(first beat, mood)] in order."""
    rng = np.random.default_rng(914)
    voice = np.concatenate([x['voice'] for x in timeline])
    n = len(voice)
    tune, fx = np.zeros((n, 2), 'f'), np.zeros((n, 2), 'f')
    starts = [timeline[i]['offset'] / fps for i, _ in moods] + [n / RATE]
    for (_, mood), a, b in zip(moods, starts, starts[1:]):
        audio.music(tune, a, b - a, mood, rng)
    for item, marks in zip(timeline, sounds):
        start, length = item['offset'] / fps, item['count'] / fps
        for e in marks:
            at = start + length * e['at']
            for j in range(min(12, int((start + length - at) / .30)) if e['name'] == 'feet' else 1):
                audio.add(fx, at + j * .30, audio.foley(e['name'], rng) * GAINS[e['name']], .37 + .26 * rng.random())
    step = RATE // 100                                         # music dips a little under speech
    loud = np.sqrt(np.mean(np.pad(voice, (0, (-n) % step)).reshape(-1, step) ** 2, axis=1))
    duck = 1 - .32 * np.convolve(np.clip(loud / .064, 0, 1), np.hanning(25) / 12, 'same')
    tune *= np.interp(np.arange(n) / step, np.arange(len(duck)), duck)[:, None] * music
    tail = np.clip((n - np.arange(n)) / (.18 * RATE), 0, 1)[:, None]
    out = np.repeat(voice[:, None], 2, axis=1) * .772 + (tune + fx * effects) * tail
    out *= min(1, .968 / max(.001, np.max(abs(out))))
    with wave.open(str(path), 'wb') as f:
        f.setparams((2, 2, RATE, 0, 'NONE', ''))
        f.writeframes(np.clip(np.rint(out * 32768), -32768, 32767).astype('<i2').tobytes())
