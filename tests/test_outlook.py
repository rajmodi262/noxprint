import numpy as np

from noxprint.outlook import BAND, outlook


def test_steady_truck_is_forecast_to_stay_usual():
    low, middle, high = outlook(np.full(60, 2.0), np.full(60, 2.0))
    assert abs(middle - 1) < 0.01 and low < 1 < high


def test_forecast_follows_a_lasting_rise_and_never_goes_below_zero():
    rise = np.linspace(2, 8, 90)
    assert outlook(np.full(60, 2.0), rise)[1] > np.median(rise[-30:]) / 2
    assert min(outlook(np.zeros(60), np.zeros(60))) >= 0


def test_band_is_the_published_width():
    low, _, high = outlook(np.full(60, 50.0), np.full(60, 50.0))
    assert abs(np.log(high / low) - 2 * BAND) < 0.01


def test_too_little_driving_gives_no_forecast():
    assert outlook(np.full(20, 2.0), np.full(30, 2.0)) is None
