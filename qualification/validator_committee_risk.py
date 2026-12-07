"""Exact sampling-only bounds for the equal-weight TEST registry."""

from fractions import Fraction
from math import comb

from .validator_registry import CAPACITY, MAX_COMMITTEE, _integer


def committee_risk(population, adversarial, size):
    """Probability of exceeding floor((size - 1) / 3) faults without replacement."""
    _integer(population, 1, CAPACITY)
    _integer(adversarial, 0, population)
    _integer(size, 1, min(MAX_COMMITTEE, population))
    honest = population - adversarial
    lower = max((size - 1) // 3 + 1, size - honest)
    upper = min(size, adversarial)
    if lower > upper:
        return Fraction(0)
    term = comb(adversarial, lower) * comb(honest, size - lower)
    total = term
    for faults in range(lower, upper):
        numerator = term * (adversarial - faults) * (size - faults)
        denominator = (faults + 1) * (honest - size + faults + 1)
        term = numerator // denominator
        total += term
    return Fraction(total, comb(population, size))


def horizon_risk(population, adversarial, size, selections):
    """Union bound for repeated draws with the same per-draw risk bound."""
    _integer(selections, 1, CAPACITY)
    return min(Fraction(1), selections * committee_risk(population, adversarial, size))
