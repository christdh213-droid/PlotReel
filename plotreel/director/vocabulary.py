"""Everything a story may say, as data. Adding a place, prop or action means adding an entry, not writing a scene.

Places live in plotreel/places/*.json. The story format itself (a JSON Schema built from these tables) is in story.py.
"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
PLACES = {p.stem: json.loads(p.read_text('utf8')) for p in sorted((HERE / 'places').glob('*.json'))}
LIGHTS = {'day': 'daylight', 'evening': 'low orange sun', 'night': 'night, lamps on', 'dark': 'almost no light', 'alarm': 'pulsing red emergency light'}
EFFECTS = {'lights_out': 'the light dies and stays off for the rest of the scene', 'flicker': 'the light flickers', 'flash': 'a burst of light', 'shake': 'the camera shakes'}
MUSIC = ('calm', 'tense', 'playful', 'sad', 'wonder', 'none')

# kind: 'small' things are held; 'ground' things stand on the floor. top: where a camera aims. grip: offset from the hand. half: from its middle down to the table.
THINGS = {
    'note': dict(kind='small', half=0.5, grip=(0, -.34, .42), top=.2, size=1.0, text=True, color='F8F1DE'),
    'letter': dict(kind='small', half=0.475, grip=(0, -.34, .40), top=.2, size=1.0, text=True, color='EBDCB8'),
    'phone': dict(kind='small', half=0.72, grip=(0, -.34, .52), top=.3, size=.85, text=True, color='CFE6F2'),
    'ticket': dict(kind='small', half=0.36, grip=(0, -.32, .34), top=.2, size=1.0, text=True, color='F8EBC8'),
    'photo': dict(kind='small', half=0.62, grip=(0, -.34, .74), top=.3, size=1.0, text=True, color='9FC3D8'),
    'book': dict(kind='small', half=0.66, grip=(0, -.38, .46), top=.3, size=.95, text=True, color='6A3F58'),
    'key': dict(kind='small', half=0.55, grip=(0, -.14, .36), top=.2, size=.95, text=False, color='E3B23C'),
    'parcel': dict(kind='small', half=0.475, grip=(0, -.50, .32), top=.3, size=.85, text=True, color='C79A63'),
    'bag': dict(kind='small', half=0.95, grip=(0, -.10, -.32), top=.2, size=.95, text=True, color='7A5A3E'),
    'cup': dict(kind='small', half=0.36, grip=(0, -.22, .16), top=.2, size=.9, text=False, color='C8714E'),
    'coin': dict(kind='small', half=0.3, grip=(0, -.14, .30), top=.2, size=.9, text=True, color='E3B23C'),
    'watch': dict(kind='small', half=0.43, grip=(0, -.16, .34), top=.2, size=.9, text=False, color='D9A93C'),
    'torch': dict(kind='small', half=0.16, grip=(0, -.40, .06), top=.1, size=.9, text=False, color='4A4F5C'),
    'orb': dict(kind='small', half=0.36, grip=(0, -.20, .46), top=.3, size=.9, text=False, color='7FE0D0'),
    'dog': dict(kind='ground', top=1.3, color='D9B48A', text=False), 'crate': dict(kind='ground', top=1.0, color='B27B4C', text=True),
    'suitcase': dict(kind='ground', top=1.1, color='8E4A3A', text=True), 'machine': dict(kind='ground', top=2.5, color='5F8C8A', text=True),
    'sign': dict(kind='ground', top=2.7, color='F4E6C0', text=True), 'door': dict(kind='ground', top=3.4, color='A5402F', text=True),
    'mirror': dict(kind='ground', top=3.2, color='8A6A3A', text=False),
}
FEELINGS = {'calm': 'neutral', 'happy': 'happy', 'excited': 'excited', 'proud': 'proud', 'smug': 'smug', 'curious': 'curious', 'confused': 'confused',
            'suspicious': 'suspicious', 'worried': 'fear', 'scared': 'terrified', 'shocked': 'shocked', 'sad': 'sad', 'touched': 'sad_smile', 'warm': 'warm',
            'angry': 'angry', 'furious': 'furious', 'stern': 'stern', 'tired': 'weary', 'determined': 'determined', 'laughing': 'laugh', 'relieved': 'relief',
            'blank': 'silent', 'sly': 'mischief'}


def A(kind, start=.04, end=.96, **kw):
    return dict(kind=kind, start=start, end=end, **kw)


# means: shown to the writer. feel: default feeling. moves: acting. back / backfeel: how the other person answers.
# needs: 'person', 'small' or 'thing' must be named. shots: camera ideas, best first.
VERBS = {
    'talks':      dict(means='speaks calmly', feel='calm', moves=[A('talk')], back=[A('nod', .5, .72)], shots=['two', 'over', 'close']),
    'asks':       dict(means='asks something', feel='curious', moves=[A('talk', .04, .7), A('shrug', .72, 1, amount=.5)], backfeel='curious', shots=['over', 'two', 'close']),
    'explains':   dict(means='explains with both hands', feel='calm', moves=[A('explain')], back=[A('nod', .55, .8)], shots=['two', 'close', 'over']),
    'argues':     dict(means='argues, leaning in', feel='angry', moves=[A('explain', .02, .98, rate=1.35)], lean=7, back=[A('cross', .1, 1)], backfeel='stern', shots=['two', 'close', 'over']),
    'accuses':    dict(means='points at someone', feel='suspicious', moves=[A('point', .12, .8)], lean=6, back=[A('flinch', .22, .7, amount=.5)], backfeel='shocked', shots=['two', 'over', 'close'], needs='person'),
    'denies':     dict(means='shakes head, throws hands', feel='stern', moves=[A('shake', .05, .55), A('throw_hands', .5, .98, amount=.6)], backfeel='suspicious', shots=['close', 'over', 'two']),
    'shrugs':     dict(means='shrugs', feel='confused', moves=[A('shrug', .1, .9)], shots=['close', 'two']),
    'refuses':    dict(means='crosses arms and shakes head', feel='stern', moves=[A('cross', .04, 1), A('shake', .25, .75)], backfeel='sad', shots=['two', 'close']),
    'begs':       dict(means='pleads with both hands', feel='worried', moves=[A('plead', .04, 1)], lean=8, backfeel='stern', shots=['over', 'two', 'close']),
    'whispers':   dict(means='leans in and speaks quietly', feel='suspicious', moves=[A('talk', .05, .95, amount=.5)], lean=10, back=[A('nod', .6, .8, amount=.5)], backfeel='curious', shots=['close', 'two', 'over']),
    'confesses':  dict(means='admits something, hands folded', feel='sad', moves=[A('clasp', .05, 1)], look=(8, 0, 0), backfeel='shocked', shots=['close', 'two', 'over']),
    'nods':       dict(means='nods', feel='determined', moves=[A('nod', .12, .7)], shots=['close', 'two']),
    'thinks':     dict(means='thinks alone, hand on chin', feel='suspicious', moves=[A('think', .08, 1)], inward=True, shots=['close', 'two']),
    'realises':   dict(means='understands something, hand drops from chin', feel='shocked', moves=[A('think', 0, .4), A('gasp', .46, .95, amount=.7)], inward=True, shots=['close', 'two'], sound='bass', turnat=.42),
    'stares':     dict(means='stands still and stares', feel='blank', moves=[A('idle', 0, 1, amount=.1)], shots=['close', 'over', 'two']),
    'discovers':  dict(means='is startled by a thing or person', feel='shocked', moves=[A('startle', .18, .95, amount=.7)], back=[A('react', .34, .95, amount=.5)], backfeel='shocked', shots=['two', 'close'], sound='pop'),
    'looks':      dict(means='looks at a thing or person', feel='curious', moves=[A('idle', .0, 1, amount=.2)], shots=['over', 'close', 'two']),
    'searches':   dict(means='looks around', feel='confused', moves=[A('look_around', .04, .98)], shots=['two', 'low', 'close']),
    'hides':      dict(means='crouches out of sight', feel='worried', moves=[A('crouch', 0, 1), A('look_around', .2, .95, amount=.5)], shots=['two', 'close'], sound='hush'),
    'sneaks':     dict(means='tiptoes across', feel='suspicious', moves=[A('sneak', 0, 1)], travel='across', shots=['wide', 'low'], sound='tick'),
    'panics':     dict(means='gasps and trembles', feel='scared', moves=[A('gasp', .05, .6), A('tremble', .3, 1)], back=[A('react', .2, .9, amount=.5)], backfeel='worried', shots=['close', 'two'], sound='bass'),
    'recoils':    dict(means='steps back in fear', feel='scared', moves=[A('flinch', .1, .9)], travel='back', backfeel='stern', shots=['two', 'close'], sound='bass'),
    'laughs':     dict(means='laughs', feel='laughing', moves=[A('laugh', .04, 1)], back=[A('laugh', .3, 1, amount=.7)], backfeel='laughing', shots=['two', 'close']),
    'celebrates': dict(means='cheers', feel='excited', moves=[A('cheer', .05, 1)], back=[A('clap', .15, 1)], backfeel='happy', shots=['low', 'two', 'wide'], sound='chime'),
    'cries':      dict(means='cries into a hand', feel='sad', moves=[A('cry', .04, 1), A('facepalm', .1, .9, amount=.8)], backfeel='sad', shots=['close', 'two']),
    'remembers':  dict(means='goes quiet, hands folded', feel='touched', moves=[A('clasp', .06, 1)], look=(6, 0, 0), inward=True, backfeel='touched', shots=['close', 'over']),
    'waits':      dict(means='stands and waits', feel='calm', moves=[A('idle', 0, 1)], back=[A('idle', 0, 1)], shots=['wide', 'two', 'close']),
    'works':      dict(means='is busy with the hands', feel='calm', moves=[A('tidy', .0, 1), A('nod', .5, .7, amount=.4)], inward=True, shots=['two', 'wide', 'close']),
    'waves':      dict(means='waves', feel='happy', moves=[A('wave', .08, .85)], back=[A('wave', .4, .95, amount=.8)], backfeel='happy', shots=['two', 'close']),
    'calls':      dict(means='talks on the phone', feel='worried', moves=[A('phone', .02, 1)], inward=True, shots=['close', 'two']),
    'sits':       dict(means='sits down', feel='calm', moves=[], sit=True, shots=['two', 'wide', 'close']),
    'stands_up':  dict(means='gets up from a seat', feel='determined', moves=[], rise=True, shots=['two', 'wide']),
    'kneels':     dict(means='kneels down', feel='warm', moves=[A('kneel', .1, 1)], shots=['two', 'low', 'close']),
    'arrives':    dict(means='walks in', feel='calm', moves=[], travel='in', backfeel='curious', shots=['wide', 'two'], sound='feet'),
    'leaves':     dict(means='walks out', feel='sad', moves=[], travel='out', backfeel='sad', shots=['wide', 'two'], sound='feet'),
    'runs':       dict(means='runs away', feel='scared', moves=[], travel='run', back=[A('react', .1, .8, amount=.6)], backfeel='shocked', shots=['wide', 'low'], sound='whoosh'),
    'vanishes':   dict(means='disappears in an instant', feel='calm', moves=[A('idle', 0, 1, amount=.1)], gone=True, back=[A('startle', .55, 1, amount=.8)], backfeel='shocked', shots=['two', 'wide'], sound='whoosh'),
    'appears':    dict(means='is suddenly there', feel='blank', moves=[A('idle', 0, 1, amount=.1)], pops=True, back=[A('startle', .32, 1, amount=.8)], backfeel='shocked', shots=['two', 'wide'], sound='bass'),
    'gives':      dict(means='hands a small thing over', feel='warm', moves=[], give=True, backfeel='touched', shots=['two', 'over'], needs='gift'),
    'shows':      dict(means='holds a small thing up; its text is shown large', feel='proud', moves=[], show=True, back=[A('react', .3, .9, amount=.4)], backfeel='curious', shots=['two', 'close'], needs='small'),
    'reads':      dict(means='reads a small thing; its text is shown large', feel='curious', moves=[], show=True, read=True, backfeel='curious', shots=['close', 'two'], needs='small'),
    'takes':      dict(means='picks a small thing up and keeps it', feel='determined', moves=[], take=True, backfeel='suspicious', shots=['two', 'close'], needs='small'),
    'touches':    dict(means='reaches out to a thing standing there', feel='curious', moves=[], touch=True, backfeel='worried', shots=['two', 'wide'], needs='thing', sound='tick'),
}
SHOTS = {'wide': 'whole place', 'two': 'both people', 'over': 'over a shoulder', 'close': 'face', 'low': 'from below, powerful', 'high': 'from above, small and watched', 'detail': 'the thing itself'}
BUILDS = {'a': 'broader', 'b': 'slimmer'}
HEIGHTS = {'small': .80, 'child': .90, 'teen': 1.02, 'adult': 1.18, 'tall': 1.28}
HAIR = ('short', 'spiky', 'curly', 'bob', 'long', 'bun', 'ponytail', 'buzz', 'bald')
OUTFITS = ('sweater', 'hoodie', 'shirt', 'coat', 'suit', 'uniform', 'apron', 'dress')
WEAR = ('glasses', 'cap', 'beanie', 'backpack', 'scarf', 'headphones', 'bow')
CROWD = ('student', 'clerk', 'runner', 'baker', 'elder', 'artist', 'courier', 'winter', 'kid', 'kid2', 'gran', 'guard')
VOICES = {'af_heart': 'warm woman', 'af_bella': 'lively young woman', 'af_nicole': 'soft whispering woman', 'af_sarah': 'clear woman', 'af_sky': 'light young woman',
          'am_adam': 'deep man', 'am_michael': 'steady man', 'am_puck': 'playful young man', 'am_fenrir': 'intense man',
          'bf_emma': 'British woman', 'bf_isabella': 'British young woman', 'bm_george': 'British older man', 'bm_lewis': 'British deep man'}
