from src.filters import OneEuroFilter


def test_one_euro_first_sample_passthrough() -> None:
    f = OneEuroFilter(min_cutoff=1.2, beta=12.0, d_cutoff=1.0)
    assert f.filter(0.5, 0.0) == 0.5


def test_one_euro_dampens_jitter_at_rest() -> None:
    f = OneEuroFilter(min_cutoff=1.0, beta=10.0, d_cutoff=1.0)
    t = 0.0
    outputs = []
    for i in range(20):
        raw = 0.5 + (0.01 if i % 2 == 0 else -0.01)
        outputs.append(f.filter(raw, t))
        t += 1.0 / 30.0
    assert max(abs(val - 0.5) for val in outputs[-5:]) < 0.005


def test_one_euro_tracks_fast_motion_with_low_lag() -> None:
    f = OneEuroFilter(min_cutoff=1.2, beta=12.0, d_cutoff=1.0)
    f.filter(0.0, 0.0)
    out = f.filter(0.8, 1.0 / 30.0)
    assert out > 0.65


def test_one_euro_reset_clears_state() -> None:
    f = OneEuroFilter()
    f.filter(0.2, 0.0)
    f.filter(0.4, 0.03)
    f.reset()
    assert f.last_time is None
    assert f.filter(0.9, 1.0) == 0.9