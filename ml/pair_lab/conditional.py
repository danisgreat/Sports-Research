"""Conditional density ratios on observed sport-specific score paths."""

import numpy as np
from scipy.special import expit, logit, softmax

from .mixture import NAMES, Pool

COMPONENTS = (*NAMES, "residual_t", "sport_law")
# Scoring increments for compound Poisson mark models. Estimate the mixture
# from past score frequencies, including multi-point combinations as one mark.
MARKS = {
    "american_football": (2, 3, 6, 7, 8),
    "rugby_union": (3, 5, 7),
    "afl": (1, 6),
}


def compound_table(points, marks):
    """Fit the jump mixture by EM using the compound Poisson recursion."""
    values = np.asarray(points, int)
    counts = np.bincount(values)
    jumps = np.array(marks)
    rates = np.full(len(jumps), max(values.mean(), 0.1) / jumps.sum())
    grid = np.arange(len(counts))
    prior = rates.copy()
    for _ in range(24):
        # Unnormalised mass is sufficient for the conditional event counts.
        mass = np.zeros(len(counts))
        mass[0] = 1.0
        for score in range(1, len(counts)):
            valid = jumps <= score
            mass[score] = (
                (rates[valid] * jumps[valid]) @ mass[score - jumps[valid]] / score
            )
        valid = (counts > 0) & (mass > 0)
        expected = np.zeros_like(rates)
        for i, jump in enumerate(jumps):
            mask = valid & (grid >= jump)
            expected[i] = rates[i] * (
                (counts[mask] / mass[mask]) @ mass[grid[mask] - jump]
            )
        rates = (expected + 12 * prior) / (counts[valid].sum() + 12)
    # Under exponential tilting, each event intensity is multiplied by exp(t * jump).
    tilt = np.linspace(-3, 1, 1601)
    means = np.exp(np.outer(tilt, jumps)) @ (rates * jumps)
    return means, tilt


def quadratic(values, mean, inverse):
    return ((values - mean) @ inverse * (values - mean)).sum(axis=1)


def precision(residual):
    covariance = residual.T @ residual / len(residual)
    return np.linalg.inv(0.95 * covariance + 0.05 * np.eye(residual.shape[1]))


class ConditionalPool(Pool):
    """Add two conditional laws to the earlier four-component ensemble."""

    def __init__(self, sport, archive):
        super().__init__(sport, archive)
        realised = self.paths[:, : self.k]
        self.location = realised.mean(axis=0)
        self.units = realised.std(axis=0).clip(0.5)
        self.observed = (realised - self.location) / self.units
        self.expected = (self.pred - self.location) / self.units
        self.adjustment = self.expected.mean(axis=0)
        centered = self.expected - self.adjustment
        # Side-order augmentation must not double a tennis match's information.
        penalty = 30 if sport == "tennis" else 15
        self.slope = np.linalg.solve(
            centered.T @ centered + penalty * np.eye(self.k),
            centered.T @ self.observed + penalty * np.eye(self.k),
        )
        self.bias = len(archive) / (len(archive) + 100) * self.adjustment
        residual = self.observed - centered @ self.slope
        self.inverse = precision(residual)
        self.prior_distance = quadratic(self.observed, 0, precision(self.observed))
        self.residual_distance = quadratic(self.observed, 0, self.inverse)
        self.counts = self.axes(realised)
        self.mark_table = None
        if sport in MARKS:
            self.mark_table = compound_table(self.counts.ravel(), MARKS[sport])
        if sport == "tennis":
            # Symmetric logistic calibration of the actual set winner, not games won.
            x = self.expected[:, 0]
            beta = 1.0
            for _ in range(12):
                p = expit(beta * x)
                beta += (x @ (self.paths[:, 2] - p) - 10 * beta) / (
                    (x * x) @ (p * (1 - p)) + 10
                )
            self.beta = beta

    def axes(self, values):
        u, v = values[:, :2].T
        if self.sport == "soccer":
            return np.column_stack([u, v - u])
        if self.sport in {"tennis", "cricket", "basketball", "corners"}:
            return values
        return np.column_stack([(v + u) / 2, (v - u) / 2])

    def residual_ratio(self, target):
        # Conditional vs unconditional multivariate Student densities.
        # df=7, covariance to scale conversion (df - 2)/df. Constants cancel.
        weighted = target @ self.inverse
        dist = self.residual_distance + (weighted * target).sum(axis=1, keepdims=True)
        dist -= 2 * weighted @ self.observed.T
        return (
            (7 + self.k)
            / 2
            * (np.log1p(self.prior_distance / 5) - np.log1p(dist.clip(0) / 5))
        )

    def sport_ratio(self, target):
        if self.sport == "basketball":
            # Gaussian conditional vs unconditional margin and total densities.
            return target @ self.inverse @ self.observed.T + 0.5 * (
                self.prior_distance - self.residual_distance
            )
        if self.sport == "tennis":
            # Conditional winner mixture. The two empirical game-score distributions
            # preserve tiebreaks and matches won despite a negative games differential.
            return np.outer(self.beta * target[:, 0], self.paths[:, 2] - 0.5)
        means = self.axes(self.location + self.units * target).clip(0.05)
        base = self.counts.mean(axis=0).clip(0.05)
        if self.mark_table is not None:
            theta = np.interp(means, *self.mark_table) - np.interp(
                base, *self.mark_table
            )
        elif self.sport in {"baseball", "rugby_league", "cricket", "corners"}:
            # NB2 moment dispersion for each count. Zero dispersion gives the Poisson limit.
            alpha = ((self.counts.var(axis=0) - base) / base**2).clip(0)
            theta = np.log(means / base) - np.log(
                (1 + alpha * means) / (1 + alpha * base)
            )
            if self.sport == "cricket":
                theta[:, 1] = logit((means[:, 1] / 10).clip(0.005, 0.995)) - logit(
                    np.clip(base[1] / 10, 0.005, 0.995)
                )
        else:
            # Hockey goals per side and soccer goals in disjoint halves.
            theta = np.log(means / base)
        return theta @ (self.counts - base).T

    def components(self, queries):
        q = np.atleast_2d(np.asarray(queries, float))
        original = super().components(q)
        target = (
            ((q - self.location) / self.units - self.adjustment) @ self.slope
            + self.adjustment
            - self.bias
        )
        target = target.clip(-3, 3)
        extra = []
        for law in (self.residual_ratio, self.sport_ratio):
            ratios = law(target)
            # Reference the mean before capping to avoid dependence on row-wise constants.
            ratios -= ratios.mean(axis=1, keepdims=True)
            extra.append(softmax(ratios.clip(-6, 6), axis=1))
        return (*original, *extra)

    def predict(self, query, weights):
        alpha = np.asarray(weights, float)
        if (
            alpha.shape != (len(COMPONENTS),)
            or not np.isfinite(alpha).all()
            or (alpha < 0).any()
            or abs(alpha.sum() - 1) > 1e-8
            or np.ndim(query) != 1
        ):
            raise ValueError("Invalid forecast mixture or query")
        w = sum(
            a * component[0]
            for a, component in zip(alpha, self.components(query), strict=True)
        )
        return w / w.sum()
