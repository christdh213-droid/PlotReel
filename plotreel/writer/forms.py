"""What every writing stage must answer, as JSON Schemas, and how demanding each complexity level is.

Lists are used instead of maps, because small local models follow them more reliably.
"""
from ..director.vocabulary import (PLACES, LIGHTS, EFFECTS, MUSIC, THINGS, FEELINGS, VERBS, SHOTS, BUILDS, HEIGHTS, HAIR, OUTFITS, WEAR, VOICES)

# cast, twists and scenes: (fewest, most). clues: planted before each twist. rounds: most revisions. pass: average score out of 10; floor: lowest single score.
LEVELS = {
    'simple':   {'cast': (2, 3), 'twists': (1, 1), 'clues': 1, 'threads': 1, 'scenes': (2, 4), 'rounds': 1, 'pass': 6.5, 'floor': 5, 'concepts': 4},
    'standard': {'cast': (2, 4), 'twists': (1, 2), 'clues': 2, 'threads': 2, 'scenes': (3, 6), 'rounds': 2, 'pass': 7.0, 'floor': 6, 'concepts': 6},
    'layered':  {'cast': (3, 5), 'twists': (2, 3), 'clues': 2, 'threads': 3, 'scenes': (4, 8), 'rounds': 3, 'pass': 7.5, 'floor': 6, 'concepts': 8},
}


def text(most=300, least=1):
    return {'type': 'string', 'minLength': least, 'maxLength': most}


def obj(optional=(), **props):
    return {'type': 'object', 'additionalProperties': False, 'required': [k for k in props if k not in optional], 'properties': props}


def many(item, least=0, most=None):
    return {'type': 'array', 'items': item, 'minItems': least, **({'maxItems': most} if most else {})}


def pick(options):
    return {'type': 'string', 'enum': list(options)}


KEY = {'type': 'string', 'pattern': '^[a-z][a-z0-9_]{0,19}$'}
COLOR = {'type': 'string', 'pattern': '^[0-9A-Fa-f]{6}$'}
WHOLE = {'type': 'integer', 'minimum': 1}


def concepts(level):
    n = LEVELS[level]['concepts']
    return obj(concepts=many(obj(title=text(60), premise=text(400), rule=text(250), hero_wants=text(200), stakes=text(250), expected_ending=text(250), real_ending=text(400)), n, n))


def ranking(n):
    return obj(ranking=many(obj(number={'type': 'integer', 'minimum': 1, 'maximum': n}, closest_cliche=text(200), score={'type': 'integer', 'minimum': 1, 'maximum': 10}, reason=text(300)), n, n))


def arc(level, episodes):
    L = LEVELS[level]
    person = obj(optional=('wear',), key=KEY, name=text(30), role=text(160), want=text(200), fear=text(200), secret=text(250), changes=text(250), build=pick(BUILDS), height=pick(HEIGHTS), skin=COLOR,
                 hair=pick(HAIR), hair_color=COLOR, outfit=pick(OUTFITS), top=COLOR, legs=COLOR, accent=COLOR, wear=many(pick(WEAR), 0, 2), voice=pick(VOICES))
    return obj(
        title=text(70), logline=text(350), tone=text(120),
        rules=many(obj(rule=text(220), limit=text(220)), 1, 4),
        cast=many(person, *L['cast']),
        relationships=many(obj(a=KEY, b=KEY, now=text(200), later=text(200)), 1, 8),
        things=many(obj(optional=('color', 'text', 'of'), key=KEY, of=KEY, **{'is': pick(THINGS)}, color=COLOR, text=text(60, 0), matters=text(200)), 0, 8),
        twists=many(obj(key=KEY, viewers_believe=text(250), truth=text(300), clues=many(obj(key=KEY, what=text(220)), L['clues'], 4), episode=WHOLE), *L['twists']),
        threads=many(obj(key=KEY, question=text(200), answer=text(300), opens=WHOLE, closes=WHOLE), L['threads'], 8),
        ending=text(600),
        episodes=many(obj(number=WHOLE, title=text(60), hook=text(250), goal=text(200), obstacle=text(250), turns=many(text(300), 3, 7), payoff=text(300), closing=text(350), why_it_ends_there=text(300)), episodes, episodes))


ARC_TESTS = {
    'originality': 'Would a viewer who watches many short stories find the central rule new?',
    'conflict': 'Do two people want things that cannot both happen, and do they act on it?',
    'stakes': 'Does it get worse at every turn, and does failing cost something a viewer cares about?',
    'motives': 'Does everybody act for a reason of their own, the opponent included?',
    'logic': 'Do the rules hold from start to end, with no convenient exception?',
    'surprise': 'Is the truth different from what the first half suggests, and not the usual alternative either?',
    'fairness': 'Looking back, do the clues make the twist feel inevitable?',
    'payoff': 'Does the ending answer the main question through a choice with a price?',
    'episodes': 'Does each episode have its own hook, progress and payoff, and does a break between episodes follow from what just happened? For a single story: does it feel complete?',
    'filmable': 'Can it be shown with the listed places, people, things and actions, without needing anything else?',
}
SCRIPT_TESTS = {
    'hook': 'Does the first line make a stranger need the next one?',
    'clarity': 'On one viewing, is it always clear who is who, where we are and what just happened?',
    'introductions': 'Is each person named and given a purpose when they first matter?',
    'dialogue': 'Do people talk like people: short, with something held back, each in their own way?',
    'shown': 'Are the big moments played in action and dialogue rather than reported by the narrator?',
    'pace': 'Does every beat add something new, with no repetition and no rush at the end?',
    'tension': 'Is there always an open question or a threat?',
    'surprise': 'Does at least one moment overturn what the viewer thought?',
    'emotion': 'Is there a moment a viewer would feel something, earned by what came before?',
    'ending': 'Does the last beat land, without a moral, an explanation or an artificial tease?',
}


def review(tests):
    one = obj(score={'type': 'integer', 'minimum': 1, 'maximum': 10}, evidence=text(350), fix=text(350))
    return obj(scores=obj(**{k: one for k in tests}), biggest_problem=text(400), keep=text(300))


def guesses():
    return obj(guesses=many(text(300), 3, 3))


def verdict():
    return obj(predicted={'type': 'boolean'}, which_guess=text(300), reason=text(300))


def outline(level, things):
    a, b = LEVELS[level]['scenes']
    return obj(scenes=many(obj(place=pick(PLACES), light=pick(LIGHTS), music=pick(MUSIC), people=many(KEY, 1, 5), things=many(KEY, 0, 4), wants_and_blocks=text(300), what_happens=many(text(250), 2, 8), changes=text(250),
                               plants=many(KEY, 0, 5), reveals=many(KEY, 0, 2), seconds={'type': 'integer', 'minimum': 5, 'maximum': 120}), a, b),
               first_line=text(140), last_moment=text(250))


def script():
    feel = pick(FEELINGS)
    beat = obj(optional=('speaker', 'to', 'feeling', 'others_feel', 'thing', 'text', 'crowd', 'shot', 'effect', 'pause', 'plants', 'reveals'),
               say=text(140, 0), speaker=KEY, who=KEY, does=pick(VERBS), to=KEY, feeling=feel, others_feel=feel, thing=KEY, text=text(60), crowd={'type': 'integer', 'minimum': 0, 'maximum': 9}, shot=pick(SHOTS),
               effect=pick(EFFECTS), pause={'type': 'number', 'minimum': 0, 'maximum': 4}, plants=KEY, reveals=KEY)
    return obj(optional=('signs',), title=text(70), signs=many(obj(sign=text(40), text=text(40)), 0, 6),
               scenes=many(obj(optional=('things', 'seated'), people=many(KEY, 1, 5), place=pick(PLACES), light=pick(LIGHTS), music=pick(MUSIC), things=many(KEY, 0, 3), seated=many(KEY, 0, 3), beats=many(beat, 1, 16)), 1, 14))


def record():
    return obj(events=many(text(250), 2, 14), knows=many(obj(who=KEY, knows=text(250)), 0, 12), relationships=many(obj(a=KEY, b=KEY, now=text(200)), 0, 8),
               people=many(obj(who=KEY, state=text(200), available={'type': 'boolean'}), 1, 8), things=many(obj(key=KEY, state=text(200)), 0, 8),
               open=many(obj(key=KEY, question=text(220)), 0, 8), closed=many(KEY, 0, 8), last_moment=text(300))
