"""Regenerate deterministic carbon-scenario examples; no crypto runs implied."""
from pathlib import Path
import json
from dataclasses import asdict
from vpg_abpre_toolkit.carbon_scheduler import solve_dispatch

ROOT=Path(__file__).resolve().parent.parent
OUT=ROOT/'results'

def main():
    OUT.mkdir(exist_ok=True)
    rows=[]
    for mode in ('price_markup','scenario_cvar'):
        for price in (20,40,60,80,100):
            for risk in (0,1,2):
                r=solve_dispatch(price, 0, risk, model=mode)
                if not r.converged or r.balance_residual_mwh > 1e-7 or r.optimality_residual>1e-7:
                    raise RuntimeError('Failed validated dispatch grid')
                rows.append(asdict(r))
    (OUT/'carbon_v0.1.19.json').write_text(json.dumps({'scenario':'synthetic reproducible 24 period example',
                                                        'models':['price_markup','scenario_cvar'],
                                                        'grid':rows},indent=2)+'\n')
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,ax=plt.subplots(figsize=(8,4.8))
    for mode in ('price_markup','scenario_cvar'):
        subset=[r for r in rows if r['model']==mode and r['risk_aversion']==1]
        ax.plot([r['carbon_price'] for r in subset], [r['high_carbon_share']*100 for r in subset],
                marker='o',label=mode)
    ax.set(xlabel='Nominal carbon price (USD/tCO2)',ylabel='High-carbon generation (%)',
           title='Reproducible synthetic dispatch: two distinct risk models')
    ax.grid(alpha=.2);ax.legend();fig.tight_layout()
    fig.savefig(OUT/'fig_v019_cvar_comparison.png',dpi=200)
    plt.close(fig)
    print(OUT/'carbon_v0.1.19.json')

if __name__=='__main__':main()
