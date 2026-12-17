"""Footstep planner for the city and hall maps. Pure Python, no Blender, so it can be unit tested.

Each foot is either planted at a fixed WORLD position or swinging between two plants, so feet cannot
slide: the body moves over them. Stateless for the renderer: plan() looks at the whole shot once and
Plan.at(frame) answers for any (fractional) frame, in any order.

Conventions: positions in world units; `size` is the rig's root scale; lengths below are avatar units
(unscaled). Yaw in degrees, a character at yaw a faces (sin a, -cos a).

Keyed paths are used exactly. Constant-speed paths (linear=True) get a 0.15 s round-off at every corner and
stop, so a body settles up to 4 frames after its mark: hold a mark for at least 10 frames before a prop contact.
One gait per travel interval: to go from a walk to a run, stop, cut, or use two shots.
"""
from math import sin, cos, pi, sqrt, hypot, radians, floor

HIP = 1.718             # hip joint height
LEG = 1.552             # thigh + shin
ANKLE = .166            # ankle height of a flat foot
LATERAL = .354          # hip half width

# beta: half the stance, in steps (walk > .5 = double support, run < .5 = flight)
# height: swing clearance. toe / heel: degrees of heel lift at push-off and toe lift at landing.
STYLES = {
    'walk':  dict(beta=.56, height=.17, toe=20, heel=-11, kick=0,  width=.86, base=.60, gain=.17, lo=.50, hi=1.34),
    'sneak': dict(beta=.60, height=.36, toe=24, heel=10,  kick=0,  width=.92, base=.50, gain=.16, lo=.44, hi=.95),
    'run':   dict(beta=.31, height=.50, toe=34, heel=-8,  kick=52, width=.70, base=.95, gain=.16, lo=1.10, hi=2.45),
}
STYLES['sprint'] = dict(STYLES['run'], height=.60, toe=40, kick=62, base=1.05)


def ease(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def lerp(a, b, f):
    return a + (b - a) * f


def _smooth(track, radius, lead, tail):
    """Box filter. Ends continue at their own velocity when the body is already moving there."""
    n = len(track)

    def get(i):
        if i < 0:
            d = [(b - a) for a, b in zip(track[0], track[1])] if lead and n > 1 else [0] * len(track[0])
            return [v + i * k for v, k in zip(track[0], d)]
        if i >= n:
            d = [(b - a) for a, b in zip(track[-2], track[-1])] if tail and n > 1 else [0] * len(track[0])
            return [v + (i - n + 1) * k for v, k in zip(track[-1], d)]
        return track[i]
    out = []
    for i in range(n):
        acc = [0.0] * len(track[0])
        for j in range(-radius, radius + 1):
            for k, v in enumerate(get(i + j)):
                acc[k] += v
        out.append([v / (2 * radius + 1) for v in acc])
    return out


class Walk:
    """One continuous travel interval."""

    def __init__(self, plan, a, b, lead, tail, style, phase, start):
        self.plan, self.a, self.b, self.lead, self.tail = plan, a, b, lead, tail
        self.style = s = STYLES[style]
        self.name = style
        self.d0, self.d1 = plan.dist[a if lead else start], plan.dist[b]     # start: where the feet last stood
        length = self.d1 - self.d0
        self.speed = length / max(1e-6, (b - a) / plan.fps)
        stride = max(s['lo'], min(s['hi'], s['base'] + s['gain'] * self.speed))
        self.parity = 0 if sin(phase * 7.3) > 0 else 1
        if not lead and not tail:
            self.n = max(1, round(length / stride))
            stride, base = length / self.n, 0.0
        elif not lead:
            self.n, base = None, 0.0
        elif not tail:
            self.n = max(1, floor(length / stride))
            base = length - self.n * stride
        else:
            self.n, base = None, (phase * .37 % 1) * stride
        self.stride, self.base = stride, base

    def phi(self, frame):
        return (self.plan.travel(frame) - self.d0 - self.base) / self.stride

    def _mark(self, k):
        d = self.base + k * self.stride
        if not self.lead:
            d = max(0.0, d)
        if self.n is not None:
            d = min(self.d1 - self.d0, d)
        return self.d0 + d

    def _window(self, k):
        beta = self.style['beta']
        up, down = k - 2 + beta, k - beta
        if not self.lead:
            up = max(0.0, up)
        if self.n is not None and k > self.n:
            down = min(down, self.n - .02)
            up = min(up, down - .2)
        return up, down

    def weight(self, frame):
        """0 standing, 1 in full stride."""
        phi = self.phi(frame)
        w = 1.0
        if not self.lead:
            w *= ease(phi / .7)
        if self.n is not None:
            w *= ease((self.n - phi) / .7)
        return w

    def foot(self, side, frame):
        s, beta = self.style, self.style['beta']
        phi = self.phi(frame)
        want = (0 if side == 1 else 1) ^ self.parity
        k = floor(phi - beta) + 1
        if k % 2 != want:
            k += 1
        if self.n is not None and k > self.n + 1:
            k -= 2
        up, down = self._window(k)
        amp = self.weight(frame)
        if phi >= down or (not self.lead and k < 1):
            p = min(1.0, max(0.0, (phi - (k - beta)) / (2 * beta)))
            x, y, z, yaw = self.plan.mark(self._mark(k), side, s['width'])
            toe = s['toe'] * ease((p - .62) / .38) + s['heel'] * (1 - ease(p / .16))
            if self.n is not None and k > self.n:
                toe = 0
            return dict(x=x, y=y, z=z, yaw=yaw, lift=0.0, pitch=toe * amp, planted=True)
        q = max(0.0, min(1.0, (phi - up) / max(1e-6, down - up)))
        A = self.plan.mark(self._mark(k - 2), side, s['width'])
        B = self.plan.mark(self._mark(k), side, s['width'])
        f = ease(q)
        x, y, z, yaw = (lerp(u, v, f) for u, v in zip(A, B))
        hop = max(.25, min(1.0, (self._mark(k) - self._mark(k - 2)) / (1.4 * self.stride)))
        lift = s['height'] * hop * sin(pi * q ** (.72 if s['kick'] else .9)) ** 1.15
        pitch = lerp(s['toe'], s['heel'], ease(q / .85)) + s['kick'] * sin(pi * min(1, q / .62)) ** 2
        return dict(x=x, y=y, z=z, yaw=yaw, lift=lift, pitch=pitch * max(amp, .35 if s['kick'] else 0), planted=False)

    def body(self, frame):
        """Pelvis drop (avatar units, + is down) and step angle for the upper body."""
        phi = self.phi(frame)
        up = .5 - .5 * cos(2 * pi * phi)            # 0 over the planted foot, 1 between steps
        if self.style['kick']:
            drop = lerp(.17, -.07, up)
        else:
            reach = min(.8, .5 * self.stride + .05)
            drop = lerp(.035, LEG - sqrt((.992 * LEG) ** 2 - reach * reach) + .01, up)
            if self.name == 'sneak':
                drop += .2
        return drop, pi * (phi + self.parity)


class Plan:
    def __init__(self, positions, yaws, fps, size=1.0, style='walk', phase=0.0, linear=True):
        n = len(positions)
        self.fps, self.size, self.n = fps, size, n
        # Shortest way round: 179 to -179 is a 2 degree turn, not a spin.
        self.yaw = [float(yaws[0])]
        for a in yaws[1:]:
            self.yaw.append(self.yaw[-1] + (a - self.yaw[-1] + 180) % 360 - 180)

        def speed(i, j):
            return hypot(positions[j][0] - positions[i][0], positions[j][1] - positions[i][1]) * fps / size
        lead = n > 2 and speed(0, 1) > .5
        tail = n > 2 and speed(n - 2, n - 1) > .5
        radius = max(1, round(fps * .15))
        self.pos = _smooth(positions, radius, lead, tail) if n > 2 and linear else [list(p) for p in positions]
        self.dist = [0.0]
        for a, b in zip(self.pos, self.pos[1:]):
            self.dist.append(self.dist[-1] + hypot(b[0] - a[0], b[1] - a[1]) / size)
        self.lead, self.tail = lead, tail
        fast = [(self.dist[min(n - 1, i + 1)] - self.dist[max(0, i - 1)]) * fps / max(1, min(n - 1, i + 1) - max(0, i - 1)) > .12
                for i in range(n)]
        runs, i = [], 0
        while i < n:
            if fast[i]:
                j = i
                while j + 1 < n and fast[j + 1]:
                    j += 1
                if runs and i - runs[-1][1] < 4:
                    runs[-1][1] = j
                else:
                    runs.append([i, j])
                i = j + 1
            else:
                i += 1
        self.walks = []
        for a, b in runs:
            a0, b0 = max(0, a - 1), min(n - 1, b + 1)
            if self.dist[b0] - self.dist[a0] < .12:
                continue
            mid = (a0 + b0) / 2 / max(1, n - 1)
            name = style(mid) if callable(style) else style
            self.walks.append(Walk(self, a0, b0, lead and a0 == 0, tail and b0 == n - 1, name, phase,
                                   self.walks[-1].b if self.walks else 0))
        self._turns()

    # -- lookups -------------------------------------------------------------
    def _at(self, track, f):
        f = max(0.0, min(self.n - 1.0, f))
        i = min(self.n - 2, int(f)) if self.n > 1 else 0
        if self.n == 1:
            return track[0]
        k = f - i
        a, b = track[i], track[i + 1]
        return [lerp(u, v, k) for u, v in zip(a, b)] if isinstance(a, (list, tuple)) else lerp(a, b, k)

    def place(self, frame):
        return self._at(self.pos, frame)

    def heading(self, frame):
        return self._at(self.yaw, frame)

    def travel(self, frame):
        return self._at(self.dist, frame)

    def _frame(self, d):
        """Frame at which the body has travelled d."""
        lo, hi = 0, self.n - 1
        while lo < hi:
            mid = (lo + hi) // 2
            if self.dist[mid] < d:
                lo = mid + 1
            else:
                hi = mid
        if lo == 0:
            return 0.0
        a, b = self.dist[lo - 1], self.dist[lo]
        return lo - 1 + (d - a) / (b - a) if b > a else float(lo)

    def mark(self, d, side, width=1.0):
        """World point of a foot planted where the body has travelled d."""
        total = self.dist[-1]
        extra = 0.0
        if d < 0:
            extra, f = d, 0.0
        elif d > total:
            extra, f = d - total, self.n - 1.0
        else:
            f = self._frame(d)
        x, y, z = self.place(f)
        if extra and self.n > 2:
            i = 0 if extra < 0 else self.n - 2
            dx, dy = self.pos[i + 1][0] - self.pos[i][0], self.pos[i + 1][1] - self.pos[i][1]
            m = hypot(dx, dy) or 1
            x, y = x + dx / m * extra * self.size, y + dy / m * extra * self.size
        return self._stand(x, y, z, self.heading(f), side, width)

    def _stand(self, x, y, z, yaw, side, width=1.0):
        a = radians(yaw)
        o = side * LATERAL * width * self.size
        return x + cos(a) * o, y + sin(a) * o, z, yaw + side * 5

    def _turns(self):
        """Turns on the spot: the feet re-plant with two quick steps instead of pivoting."""
        self.turns = []
        i = 0
        free = [True] * self.n
        for w in self.walks:
            for k in range(w.a, w.b + 1):
                free[k] = False
        while i < self.n - 1:
            if free[i] and free[i + 1] and abs(self.yaw[i + 1] - self.yaw[i]) > .15:
                j = i + 1
                while j < self.n - 1 and free[j + 1] and abs(self.yaw[j + 1] - self.yaw[j]) > .15:
                    j += 1
                if abs(self.yaw[j] - self.yaw[i]) > 12:
                    self.turns.append((i, j))
                i = j
            else:
                i += 1

    def walk_at(self, frame):
        return next((w for w in self.walks if w.a <= frame <= w.b), None)

    def _rest(self, frame, side):
        """Standing: planted where the last step, turn or the shot start left it."""
        mark, width, done = 0.0, 1.0, -1
        for w in self.walks:
            if w.b <= frame:
                mark, width, done = w.b, w.style['width'], w.b
            elif w.a >= frame:
                break
        if done < 0 and self.walks:
            nxt = self.walks[0]
            if not nxt.lead:
                width = nxt.style['width']
        x, y, z = self.place(mark)
        yaw = self.heading(mark)
        out = dict(zip(('x', 'y', 'z', 'yaw'), self._stand(x, y, z, yaw, side, width)), lift=0.0, pitch=0.0, planted=True)
        for a, b in self.turns:
            if a < done or a > frame:
                continue
            p = (frame - a) / max(1, b - a)
            first = 1 if self.yaw[b] > self.yaw[a] else -1
            lo, hi = (.04, .5) if side == first else (.5, .98)
            q = max(0.0, min(1.0, (p - lo) / (hi - lo)))
            goal = self._stand(x, y, z, self.yaw[b], side, width)
            f = ease(q)
            for k, v in zip(('x', 'y', 'z', 'yaw'), goal):
                out[k] = lerp(out[k], v, f)
            if 0 < q < 1:
                out['lift'], out['planted'] = .13 * sin(pi * q), False
        return out

    def at(self, frame):
        w = self.walk_at(frame)
        if w:
            feet = {s: w.foot(s, frame) for s in (-1, 1)}
            drop, angle = w.body(frame)
            k = w.weight(frame)
            # Walking backwards or sideways: roll the foot only along its own heading.
            i = max(0, min(self.n - 2, int(frame)))
            dx, dy = self.pos[i + 1][0] - self.pos[i][0], self.pos[i + 1][1] - self.pos[i][1]
            m = hypot(dx, dy)
            along = 1.0
            if m > 1e-6:
                a = radians(self.heading(frame))
                along = (dx * sin(a) - dy * cos(a)) / m
            for f in feet.values():
                f['pitch'] *= along
            return dict(feet=feet, drop=drop * k, angle=angle, weight=k, style=w.name, speed=w.speed, along=along)
        return dict(feet={s: self._rest(frame, s) for s in (-1, 1)}, drop=0.0, angle=0.0, weight=0.0,
                    style=None, speed=0.0, along=1.0)

    def push(self, frame, lag=2.0):
        """Forward acceleration (avatar u/s2) a moment ago: the torso trails starts and stops."""
        f = frame - lag
        h = 3.0

        def v(g):
            return (self.travel(g + h) - self.travel(g - h)) * self.fps / (2 * h)
        if self.lead and f < 2 * h + 1:
            return 0.0
        if self.tail and f > self.n - 2 - 2 * h:
            return 0.0
        return (v(f + h) - v(f - h)) * self.fps / (2 * h)
