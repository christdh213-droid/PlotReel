"""Two-link contact constraints: hands reach things and people without passing through bodies."""
from math import sin,cos,pi,acos,atan2,sqrt,hypot,radians as rad
from mathutils import Vector,Matrix,Quaternion

def mat(o):
    return Matrix.LocRotScale(o.location,o.rotation_euler,o.scale)

def head(r):
    return (mat(r['root'])@mat(r['body'])@mat(r['neck'])@mat(r['head'])).translation

def avoid(p,center,radius,fallback):
    delta=p-center
    if delta.length<radius:
        return center+(delta.normalized() if delta.length>.00001 else fallback)*radius
    return p

def spacing(active):
    # Horizontal head and chest envelopes. Held actors are immovable.
    for k,(a,can_a) in enumerate(active):
        for b,can_b in active[k+1:]:
            if not (can_a or can_b):
                continue
            for A,B,ra,rb in [(head(a),head(b),.734,.734),
                     ((mat(a['root'])@mat(a['body']))@Vector((0,0,.7)),
                      (mat(b['root'])@mat(b['body']))@Vector((0,0,.7)),.54,.54)]:
                delta=A-B
                size=ra*a['root'].scale.z+rb*b['root'].scale.z
                want=sqrt(max(0,size**2-delta.z**2))
                delta.z=0
                if delta.length>=want:
                    continue
                correction=(delta.normalized() if delta.length>.001 else Vector((-1,0,0)))*(want-delta.length)
                if can_a:
                    a['root'].location+=correction*(.5 if can_b else 1)
                if can_b:
                    b['root'].location-=correction*(.5 if can_a else 1)

def embrace_target(r,s,partner,level,blend):
    # Reach out first. Draw the elbows in only once the partner is close.
    frame=mat(r['root'])@mat(r['body'])
    size=r['root'].scale.z
    shoulder=frame@r['arms'][s][0].location
    right=frame.to_3x3()@Vector((s,0,0))
    side=Vector((right.x,right.y,0)).normalized()
    front=Vector((side.y*s,-side.x*s,0))
    other=mat(partner['root'])@mat(partner['body'])
    center=other@Vector((0,0,1.2))
    diff=center-shoulder
    upper=level=='upper'
    along=min((1.32 if upper else 1.36)*size,diff.dot(front))
    side_gap=(1.88 if upper else 1.016)*partner['root'].scale.z
    reach=shoulder+front*along+side*(side_gap+diff.dot(side))
    reach.z=shoulder.z+(.318 if upper else -.91)*size
    ready=shoulder+front*(.88 if upper else .48)*size+side*(.78 if upper else .43)*size
    ready.z=shoulder.z+(-.18 if upper else -1.29)*size
    return ready.lerp(reach,blend)

def place_hand(r,s,goal,alpha,others,pole=None):
    """Keep the bone lengths. Use a stable outward elbow plane and
    quaternion FK/IK blending so reaching and releasing never flip the wrist."""
    if alpha<=0:
        return
    arm,fore,wrist=r['arms'][s]
    frame=mat(r['root'])@mat(r['body'])
    inv=frame.inverted()
    start=arm.location.copy()
    side=Vector((s,0,0))
    end=inv@goal
    scale=r['root'].scale.z
    spheres=[]
    for other in others:
        ratio=other['root'].scale.z/scale
        center=inv@head(other)
        spheres.append((center,.65*ratio+.333))
        if other is not r:
            torso=inv@mat(other['root'])@mat(other['body'])
            for z in (.38,.94):
                spheres.append((torso@Vector((0,0,z)),.49*ratio+.285))
    for _ in range(3):
        for center,radius in spheres:
            end=avoid(end,center,radius,side)
        diff=end-start
        if diff.length>1.475:
            end=start+diff.normalized()*1.475
    v=end-start
    if v.length<.001:
        return
    axis=v.normalized()
    d=v.length
    a=.738
    direction=Vector(pole or (s*.93,.34,-.65))
    normal=direction-axis*direction.dot(axis)
    if normal.length<.001:
        normal=axis.orthogonal()
    normal.normalize()
    # Adjust elbow around the shoulder-to-hand axis, leaving the grip unchanged.
    middle=(start+end)*.5
    radius=sqrt(max(.00001,a*a-.25*d*d))
    for _ in range(3):
        elbow=middle+normal*radius
        for center,clearance in spheres:
            elbow=avoid(elbow,center,clearance,side)
        bend=elbow-middle
        bend-=axis*axis.dot(bend)
        if bend.length>.0001:
            normal=bend.normalized()
    first=(axis*(d*.5)+normal*radius).normalized()
    second=(axis*(d*.5)-normal*radius).normalized()
    z=-first
    y=-(second-first*first.dot(second)).normalized()
    solution=Matrix((y.cross(z),y,z)).transposed().to_quaternion()
    arm.rotation_euler=arm.rotation_euler.to_quaternion().slerp(solution,alpha).to_euler()
    fore.rotation_euler.x+=( -first.angle(second)-fore.rotation_euler.x)*alpha
    wrist.rotation_euler.y=rad(5*s)*alpha

def bounds(node,center,half):
    basis=node.to_3x3()
    return (node@Vector(center),[v.normalized() for v in basis.col],
            [v.length*h for v,h in zip(basis.col,half)])

def arm_boxes(r,s):
    base=mat(r['root'])@mat(r['body'])
    arm,elbow,hand=r['arms'][s]
    upper=base@mat(arm)
    fore=upper@mat(elbow)
    yield bounds(upper,(0,0,-.34),(.23,.25,.5))
    yield bounds(fore,(0,0,-.24),(.21,.23,.34))
    yield bounds(fore@mat(hand),(0,0,0),(.21,.23,.21))

def body_boxes(r):
    trunk=mat(r['root'])@mat(r['body'])
    yield bounds(trunk@mat(r['neck'])@mat(r['head']),(0,0,0),(.64,.6,.62))
    yield bounds(trunk,(0,0,.704),(r['half']-.2,.38,.767))
    for side in (-1,1):
        yield from arm_boxes(r,side)

def overlaps(a,b):
    # Separating axes for the two rotated blocks, including edge-edge axes.
    p,A,ah=a
    q,B,bh=b
    d=q-p
    if d.length_squared>6:
        return False
    for n in A+B+[x.cross(y) for x in A for y in B]:
        if n.length_squared<1e-9:
            continue
        width=sum(h*abs(v.dot(n)) for h,v in zip(ah,A))+sum(h*abs(v.dot(n)) for h,v in zip(bh,B))
        if abs(d.dot(n))>width:
            return False
    return True

def protected_reach(r,s,goal,alpha,others,pole,partner):
    # Search only along the intended gesture. Stay on the approach side of
    # contact rather than letting a hand cross through to a second solution.
    boxes=list(body_boxes(partner))
    nodes=r['arms'][s]
    home=[obj.rotation_euler.copy() for obj in nodes]
    def apply(f):
        for obj,rot in zip(nodes,home):
            obj.rotation_euler=rot
        place_hand(r,s,goal,f,others,pole)
        return any(overlaps(a,b) for a in arm_boxes(r,s) for b in boxes)
    if apply(0):
        # The starting marks already conflict. Leave this to the staging audit.
        apply(alpha)
        return
    low=0
    for k in range(1,9):
        high=k/8
        if apply(high):
            for _ in range(8):
                mid=(low+high)*.5
                if apply(mid):
                    high=mid
                else:
                    low=mid
            break
        low=high
    apply(low*alpha)
