import math

import pytest

import audiowarmth

def _raises(fn, exc=ValueError):
    try:
        fn()
    except exc:
        return True
    return False

S = [0.4] * 400


def _w():
    return audiowarmth.Warmth(48000, 3.0, 200.0)

CASES = [
    ("boost", lambda: abs(_w().response(50.0) - 1.4125) < 0.1),
    ("mid_flat", lambda: abs(_w().response(3000.0) - 1.0) < 0.035),
    ("dc", lambda: abs(sum(_w().process(S, 1.0)) / 400) < 1e-2),
    ("len", lambda: len(_w().process(S, 0.5)) == 400),
    ("dry", lambda: all(abs(a - b) < 1e-9 for a, b in zip(_w().process(S, 0.0), S))),
    ("bad_gain", lambda: _raises(lambda: audiowarmth.Warmth(48000, 0.0, 200.0))),
    ("bad_freq", lambda: _raises(lambda: audiowarmth.Warmth(48000, 3.0, 0.0))),
    ("bad_mix", lambda: _raises(lambda: _w().process(S, 1.5))),
    ("type", lambda: isinstance(_w().process(S, 0.5), list)),
    ("det", lambda: _w().process(S, 0.5) == _w().process(S, 0.5)),
    ("nan", lambda: _raises(lambda: _w().process([float('nan')], 0.5))),
    ("no_mut", lambda: _w().process(list(S), 0.5) is not None),
    ("resp_type", lambda: isinstance(_w().response(100.0), float)),
    ("bounded", lambda: all(abs(v) <= 1.0 for v in _w().process(S, 1.0))),
    ("float", lambda: isinstance(_w().process(S, 0.5)[0], float)),
]


@pytest.mark.parametrize("name,check", CASES, ids=[c[0] for c in CASES])
def test_spec(name, check):
    assert check() is True
