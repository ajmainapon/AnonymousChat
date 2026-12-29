from dataclasses import dataclass, field
from random import Random

STAGES = ("uni", "work", "finding", "any")
TOPICS = ("future", "fun", "ideas", "any")
MODES = ("next", "more", "different")


@dataclass(frozen=True)
class Person:
    uid: str
    stage: str = "any"
    topic: str = "any"
    langs: frozenset = frozenset({"bn", "en"})
    allowed: frozenset = frozenset(STAGES)
    adult: bool = False
    ready: bool = False
    verified: bool = False
    strict: bool = False
    avoid: frozenset = frozenset()
    since: float = 0
    mode: str = "next"
    last: tuple = ("any", "any")
    history: dict = field(default_factory=dict)


def eligible(a, b):
    if a.uid == b.uid or not a.langs.intersection(b.langs):
        return False
    for x, y in ((a, b), (b, a)):
        if not (x.adult and x.ready) or y.uid in x.avoid:
            return False
        if x.stage not in STAGES or x.topic not in TOPICS or x.mode not in MODES:
            return False
        if y.stage not in x.allowed:
            return False
        if x.strict and not (x.verified and y.verified and
                             x.stage == y.stage == "uni"):
            return False
    return True


def affinity(x, y):
    if "any" in (x, y):
        return 0.5
    return 1.0 if x == y else 0.2


def direction(a, b):
    key = (b.stage, b.topic)
    yes, n = a.history.get(key, (0, 0)) if key != ("any", "any") else (0, 0)
    if not 0 <= yes <= n:
        raise ValueError("invalid rating counts")
    prior = (yes + 3) / (n + 6)
    overlap = [float(x == y) for x, y in zip(a.last, key)
               if "any" not in (x, y)]
    steer = 0.5
    if overlap and a.mode != "next":
        same = sum(overlap) / len(overlap)
        steer = same if a.mode == "more" else 1 - same
    return (0.40 * affinity(a.stage, b.stage) +
            0.20 * affinity(a.topic, b.topic) + 0.25 * prior + 0.15 * steer)


def pair(a, b):
    x, y = direction(a, b), direction(b, a)
    return 2 * x * y / (x + y)


def pick(a, waiting, now, rng: Random, explore=0.10):
    options = [b for b in waiting if eligible(a, b)]
    if not options:
        return None

    def score(b):
        bonus = 0.06 * min(1, max(0, now - b.since) / 20)
        return pair(a, b) + bonus

    rng.shuffle(options)
    options.sort(key=score, reverse=True)
    if rng.random() < explore:
        return rng.choice(options[:3])
    return options[0]
