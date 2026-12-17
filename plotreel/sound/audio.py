"""Effects and music, made from sine waves and noise, so the project ships no recordings."""
import numpy as np

RATE = 24000
# Music per mood: bass notes in Hz (2.5 s each), the notes picked on top as ratios, picking distance in seconds, loudness.
MOODS = {
    'calm': ([130.813, 174.614, 146.832, 195.998], [2, 2.5198, 2.9966, 4], .60, .85),
    'tense': ([110.0, 116.541, 110.0, 103.826], [2, 2.1189, 2.9966], .34, 1.0),
    'playful': ([130.813, 164.814, 174.614, 195.998], [2, 2.5198, 2.9966, 4, 5.0397], .28, .80),
    'sad': ([146.832, 116.541, 130.813, 110.0], [2, 2.3784, 2.9966], .80, .90),
    'wonder': ([146.832, 220.0, 123.471, 195.998], [2, 2.9966, 4, 5.0397, 5.9932], .42, .90),
}


def envelope(x, attack, decay):
    return (1-np.exp(-x/attack))*np.exp(-decay*x)

def osc(t, hz):
    return np.sin(2*np.pi*t*hz)

def foley(kind, rng):
    length=dict(knock=.48,feet=.22,creak=1.18,pop=.28,bass=1.95,rise=1.2,chime=2.15,
                tick=.05,ding=1.3,clunk=.5,whoosh=.6,smack=.5,boom=2.6,crash=1.5,clink=.55,hush=.9)[kind]
    t=np.arange(int(RATE*length))/RATE
    noise=rng.standard_normal(t.shape)
    if kind=='knock':
        strike=.36*noise*envelope(t,.00018,192)
        resonances=sum(osc(t,hz*rng.uniform(.97,1.03))*amp*envelope(t,.0006,decay)
                       for hz,amp,decay in [(113,.78,36),(202,.51,25),(481,.58,51),(735,.38,72),(1289,.21,86)])
        dry=strike+resonances
        return dry+.17*np.roll(dry,777)+.09*np.roll(dry,1819)
    if kind=='feet':
        return (.32*osc(t,93)+.16*noise+.093*osc(t,220))*envelope(t,.004,29)
    if kind=='creak':
        a=340*t+23*np.sin(6*t)+.32*np.sin(53*t)
        return (.087*np.sin(a*2*np.pi)+.07*np.sin(a*4*np.pi)+.055*noise)*np.sin(t*np.pi/length)**2
    if kind=='pop':
        return .55*osc(t,661-1567*t)*envelope(t,.006,19)
    if kind=='bass':
        return (.71*osc(t,57+10*np.exp(-t*5))+.38*osc(t,98)+.12*noise*np.exp(-12*t))*envelope(t,.019,2.7)
    if kind=='tick':
        return (.5*noise*envelope(t,.0003,420)+.6*osc(t,2350)*envelope(t,.0004,190))
    if kind=='ding':
        return sum(osc(t,f)*a*envelope(t,.002,d) for f,a,d in [(1318.5,.42,4),(2637,.2,6),(3951,.1,9)])
    if kind=='clunk':
        return (.7*osc(t,118-60*t)+.35*osc(t,372))*envelope(t,.001,17)+.4*noise*envelope(t,.0004,120)
    if kind=='whoosh':
        air=np.convolve(noise,np.hanning(31)/9,'same')
        return .9*air*np.sin(np.pi*(t/length)**1.7)**2
    if kind=='smack':
        thud=osc(t,128*np.exp(-t*9)+44)*envelope(t,.0012,13)
        return 1.0*thud+.62*np.convolve(noise,np.hanning(9)/4,'same')*envelope(t,.0003,52)
    if kind=='boom':
        low=np.sin(2*np.pi*np.cumsum(34+74*np.exp(-t*7))/RATE)*envelope(t,.002,2.1)
        roll=np.convolve(noise,np.hanning(161)/34,'same')*envelope(t,.01,2.6)
        crack=np.convolve(noise,np.hanning(7)/3,'same')*envelope(t,.0002,34)
        return 1.25*low+.85*roll+.9*crack
    if kind=='crash':
        ring=sum(osc(t,f*rng.uniform(.97,1.03))*a*envelope(t,.0006,d) for f,a,d in [(311,.3,9),(523,.24,8),(911,.2,10),(1490,.14,12),(2380,.1,15)])
        grit=np.convolve(noise,np.hanning(5)/2.2,'same')*(envelope(t,.0005,9)+.35*np.exp(-((t-.21)/.05)**2))
        return ring+.55*grit+.8*osc(t,71)*envelope(t,.001,9)
    if kind=='clink':
        return sum(osc(t,f)*a*envelope(t,.0006,d) for f,a,d in [(1730,.3,15),(2890,.22,19),(4410,.12,26)])+.1*noise*envelope(t,.0003,160)
    if kind=='hush':
        # Air pulled in before a blow: rises and stops dead.
        air=np.convolve(noise,np.hanning(61)/13,'same')
        return .8*air*(t/length)**2.6*(t<length-.004)
    if kind=='rise':
        wind=np.convolve(noise,np.hanning(43)/17,'same')
        return (.05*osc(t,196+53*t)+.034*osc(t,784+224*t)+.69*wind)*np.sin(np.pi*t/length)**2
    return sum(osc(t,f)*envelope(t,.019,3+i) for i,f in enumerate([783.99,1174.66,1567.98,1974]))*.19

def music(track, start, seconds, mood, rng):
    """A soft pad with plucked notes over it."""
    if mood == 'none' or seconds <= 0:
        return
    roots, ratios, step, loud = MOODS[mood]
    part = np.zeros((round(seconds * RATE), 2), 'f')
    long = np.arange(4 * RATE) / RATE
    for i, at in enumerate(np.arange(0, seconds, 2.5)):
        f = roots[i % len(roots)]
        pad = osc(long, f / 2) + .5 * osc(long, f) + .18 * osc(long, f * (2.3784 if mood in ('tense', 'sad') else 2.5198)) + .16 * osc(long, f * 1.4983)
        add(part, at, .034 * loud * pad * envelope(long, .31, .75), .5)
        for j, beat in enumerate(np.arange(0, 2.5 - .01, step)):
            if rng.random() < .22:
                continue
            h = f * ratios[(j * (3 if mood == 'playful' else 1) + i) % len(ratios)]
            note = (osc(long, h) + .33 * osc(long, h * 2.005) + .14 * osc(long, h * 3.01)) * envelope(long, .008, 3.6)
            add(part, at + beat, .026 * loud * note, .3 + .4 * rng.random())
    t = np.arange(len(part)) / RATE
    part *= np.clip(np.minimum((t + .05) / .4, (seconds - t) / .8), 0, 1)[:, None]
    a = round(start * RATE)
    n = min(len(part), len(track) - a)
    track[a:a + n] += part[:n]


def add(track,start,mono,pan=.5):
    index=round(start*RATE)
    n=min(len(mono),len(track)-index)
    if n>0:
        track[index:index+n]+=mono[:n,None]*np.sqrt([1-pan,pan])
