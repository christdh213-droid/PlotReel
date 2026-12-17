"""The questions put to the AI. Each one is self-contained: the model keeps no memory between stages."""
import json
from ..director.vocabulary import PLACES, LIGHTS, EFFECTS, THINGS, FEELINGS, VERBS, SHOTS, VOICES
from .forms import LEVELS, ARC_TESTS, SCRIPT_TESTS
from .checks import PACE

CRAFT = """What makes a story worth watching here:
- One fictional rule, simple to say, that nobody has seen quite like this, and that forces hard choices.
- A person who wants something badly, and someone or something with a good reason to stop them.
- Every turn makes the problem worse or changes what it is. Nobody is saved by luck.
- The truth, when it comes, changes the meaning of what was already shown. It was visible all along.
- The ending is a choice that costs something.
Avoid: thefts solved by finding an animal or a child, misunderstandings that one sentence would clear up, dreams, simulations, twins, "they were dead all along", chosen ones, lessons, and anything a ten-year-old would guess."""


def dump(x):
    return json.dumps(x, ensure_ascii=False, separators=(',', ':'))


def stock(short=False):
    """What can be filmed."""
    out = 'Places: ' + '; '.join(f'{k} ({p["about"].rstrip(".")})' for k, p in PLACES.items())
    out += '\nLight: ' + '; '.join(f'{k} = {v}' for k, v in LIGHTS.items())
    out += '\nThings, held in a hand: ' + ', '.join(k for k, t in THINGS.items() if t['kind'] == 'small') + '. Standing on the floor: ' + ', '.join(k for k, t in THINGS.items() if t['kind'] == 'ground')
    out += '. These can show writing, which may change: ' + ', '.join(k for k, t in THINGS.items() if t['text'])
    if short:
        return out + '\nPeople can also vanish, appear, run, hide, read, show, give, take, touch, phone, sit, cry, laugh. Lights can fail and the ground can shake. There are no fights, vehicles in use, animals that act, weather effects or crowds with lines.'
    signs = sorted({s for p in PLACES.values() for s in p.get('signs', {})})
    out += '\nActions ("does"): ' + '; '.join(f'{k} = {v["means"]}' + ({'person': ' [needs "to": person]', 'gift': ' [needs "to": person and "thing"]', 'small': ' [needs "thing": held kind]', 'thing': ' [needs "thing"]'}.get(v.get('needs'), '')) for k, v in VERBS.items())
    out += '\nFeelings: ' + ', '.join(FEELINGS) + '\nShots (leave out unless it matters): ' + '; '.join(f'{k} = {v}' for k, v in SHOTS.items()) + '\nEffects: ' + '; '.join(f'{k} = {v}' for k, v in EFFECTS.items())
    return out + ('\nSigns on walls you may rewrite: ' + ', '.join(signs) if signs else '')


def brief(p):
    form = f'{p["episodes"]} episodes of about {p["seconds"]} seconds each, one continuous story' if p['episodes'] > 1 else f'one complete story of about {p["seconds"]} seconds'
    return f'Idea from the user: {p["idea"] or "none, invent freely"}\nForm: {form}, vertical animated video with a narrator and spoken dialogue.' + (f'\nTaste of the user: {p["taste"]}' if p['taste'] else '')


def concepts(p):
    n = LEVELS[p['complexity']]['concepts']
    return f"""{brief(p)}

{CRAFT}

What can be filmed:
{stock(True)}

Write {n} concepts that differ in genre, rule and kind of twist. For each, give the ending most viewers would expect after the first twenty seconds, then the real ending, which must be better than the expected one and not merely its opposite."""


def rank(p, found):
    return f"""{brief(p)}

Concepts:
""" + '\n'.join(f'{i}. {dump(c)}' for i, c in enumerate(found, 1)) + """

You did not write these and you have seen thousands of short stories. For each concept name the closest existing cliché, then score it from 1 (seen a hundred times) to 10 (I must see this). Judge the rule, the conflict and whether the real ending would truly surprise. Use the whole scale; at most two concepts may share a score."""


def arc(p, concept):
    L = LEVELS[p['complexity']]
    split = (f"""Plan the complete story first, to its final ending, then divide it into {p['episodes']} episodes. Each episode needs its own hook, its own goal, turns that change the situation and a payoff that satisfies on its own. An episode ends where the story itself turns: the new situation is the consequence of what somebody just did. Never cut off a moment only to tease.
In "threads", list every question the viewer carries, the episode that opens it and the one that closes it. At least one stays open across each break; all are closed by the end.""" if p['episodes'] > 1
             else 'It is one episode: the arc must be complete, with every thread opened and closed in episode 1.')
    return f"""{brief(p)}

Chosen concept: {dump(concept)}

{CRAFT}

What can be filmed:
{stock(True)}
Voices: {'; '.join(f'{k} = {v}' for k, v in VOICES.items())}

Write the full story arc.
- {L['cast'][0]} to {L['cast'][1]} people. Give each a want, a fear and a secret that collide with the others'. Make them easy to tell apart: different hair, outfit, colours (six-digit hex), height and voice.
- {L['twists'][0]} to {L['twists'][1]} twist(s). For each: what viewers believe, the truth, and at least {L['clues']} clue(s) that are visible or audible before the reveal and seem to mean something else.
- rules: each with its limit or price. The ending must follow from the rules.
- things: only objects the plot needs, with the words written on them if any. For a photo of somebody in the cast, put their key in "of".
- The story must fit: about {p['seconds']} seconds is only {round(p['seconds'] * PACE)} spoken words per episode. Prefer few events with weight over many.
{split}
Keys are short lower-case names without spaces."""


def review_arc(p, a):
    return f"""{brief(p)}

Story arc:
{dump(a)}

You are the editor who decides whether this is worth animating. You did not write it. Score each test from 1 to 10, quote or name the exact part you judge in "evidence", and give a concrete repair in "fix" (a changed event, not advice). 5 is ordinary, 7 is good, 9 is rare. A story that merely works is a 5.
""" + '\n'.join(f'- {k}: {v}' for k, v in ARC_TESTS.items())


def revise_arc(p, a, review, weak):
    return f"""{brief(p)}

Story arc:
{dump(a)}

The editor's verdict: {review['biggest_problem']}
Keep: {review['keep']}
Repair these:
""" + '\n'.join(f'- {k} ({r["score"]}/10): {r["evidence"]} Suggested: {r["fix"]}' for k, r in weak) + f"""

{CRAFT}

Rewrite the whole arc so that each point is solved by the events themselves. Find a better idea than the suggested fix if you can. Do not add people or scenes unless a point needs it. Same schema, complete answer.

What can be filmed:
{stock(True)}"""


def blind(teaser):
    return f"""Here is the first part of a short story. You do not know the rest.

{teaser}

Write your three best guesses about how it ends: what the truth is and what the main person does. Be specific. Experienced viewers are good at this."""


def judge(found, truth):
    return f"""A viewer saw only the first part of a story and guessed:
""" + '\n'.join(f'{i}. {g}' for i, g in enumerate(found, 1)) + f"""

What really happens: {truth}

Did any guess hit the central truth and the final choice? Answer predicted = true only if someone with that guess would not be surprised by the ending. Sharing the mood or one detail is not enough."""


def outline(p, a, n, memory):
    L, e = LEVELS[p['complexity']], a['episodes'][n - 1]
    clues = [dict(twist=t['key'], reveal_in=t['episode'], clues=t['clues']) for t in a['twists']]
    return f"""Story arc:
{dump({k: v for k, v in a.items() if k != 'episodes'})}

Episodes: {dump(a['episodes'])}

{('What has happened so far (binding):' + chr(10) + dump(memory)) if memory else ''}

Plan episode {n} of {p['episodes']} ("{e['title']}"), about {p['seconds']} seconds, as {L['scenes'][0]} to {L['scenes'][1]} scenes.
- Every scene has a person who wants something now and something in the way, and ends with the situation changed.
- "plants": keys of clues shown in that scene. Clues: {dump(clues)}. Every clue must be planted before its twist is revealed, in this episode or an earlier one.
- "reveals": key of a twist revealed in that scene.
- The seconds of all scenes add up to about {p['seconds']}. Give the turning point and the ending the most time.
- first_line: the spoken hook, at most 18 words, concrete and strange.{' A new viewer must understand who and what within the first 12 seconds, without a recap voice saying "previously".' if n > 1 else ''}
What can be filmed:
{stock(True)}"""


RULES = """How to write beats. One beat = one spoken line or a silent moment, plus what is seen.
- "say": at most 20 words. Without "speaker" the narrator says it. With "speaker" that person does.
- "who" does "does", perhaps "to" a person or thing. The picture shows "who"; normally the speaker is "who".
- "people" of a scene: everybody who is in the place when it begins, silent ones too. Others come in with "arrives" or "appears". After "leaves", "runs" or "vanishes" they are gone from that scene.
- "thing" is a key from the list. "text" replaces what is written on it, from this beat on. reads and shows put the writing on screen, so it can carry plot without being read aloud.
- A silent beat has an empty "say" and a "pause" of 1 to 2.5 seconds. Use one or two where the viewer needs to feel something.
- The narrator is close and dry, and says what cannot be seen: what someone knows, hides or decides. Never describe what the picture already shows. At least a third of the beats are dialogue.
- Dialogue: short, unfinished, specific. People avoid the question, lie, interrupt. Nobody explains the rules to someone who knows them.
- Name each person in the first beats they appear in.
- Vary actions and distances. Do not use the same action more than about five times.
- Mark the beat that shows a clue with "plants" and the beat that reveals a twist with "reveals"."""


def script(p, a, n, plan, memory, words):
    cast = [{k: c[k] for k in ('key', 'name', 'role', 'want', 'fear', 'secret')} for c in a['cast']]
    return f"""Story: {a['title']}. {a['logline']}
Rules of this world: {dump(a['rules'])}
Cast: {dump(cast)}
Things: {dump([{k: t[k] for k in ('key', 'is', 'text', 'matters') if k in t} for t in a['things']])}
Twists and clues: {dump(a['twists'])}
{('What has happened so far (binding):' + chr(10) + dump(memory)) if memory else ''}
Outline of episode {n} of {p['episodes']}:
{dump(plan)}

Write episode {n} in full: about {words} spoken words ({p['seconds']} seconds). Stay within 10 percent.
{RULES}

{stock()}"""


def readable(s, a):
    """The script as a page a person can read."""
    names, out = {c['key']: c['name'] for c in a['cast']}, []
    for sc in s['scenes']:
        out.append(f'\n[{sc["place"]}, {sc["light"]}; there: {", ".join(names.get(k, k) for k in sc.get("people", []))}]')
        for b in sc['beats']:
            act = f'{names.get(b["who"], b["who"])} {b["does"].replace("_", " ")}' + (f' -> {names.get(b["to"], b["to"])}' if b.get('to') else '') + (f' [{b["thing"]}' + (f': "{b["text"]}"' if b.get('text') else '') + ']' if b.get('thing') else '') + \
                  (f', {b["feeling"]}' if b.get('feeling') else '') + (f' ({b["effect"]})' if b.get('effect') else '')
            out.append(f'{names.get(b.get("speaker"), "NARRATOR")}: {b["say"] or "(silence)"}   <{act}>')
    return '\n'.join(out).strip()


def review_script(p, a, s, n):
    things = {t['key']: t.get('text', '') for t in a['things']}
    return f"""Episode {n} of {p['episodes']} of "{a['title']}", as the viewer gets it. Between < > is what is seen.
Words on things: {dump(things)}

{readable(s, a)}

You have not seen the plan, only this. You are the editor who decides whether it gets animated. Score each test from 1 to 10. In "evidence" quote the exact line you judge. In "fix" write the replacement line or the new beat itself, not advice. 5 is ordinary, 7 is good, 9 is rare.
""" + '\n'.join(f'- {k}: {v}' for k, v in SCRIPT_TESTS.items())


def revise_script(p, a, n, plan, s, review, weak, guessed, words):
    return f"""Story: {a['title']}. {a['logline']}
Twists and clues: {dump(a['twists'])}
Outline of episode {n}: {dump(plan)}

Current script: {dump(s)}

The editor's verdict: {review['biggest_problem']}
Keep: {review['keep']}
Repair these:
""" + '\n'.join(f'- {k} ({r["score"]}/10): {r["evidence"]} Suggested: {r["fix"]}' for k, r in weak) + (f'\n- A test viewer guessed the ending from the first half: "{guessed}". Mislead fairly: make the first half support another explanation.' if guessed else '') + f"""

Rewrite the whole episode, about {words} spoken words. Keep what works. Same schema, complete answer.
{RULES}

{stock()}"""


def record(a, s, n, memory):
    return f"""You keep the continuity record of a series. Cast: {dump([{k: c[k] for k in ('key', 'name', 'role')} for c in a['cast']])}
Threads: {dump(a['threads'])}
{('Record before this episode: ' + dump(memory)) if memory else ''}

Episode {n}:
{readable(s, a)}

Write down only what this episode really showed or said, for the writer of the next one: events in order, what each person knows now (and wrongly believes), how relationships stand, the state and place of each person and thing, whether a person can still appear ("available"), questions still open, and which thread keys were answered ("closed")."""
