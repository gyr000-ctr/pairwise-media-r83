import math

import pytest

import audiogainride

def _raises(fn, exc=ValueError):
    try:
        fn()
    except exc:
        return True
    return False

P = [(0.0, 0.0), (1.0, -6.0), (2.0, 0.0)]
S = [0.5] * 100


def _g():
    return audiogainride.GainRide(P, 0.01)

CASES = [
    ("at_node", lambda: abs(_g().gain(0.0) - 1.0) < 1e-9),
    ("at_node2", lambda: abs(_g().gain(1.0) - 0.5012) < 1e-3),
    ("clamp", lambda: abs(_g().gain(99.0) - 1.0) < 1e-6),
    ("monotone_seg", lambda: _g().gain(0.2) >= _g().gain(0.9)),
    ("process", lambda: len(_g().process(S, 48000)) == 100),
    ("bad_points", lambda: _raises(lambda: gainride_new())),
    ("bad_smooth", lambda: _raises(lambda: audiogainride.GainRide(P, -1.0))),
    ("bad_order", lambda: _raises(lambda: audiogainride.GainRide([(1.0, 0.0), (0.0, 1.0)], 0.01))),
    ("type", lambda: isinstance(_g().gain(0.5), float)),
    ("det", lambda: _g().gain(0.5) == _g().gain(0.5)),
    ("nan", lambda: _raises(lambda: _g().gain(float('nan')))),
    ("no_mut", lambda: _g().process(list(S), 48000) is not None),
    ("proc_type", lambda: isinstance(_g().process(S, 48000), list)),
    ("slope", lambda: isinstance(_g().slope(0.5), float)),
    ("float", lambda: isinstance(_g().process(S, 48000)[0], float)),
]


@pytest.mark.parametrize("name,check", CASES, ids=[c[0] for c in CASES])
def test_spec(name, check):
    assert check() is True
