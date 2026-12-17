"""Release checks. Only tiny synthetic fixtures use FFmpeg. No renderer or external services."""
from contextlib import redirect_stdout
from hashlib import sha256
import io
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from plotreel import __main__ as cli, film, models, settings
from plotreel.writer import build

ROOT = Path(__file__).resolve().parents[1]


class Reviews(unittest.TestCase):
    def test_writer_saves_passing_arc_and_episode_even_if_average_drops(self):
        # Isolate the writer's real review loop from prompts, network and story invention.
        arc = dict(title='Failed arc', episodes=[dict(hook='', goal='', obstacle='', turns=[])],
                   logline='', twists=[], ending='', things=[], threads=[], rules=[], cast=[])
        script = film.load(ROOT / 'examples/quick/episode-1.json')
        low_floor = dict(scores={str(i): dict(score=10 if i else 4) for i in range(10)}, biggest_problem='logic')
        passing = dict(scores={'logic': dict(score=8)}, biggest_problem='')
        replies = {
            'arc': arc, 'arc-review-1': low_floor, 'arc-revision-1': dict(arc, title='Passed arc'),
            'arc-review-2': passing, 'outline-1': dict(last_moment=''),
            'script-1': script, 'script-1-review-1': low_floor,
            'script-1-revision-1': dict(script, title='Passed episode'), 'script-1-review-2': passing,
            'record-1': dict(relationships=[], knows=[], things=[], open=[], closed=[], events=[], last_moment=''),
        }
        with (tempfile.TemporaryDirectory() as folder, patch.object(build, 'prompts') as prompts,
              patch.object(build, 'guessed', return_value=''), patch.object(build, 'AI') as ai):
            prompts.readable.return_value = 'Dialogue'
            ai.return_value.ask.side_effect = lambda stage, *args, **kwargs: replies[stage]
            project = Path(folder)
            build.save(project / 'project.json', dict(complexity='simple', episodes=1, seconds=20, concept='Test'))
            result = build.write(project, settings.DEFAULTS, log=lambda msg: None)
            self.assertEqual(result['below_bar'], [])
            self.assertEqual(build.read(project / 'arc.json')['title'], 'Passed arc')
            self.assertEqual(build.read(project / 'episode-1.json')['title'], 'Passed episode')
            report = build.read(project / 'review.json')
            for rounds in (report['arc'], report['episodes']['1']):
                self.assertEqual([r['selected'] for r in rounds], [False, True])

    def select(self, rows):
        rounds, best = [], None
        for i, (score, passed, guessed) in enumerate(rows):
            rounds.append(dict(score=score, passed=passed, ending_guessed=guessed))
            best = build.prefer(best, f'draft-{i}', rounds)
        self.assertEqual(sum(r['selected'] for r in rounds), 1)
        self.assertTrue(best[2]['selected'])
        return best[1]

    def test_failing_high_average_cannot_displace_pass(self):
        self.assertEqual(self.select([(9, False, ''), (8, True, '')]), 'draft-1')

    def test_guessed_ending_cannot_displace_pass(self):
        self.assertEqual(self.select([(10, False, 'yes'), (8, True, '')]), 'draft-1')

    def test_all_failed_keeps_best_adjusted_score(self):
        self.assertEqual(self.select([(7, False, ''), (8, False, 'yes')]), 'draft-0')


class Setup(unittest.TestCase):
    def test_models_verified_before_replacement(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'model'
            path.write_bytes(b'previous')
            want = sha256(b'new').hexdigest()
            with patch.object(models, 'urlopen', return_value=io.BytesIO(b'bad')), redirect_stdout(io.StringIO()):
                with self.assertRaisesRegex(ValueError, 'SHA-256'):
                    models.install(path, want)
            self.assertEqual(path.read_bytes(), b'previous')
            with patch.object(models, 'urlopen', return_value=io.BytesIO(b'new')) as fetch, redirect_stdout(io.StringIO()):
                models.install(path, want)
                models.install(path, want)
            fetch.assert_called_once()
            self.assertEqual(path.read_bytes(), b'new')
            self.assertEqual(list(path.parent.iterdir()), [path])

    def test_doctor_needs_no_provider_or_key(self):
        with (patch.object(cli, 'blender', return_value='blender'),
              patch.object(cli, 'ffmpeg', return_value='ffmpeg'),
              patch.object(models, 'valid', return_value=True),
              patch.object(cli.urllib.request, 'urlopen') as network,
              patch.dict(cli.os.environ, {}, clear=True), redirect_stdout(io.StringIO())):
            for provider in ('ollama', 'openai', 'handoff'):
                self.assertEqual(cli.doctor(dict(settings.DEFAULTS, provider=provider)), 0)
            network.assert_not_called()

    def test_doctor_rejects_wrong_model(self):
        with (patch.object(cli, 'blender', return_value='blender'),
              patch.object(models, 'valid', return_value=False), redirect_stdout(io.StringIO())):
            self.assertEqual(cli.doctor(settings.DEFAULTS), 1)

    def test_example_settings_and_demo(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / 'plotreel.json').write_bytes((ROOT / 'plotreel.example.json').read_bytes())
            opts = settings.settings(d)
        self.assertEqual(opts['copies_rooms'], 1)
        story = film.load(ROOT / 'examples/quick/episode-1.json')
        jobs, _ = film.stage(story, [dict(offset=48*i, count=48, words=[], shapes=[]) for i in range(2)], 24)
        self.assertEqual([j['set'] for j in jobs], ['rooms', 'rooms'])

    def test_smoke_uses_one_small_render_without_writer(self):
        with (patch.object(cli, 'doctor', return_value=0), patch.object(cli, 'make') as make,
              patch.object(cli, 'settings', return_value=dict(settings.DEFAULTS, blender='custom')),
              patch.object(cli.sys, 'stdout'), patch.object(cli.sys, 'stderr')):
            self.assertEqual(cli.main(['smoke']), 0)
            demo, opts = make.call_args.args
            self.assertEqual(demo, ROOT / 'examples/quick/episode-1.json')
            self.assertEqual((opts['width'], opts['samples'], opts['copies_rooms'], opts['blender']),
                             (360, 4, 1, 'custom'))

    def test_smoke_stops_before_render_if_setup_is_incomplete(self):
        with (patch.object(cli, 'doctor', return_value=1), patch.object(cli, 'make') as make,
              patch.object(cli.sys, 'stdout'), patch.object(cli.sys, 'stderr')):
            self.assertEqual(cli.main(['smoke']), 1)
            make.assert_not_called()


class Movie(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix='film test ')
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)
        self.target = self.work / 'episode.mp4'
        self.target.write_bytes(b'previous')
        self.frames = self.work / 'frames'
        (self.frames / 'shot').mkdir(parents=True)
        self.jobs = [dict(name='shot', count=25)]

    def assemble(self, width=90):
        return film.assemble(self.work, self.frames, self.jobs, 24, self.target, width)

    def test_interrupted_encode_preserves_existing_movie(self):
        def interrupt(cmd, **kwargs):
            Path(cmd[-1]).write_bytes(b'partial')
            raise KeyboardInterrupt
        with patch.object(film.sp, 'run', side_effect=interrupt), self.assertRaises(KeyboardInterrupt):
            self.assemble()
        self.assertEqual(self.target.read_bytes(), b'previous')
        self.assertFalse(list(self.work.glob('.plotreel-*')))

    def test_encoder_error_preserves_existing_movie(self):
        with patch.object(film.sp, 'run', side_effect=subprocess.CalledProcessError(1, 'ffmpeg')):
            with self.assertRaises(film.Stop):
                self.assemble()
        self.assertEqual(self.target.read_bytes(), b'previous')

    def test_encode_verify_and_replace(self):
        from PIL import Image
        from plotreel.sound import captions
        import math, struct, wave
        for i in range(25):
            Image.new('RGB', (90, 160), (15, i * 10, 90)).save(self.frames / 'shot' / f'{i+1:04d}.png')
        captions.write([dict(words=[(0, .7, 'Hello')], offset=0, count=25)], 24,
                       self.work / 'captions.ass', settings.DEFAULTS['captions'])

        def tone(samples):
            with wave.open(str(self.work / 'mix.wav'), 'wb') as f:
                f.setparams((2, 2, 24000, 0, 'NONE', ''))
                f.writeframes(b''.join(struct.pack('<h', int(8000 * math.sin(i * .1))) * 2 for i in range(samples)))

        tone(12000)
        with self.assertRaisesRegex(film.Stop, 'durations differ'):
            self.assemble()
        self.assertEqual(self.target.read_bytes(), b'previous')
        tone(25000)
        report = self.assemble()
        self.assertEqual(report['frames'], 25)
        self.assertLess(report['av_end_difference_ms'], 50)
        with self.assertRaisesRegex(film.Stop, 'expected 26'):
            film.verify(self.target, 26, 24, 90)
        with self.assertRaisesRegex(film.Stop, 'Expected H.264'):
            film.verify(self.target, 25, 24, 180)
        self.assertFalse(list(self.work.glob('.plotreel-*')))

    def test_broken_video_is_rejected(self):
        with self.assertRaisesRegex(film.Stop, 'decode'):
            film.verify(self.target, 25, 24, 90)
