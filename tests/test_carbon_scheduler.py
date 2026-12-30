"""Regression tests for synthetic two-source dispatch."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from vpg_abpre_toolkit.carbon_scheduler import solve_dispatch, sweep_carbon_price, sweep_growth_rate

def test_higher_carbon_price_never_decreases_cost():
    r_low = solve_dispatch(carbon_price=20, growth_rate=0, risk_aversion=0.0)
    r_high = solve_dispatch(carbon_price=100, growth_rate=0, risk_aversion=0.0)
    assert r_high.total_cost_usd_per_day >= r_low.total_cost_usd_per_day

def test_higher_carbon_price_never_increases_high_carbon_share():
    r_low = solve_dispatch(carbon_price=20, growth_rate=0, risk_aversion=0.0)
    r_high = solve_dispatch(carbon_price=100, growth_rate=0, risk_aversion=0.0)
    assert r_high.high_carbon_share <= r_low.high_carbon_share

def test_higher_risk_aversion_never_increases_high_carbon_share():
    r_neutral = solve_dispatch(carbon_price=40, growth_rate=0, risk_aversion=0.0)
    r_averse = solve_dispatch(carbon_price=40, growth_rate=0, risk_aversion=2.0)
    assert r_averse.high_carbon_share <= r_neutral.high_carbon_share

def test_risk_aversion_actually_changes_dispatch_not_only_cost():
    """Check that the dispatch mix responds to a change in risk aversion."""
    r_neutral = solve_dispatch(carbon_price=40, growth_rate=0, risk_aversion=0.0)
    r_averse = solve_dispatch(carbon_price=40, growth_rate=0, risk_aversion=2.0)
    assert r_averse.high_carbon_share < r_neutral.high_carbon_share - 1e-6

def test_dispatch_meets_demand_feasibly():
    r = solve_dispatch(carbon_price=40, growth_rate=0, risk_aversion=1.0)
    assert 0.0 <= r.high_carbon_share <= 1.0
    assert r.total_cost_usd_per_day > 0

def test_sweeps_return_expected_lengths():
    prices = [20, 40, 60, 80, 100]
    rows = sweep_carbon_price(prices, risk_levels=(0.0, 1.0, 2.0))
    assert len(rows) == len(prices) * 3
    rates = [0, 2, 4, 6, 8]
    rows2 = sweep_growth_rate(rates, risk_levels=(0.0, 1.0, 2.0))
    assert len(rows2) == len(rates) * 3

def test_dispatch_is_deterministic():
    r1 = solve_dispatch(carbon_price=40, growth_rate=0, risk_aversion=1.0)
    r2 = solve_dispatch(carbon_price=40, growth_rate=0, risk_aversion=1.0)
    assert r1.total_cost_usd_per_day == r2.total_cost_usd_per_day
    assert r1.high_carbon_share == r2.high_carbon_share

