"""Story problems a program can find by itself. They are fixed before any reviewer spends time on the text."""
import re
from collections import Counter
from ..director import story as rules
from ..director.vocabulary import PLACES, VERBS
from .forms import LEVELS

PACE = 2.9                                               # words per second of finished film at narrator speed 1.15, with all gaps
TALK = 3.4                                               # words per second inside a spoken line
LAZY = ('once upon', 'there was', 'there once', 'meet ', 'this is the story', 'one day', 'it was a normal', 'it was an ordinary', 'have you ever')
MORAL = ('learned that', 'learnt that', 'lesson', 'real treasure', 'moral of', 'true friend', 'power of friendship', 'always be kind', 'all along was', 'never judge', 'what really matters')
WORN = ('all a dream', 'just a dream', 'little did', 'to be continued', 'plot twist', 'only time will tell', 'find out next', 'but that was only the beginning', 'nothing would ever be the same')


def arc(a, level, episodes):
    out, L = [], LEVELS[level]
    people = [c['key'] for c in a['cast']]
    for label, rows in (('cast', people), ('things', [t['key'] for t in a['things']]), ('twists', [t['key'] for t in a['twists']]), ('threads', [t['key'] for t in a['threads']]),
                        ('clues', [c['key'] for t in a['twists'] for c in t['clues']])):
        for k, n in Counter(rows).items():
            if n > 1:
                out.append(f'{label}: the key "{k}" is used {n} times.')
    if set(people) & {t['key'] for t in a['things']}:
        out.append('A person and a thing share a key.')
    for r in a['relationships']:
        out += [f'relationships: "{k}" is not in the cast.' for k in (r['a'], r['b']) if k not in people]
    out += [f'things: "of" in {t["key"]} must be a person in the cast.' for t in a['things'] if t.get('of') and t['of'] not in people]
    voices = Counter(c['voice'] for c in a['cast'])
    out += [f'Two people share the voice {v}. Give each their own.' for v, n in voices.items() if n > 1]
    looks = Counter((c['hair'], c['outfit']) for c in a['cast'])
    out += [f'Two people have the same hair and outfit ({h}, {o}); viewers will mix them up.' for (h, o), n in looks.items() if n > 1]
    if [e['number'] for e in a['episodes']] != list(range(1, episodes + 1)):
        out.append(f'episodes must be numbered 1 to {episodes}.')
    for t in a['twists']:
        if t['episode'] > episodes:
            out.append(f'twist {t["key"]}: there is no episode {t["episode"]}.')
    for t in a['threads']:
        if not t['opens'] <= t['closes'] <= episodes:
            out.append(f'thread {t["key"]}: it must close in episode {t["opens"]} to {episodes}, not {t["closes"]}. The whole story has to be answered.')
    for e in range(1, episodes):
        if not any(t['opens'] <= e < t['closes'] for t in a['threads']):
            out.append(f'Nothing is left open between episode {e} and {e + 1}. One thread must open in {e} or earlier and close later.')
    for e in range(1, episodes + 1):
        if not any(t['closes'] == e for t in a['threads']) and not any(t['episode'] == e for t in a['twists']):
            out.append(f'Episode {e} closes no thread and reveals no twist, so it has no payoff of its own.')
    return out


def outline(o, a, episode):
    out, people, things = [], {c['key'] for c in a['cast']}, {t['key'] for t in a['things']}
    due = {t['key'] for t in a['twists'] if t['episode'] == episode}
    clues = {c['key'] for t in a['twists'] for c in t['clues']}
    for n, s in enumerate(o['scenes'], 1):
        out += [f'scene {n}: "{k}" is not in the cast.' for k in s['people'] if k not in people]
        out += [f'scene {n}: "{k}" is not in the things list.' for k in s['things'] if k not in things]
        out += [f'scene {n}: plants "{k}", which is not a clue key.' for k in s['plants'] if k not in clues]
        out += [f'scene {n}: reveals "{k}", which is not due in this episode.' for k in s['reveals'] if k not in due]
    shown = {k for s in o['scenes'] for k in s['reveals']}
    out += [f'The twist "{k}" belongs to this episode but no scene reveals it.' for k in due - shown]
    return out


def words(script):
    return sum(len(b['say'].split()) for s in script['scenes'] for b in s['beats'])


def seconds(script, speed=1.15):
    """Estimated length, with the gaps that sound/track.py leaves. Measured against finished films: within about 5 percent."""
    total = .4 * len(script['scenes'])
    for s in script['scenes']:
        for b in s['beats']:
            n = len(b['say'].split()) / TALK * 1.15 / speed + (.22 if b['say'] else 0) + b.get('pause', 0)
            total += max(n, 2 + .3 * len(b['text'].split()) if b.get('text') else 1.15)
    return total


def script(s, a, plan, episode, goal, level, speed, planted=()):
    """Problems of one episode. planted: clue keys shown in earlier episodes."""
    from .build import film_file
    out = rules.check(film_file(s, a, episode, 1, {}))
    beats = [(n, b) for n, sc in enumerate(s['scenes'], 1) for b in sc['beats']]
    long = seconds(s, speed)
    if not .88 * goal <= long <= 1.12 * goal:
        change = round((goal - long) * PACE)
        out.append(f'About {long:.0f} seconds, but {goal} are wanted. {"Add" if change > 0 else "Cut"} about {abs(change)} spoken words' + (' by deepening the conflict, not by padding.' if change > 0 else '.'))
    first = beats[0][1]['say'].casefold()
    if not first or any(first.startswith(x) for x in LAZY) or len(first.split()) > 18:
        out.append('The first line must be a short, concrete hook of at most 18 words: something wrong, forbidden or impossible. No general introduction.')
    for n, b in beats:
        if len(b['say'].split()) > 24:
            out.append(f'scene {n}: this line is too long for one beat, split it: "{b["say"][:60]}..."')
    everything = ' '.join(b['say'] for _, b in beats).casefold()
    out += [f'Worn phrase: "{w}". Say it in a fresh way.' for w in WORN if w in everything]
    close = ' '.join(b['say'] for _, b in beats[-4:]).casefold()
    out += [f'The ending explains a lesson ("{w}"). End on an action or an image.' for w in MORAL if w in close]
    said = Counter(b['say'].strip().casefold() for _, b in beats if len(b['say'].split()) > 3)
    out += [f'The line "{t[:50]}" is used {n} times.' for t, n in said.items() if n > 1]
    verbs = Counter(b['does'] for _, b in beats)
    for v, n in verbs.items():
        if n > max(4, .24 * len(beats)):
            out.append(f'"{v}" is the action of {n} of {len(beats)} beats. Use other actions, or it looks static.')
    spoken = sum(1 for _, b in beats if b.get('speaker'))
    if len(a['cast']) > 1 and spoken < .3 * len(beats):
        out.append(f'Only {spoken} of {len(beats)} beats are dialogue. Let people speak for themselves in at least a third.')
    if goal >= 60 and len({sc['place'] for sc in s['scenes']}) < 2:
        out.append('Everything happens in one place. Use at least two.')
    # People: named in speech or narration by their second beat.
    names = {c['key']: c['name'].split()[0].casefold() for c in a['cast']}
    if episode == 1:
        for k, name in names.items():
            mine = [i for i, (_, b) in enumerate(beats) if k in (b['who'], b.get('to'), b.get('speaker'))]
            if mine and name not in ' '.join(b['say'] for _, b in beats[:mine[min(2, len(mine) - 1)] + 4]).casefold():
                out.append(f'{name.title()} appears without ever being named near the first appearance.')
    # Clues before reveals.
    seen = set(planted)
    due = {t['key']: t for t in a['twists'] if t['episode'] == episode}
    for _, b in beats:
        if b.get('plants'):
            seen.add(b['plants'])
        if b.get('reveals') in due:
            missing = [c['key'] for c in due[b['reveals']]['clues'] if c['key'] not in seen]
            if missing:
                out.append(f'The twist "{b["reveals"]}" is revealed before its clue(s) {", ".join(missing)}. Mark the beat that shows a clue with "plants".')
            due.pop(b['reveals'])
    out += [f'No beat is marked as revealing "{k}".' for k in due]
    wanted = {k for sc in plan['scenes'] for k in sc['plants']}
    out += [f'The outline plants the clue "{k}" in this episode, but no beat is marked with it.' for k in wanted - seen]
    return out
