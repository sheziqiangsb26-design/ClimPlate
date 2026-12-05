"""Known-answer checks for the 15 daily and three monthly annual kernels."""
from cftime import datetime
import numpy as np

from indices import calculate
from monthly import summarize


def main():
    pr = np.array([0, 0, 1, 10, 20, 0, 0, 3, 5, 0], dtype=float)[:, None]
    tx = np.array([-2, 0, 2, 25, 26, 31, 33, 20, 10, 4], dtype=float)[:, None]
    tn = np.array([-5, -1, 0, 20, 19, 21, 22, 20, -1, -1], dtype=float)[:, None]
    results, counts = calculate(pr, tx, tn)
    expected = {"Rx1d": 20, "Rx5d": 33, "R10mm": 2, "R20mm": 1, "PRCPTOT": 39,
                "SDII": 7.8, "CDD": 2, "CWD": 3, "TXx": 33, "TNn": -5,
                "FD": 4, "SU": 3, "TR": 2, "DTR": 5.5, "FTD": 2}
    assert set(results) == set(expected)
    for method, value in expected.items():
        np.testing.assert_allclose(results[method], value, err_msg=method)
    assert counts["tx+tn"].item() == len(pr)
    pr[0, 0] = np.nan
    incomplete, counts = calculate(pr, tx, tn)
    assert counts["pr"].item() == 9 and np.isnan(incomplete["Rx1d"]).all()
    assert incomplete["TXx"].item() == 33

    months = np.arange(1, 13, dtype=float)[:, None]
    dates = [datetime(2020, month, 1, calendar="gregorian") for month in range(1, 13)]
    tests = {"annual_sum": 78, "max_monthly_total": 12, "annual_mean": 2384 / 366}
    for method, expected_value in tests.items():
        value, count = summarize(months, dates, 2020, method)
        np.testing.assert_allclose(value, expected_value, err_msg=method)
        assert count == 12
    print("15 daily and 3 monthly kernels passed their known-answer checks.")


if __name__ == "__main__":
    main()
