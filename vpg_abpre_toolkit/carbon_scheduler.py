"""Reproducible two-source 24-period convex dispatch (v0.1.19).

Two deliberately distinct risk models:
* price_markup: historical v0.1.18 heuristic, price*(1+.15*risk_aversion).
* scenario_cvar: finite discrete carbon-price scenarios and Rockafellar--
  Uryasev CVaR_α of *carbon expenditure*.  The objective is expected total
  generation cost + lambda*CVaR_α(carbon expenditure). With nonnegative
  emissions and a COMMON scenario price multiplier across periods, the
  CVaR term is linear in aggregate exposed emissions, allowing a proven
  separable analytical solution, independently verifiable using SLSQP.

No claim is made that this compact scenario model reproduces the original
steel-plant study's complete robust/CVaR scheduling model or real grid data.
All parameters and the random-seed-generated illustrative demand are explicit.
Reported cost is the expected/basic operating cost, while planning objective
includes the additional risk penalty and is separately reported.
"""
from __future__ import annotations
from dataclasses import dataclass
import math
from typing import List, Sequence, Tuple
import numpy as np
from scipy.optimize import minimize, Bounds


@dataclass
class ScheduleResult:
    carbon_price: float
    growth_rate: float
    risk_aversion: float
    total_cost_usd_per_day: float
    high_carbon_share: float
    converged: bool = True
    model: str = "price_markup"
    solver: str = "analytic"
    objective_value_usd: float = 0.0
    cvar_carbon_cost_usd: float = 0.0
    balance_residual_mwh: float = 0.0
    optimality_residual: float = 0.0
    max_reference_error: float = 0.0


def weighted_var_cvar(values: Sequence[float], probabilities: Sequence[float], alpha: float) -> Tuple[float, float]:
    """Discrete weighted upper-tail VaR and CVaR, including threshold atoms.

    CVaR := min_eta eta + E[(loss-eta)_+] / (1-alpha).
    """
    if not 0 < alpha < 1:
        raise ValueError("CVaR confidence alpha must be in (0,1)")
    v, p = np.asarray(values, dtype=float), np.asarray(probabilities, dtype=float)
    if v.ndim != 1 or p.shape != v.shape or len(v) == 0 or not np.all(np.isfinite(v)) or not np.all(np.isfinite(p)) or np.any(p < 0):
        raise ValueError("values and probability vectors must be finite and aligned")
    if abs(float(np.sum(p))-1.0) > 1e-10:
        raise ValueError("scenario probabilities must sum to one")
    idx = np.argsort(v)
    vv, pp = v[idx], p[idx]
    pos = min(int(np.searchsorted(np.cumsum(pp), alpha, side="left")), len(vv)-1)
    eta = float(vv[pos])
    return eta, float(eta + np.dot(pp, np.maximum(vv-eta, 0.0))/(1.0-alpha))


def _model_demand(T: int, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    return np.clip(40.0 + 8.0*np.sin(np.linspace(0, 2*np.pi, T)) + rng.normal(0, 1.5, T), 20, None)


def _check_params(carbon_price, growth_rate, risk_aversion, T, seed, scenario_multipliers, probabilities, alpha):
    if type(T) is not int or T < 1 or T > 8760 or type(seed) is not int or seed < 0:
        raise ValueError("T must be 1..8760 and seed a nonnegative integer")
    for name, v in (("carbon_price",carbon_price), ("growth_rate",growth_rate), ("risk_aversion",risk_aversion)):
        if not isinstance(v, (int, float)) or not math.isfinite(v):
            raise ValueError(name + " must be finite")
    if carbon_price < 0 or growth_rate <= -100 or risk_aversion < 0:
        raise ValueError("carbon price/risk must be nonnegative and growth > -100%")
    m, p = np.asarray(scenario_multipliers, dtype=float), np.asarray(probabilities, dtype=float)
    if m.ndim != 1 or m.size == 0 or not np.all(np.isfinite(m)) or np.any(m < 0):
        raise ValueError("scenario multipliers must be nonnegative and finite")
    weighted_var_cvar(m,p,alpha)


def solve_dispatch(carbon_price: float, growth_rate: float, risk_aversion: float,
                   T: int = 24, seed: int = 0, *, model: str = "price_markup",
                   solver: str = "analytic", alpha: float = 0.75,
                   scenario_multipliers: Sequence[float] = (0.7, 1.0, 1.3, 1.6),
                   probabilities: Sequence[float] = (0.25, 0.25, 0.25, 0.25)) -> ScheduleResult:
    """Solve with analytical optimum or independently checked SLSQP.

    Historical price_markup remains the default for comparability with 0.1.18.
    `scenario_cvar` is a real discrete scenario-CVaR model; no simulated
    CVaR numbers are substituted. The analytic derivation holds ONLY for the
    declared common price-multiplier scenarios and separable quadratic costs.
    """
    if model not in ("price_markup", "scenario_cvar") or solver not in ("analytic", "slsqp"):
        raise ValueError("model must be price_markup/scenario_cvar; solver analytic/slsqp")
    _check_params(carbon_price, growth_rate, risk_aversion, T, seed, scenario_multipliers, probabilities, alpha)
    demand = _model_demand(T, seed)
    cb_low, cb_high, q_low, q_high, kappa = 22.0, 15.0, 0.45, 0.50, 0.35
    base_prices = carbon_price * np.power(1.0 + growth_rate/100.0, np.arange(T) / T)
    mean_factor = float(np.dot(probabilities, scenario_multipliers))
    _, tail_factor = weighted_var_cvar(scenario_multipliers, probabilities, alpha)
    if model == "price_markup":
        planning_prices = base_prices * (1.0 + 0.15*risk_aversion)
        reporting_prices = base_prices
        tail_factor_for_cost = 0.0
    else:
        # E[carbon spend] + lambda*CVaR(carbon spend). Every scenario's
        # expense is multiplier * sum_t(base_price_t*kappa*h_t), a positive
        # scale of one common factor; CVaR is positively homogeneous.
        planning_prices = base_prices * (mean_factor + risk_aversion*tail_factor)
        reporting_prices = base_prices * mean_factor
        tail_factor_for_cost = tail_factor

    # d/dh[ cb_low*(D-h)+q_low/2*(D-h)^2 + cb_high*h + q_high/2*h^2
    #          + kappa * planned_price *h] == 0
    h_analytic = np.clip((cb_low-cb_high+q_low*demand-kappa*planning_prices)/(q_low+q_high), 0, demand)
    def objective(h):
        l = demand-h
        return float(np.sum(cb_low*l+q_low/2*l*l + cb_high*h+q_high/2*h*h + kappa*planning_prices*h))
    def gradient(h):
        return (cb_high-cb_low-q_low*demand)+(q_low+q_high)*h+kappa*planning_prices

    converged = True
    if solver == "slsqp":
        res = minimize(objective, np.clip(0.4*demand,0,demand), jac=gradient, method="SLSQP",
                       bounds=Bounds(np.zeros(T), demand), options={"maxiter":1000,"ftol":1e-11})
        h = np.asarray(res.x, dtype=float)
        converged = bool(res.success)
        if not converged:
            raise RuntimeError("SLSQP did not converge: "+str(res.message))
    else:
        h = h_analytic
    l = demand-h
    balance = float(np.max(np.abs(l+h-demand)))
    g = gradient(h)
    kkt = np.where(h <= 1e-7, np.minimum(g,0.0), np.where(h >= demand-1e-7, np.maximum(g,0.0), g))
    optimality = float(np.max(np.abs(kkt)))
    ref_error = float(np.max(np.abs(h-h_analytic)))
    if balance > 1e-7 or optimality > 1e-4 or ref_error > 1e-3:
        raise RuntimeError(f"dispatch failed primal/KKT/reference check: balance={balance} KKT={optimality} ref={ref_error}")

    baseline_cost = cb_low*l+q_low/2*l*l + cb_high*h+q_high/2*h*h
    reported_cost = float(np.sum(baseline_cost + kappa*reporting_prices*h))
    exposed_carbon_usd = float(np.dot(base_prices, kappa*h))
    cvar = exposed_carbon_usd*tail_factor_for_cost
    return ScheduleResult(carbon_price, growth_rate, risk_aversion, reported_cost,
                          float(np.sum(h)/np.sum(demand)), converged,
                          model=model, solver=solver,
                          objective_value_usd=objective(h), cvar_carbon_cost_usd=cvar,
                          balance_residual_mwh=balance, optimality_residual=optimality,
                          max_reference_error=ref_error)


def sweep_carbon_price(prices: List[float], risk_levels=(0.0,1.0,2.0), *, model: str = "price_markup") -> List[ScheduleResult]:
    return [solve_dispatch(p, growth_rate=0.0, risk_aversion=r, model=model) for r in risk_levels for p in prices]


def sweep_growth_rate(rates: List[float], risk_levels=(0.0,1.0,2.0), base_price: float = 40.0,
                      *, model: str = "price_markup") -> List[ScheduleResult]:
    return [solve_dispatch(base_price, growth_rate=g, risk_aversion=r, model=model) for r in risk_levels for g in rates]


if __name__ == "__main__":
    for r in sweep_carbon_price([20,40,60,80,100]):
        print(r)
