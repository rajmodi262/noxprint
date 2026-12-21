"""Cold-Start Key: use cold-catalyst driving as a stand-in for the missing NOx sensor before the catalyst.

A cold SCR catalyst removes little NOx, so the tailpipe then shows roughly what the engine makes.
Comparing hot driving with that reference gives an estimate of catalyst efficiency from one sensor.
It is an estimate: engines may run differently when cold, and no upstream sensor was available to check it.
"""
import numpy as np

COLD_C, HOT_C = (100.0, 175.0), (250.0, 400.0)
TYPICAL = 3.7        # g NOx per kg CO2, used when a truck has no cold driving (development-set typical value)
PLAUSIBLE = (1.0, 15.0)


def ratio_between(d, low, high, need=120):
    """Grams of NOx per kilogram of CO2 while the exhaust is between two temperatures, or NaN if data is short."""
    ok = (d.exhaust_c >= low) & (d.exhaust_c < high) & (d.zero_check != 1) & (d.regen != 1) & (d.co2_gs > 1) & d.nox_gs.notna()
    return float(d.nox_gs[ok].sum() / d.co2_gs[ok].sum() * 1000) if ok.sum() >= need else np.nan


def reference(d):
    """(engine-out estimate in g/kg CO2, True if measured on this truck)."""
    r = ratio_between(d, *COLD_C)
    return (r, True) if PLAUSIBLE[0] <= r <= PLAUSIBLE[1] else (TYPICAL, False)


def efficiency(d):
    """Estimated catalyst efficiency in percent while hot, or NaN without a cold reference of its own."""
    ref, own = reference(d)
    return 100 * (1 - ratio_between(d, *HOT_C) / ref) if own else np.nan


def wake_up_curve(d, edges=np.arange(75, 426, 25)):
    """Efficiency by exhaust temperature: the catalyst 'waking up' as it warms."""
    ref, _ = reference(d)
    return (edges[:-1] + edges[1:]) / 2, np.array([100 * (1 - ratio_between(d, a, b, 60) / ref) for a, b in zip(edges[:-1], edges[1:])])
