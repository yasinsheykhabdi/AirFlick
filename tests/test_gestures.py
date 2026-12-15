from types import SimpleNamespace

import pytest

from src.gestures import angle_diff_deg, dist_2d, is_finger_up, joint_angle_deg


def pt(x: float, y: float) -> SimpleNamespace:
    return SimpleNamespace(x=x, y=y)


def test_dist_2d() -> None:
    assert dist_2d(pt(0.0, 0.0), pt(3.0, 4.0)) == pytest.approx(5.0)


def test_joint_angle_straight_and_right() -> None:
    assert joint_angle_deg(pt(0.0, 0.0), pt(1.0, 0.0), pt(2.0, 0.0)) == pytest.approx(180.0)
    assert joint_angle_deg(pt(0.0, 1.0), pt(0.0, 0.0), pt(1.0, 0.0)) == pytest.approx(90.0)


def test_angle_diff_wraparound() -> None:
    assert angle_diff_deg(10.0, 350.0) == pytest.approx(20.0)
    assert angle_diff_deg(350.0, 10.0) == pytest.approx(-20.0)


def test_is_finger_up() -> None:
    # Landmark 0 = wrist, 6 = PIP, 8 = TIP
    lm = [pt(0.0, 0.0)] * 21
    lm[0] = pt(0.5, 0.9)
    lm[6] = pt(0.5, 0.5)
    lm[8] = pt(0.5, 0.2)
    assert is_finger_up(lm, 8, 6) is True

    # Bent finger (tip closer to wrist than PIP)
    lm[8] = pt(0.5, 0.65)
    assert is_finger_up(lm, 8, 6) is False