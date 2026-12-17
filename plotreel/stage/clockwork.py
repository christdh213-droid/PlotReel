"""Normalized time for physical animation, independent of the moving camera."""
def smooth(x):
    x=max(0,min(1,x))
    return x*x*(3-2*x)

def glide(v,u):
    """Linear (constant-speed) interpolation for position tracks of walkers marked "glide"."""
    if not isinstance(v,list) or not isinstance(v[0],list):
        return v
    if u<=v[0][0]:
        return v[0][1]
    for (a,x),(b,y) in zip(v,v[1:]):
        if u<=b:
            f=(u-a)/(b-a) if b>a else 1
            return [p+(q-p)*f for p,q in zip(x,y)]
    return v[-1][1]

def sample(v,u,table=None):
    def expand(value):
        return table[value] if table else value
    if not isinstance(v,list) or not isinstance(v[0],list):
        return expand(v)
    if u<=v[0][0]:
        return expand(v[0][1])
    for (a,x),(b,y) in zip(v,v[1:]):
        if u<=b:
            f=smooth((u-a)/(b-a))
            x,y=expand(x),expand(y)
            if isinstance(x,(list,tuple)):
                return [p+(q-p)*f for p,q in zip(x,y)]
            return x+(y-x)*f
    return expand(v[-1][1])

def world_time(stage,u):
    # Integrated time has no discontinuity on restart.
    elapsed=cursor=0.
    for a,b,speed in stage.get('time',[]):
        if u<=a:
            break
        elapsed+=a-cursor+(min(u,b)-a)*speed
        if u<=b:
            return elapsed
        cursor=b
    return elapsed+(u-cursor)

def local_time(stage,spec,i,job,delay=0):
    frame=max(0,i-round(delay*job['fps']))
    span=max(1,job['count']-1)
    u=frame/span
    if not spec.get('free'):
        u=world_time(stage,u)
    return u,u*span/job['fps']

def visible(spec,u):
    a,b=spec.get('visible',[0,1])
    return a<=u<=b
