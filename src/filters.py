import math


class LowPassFilter:
    """Simple exponential smoothing filter."""

    def __init__(self) -> None:
        self.y: float | None = None
        self.s: float | None = None

    def filter(self, value: float, alpha: float) -> float:
        if self.s is None:
            self.s = value
        else:
            self.s = alpha * value + (1.0 - alpha) * self.s
        self.y = value
        return self.s

    def reset(self) -> None:
        self.y = None
        self.s = None


class OneEuroFilter:
    """Adaptive 1€ filter: low jitter at rest, low latency during fast motion."""

    def __init__(
        self,
        min_cutoff: float = 1.2,
        beta: float = 12.0,
        d_cutoff: float = 1.0,
    ) -> None:
        self.min_cutoff = float(min_cutoff)
        self.beta = float(beta)
        self.d_cutoff = float(d_cutoff)
        self.x_filter = LowPassFilter()
        self.dx_filter = LowPassFilter()
        self.last_time: float | None = None

    @staticmethod
    def _alpha(cutoff: float, dt: float) -> float:
        tau = 1.0 / (2.0 * math.pi * max(cutoff, 1e-5))
        return 1.0 / (1.0 + tau / max(dt, 1e-5))

    def filter(self, x: float, t: float) -> float:
        if self.last_time is None:
            self.last_time = t
            self.dx_filter.filter(0.0, 1.0)
            return self.x_filter.filter(x, 1.0)

        dt = max(t - self.last_time, 1e-4)
        self.last_time = t
        prev_x = self.x_filter.y if self.x_filter.y is not None else x
        dx = (x - prev_x) / dt
        edx = self.dx_filter.filter(dx, self._alpha(self.d_cutoff, dt))
        cutoff = self.min_cutoff + self.beta * abs(edx)
        return self.x_filter.filter(x, self._alpha(cutoff, dt))

    def reset(self) -> None:
        self.x_filter.reset()
        self.dx_filter.reset()
        self.last_time = None