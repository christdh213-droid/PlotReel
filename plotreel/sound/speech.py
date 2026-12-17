"""Offline speech (Kokoro). Whole spoken lines are cached together with the time of every word."""
import os
import re
import shutil
import tempfile
from functools import lru_cache
from difflib import SequenceMatcher
from pathlib import Path
import numpy as np
from ..common import CACHE, digest, read, save
from ..models import MODEL, VOICES

RATE = 24000

def timed_model():
    # Expose the token lengths already used by Kokoro's length regulator.
    import onnx
    cached = CACHE / ("timed-" + digest(MODEL.name, MODEL.stat().st_size) + ".onnx")
    if not cached.is_file():
        model = onnx.load(MODEL)
        source = next(n for n in model.graph.node if n.name == "/encoder/CumSum").input[0]
        model.graph.node.append(onnx.helper.make_node("Identity", [source], ["duration"]))
        model.graph.output.append(onnx.helper.make_tensor_value_info("duration", onnx.TensorProto.INT64, [None]))
        tmp = cached.with_suffix(".tmp")
        onnx.save(model, tmp)
        tmp.replace(cached)
    return str(cached)

def espeak():
    """eSpeak cannot read its data from a folder with accented letters, so then it gets a copy elsewhere."""
    import espeakng_loader
    from kokoro_onnx.config import EspeakConfig
    data = Path(espeakng_loader.get_data_path())
    if not str(data).isascii():
        copies = [Path(tempfile.gettempdir()), Path(os.environ.get("PUBLIC", "/var/tmp")), Path("/var/tmp")]
        place = next((c for c in copies if str(c).isascii() and c.is_dir()), None)
        if place:
            copy = place / "plotreel-espeak" / data.name
            if not copy.is_dir():
                shutil.copytree(data, copy)
            data = copy
    return EspeakConfig(lib_path=espeakng_loader.get_library_path(), data_path=str(data))

def align(words, groups, phonetic, tokenizer):
    """Match contractions, linked words and expanded numerals to measured spans."""
    def clean(p):
        return re.sub(r"[\sˈˌ.,!?:;ː]", "", p)
    reference = [clean(tokenizer.phonemize(w,"en-us")) for w in words]
    phones = [clean(p) for p in phonetic]

    @lru_cache(None)
    def match(i,j):
        if i==len(words) and j==len(groups):
            return 0,[]
        best = (float("inf"),[])
        for a in range(i+1,min(i+4,len(words))+1):
            for b in range(j+1,min(j+6,len(groups))+1):
                expected,actual = "".join(reference[i:a]),"".join(phones[j:b])
                score=(1-SequenceMatcher(None,expected,actual).ratio())*max(len(expected),len(actual))
                cost,tail=match(a,b)
                cost+=score+.46*(a-i+b-j-2)
                if cost<best[0]:
                    best=cost,[(groups[j][0],groups[b-1][1]," ".join(words[i:a]))]+tail
        return best
    aligned=match(0,0)[1]
    if not aligned:
        raise ValueError("Cannot align this sentence. Spell out numbers or abbreviations.")
    return aligned

class LocalVoice:
    def __init__(self):
        self.model = None
        self.signature = digest(MODEL.name, MODEL.stat().st_size, VOICES.stat().st_size, 1)

    def speak(self, text, voice, speed, lang="en-us", sentence_pause=.21, clause_pause=.07):
        folder = CACHE / "speech"
        folder.mkdir(parents=True, exist_ok=True)
        key = digest(self.signature, text, voice, speed, lang, sentence_pause, clause_pause)
        wav, meta = folder / (key+".npy"), folder / (key+".json")
        if meta.exists() and wav.exists():
            return np.load(wav), read(meta)
        if self.model is None:
            from kokoro_onnx import Kokoro
            self.model = Kokoro(timed_model(), str(VOICES), espeak_config=espeak())
        x, rate, phones = self.model.create_timed(text, voice, speed=speed, lang=lang,
                                                 sentence_pause=sentence_pause, clause_pause=clause_pause)
        if not phones or rate != RATE:
            raise ValueError("Expected timed 24 kHz Kokoro speech")
        groups, phonetic = [], []
        gap = True
        for p in phones:
            if p.phoneme.isspace():
                gap = True
            elif p.phoneme not in ".,!?;:—":
                if gap:
                    groups.append([p.start,p.end])
                    phonetic.append("")
                else:
                    groups[-1][1] = p.end
                phonetic[-1]+=p.phoneme
                gap = False
        words = text.split()
        if len(groups) != len(words):
            aligned=align(words,groups,phonetic,self.model.tokenizer)
        else:
            aligned=[(a,b,w) for (a,b),w in zip(groups,words)]
        cues = [[round(float(a),4), round(min(float(b),len(x)/rate),4),w] for a,b,w in aligned]
        np.save(wav, x)
        save(meta, cues)
        return x, cues
