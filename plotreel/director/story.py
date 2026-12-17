"""The story format: schema() describes it, check() explains every problem in plain words. No Blender, no AI."""
import difflib
from .vocabulary import (PLACES, LIGHTS, EFFECTS, MUSIC, THINGS, FEELINGS, VERBS, SHOTS, BUILDS, HEIGHTS, HAIR, OUTFITS, WEAR, VOICES)

NAME = {'type': 'string', 'pattern': '^[a-z][a-z0-9_]{0,19}$'}
COLOR = {'type': 'string', 'pattern': '^[0-9A-Fa-f]{6}$'}


def person():
    return dict(type='object', additionalProperties=False, required=['build', 'height', 'skin', 'hair', 'hair_color', 'outfit', 'top', 'legs', 'accent'], properties=dict(
        build={'enum': list(BUILDS)}, height={'enum': list(HEIGHTS)}, skin=COLOR, hair={'enum': list(HAIR)}, hair_color=COLOR, outfit={'enum': list(OUTFITS)}, top=COLOR, legs=COLOR,
        accent=COLOR, shoes=COLOR, wear={'type': 'array', 'items': {'enum': list(WEAR)}, 'maxItems': 2}, voice={'enum': list(VOICES)}, spoken_name={'type': 'string', 'maxLength': 30}))


def thing():
    return dict(type='object', additionalProperties=False, required=['is'], properties=dict(**{'is': {'enum': list(THINGS)}}, color=COLOR, text={'type': 'string', 'maxLength': 60}, of=NAME))


def scene():
    feel = {'enum': list(FEELINGS)}
    beat = dict(type='object', additionalProperties=False, required=['say', 'who', 'does'], properties=dict(
        say={'type': 'string', 'maxLength': 140}, pause={'type': 'number', 'minimum': 0, 'maximum': 4}, speaker=NAME, who=NAME, does={'enum': list(VERBS)}, to=NAME, feeling=feel, others_feel=feel,
        thing=NAME, text={'type': 'string', 'maxLength': 60}, crowd={'type': 'integer', 'minimum': 0, 'maximum': 9}, shot={'enum': list(SHOTS)}, effect={'enum': list(EFFECTS)}))
    return dict(type='object', additionalProperties=False, required=['place', 'light', 'beats'], properties=dict(
        place={'enum': list(PLACES)}, light={'enum': list(LIGHTS)}, music={'enum': list(MUSIC)}, things={'type': 'array', 'items': NAME, 'maxItems': 3},
        people={'type': 'array', 'items': NAME, 'maxItems': 5}, seated={'type': 'array', 'items': NAME, 'maxItems': 3}, beats={'type': 'array', 'minItems': 1, 'maxItems': 16, 'items': beat}))


def schema():
    return {'$schema': 'https://json-schema.org/draft/2020-12/schema', 'type': 'object', 'additionalProperties': False, 'required': ['title', 'cast', 'scenes'], 'properties': dict(
        title={'type': 'string', 'minLength': 2, 'maxLength': 70}, seed={'type': 'integer'}, part={'type': 'string', 'maxLength': 20},
        narrator=dict(type='object', additionalProperties=False, properties=dict(voice={'enum': list(VOICES)}, speed={'type': 'number', 'minimum': .7, 'maximum': 1.6}, name={'type': 'string'})),
        cast={'type': 'object', 'minProperties': 1, 'maxProperties': 8, 'propertyNames': NAME, 'additionalProperties': person()},
        things={'type': 'object', 'propertyNames': NAME, 'additionalProperties': thing()}, signs={'type': 'object', 'additionalProperties': {'type': 'string', 'maxLength': 60}},
        scenes={'type': 'array', 'minItems': 1, 'maxItems': 14, 'items': scene()})}


def broken(data, rules):
    """Schema problems as readable sentences."""
    from jsonschema import Draft202012Validator
    out = []
    for e in sorted(Draft202012Validator(rules).iter_errors(data), key=lambda e: list(map(str, e.path))):
        where = ' > '.join(str(p + 1) if isinstance(p, int) else p for p in e.path) or 'file'
        if e.validator == 'enum':
            near = difflib.get_close_matches(str(e.instance), list(map(str, e.validator_value)), 1, .5)
            out.append(f'{where}: "{e.instance}" is not available.' + (f' Did you mean "{near[0]}"?' if near else '') + ' Choose one of: ' + ', '.join(map(str, e.validator_value[:50])))
        elif e.validator == 'pattern':
            out.append(f'{where}: "{e.instance}" must be ' + ('a six-digit colour such as C8503C.' if '9A-F' in e.validator_value else 'a short lower-case name without spaces.'))
        elif e.validator == 'maxLength':
            out.append(f'{where}: too long ({len(e.instance)} characters, the limit is {e.validator_value}).')
        else:
            out.append(f'{where}: {e.message[:180]}')
    return out


def check(story):
    """An empty list means the story can be filmed."""
    out = broken(story, schema())
    if out:
        return out
    cast, things = story['cast'], story.get('things', {})
    small = [n for n, t in things.items() if THINGS[t['is']]['kind'] == 'small']
    if set(cast) & set(things):
        out.append('These names are used for both a person and a thing: ' + ', '.join(set(cast) & set(things)))
    for n, t in things.items():
        if t.get('text') and not THINGS[t['is']]['text']:
            out.append(f'things > {n}: a {t["is"]} cannot show text. Use a note, letter, phone, ticket, photo, book, sign or machine.')
    for n, t in things.items():
        if t.get('of') and t['of'] not in cast:
            out.append(f'things > {n}: "of" must name a person in the cast, not "{t["of"]}".')
    for s, sc in enumerate(story['scenes'], 1):
        gone, seated = set(), set(sc.get('seated', []))
        for n in sc.get('things', []):
            if n not in things:
                out.append(f'scene {s}: "{n}" is not listed under things.')
        there = set(sc.get('people', []))
        out += [f'scene {s}: "{n}" under people is not in the cast.' for n in there if n not in cast]
        for n in seated:
            if n not in cast:
                out.append(f'scene {s}: seated "{n}" is not in the cast.')
        for b, beat in enumerate(sc['beats'], 1):
            at, v, who, to, t = f'scene {s}, beat {b}', VERBS[beat['does']], beat['who'], beat.get('to'), beat.get('thing')
            for key in ('who', 'speaker'):
                if key in beat and beat[key] not in cast:
                    out.append(f'{at}: "{beat[key]}" is not in the cast ({", ".join(cast)}).')
            if not beat['say'].strip() and not beat.get('pause'):
                out.append(f'{at}: nothing is said, so it needs a "pause" in seconds.')
            if to and to not in cast and to not in things:
                out.append(f'{at}: "to" must be a person in the cast or a thing from the things list, not "{to}".')
            if to == who:
                out.append(f'{at}: {to} cannot act on themselves.')
            if t and t not in things:
                out.append(f'{at}: "{t}" is not listed under things.')
                continue
            need = v.get('needs')
            if need == 'person' and to not in cast:
                out.append(f'{at}: "{beat["does"]}" needs a person in "to".')
            if need == 'gift' and not (to in cast and t in small):
                out.append(f'{at}: "gives" needs a person in "to" and a small thing in "thing".')
            if need == 'small' and t not in small:
                out.append(f'{at}: "{beat["does"]}" needs a small thing in "thing" ({", ".join(small) or "the story has none"}).')
            if need == 'thing' and not ((t or to) in things):
                out.append(f'{at}: "{beat["does"]}" needs a thing in "thing".')
            if beat.get('text') and not (t and THINGS[things[t]['is']]['text']):
                out.append(f'{at}: "text" changes what a thing says, so "thing" must name one that can show text.')
            if who in gone and v.get('travel') != 'in' and not v.get('pops'):
                out.append(f'{at}: {who} has already left this scene. Let them arrive first.')
            if to in gone:
                out.append(f'{at}: {to} has already left this scene.')
            if who in there and who not in gone and (v.get('travel') == 'in' or v.get('pops')):
                out.append(f'{at}: {who} cannot come in, because "people" says they are there from the start.')
                there.discard(who)
            if v.get('rise') and who not in seated:
                out.append(f'{at}: {who} is not sitting, so cannot stand up.')
            if v.get('sit'):
                seated.add(who)
            if v.get('rise') or v.get('travel'):
                seated.discard(who)
            if v.get('travel') in ('out', 'run') or v.get('gone'):
                gone.add(who)
            elif v.get('travel') == 'in' or v.get('pops'):
                gone.discard(who)
        people = {b['who'] for b in sc['beats']} | {b['to'] for b in sc['beats'] if b.get('to') in cast} | set(sc.get('seated', [])) | set(sc.get('people', []))
        if len(people) > 5:
            out.append(f'scene {s}: at most 5 people can act in one scene, this one has {len(people)}.')
    return out
