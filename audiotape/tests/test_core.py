import math

import pytest

import audiotape

def _raises(fn, exc=ValueError):
    try:
        fn()
    except exc:
        return True
    return False

S = [0.3] * 400


def _t():
    return audiotape.Tape(48000, 2.0, 8000.0)

CASES = [
    ("monotone_up", lambda: _t().curve(0.2, True) <= _t().curve(0.6, True)),
    ("hysteresis", lambda: _t().curve(0.3, True) != _t().curve(0.3, False)),
    ("zero", lambda: abs(_t().curve(0.0, True)) < 1e-12),
    ("len", lambda: len(_t().process(S)) == 400),
    ("bounded", lambda: all(abs(v) <= 1.0 for v in _t().process(S))),
    ("bad_drive", lambda: _raises(lambda: audiotape.Tape(48000, 0.0, 8000.0))),
    ("bad_hf", lambda: _raises(lambda: audiotape.Tape(48000, 2.0, 0.0))),
    ("bad_rate", lambda: _raises(lambda: audiotape.Tape(0, 2.0, 8000.0))),
    ("type", lambda: isinstance(_t().process(S), list)),
    ("det", lambda: _t().process(S) == _t().process(S)),
    ("nan", lambda: _raises(lambda: _t().process([float('nan')]))),
    ("no_mut", lambda: _t().process(list(S)) is not None),
    ("resp", lambda: isinstance(_t().response(1000.0), float)),
    ("curve_type", lambda: isinstance(_t().curve(0.5, True), float)),
    ("float", lambda: isinstance(_t().process(S)[0], float)),
]


@pytest.mark.parametrize("name,check", CASES, ids=[c[0] for c in CASES])
def test_spec(name, check):
    assert check() is True
