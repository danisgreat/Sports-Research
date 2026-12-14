"""Sport-level stacking over intact historical score paths."""

import numpy as np
from scipy.optimize import minimize
from scipy.special import softmax

NAMES = ("original", "flat", "tilted", "local_tilt")


def scores(sport, paths):
    if sport == "cricket":
        return np.column_stack([paths[:, 0], paths[:, [0, 2, 3]].sum(axis=1)])
    return paths[:, :2]


class Pool:
    """Batch version of the original kernel plus two score-conditioned alternatives."""

    def __init__(self, sport, archive):
        a = np.asarray(archive, float)
        self.sport = sport
        self.k = 4 if sport == "cricket" else 2
        if (a.ndim != 2 or a.shape[1] != (8 if self.k == 4 else 5)
                or len(a) < 80 or not np.isfinite(a).all()):
            raise ValueError("Missing or invalid paired history")
        if sport == "tennis":
            # Mirrored results are alternative orientations of one observation.
            mirror = a.copy()
            mirror[:, [0, 2]] *= -1
            mirror[:, 4] = 1 - mirror[:, 4]
            a = np.vstack([a, mirror])
        self.pred, self.paths = a[:, : self.k], a[:, self.k :]
        self.values = scores(sport, self.paths)
        if sport == "cricket":
            self.scale = np.maximum(self.pred.std(axis=0), [2, 0.15, 3, 3])
            self.scale /= np.sqrt([1.0, 0.4, 0.65, 0.4])
            self.floor = 0.38
        else:
            self.scale = np.maximum(self.pred.std(axis=0), 0.12 * self.values.std(axis=0)).clip(0.15)
            self.floor = 0.22
        self.center = self.values.mean(axis=0)
        self.sd = self.values.std(axis=0).clip(0.5)
        self.z = (self.values - self.center) / self.sd
        cov = self.z.T @ self.z / len(a)
        self.precision = np.linalg.inv(0.85 * cov + 0.15 * np.eye(2))

    def components(self, queries):
        q = np.atleast_2d(np.asarray(queries, float))
        if q.ndim != 2 or q.shape[1] != self.k or not np.isfinite(q).all():
            raise ValueError("Bad projected scores")
        dist = np.zeros((len(q), len(self.pred)))
        for i in range(self.k):
            dist += ((self.pred[:, i] - q[:, i, None]) / self.scale[i]) ** 2
        width = np.maximum(self.floor, np.partition(dist, 39, axis=1)[:, 39:40])
        flat = np.full_like(dist, 1 / len(self.values))
        kernel = 0.95 * softmax(-0.5 * dist / width, axis=1) + 0.05 * flat
        target = (scores(self.sport, q) - self.center) / self.sd

        def tilt(base, shift):
            # Rotate the mean shift by the inverse covariance so correlated
            # scoring axes do not count the same signal twice. Bound tail influence.
            logits = (shift.clip(-1.75, 1.75) @ self.precision @ self.z.T).clip(-4, 4)
            return 0.97 * softmax(np.log(base) + logits, axis=1) + 0.03 * flat

        return kernel, flat, tilt(flat, target), tilt(kernel, target - kernel @ self.z)

    def predict(self, query, weights):
        alpha = np.asarray(weights, float)
        if (alpha.shape != (len(NAMES),) or not np.isfinite(alpha).all()
                or (alpha < 0).any() or abs(alpha.sum() - 1) > 1e-8):
            raise ValueError("Invalid mixture")
        if np.ndim(query) != 1:
            raise ValueError("Expected one game")
        w = sum(a * comp[0] for a, comp in zip(alpha, self.components(query)))
        return w / w.sum()

    def effective(self, w):
        if self.sport == "tennis":
            w = w.reshape(2, -1).sum(axis=0)
        return float(1 / (w @ w))


def learn(probs, truth):
    """Minimise validation four-way Brier loss with a weak pull to the original kernel."""
    probs = np.asarray(probs)
    x = probs.reshape(-1, probs.shape[-1])
    y = np.asarray(truth).ravel()
    base = np.zeros(x.shape[1])
    base[0] = 1.0
    if not len(x) or len(y) != len(x) or not np.isfinite(x).all() or not np.isfinite(y).all():
        raise ValueError("Invalid validation data")
    # A fixed penalty equivalent to a small number of games. Each game has nine grids.
    gram = x.T @ x / 9 + 2 * np.eye(len(base))
    target = x.T @ y / 9 + 2 * base

    def objective(a):
        return a @ gram @ a - 2 * a @ target, 2 * (gram @ a - target)

    opt = minimize(objective, base, jac=True, method="SLSQP", bounds=[(0, 1)] * len(base),
                   constraints={"type": "eq", "fun": lambda a: a.sum() - 1},
                   options={"ftol": 1e-10})
    if not opt.success:
        raise ValueError(opt.message)
    a = opt.x.clip(0, 1)
    return a / a.sum()
