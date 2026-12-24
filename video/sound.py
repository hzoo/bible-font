import json
import sys
import wave
from array import array
from collections import Counter
from math import cos, exp, pi, sin, sqrt, tau
from random import Random

RATE = 48000
BODY = 362.0


def frames(seconds):
    return round(seconds * RATE)


def ease(x):
    x = max(0., min(x, 1.))
    return x * x * (3 - 2 * x)


def mode(hz, decay, attack):
    n = frames(7 * decay)
    fall = exp(-1 / (RATE * decay))
    step = tau * hz / RATE
    rise = frames(attack)
    tail = frames(decay)
    level = 1.
    samples = []
    for i in range(n):
        a = level
        if i < rise:
            a *= ease(i / rise)
        if n - i < tail:
            a *= ease((n - i) / tail)
        samples.append(a * sin(step * i))
        level *= fall
    return samples


def friction(rng, duration, hz, q, crest):
    n = frames(duration)
    up = max(1, round(n * crest))
    w = tau * hz / RATE
    alpha = sin(w) / (2 * q)
    b = 2 * cos(w) / (1 + alpha)
    c = (alpha - 1) / (1 + alpha)
    gain = sqrt(3 * alpha / (1 + alpha))
    x1 = x2 = y1 = y2 = 0.
    samples = []
    for i in range(n):
        x = rng.random() * 2 - 1
        y = gain * (x - x2) + b * y1 + c * y2
        x2, x1, y2, y1 = x1, x, y1, y
        env = i / up if i < up else (n - i) / (n - up)
        samples.append(y * env * env * (3 - 2 * env))
    return samples


class Sound:
    def __init__(self, seed):
        self.rng = Random(seed)
        self.left = array('d')
        self.right = array('d')

    def place(self, offset, samples, level, pan):
        start = frames(offset)
        extra = start + len(samples) - len(self.left)
        if extra > 0:
            pad = array('d', [0.]) * extra
            self.left.extend(pad)
            self.right.extend(pad)
        l = level * sqrt(1 - pan)
        r = level * sqrt(1 + pan)
        for i, x in enumerate(samples, start):
            self.left[i] += l * x
            self.right[i] += r * x

    def strike(self, t, pan, level, hz, attack, modes):
        for ratio, strength, decay in modes:
            self.place(t, mode(hz * ratio, decay, attack), level * strength, pan)

    def rub(self, t, pan, level, duration, hz, q=1.25, crest=.25):
        self.place(t, friction(self.rng, duration, hz, q, crest), level, pan)

    def paper(self, t, duration, level, origin, spread, travel, count, color=1.):
        u = self.rng.uniform
        for i in range(count):
            x = (i + u(.05, .95)) / count
            p = origin + travel * (x - .5) + spread * u(-1, 1)
            weight = (.22 + .78 * sin(pi * x)) * u(.48, 1.32)
            size = min(duration * .38, u(.016, .083))
            self.rub(t + x * (duration - size), p, level * weight, size,
                     color * u(920, 3000), u(1.3, 3.7), u(.08, .46))

    def key(self, before, after):
        u = self.rng.uniform
        force = u(.76, 1.16) * (.79 + .21 * ease(before / .16))
        p = u(-.22, .22)
        f = u(480, 628)
        self.rub(0, p, .049 * force, u(.009, .017), u(1900, 3220), 1.7)
        self.strike(u(.001, .003), p, .287 * force, f, u(.0014, .0031), (
            (1, 1, u(.011, .018)), (1.72, .47, .008),
            (u(2.85, 3.3), .33, .0048), (4.22, .14, .003)))
        lift = min(after * u(.46, .81), u(.034, .072))
        if lift > .015:
            self.rub(lift, p, u(.012, .026) * force, .014, 1740)
            self.strike(lift, p, .059 * force, f * 1.37, .0018,
                        ((1, 1, .006), (2.5, .42, .003)))

    def felt(self, t, level, decay):
        self.rub(t, 0, level * .087, .032, 1130, 1.4, .16)
        self.strike(t, 0, level, BODY, .006, (
            (1, 1, decay), (2.012, .34, decay * .53),
            (3.81, .185, .041), (5.26, .068, .018)))
        self.strike(t + .003, .16, level * .12, BODY * 1.005, .014,
                    ((1, 1, decay * .76),))

    def opening(self, d):
        self.strike(0, 0, .24, 543, .002, ((1, 1, .017), (2.7, .42, .008)))
        self.felt(.003, .72, .18)
        self.rub(.008, -.09, .062, d * .34, 1460, 1.5)
        self.paper(0, d * .78, .059, 0, .44, .72, 48)
        self.paper(d * .48, d * .51, .023, .1, .32, -.28, 21, .81)

    def zoom(self, d):
        for start, width, pan, force, hz in (
                (0, .44, -.48, .044, 740), (.08, .38, .45, .035, 1020),
                (.31, .48, .18, .054, 660), (.54, .46, -.05, .048, 540)):
            self.rub(start * d, pan, force, width * d, hz, 2.1, .44)
        self.paper(.14 * d, .68 * d, .019, 0, .22, .1, 22, .68)

    def grow(self, d):
        u = self.rng.uniform
        count = max(3, round(d * 13))
        for i in range(count):
            x = (i + u(.05, .95)) / count
            size = min(d * .22, u(.04, .155))
            p = .48 * (x - .5)
            t = x * (d - size)
            force = u(.55, 1.24) * (.38 + .62 * x)
            self.rub(t, p, .046 * force, size, u(610, 1490), 2.4, .32)
            self.strike(t, p, .109 * force, u(680, 850), .0025,
                        ((1, 1, .009), (2.61, .36, .004)))

    def sweep(self, d):
        self.rub(0, -.38, .082, d * .48, 1180, 1.4, .27)
        self.rub(.35 * d, .32, .064, d * .65, 865, 1.7, .47)
        self.paper(0, d, .049, 0, .19, 1.28, 35, 1.06)
        self.rub(d * .72, .54, .033, d * .19, 2190, 2.6)

    def language(self, index, total):
        last = index == total - 1
        x = index / max(1, total - 1)
        p = 0 if last else .56 * (x - .5)
        self.paper(0, .13, .041, p, .12, .32, 12, 1.12 - .28 * x)
        self.rub(0, p, .069, .041, 1840 - 620 * x, 1.9, .15)
        self.strike(.004, p, .36, 518, self.rng.uniform(.0024, .0044), (
            (1, 1, .025 + .012 * x), (1.83, .54 - .22 * x, .017),
            (3.23, .23, .009)))
        if last:
            self.felt(.012, .31, .119)

    def pull(self, d):
        u = self.rng.uniform
        self.rub(0, 0, .052, d * .23, 810, 1.65)
        count = max(8, round(59 * d))
        for i in range(count):
            x = (i + u(0, 1)) / count
            p = u(-1, 1) * (.15 + .77 * x)
            weight = (1 - ease(x)) * u(.45, 1.3)
            self.rub(d * x, p, .028 * weight, u(.018, .092), u(850, 2440), 2.)
            self.strike(d * x, p, .085 * weight, u(428, 875), .003,
                        ((1, 1, .013), (2.4, .38, .005)))

    def claim(self):
        self.rub(0, 0, .074, .069, 765, 1.4, .13)
        self.strike(.003, 0, .645, 282, .005, (
            (1, 1, .098), (2.05, .41, .054), (3.42, .22, .032),
            (5.28, .14, .014)))
        self.paper(.014, .19, .035, 0, .42, .12, 16, .76)

    def title(self):
        self.rub(0, 0, .05, .029, 2120)
        self.felt(.002, .393, .246)


def events(data):
    cues = sorted(data['cues'], key=lambda cue: cue['t'])
    sequence = Counter()
    motions = {'open': Sound.opening, 'zoom': Sound.zoom, 'grow': Sound.grow,
               'sweep': Sound.sweep, 'pull': Sound.pull}
    for i, cue in enumerate(cues):
        kind, t = cue['kind'], cue['t']
        s = Sound(f'{kind}/{sequence[kind]}')
        sequence[kind] += 1
        if kind == 'key':
            before = t - cues[i - 1]['t'] if i else 1
            after = cues[i + 1]['t'] - t if i + 1 < len(cues) else 1
            s.key(before, after)
        elif kind == 'language':
            s.language(cue['index'], cue['of'])
        elif kind == 'claim':
            s.claim()
        elif kind == 'title':
            s.title()
        else:
            end = cue['end']
            if kind in ('grow', 'pull'):
                stop = 'open' if kind == 'grow' else 'claim'
                end = next((c['t'] for c in cues[i+1:]
                            if c['kind'] == stop and c['t'] < end), end)
            if end > t:
                motions[kind](s, end - t)
        yield cue, s


def mix(data):
    n = frames(data['length'])
    left = array('d', [0.]) * n
    right = array('d', [0.]) * n
    for cue, s in events(data):
        start = frames(cue['t'])
        for j in range(max(0, -start), min(n - start, len(s.left))):
            left[start + j] += s.left[j]
            right[start + j] += s.right[j]
    return left, right


def finish(left, right):
    n = len(left)
    mono = array('d', (a + b for a, b in zip(left, right)))
    for channel, taps in ((left, ((.0083, .046), (.019, -.024), (.032, .015))),
                          (right, ((.011, .041), (.0163, -.028), (.039, .013)))):
        for delay, gain in taps:
            lag = frames(delay)
            for i in range(lag, n):
                channel[i] += mono[i - lag] * gain
        for hz, highpass in ((157, True), (7100, False)):
            w = tau * hz / RATE
            a = sin(w) / sqrt(2)
            b = 2 * cos(w) / (1 + a)
            c = (a - 1) / (1 + a)
            sign = -1 if highpass else 1
            g = (1 - sign * cos(w)) / (2 * (1 + a))
            x1 = x2 = y1 = y2 = 0.
            for i, x in enumerate(channel):
                y = g * (x + 2 * sign * x1 + x2) + b * y1 + c * y2
                channel[i] = y
                x2, x1, y2, y1 = x1, x, y1, y
                if abs(y1) + abs(y2) < 1e-18 and x1 == x2 == 0:
                    y1 = y2 = 0.
        for i in range(min(n, frames(.001))):
            channel[i] *= ease(i / frames(.001))
        fade = min(n, frames(.16))
        for i in range(fade):
            channel[-1 - i] *= ease(i / fade)


def write(data, path):
    left, right = mix(data)
    finish(left, right)
    peak = max(max(left), max(right), -min(left), -min(right)) if left else 0.
    gain = 32767 * .66 / max(.88, peak)
    pcm = array('h')
    for l, r in zip(left, right):
        pcm.append(round(l * gain))
        pcm.append(round(r * gain))
    if sys.byteorder == 'big':
        pcm.byteswap()
    with wave.open(path, 'wb') as out:
        out.setparams((2, 2, RATE, 0, 'NONE', ''))
        out.writeframes(pcm.tobytes())


if __name__ == '__main__':
    with open(sys.argv[1]) as source:
        write(json.load(source), sys.argv[2])
