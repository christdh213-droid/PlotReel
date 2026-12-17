"""Fast tests: no Blender, no AI, no speech. Run: python -m unittest discover tests"""
import copy, json, random, tempfile, unittest
from pathlib import Path
from plotreel import film, settings
from plotreel.director import story
from plotreel.director.direct import direct
from plotreel.director.vocabulary import CROWD, FEELINGS, LIGHTS, PLACES, SHOTS, THINGS, VERBS
from plotreel.writer import ai, build, checks, forms, prompts

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = sorted((ROOT / 'examples').glob('*/episode-*.json'))


def person(k):
    return dict(build='ab'[k % 2], height=('child', 'teen', 'adult', 'tall')[k % 4], skin='C98A5E', hair='short', hair_color='2A1B16', outfit='shirt', top='3C7F88', legs='34455F', accent='F2C14E')


def invented(seed):
    """A random but valid story: every place, light and action gets used across seeds."""
    rng = random.Random(seed)
    cast = {n: person(i) for i, n in enumerate(('ann', 'bo', 'cy', 'di')[:rng.randint(2, 4)])}
    small, big = [k for k, t in THINGS.items() if t['kind'] == 'small'], [k for k, t in THINGS.items() if t['kind'] == 'ground']
    things = {'prop': {'is': rng.choice(small)}, 'object': {'is': rng.choice(big)}}
    scenes = []
    for _ in range(3):
        people = rng.sample(list(cast), rng.randint(1, len(cast)))
        here, beats = set(people), []
        for _ in range(6):
            does = rng.choice(list(VERBS))
            v, need = VERBS[does], VERBS[does].get('needs')
            who = rng.choice([n for n in cast if (n not in here) == (v.get('travel') == 'in' or bool(v.get('pops')))] or [None])
            others = [n for n in here if n != who]
            if who is None or v.get('rise') or (need in ('person', 'gift') and not others):
                continue
            b = dict(say='Nobody moved for a while.', who=who, does=does, feeling=rng.choice(list(FEELINGS)))
            if need in ('person', 'gift') or (others and rng.random() < .5):
                b['to'] = rng.choice(others)
            if need in ('gift', 'small'):
                b['thing'] = 'prop'
            if need == 'thing':
                b['thing'] = 'object'
            if rng.random() < .3:
                b['speaker'] = who
            if rng.random() < .2:
                b['shot'] = rng.choice([s for s in SHOTS if s != 'detail'])
            beats.append(b)
            here = here - {who} if v.get('travel') in ('out', 'run') or v.get('gone') else here | {who}
        if beats:
            scenes.append(dict(place=rng.choice(list(PLACES)), light=rng.choice(list(LIGHTS)), people=people, beats=beats))
    return dict(title='Invented', seed=seed, cast=cast, things=things, scenes=scenes)


def silent_track(data, fps=24, seconds=2.6):
    n = round(fps * seconds)
    return [dict(offset=i * n, count=n, words=[[i * seconds + .1, i * seconds + 1.2, 'a'], [i * seconds + 1.3, i * seconds + 2.2, 'b']], shapes=[]) for i in range(sum(len(s['beats']) for s in data['scenes']))]


class Stories(unittest.TestCase):
    def test_examples_are_valid(self):
        self.assertTrue(EXAMPLES)
        for p in EXAMPLES:
            self.assertEqual(story.check(json.loads(p.read_text('utf8'))), [], p)

    def test_problems_are_explained(self):
        s = invented(1)
        s['scenes'][0]['beats'][0]['does'] = 'explain'
        self.assertIn('Did you mean "explains"', ' '.join(story.check(s)))
        s = invented(1)
        s['scenes'][0]['beats'][0]['who'] = 'zed'
        self.assertIn('zed', ' '.join(story.check(s)))

    def test_people_who_left_cannot_act(self):
        s = dict(title='Gone', cast={'ann': person(0), 'bo': person(1)}, scenes=[dict(place='office', light='day', beats=[dict(say='Bye.', who='ann', does='leaves'), dict(say='Hm.', who='ann', does='thinks')])])
        self.assertIn('already left', ' '.join(story.check(s)))

    def test_any_valid_story_can_be_staged(self):
        seen = set()
        for seed in range(40):
            s = invented(seed)
            self.assertEqual(story.check(s), [], seed)
            jobs, things = film.stage(s, silent_track(s), 24)
            self.assertEqual(len(jobs), sum(len(x['beats']) for x in s['scenes']))
            for j in jobs:
                seen.add(j['beat']['does'])
                self.assertTrue(j['cuts'] and all(c['options'] for c in j['cuts']))
                self.assertEqual(j['stage']['camera'][0]['at'], 0)
                self.assertTrue(set(j['stage']['props']) <= set(things))
                for e in j['stage'].get('extras', []):
                    self.assertIn(e['style'], CROWD)
                json.dumps(j)
        self.assertGreater(len(seen), 35)

    def test_staging_is_repeatable(self):
        s = invented(3)
        self.assertEqual(json.dumps(direct(s, silent_track(s))), json.dumps(direct(copy.deepcopy(s), silent_track(s))))

    def test_one_hand_carries_one_thing(self):
        s = dict(title='Two things', cast={'ann': person(0)}, things={'a': {'is': 'note'}, 'b': {'is': 'key'}},
                 scenes=[dict(place='office', light='day', beats=[dict(say='One.', who='ann', does='reads', thing='a'), dict(say='Two.', who='ann', does='shows', thing='b')])])
        jobs, _ = film.stage(s, silent_track(s), 24)
        self.assertEqual([k for k in jobs[1]['stage']['props']], ['b'])


    def test_half_written_frames_are_thrown_away(self):
        with tempfile.TemporaryDirectory() as d:
            shot = Path(d) / 's01b01'
            shot.mkdir()
            (shot / '0001.png').write_bytes(b'....' * 9 + b'\0\0\0\0IEND\xaeB`\x82')
            (shot / '0002.png').write_bytes(b'....' * 9)
            (shot / '0003.png').write_bytes(b'')
            self.assertEqual(film.torn(Path(d)), 1)
            self.assertEqual([f.name for f in shot.iterdir()], ['0001.png'])


class Writing(unittest.TestCase):
    """The example project holds an arc and its episodes, so the checks can be tried on a real story."""
    def setUp(self):
        folder = ROOT / 'examples/lost-property'
        self.arc, self.p = json.loads((folder / 'arc.json').read_text('utf8')), json.loads((folder / 'project.json').read_text('utf8'))

    def test_arc_rules(self):
        level, n = self.p['complexity'], self.p['episodes']
        self.assertEqual(story.broken(self.arc, forms.arc(level, n)) + checks.arc(self.arc, level, n), [])
        for t in self.arc['threads']:
            t['closes'] = t['opens']
        self.assertTrue(any('left open' in x for x in checks.arc(self.arc, level, n)))

    def test_twist_needs_its_clues_first(self):
        t = next(t for t in self.arc['twists'] if t['episode'] == 1)
        beat = dict(say='The tag on the table said something else now.', who=self.arc['cast'][0]['key'], does='thinks', reveals=t['key'])
        s = dict(title='x', scenes=[dict(place='office', light='day', music='calm', people=[beat['who']], beats=[beat])])
        found = ' '.join(checks.script(s, self.arc, dict(scenes=[]), 1, 60, 'standard', 1.15))
        self.assertIn('before its clue', found)
        self.assertIn('seconds', found)

    def test_lazy_lines_are_caught(self):
        who = self.arc['cast'][0]['key']
        s = dict(title='x', scenes=[dict(place='office', light='day', music='calm', people=[who], beats=[dict(say='Once upon a time.', who=who, does='waits'), dict(say='She learned that friends matter.', who=who, does='waits')])])
        found = ' '.join(checks.script(s, self.arc, dict(scenes=[]), 2, 60, 'simple', 1.15))
        self.assertIn('hook', found)
        self.assertIn('lesson', found)

    def test_looks_never_change_between_episodes(self):
        looks = {}
        for p in EXAMPLES:
            for k, c in json.loads(p.read_text('utf8'))['cast'].items():
                self.assertEqual(looks.setdefault((p.parent, k), c), c)

    def test_review_gate(self):
        tests = {k: dict(score=8, evidence='', fix='') for k in forms.ARC_TESTS}
        self.assertTrue(build.judged(dict(scores=tests), 'layered')[0])
        tests['logic'] = dict(score=3, evidence='', fix='')
        ok, _, weak = build.judged(dict(scores=tests), 'layered')
        self.assertFalse(ok)
        self.assertEqual(weak[0][0], 'logic')

    def test_every_prompt_can_be_built(self):
        p = dict(self.p, idea='x', taste='')
        self.assertIn('2 episodes' if p['episodes'] == 2 else 'story', prompts.concepts(p))
        self.assertIn('episode 1', prompts.outline(p, self.arc, 1, None))

    def test_ai_answers_are_repaired_and_kept(self):
        with tempfile.TemporaryDirectory() as d:
            a = ai.AI(dict(settings.DEFAULTS), d, lambda t: None)
            replies = iter(['not json', '{"n": "x"}', '<think>hm</think>{"n": 3}'])
            asked = []
            a.send = lambda prompt, schema, warm: asked.append(prompt) or next(replies)
            form = forms.obj(n={'type': 'integer'})
            self.assertEqual(a.ask('t', 'Give n.', form), {'n': 3})
            self.assertEqual(len(asked), 3)
            again = ai.AI(dict(settings.DEFAULTS), d, lambda t: None)
            again.send = None
            self.assertEqual(again.ask('t', 'Give n.', form), {'n': 3})


class Servers(unittest.TestCase):
    """Talks to a pretend AI server on this computer, to check what is sent and how answers and errors are read."""
    def serve(self, answer, status=200):
        import http.server, threading
        got = []

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                got.append((self.path, json.loads(self.rfile.read(int(self.headers['Content-Length']))), self.headers.get('Authorization')))
                code = status(got) if callable(status) else status
                self.send_response(code)
                self.end_headers()
                self.wfile.write(json.dumps(answer).encode())

            def log_message(self, *a):
                pass
        s = http.server.HTTPServer(('127.0.0.1', 0), Handler)
        threading.Thread(target=s.serve_forever, daemon=True).start()
        self.addCleanup(s.server_close)
        self.addCleanup(s.shutdown)
        return f'http://127.0.0.1:{s.server_port}', got

    def ask(self, **o):
        with tempfile.TemporaryDirectory() as d:
            return ai.AI({**settings.DEFAULTS, **o}, d, lambda t: None).ask('t', 'Give n.', forms.obj(n={'type': 'integer'}))

    def test_ollama(self):
        url, got = self.serve({'message': {'content': '{"n": 7}'}})
        self.assertEqual(self.ask(provider='ollama', url=url), {'n': 7})
        self.assertEqual(got[0][0], '/api/chat')
        self.assertEqual(got[0][1]['format']['required'], ['n'])

    def test_ollama_without_the_model(self):
        url, _ = self.serve({}, 404)
        with self.assertRaisesRegex(film.Stop, 'ollama pull'):
            self.ask(provider='ollama', url=url)

    def test_openai_compatible_without_schema_support(self):
        url, got = self.serve({'choices': [{'message': {'content': '{"n": 8}'}}]}, lambda got: 400 if 'response_format' in got[-1][1] else 200)
        self.assertEqual(self.ask(provider='openai', url=url), {'n': 8})
        self.assertIn('JSON Schema', got[1][1]['messages'][1]['content'])


class Clean(unittest.TestCase):
    def test_documented_example_is_valid(self):
        page = (ROOT / 'docs/STORY_FORMAT.md').read_text('utf8')
        self.assertEqual(story.check(json.loads(page.split('```json')[1].split('```')[0])), [])

    def test_no_secrets_in_settings(self):
        self.assertFalse([k for k in settings.DEFAULTS if k in ('key', 'api_key', 'token')])

    def test_settings_reject_unknown_names(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / 'plotreel.json').write_text('{"secnds": 4}')
            with self.assertRaises(SystemExit):
                settings.settings(d)


if __name__ == '__main__':
    unittest.main()
