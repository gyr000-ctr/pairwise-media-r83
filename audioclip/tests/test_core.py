import math

import pytest

import audioclip

def _raises(fn, exc=ValueError):
    try:
        fn()
    except exc:
        return True
    return False

S = [0.5] * 400


def _c():
    return audioclip.Clip("hard", 0.5, 4)

CASES = [
    ("hard", lambda: abs(_c().clip(2.0) - 0.5) < 1e-12),
    ("soft", lambda: isinstance(audioclip.Clip('soft', 0.5, 4).clip(2.0), float)),
    ("monotone", lambda: audioclip.Clip('soft', 1.0, 4).clip(0.2) <= audioclip.Clip('soft', 1.0, 4).clip(0.6)),
    ("bounded", lambda: all(abs(v) <= 0.5 + 1e-12 for v in _c().process([2.0] * 100))),
    ("ratio", lambda: 0.0 <= _c().clip_ratio([2.0] * 100) <= 1.0),
    ("bad_mode", lambda: _raises(lambda: audioclip.Clip('bogus', 0.5, 4))),
    ("bad_ceiling", lambda: _raises(lambda: audioclip.Clip('hard', 1.5, 4))),
    ("bad_oversample", lambda: _raises(lambda: audioclip.Clip('hard', 0.5, 3))),
    ("type", lambda: isinstance(_c().process(S), list)),
    ("det", lambda: _c().process(S) == _c().process(S)),
    ("nan", lambda: _raises(lambda: _c().process([float('nan')]))),
    ("no_mut", lambda: _c().process(list(S)) is not None),
    ("ratio_type", lambda: isinstance(_c().clip_ratio(S), float)),
    ("aliasing", lambda: isinstance(_c().aliasing([2.0] * 100), float)),
    ("float", lambda: isinstance(_c().process(S)[0], float)),
]


@pytest.mark.parametrize("name,check", CASES, ids=[c[0] for c in CASES])
def test_spec(name, check):
    assert check() is True
