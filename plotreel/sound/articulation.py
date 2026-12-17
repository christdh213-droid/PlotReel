"""Audio-derived jaw, aperture and rounding from the existing dry track."""
import numpy as np
import re

def shapes(entry,fps):
    # Use the exact voiced samples on the video clock. No TTS or time stretching.
    if 'voice' not in entry:
        return [[v,1.,0.] for v in entry['mouth']]
    x=entry['voice'].reshape(entry['count'],-1)
    power=np.sqrt(np.mean(x*x,axis=1))
    spec=np.abs(np.fft.rfft(x*np.hanning(x.shape[1]),axis=1))**2
    hz=np.fft.rfftfreq(x.shape[1],1/(fps*x.shape[1]))
    def band(lo,hi):
        return spec[:,(lo<=hz)&(hz<hi)].sum(axis=1)
    low,mid,high=band(110,850),band(850,2500),band(2500,8500)
    voiced=(low+mid)/(low+mid+high+1e-8)
    roundness=low/(low+mid+1e-8)
    openness=np.clip((power-.009)/max(.065,np.percentile(power,89)),0,1)**.61
    opening=openness*(.18+.82*voiced)
    spread=1.14-.37*roundness
    closed=np.zeros(len(x),bool)
    for start,end,word in entry['words']:
        a=max(0,round(start*fps-entry['offset']))
        b=min(len(x),round(end*fps-entry['offset']))
        w=re.sub('[^a-z]','',word.lower())
        if w[:1] in ('m','p','b'):
            closed[a:min(b,a+max(1,min(2,(b-a)//4)))]=True
        if w[-1:] in ('m','p','b'):
            closed[max(a,b-1):b]=True
        if re.search('oo|ou|ow|^who|^you|^to$',w):
            spread[a:b]*=.75
        if re.search('ee|ea|ie',w):
            spread[a:b]*=1.24
            opening[a:b]*=.73
    def filter_frames(arr):
        return np.convolve(np.pad(arr,1,mode='edge'),[.22,.56,.22],mode='valid')
    opening=filter_frames(opening)
    opening[closed | (power<.002)]=0
    return np.stack([opening,filter_frames(spread),filter_frames(roundness)],axis=1).round(4).tolist()
