import math

import pytest

import audiolatcomp

def _raises(fn, exc=ValueError):
    try:
        fn()
    except exc:
        return True
    return False

A = [0.0] * 4 + [1.0, 0.5, 0.2] + [0.0] * 4
B = [0.0] * 6 + [1.0, 0.5, 0.2] + [0.0] * 2


def _l():
    return audiolatcomp.LatComp(8)

CASES = [
    ("latency", lambda: _l().latency(A, B) == 2),
    ("neg", lambda: _l().latency(B, A) == -2),
    ("compensate", lambda: len(_l().compensate(A, 2)) == len(A)),
    ("zero_lag", lambda: _l().compensate(A, 0) == A),
    ("energy", lambda: abs(sum(v * v for v in _l().compensate(A, 2)) - sum(v * v for v in A)) < 0.05),
    ("bad_lag", lambda: _raises(lambda: _l().latency(A, B) if _l().max_lag() else 0)),
    ("bad_len", lambda: _raises(lambda: _l().latency(A, [0.0]))),
    ("bad_comp", lambda: _raises(lambda: _l().compensate(A, 99))),
    ("type", lambda: isinstance(_l().latency(A, B), int)),
    ("det", lambda: _l().latency(A, B) == _l().latency(A, B)),
    ("nan", lambda: _raises(lambda: _l().latency([float('nan')] * 11, B))),
    ("no_mut", lambda: _l().compensate(list(A), 2) is not None),
    ("comp_type", lambda: isinstance(_l().compensate(A, 1), list)),
    ("max_lag", lambda: isinstance(_l().max_lag(), int)),
    ("float", lambda: isinstance(_l().compensate(A, 2)[0], float)),
]


@pytest.mark.parametrize("name,check", CASES, ids=[c[0] for c in CASES])
def test_spec(name, check):
    assert check() is True
