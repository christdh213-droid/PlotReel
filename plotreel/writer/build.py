"""From an idea to checked episode files: concepts, arc, critique, outline, script, critique, continuity record.

Nothing is animated here. The result is one story file per episode plus continuity.json, all plain text you can edit.
"""
import re
from pathlib import Path
from ..common import read, save
from ..film import Stop
from . import checks, forms, prompts
from .ai import AI
from .forms import LEVELS

LOOK = ('build', 'height', 'skin', 'hair', 'hair_color', 'outfit', 'top', 'legs', 'accent', 'wear', 'voice')


def film_file(s, a, n, episodes, narrator, now=None):
    """The file the director films. Looks, voices and things always come from the arc, so no episode can change them."""
    used = {x for sc in s['scenes'] for b in sc['beats'] for x in (b['who'], b.get('to'), b.get('speaker'), b.get('thing'))} | {x for sc in s['scenes'] for x in (*sc.get('things', []), *sc.get('seated', []))}
    cast = {c['key']: dict({k: c[k] for k in LOOK if k in c}, spoken_name=c['name']) for c in a['cast'] if c['key'] in used}
    things = {}
    for t in a['things']:
        if t['key'] in used:
            spec = {k: t[k] for k in ('is', 'color', 'of') if t.get(k)}
            if 'of' in spec:                                             # a photo needs the person's look even if they are not in this episode
                person = next(c for c in a['cast'] if c['key'] == spec['of'])
                cast.setdefault(spec['of'], dict({k: person[k] for k in LOOK if k in person}, spoken_name=person['name']))
            words = (now or {}).get(t['key'], t.get('text', ''))         # what earlier episodes wrote on it stays
            from ..director.vocabulary import THINGS
            if words and THINGS[t['is']]['text']:
                spec['text'] = words
            things[t['key']] = spec
    scenes = [dict(sc, beats=[{k: v for k, v in b.items() if k not in ('plants', 'reveals') and v not in ('', None) or k == 'say'} for b in sc['beats']]) for sc in s['scenes']]
    out = dict(title=s['title'], seed=n, narrator=narrator, cast=cast, things=things, scenes=scenes)
    if episodes > 1:
        out['part'] = f'Part {n} of {episodes}'
    signs = {x['sign']: x['text'] for x in s.get('signs', [])}
    if signs:
        out['signs'] = signs
    return out


def judged(review, level):
    """(passes, average, weakest points first)."""
    L, scores = LEVELS[level], review['scores']
    average = sum(r['score'] for r in scores.values()) / len(scores)
    weak = sorted(((k, r) for k, r in scores.items() if r['score'] < L['pass']), key=lambda x: x[1]['score'])
    return average >= L['pass'] and min(r['score'] for r in scores.values()) >= L['floor'], round(average, 2), weak


def prefer(best, draft, rounds):
    """A passing draft always wins. Keep the strongest fallback for manual review."""
    row = rounds[-1]
    rank = (row['passed'], row['score'] - (1.5 if row['ending_guessed'] else 0))
    if best is None or rank > best[0]:
        if best is not None:
            best[2]['selected'] = False
        row['selected'] = True
        return rank, draft, row
    row['selected'] = False
    return best


def guessed(ai, teaser, truth, label):
    """Show the first half to a reader who knows nothing. Returns the guess that gave the ending away, or ''."""
    found = ai.ask(f'guess-{label}', prompts.blind(teaser), forms.guesses())['guesses']
    v = ai.ask(f'judge-{label}', prompts.judge(found, truth), forms.verdict(), warm=.2)
    return v['which_guess'] if v['predicted'] else ''


def write(folder, opts, log=print):
    """Continue a project until every episode file exists. Safe to stop and run again."""
    folder = Path(folder)
    p = read(folder / 'project.json')
    level, L = p['complexity'], LEVELS[p['complexity']]
    ai, report = AI(opts, folder / 'ai', log), dict(arc=[], episodes={})
    log(f'Writing in {folder}')
    # 1. Several ideas, judged by somebody who did not write them.
    if p.get('concept'):
        chosen = p['concept']
    else:
        found = ai.ask('concepts', prompts.concepts(p), forms.concepts(level), warm=1.0)['concepts']
        order = ai.ask('ranking', prompts.rank(p, found), forms.ranking(len(found)), lambda r: [] if len({x['number'] for x in r['ranking']}) == len(found) else ['Rank every concept exactly once.'], .3)['ranking']
        order.sort(key=lambda r: -r['score'])
        chosen = found[order[0]['number'] - 1]
        save(folder / 'concepts.json', dict(chosen=chosen['title'], concepts=[dict(found[r['number'] - 1], score=r['score'], closest_cliche=r['closest_cliche'], reason=r['reason']) for r in order]))
        log(f'  chosen: {chosen["title"]} ({order[0]["score"]}/10)')
    # 2. The whole story, criticised and rewritten before it is divided into scenes.
    right = lambda a: checks.arc(a, level, p['episodes'])
    arc = ai.ask('arc', prompts.arc(p, chosen), forms.arc(level, p['episodes']), right)
    best = None
    for r in range(L['rounds'] + 1):
        review = ai.ask(f'arc-review-{r + 1}', prompts.review_arc(p, arc), forms.review(forms.ARC_TESTS), warm=.3)
        half = [dict(hook=e['hook'], goal=e['goal'], obstacle=e['obstacle'], turns=e['turns'][:max(1, len(e['turns']) // 2)]) for e in arc['episodes'][:max(1, p['episodes'] // 2)]]
        hit = guessed(ai, f'{arc["logline"]}\n{prompts.dump(half)}', ' '.join(t['truth'] for t in arc['twists']) + ' ' + arc['ending'], f'arc-{r + 1}')
        ok, score, weak = judged(review, level)
        report['arc'].append(dict(round=r + 1, score=score, passed=ok and not hit, ending_guessed=hit, scores={k: v['score'] for k, v in review['scores'].items()}, biggest_problem=review['biggest_problem']))
        log(f'  arc, round {r + 1}: {score}/10' + (', a test reader guessed the ending' if hit else ', ending not guessed'))
        best = prefer(best, arc, report['arc'])
        if (ok and not hit) or r == L['rounds']:
            break
        if hit:
            weak = [('surprise', dict(score=3, evidence=f'A test reader guessed: {hit}', fix='Change the truth itself, or give the first half a stronger false explanation.')), *[w for w in weak if w[0] != 'surprise']]
        arc = ai.ask(f'arc-revision-{r + 1}', prompts.revise_arc(p, arc, review, weak[:6]), forms.arc(level, p['episodes']), right)
    arc = best[1]
    save(folder / 'arc.json', arc)
    # 3. Episode by episode: outline, script, critique, record.
    memory, planted, writing = None, set(), {}
    goal, speed = p['seconds'], opts['narrator'].get('speed', 1.15)
    for n in range(1, p['episodes'] + 1):
        plan = ai.ask(f'outline-{n}', prompts.outline(p, arc, n, memory), forms.outline(level, arc['things']), lambda o: checks.outline(o, arc, n))
        aim = round(goal * checks.PACE * speed / 1.15)
        fits = lambda s: checks.script(s, arc, plan, n, goal, level, speed, planted)
        s = ai.ask(f'script-{n}', prompts.script(p, arc, n, plan, memory, aim), forms.script(), fits)
        best, rounds = None, []
        truth = ' '.join(t['truth'] for t in arc['twists'] if t['episode'] == n) + ' ' + plan['last_moment']
        for r in range(L['rounds'] + 1):
            review = ai.ask(f'script-{n}-review-{r + 1}', prompts.review_script(p, arc, s, n), forms.review(forms.SCRIPT_TESTS), warm=.3)
            lines = prompts.readable(s, arc).split('\n')
            hit = guessed(ai, '\n'.join(lines[:round(len(lines) * .55)]), truth, f'{n}-{r + 1}')
            ok, score, weak = judged(review, level)
            rounds.append(dict(round=r + 1, score=score, passed=ok and not hit, ending_guessed=hit, scores={k: v['score'] for k, v in review['scores'].items()}, biggest_problem=review['biggest_problem']))
            log(f'  episode {n}, round {r + 1}: {score}/10' + (', a test reader guessed the ending' if hit else ', ending not guessed'))
            best = prefer(best, s, rounds)
            if (ok and not hit) or r == L['rounds']:
                break
            s = ai.ask(f'script-{n}-revision-{r + 1}', prompts.revise_script(p, arc, n, plan, s, review, weak[:6], hit, aim), forms.script(), fits)
        s = best[1]
        planted |= {b['plants'] for sc in s['scenes'] for b in sc['beats'] if b.get('plants')}
        path = folder / f'episode-{n}.json'
        save(path, film_file(s, arc, n, p['episodes'], opts['narrator'], writing))
        (folder / f'episode-{n}.txt').write_text(prompts.readable(s, arc) + '\n', 'utf8')
        writing.update({b['thing']: b['text'] for sc in s['scenes'] for b in sc['beats'] if b.get('text')})
        # 4. The continuity record. The program writes what it can know for certain; the AI adds what was understood.
        notes = ai.ask(f'record-{n}', prompts.record(arc, s, n, memory), forms.record(), lambda m: record_faults(m, arc, n), .2)
        memory = remember(memory, notes, arc, s, n, writing, planted)
        save(folder / 'continuity.json', memory)
        report['episodes'][str(n)] = rounds
        save(folder / 'review.json', report)
    def passed(rounds):
        return any(x['selected'] and x['passed'] for x in rounds)

    weak = [f'episode {n}' for n, r in report['episodes'].items() if not passed(r)]
    if not passed(report['arc']):
        weak.append('the arc')
    if weak:
        log('  Below the quality bar after all rounds: ' + ', '.join(weak) + '. Read review.json before animating, or try another idea or a larger model.')
    return dict(episodes=[folder / f'episode-{n}.json' for n in range(1, p['episodes'] + 1)], below_bar=weak)


def record_faults(m, arc, n):
    out, people = [], {c['key'] for c in arc['cast']}
    threads = {t['key']: t for t in arc['threads']}
    out += [f'"{x["who"]}" is not in the cast.' for x in (*m['knows'], *m['people']) if x['who'] not in people]
    out += [f'"{k}" is not a thread key.' for k in m['closed'] if k not in threads]
    out += [f'The thread "{k}" should be answered by episode {n} but is not listed as closed. If the episode really does not answer it, add it under "open" with the same key.'
            for k, t in threads.items() if t['closes'] <= n and k not in m['closed'] and k not in {o['key'] for o in m['open']} and t['closes'] == n]
    return out


def remember(old, notes, arc, s, n, writing, planted):
    """Merge one episode into the record."""
    old = old or dict(episodes=[], closed=[])
    due = {t['key'] for t in arc['threads'] if t['closes'] <= n}
    closed = sorted(set(old['closed']) | set(notes['closed']))
    return dict(
        title=arc['title'], after_episode=n, rules=arc['rules'],
        people={c['key']: dict(name=c['name'], role=c['role'], look={k: c[k] for k in LOOK if k in c}, **next(({k: x[k] for k in ('state', 'available')} for x in notes['people'] if x['who'] == c['key']), old.get('people', {}).get(c['key'], {}) and
                  {k: old['people'][c['key']][k] for k in ('state', 'available') if k in old['people'][c['key']]})) for c in arc['cast']},
        relationships=notes['relationships'] or old.get('relationships', []), knows=notes['knows'], things={**old.get('things', {}), **{t['key']: t['state'] for t in notes['things']}}, written_on_things=dict(writing),
        clues_planted=sorted(planted), open=notes['open'], closed=closed, overdue=sorted(due - set(closed)),
        episodes=old['episodes'] + [dict(number=n, title=s['title'], places=list(dict.fromkeys(sc['place'] for sc in s['scenes'])), events=notes['events'], last_moment=notes['last_moment'])])


def start(folder, idea, opts):
    """Create a project folder."""
    folder = Path(folder)
    if (folder / 'project.json').exists():
        raise Stop(f'{folder} already holds a project. Continue it with: plotreel write {folder}')
    if opts['complexity'] not in LEVELS:
        raise Stop(f'Complexity must be one of: {", ".join(LEVELS)}')
    if not (1 <= opts['episodes'] <= 12 and 15 <= opts['seconds'] <= 240):
        raise Stop('Use 1 to 12 episodes of 15 to 240 seconds.')
    save(folder / 'project.json', {k: v for k, v in dict(idea=idea, episodes=opts['episodes'], seconds=opts['seconds'], complexity=opts['complexity'], taste=opts['taste']).items()})


def slug(text):
    return re.sub(r'[^a-z0-9]+', '-', text.casefold()).strip('-')[:40].strip('-') or 'story'
