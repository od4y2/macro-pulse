"""U08 independent regression pins (main, BEFORE dispatch).

Computes OLS / Pearson / 95% slope-interval reference values from the REAL
U07 Phillips USA paired sample using an INDEPENDENT code path:
  - slope/intercept/SE via numpy.polyfit(..., cov=True)  (linalg, not the
    manual Sxy/Sxx formula B will implement);
  - Pearson r via numpy.corrcoef;
  - the Student-t 97.5th percentile via NUMERICAL INTEGRATION of the t PDF
    (fine-grid cumulative trapezoid), independent of B's incomplete-beta
    inverse. Published t constants are printed alongside as a cross-check.

No secrets; reads only the local query service. Synthetic hand fixture is
isolated and labelled. Run: PYTHONPATH=src python evidence/U08/make_regression_pins.py
"""

from __future__ import annotations

import math

import numpy as np

from macropulse.views import pairing
from macropulse.views.fetch import fetch_observations

API = "http://127.0.0.1:8000"

# Published two-sided 95% Student-t critical values (cross-check only).
T_PUBLISHED = {
    1: 12.706204736432095, 2: 4.302652729911275, 3: 3.182446305284263,
    4: 2.7764451051977987, 5: 2.5705818366147395, 10: 2.2281388519649385,
    15: 2.131449545559323, 16: 2.119905299221011, 17: 2.1098155778331806,
    30: 2.0422724563012373, 32: 2.036933343460101, 60: 2.0002978220142578,
    120: 1.9799304050997283,
}


def t_ppf_975_numeric(df: int) -> float:
    """Independent t quantile by integrating the t PDF (no scipy)."""
    logc = (math.lgamma((df + 1) / 2) - math.lgamma(df / 2)
            - 0.5 * math.log(df * math.pi))
    c = math.exp(logc)
    grid = np.linspace(0.0, 60.0, 600001)
    pdf = c * (1.0 + grid * grid / df) ** (-(df + 1) / 2)
    cum = np.concatenate(([0.0], np.cumsum((pdf[1:] + pdf[:-1]) / 2 * np.diff(grid))))
    # CDF(t) = 0.5 + cum; want 0.975 -> cum = 0.475
    return float(np.interp(0.475, cum, grid))


def ols_reference(xs: list[float], ys: list[float]) -> dict:
    x = np.asarray(xs, dtype=float)
    y = np.asarray(ys, dtype=float)
    n = len(x)
    out = {"n": n}
    if n < 2:
        out["status"] = "insufficient_n"
        return out
    coef, cov = np.polyfit(x, y, 1, cov=True)
    slope, intercept = float(coef[0]), float(coef[1])
    se = float(math.sqrt(cov[0, 0]))
    r = float(np.corrcoef(x, y)[0, 1])
    yhat = intercept + slope * x
    sse = float(np.sum((y - yhat) ** 2))
    sst = float(np.sum((y - y.mean()) ** 2))
    r2 = 1.0 - sse / sst if sst > 0 else None
    df = n - 2
    out.update(slope=slope, intercept=intercept, r=r, r_squared=r2,
               slope_std_err=se, df=df, sse=sse, sst=sst)
    sxx = float(np.sum((x - x.mean()) ** 2))
    if sxx == 0:
        out["status"] = "constant_x"
        return out
    if sst == 0:
        out["status"] = "constant_y"
        return out
    if df < 1:
        out["status"] = "insufficient_df"
        out["ci"] = None
        return out
    t = t_ppf_975_numeric(df)
    out["t_975"] = t
    out["t_published"] = T_PUBLISHED.get(df)
    out["ci_low"] = slope - t * se
    out["ci_high"] = slope + t * se
    out["status"] = "ok"
    return out


def show(tag: str, xs, ys) -> None:
    print(f"--- {tag} ---")
    ref = ols_reference(xs, ys)
    for k, v in ref.items():
        print(f"  {k}: {v!r}")


def main() -> None:
    # Hand fixture (ISOLATED SYNTHETIC).
    show("SYNTHETIC hand fixture X=[1,2,3,4] Y=[2,3,5,6]",
         [1, 2, 3, 4], [2, 3, 5, 6])

    # Real Phillips USA annual k=0 via the U07 engine.
    x_obs = fetch_observations(API, "unemployment_rate", "USA", vintage_mode="latest")
    y_obs = fetch_observations(API, "cpi_inflation", "USA", vintage_mode="latest")
    sample = pairing.build_pair_sample(
        x_obs, y_obs, x_indicator="unemployment_rate", y_indicator="cpi_inflation",
        mode="time_series", lag_steps=0, x_transform="level", y_transform="level",
        country_order=["USA"],
    )
    pts = sorted(sample.points, key=lambda p: p.y_period)
    xs = [p.x_value for p in pts]
    ys = [p.y_value for p in pts]
    years = [int(p.y_period[:4]) for p in pts]
    print(f"\n=== REAL Phillips USA: n={len(pts)} span {years[0]}-{years[-1]} ===")
    show("FULL sample", xs, ys)

    # Editable windows (membership by Y observation year, inclusive).
    latest = max(years)
    for (a, b) in [(1990, 2007), (2008, 2019), (2020, latest)]:
        idx = [i for i, yr in enumerate(years) if a <= yr <= b]
        wx = [xs[i] for i in idx]
        wy = [ys[i] for i in idx]
        wy_years = [years[i] for i in idx]
        cov = f"{min(wy_years)}-{max(wy_years)}" if wy_years else "none"
        print(f"\n=== WINDOW {a}-{b} (actual coverage {cov}, n={len(idx)}) ===")
        show(f"window {a}-{b}", wx, wy)

    # t critical cross-check (numeric vs published).
    print("\n=== t_0.975 numeric vs published ===")
    for df in sorted(T_PUBLISHED):
        tn = t_ppf_975_numeric(df)
        print(f"  df={df}: numeric={tn:.10f} published={T_PUBLISHED[df]:.10f} "
              f"absdiff={abs(tn - T_PUBLISHED[df]):.2e}")


if __name__ == "__main__":
    main()
