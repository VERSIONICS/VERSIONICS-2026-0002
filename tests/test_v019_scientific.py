"""v0.1.19 deterministic scientific-model and serialization regression checks."""
import math
import pytest
from vpg_abpre_toolkit.carbon_scheduler import solve_dispatch, weighted_var_cvar
from vpg_abpre_toolkit.cost_model import (compute_wire_bytes, SerializationProfile,
                                         compute_wire_by_phase, phase_time_ms)
from vpg_abpre_toolkit.crypto_bench import bench_hash


def test_sha256_not_conflated_with_hash_to_group():
    r = bench_hash(n_trials=6)
    assert r.algorithm_id == 'sha256'
    assert r.mean_ms > 0
    assert len(r.samples_ms) == 6
    with pytest.raises(ValueError):
        bench_hash(5, mode='rfc9380')  # unimplemented -- never pretend RFC-compliant


def test_wire_accounting_bn128_uncompressed():
    result = compute_wire_bytes({'g1':2, 'g2':1, 'gt':0,'scalar':1},metadata_bytes=12,payload_bytes=5)
    assert result.cryptographic_bytes == (2*64+128+32)
    assert result.total_bytes == 305 and result.total_bits == 2440
    manifest = {'Example':{'Encrypt':{'elements':{'g1':2},'metadata_bytes':4}}}
    assert compute_wire_by_phase(manifest)['Example']['Encrypt'].total_bytes == 132


def test_opcount_is_not_a_wire_format():
    with pytest.raises(ValueError):
        compute_wire_bytes({'unknown_group':1})
    with pytest.raises(ValueError):
        compute_wire_bytes({'g1':-1})
    with pytest.raises(ValueError):
        phase_time_ms((1,2,-3,4),{'E':1,'P':1,'M':1,'H':1})
    with pytest.raises(ValueError):
        phase_time_ms((1,2,3,4),{'E':1,'P':-1,'M':1,'H':1})


def test_discrete_cvar_known_values():
    var, cvar = weighted_var_cvar((0.7,1.0,1.3,1.6),(.25,)*4, .75)
    assert var == pytest.approx(1.3)
    assert cvar == pytest.approx(1.6)
    with pytest.raises(ValueError):
        weighted_var_cvar([1,2],[.6,.6],.95)


@pytest.mark.parametrize('mode',['price_markup','scenario_cvar'])
@pytest.mark.parametrize('price',[0,20,40,100,400])
@pytest.mark.parametrize('risk',[0,1,2])
def test_analytic_dispatch_kkt_for_modes(mode,price,risk):
    r=solve_dispatch(price,0,risk,model=mode)
    assert r.converged
    assert r.balance_residual_mwh < 1e-8
    assert r.optimality_residual < 1e-7
    assert 0 <= r.high_carbon_share <= 1
    assert math.isfinite(r.total_cost_usd_per_day)
    assert r.objective_value_usd >= 0
    if mode == 'scenario_cvar':
        assert r.objective_value_usd+1e-6 >= r.total_cost_usd_per_day


@pytest.mark.parametrize('mode',['price_markup','scenario_cvar'])
def test_slsqp_crosschecks_analytical_solution(mode):
    r1=solve_dispatch(40,0,1,model=mode,solver='analytic')
    r2=solve_dispatch(40,0,1,model=mode,solver='slsqp')
    assert r2.converged
    assert r1.objective_value_usd == pytest.approx(r2.objective_value_usd, abs=.01)
    assert r1.high_carbon_share == pytest.approx(r2.high_carbon_share, abs=1e-4)


@pytest.mark.parametrize('args',[(float('nan'),0,1),(20,-100,1),(-1,0,1),(20,0,-1)])
def test_invalid_risk_inputs_rejected(args):
    with pytest.raises(ValueError):
        solve_dispatch(*args)
