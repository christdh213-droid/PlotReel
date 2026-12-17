"""One way to ask any AI for JSON. Every answer is kept in the project's ai folder, so a run can stop and continue.

ollama   a model on this computer (default, free, private)
openai   any server with an OpenAI-compatible /chat/completions address; the key is read from an environment variable
handoff  no connection at all: plotreel writes the question to a file, you paste it into any assistant and save the answer
"""
import json, os, re, urllib.error, urllib.request
from pathlib import Path
from ..common import digest
from ..director.story import broken
from ..film import Stop

SYSTEM = 'You are a working screenwriter and story editor for short animated films. Answer with one JSON object that follows the given schema, and nothing else.'


class AI:
    def __init__(self, opts, folder, log=print):
        self.o, self.folder, self.log, self.n = opts, Path(folder), log, 0
        self.folder.mkdir(parents=True, exist_ok=True)

    def ask(self, stage, prompt, schema, check=None, warm=.8):
        """Answer as a dictionary that fits the schema and passes check(answer) -> list of problems."""
        self.n += 1
        name = f'{self.n:02d}-{stage}-{digest(prompt, schema)[:6]}'
        kept, problems, answer = self.folder / f'{name}.json', [], None
        if kept.is_file():
            answer = self.parse(kept.read_text('utf8'))
            problems = self.faults(answer, schema, check)
            if not problems:
                self.log(f'  {stage}: kept from last time')
                return answer
        if self.o['provider'] == 'handoff':
            return self.by_hand(name, stage, prompt, schema, problems)
        for attempt in range(4):
            more = ''
            if problems:
                more = '\n\nYour last answer:\n' + json.dumps(answer, ensure_ascii=False)[:24000] + '\n\nIt cannot be used yet. Fix every point and send the whole JSON again:\n- ' + '\n- '.join(problems[:25])
            self.log(f'  {stage}: ' + ('asking' if not attempt else f'correcting {len(problems)} point(s)'))
            answer = self.parse(self.send(prompt + more, schema, warm if not attempt else .4))
            problems = self.faults(answer, schema, check)
            if not problems:
                kept.write_text(json.dumps(answer, indent=1, ensure_ascii=False), 'utf8')
                return answer
        raise Stop(f'The model could not produce a usable "{stage}" after 4 tries. A larger model usually helps. Last problems:\n  - ' + '\n  - '.join(problems[:12]))

    @staticmethod
    def faults(answer, schema, check):
        if answer is None:
            return ['The answer is not valid JSON.']
        return broken(answer, schema) or (check(answer) if check else [])

    @staticmethod
    def parse(raw):
        raw = re.sub(r'<think>.*?</think>', '', raw, flags=re.S)
        a, b = raw.find('{'), raw.rfind('}')
        try:
            return json.loads(raw[a:b + 1])
        except json.JSONDecodeError:
            return None

    def by_hand(self, name, stage, prompt, schema, problems):
        ask, kept = self.folder / f'{name}.prompt.md', self.folder / f'{name}.json'
        ask.write_text(f'{SYSTEM}\n\n{prompt}\n\nJSON Schema of the answer:\n{json.dumps(schema)}\n', 'utf8')
        bad = '\nThe answer there now has these problems:\n  - ' + '\n  - '.join(problems[:25]) if problems else ''
        raise Stop(f'Next question ({stage}): {ask}\nGive it to any assistant, save the JSON answer as {kept.name} in the same folder, then run the command again.{bad}')

    def send(self, prompt, schema, warm):
        talk = [{'role': 'system', 'content': SYSTEM}, {'role': 'user', 'content': prompt}]
        if self.o['provider'] == 'ollama':
            url = (self.o['url'] or 'http://localhost:11434').rstrip('/')
            data = self.post(url + '/api/chat', dict(model=self.o['model'], messages=talk, stream=False, format=schema, options=dict(temperature=warm, num_ctx=24576)), {})
            return data['message']['content']
        if self.o['provider'] == 'openai':
            url = (self.o['url'] or 'https://api.openai.com/v1').rstrip('/')
            key = os.environ.get(self.o['key_env'], '')
            head = {'Authorization': 'Bearer ' + key} if key else {}
            body = dict(model=self.o['model'], messages=talk, temperature=warm)
            note = dict(talk[1], content=prompt + '\n\nJSON Schema of the answer:\n' + json.dumps(schema))
            try:
                data = self.post(url + '/chat/completions', dict(body, response_format=dict(type='json_schema', json_schema=dict(name='answer', schema=schema))), head)
            except Refused:                                        # servers without schema support still get it in words
                data = self.post(url + '/chat/completions', dict(body, messages=[talk[0], note]), head)
            return data['choices'][0]['message']['content']
        raise Stop(f'Unknown provider "{self.o["provider"]}". Use ollama, openai or handoff.')

    def post(self, url, body, head):
        req = urllib.request.Request(url, json.dumps(body).encode(), {'Content-Type': 'application/json', **head})
        try:
            with urllib.request.urlopen(req, timeout=1800) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            why = e.read().decode('utf8', 'replace')[:400]
            if e.code == 404 and self.o['provider'] == 'ollama':
                raise Stop(f'Ollama does not have the model {self.o["model"]}. Get it once with: ollama pull {self.o["model"]}')
            if e.code in (400, 422) and 'response_format' in body:
                raise Refused(why)
            raise Stop(f'The AI server answered {e.code}: {why}')
        except (urllib.error.URLError, TimeoutError) as e:
            raise Stop(f'No answer from {url} ({e}). Start the server, or choose another provider in plotreel.json.')


class Refused(Exception):
    pass
