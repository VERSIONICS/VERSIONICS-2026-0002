# vpg-abpre-toolkit 0.1.19

**Software archive** · VERSIONICS-2026-0002 · **Research release candidate**

[Download this version](https://github.com/VERSIONICS/VERSIONICS-2026-0002/releases/tag/v0.1.19) · [Catalog record](https://versionics.github.io/Software-Catalog/?id=VERSIONICS-2026-0002) · [Verification](CHECKS.md)

Chuanhao Nie and Chengyang Nie · [MIT license](LICENSE)

The toolkit lets researchers vary the cost of individual operations, estimate message sizes from explicit inventories and compare two carbon-pricing models in a synthetic power grid. A separate Solidity example illustrates a role-based request workflow.

## Run a dispatch example

Use an activated Python 3.9+ virtual environment. From the directory containing the downloaded wheel, run the commands below.

```shell
python -m pip install vpg_abpre_toolkit-0.1.19-1versionics-py3-none-any.whl
python -c "from vpg_abpre_toolkit.carbon_scheduler import solve_dispatch; print(solve_dispatch(40, 0, 1, model='scenario_cvar'))"
```

Alternatively, extract the VERSIONICS source ZIP and run the following commands from the directory containing `pyproject.toml`.

```shell
python -m pip install ".[test]"
python -m pytest -q tests
python scripts/generate_v019_results.py
```

The last command writes `results/carbon_v0.1.19.json` and `results/fig_v019_cvar_comparison.png`. It overwrites the two example output files on subsequent runs. The grid has two models, five carbon prices and three risk weights. Each of the 30 cases covers 24 synthetic periods. The markup rule adjusts the price directly. The scenario model accounts for tail risk in carbon expenditure.

## What the software covers

- `carbon_scheduler.py` computes a two-source dispatch and supports an independent SLSQP check.
- `cost_model.py` applies illustrative operation counts to supplied timings. Its explicit message inventories support byte accounting.
- `crypto_bench.py` measures selected library operations. The default hash timing in 0.1.19 covers SHA-256 alone.
- `scripts/abpre_e2e_adapter.py` defines an interface for an external provider. The included mock checks interface behavior only.
- `contracts/SecureVPPGridScheduler.sol` is an unaudited reference for isolated testing.

These examples use synthetic inputs. Operation timings and illustrative counts cannot establish end-to-end protocol performance or security. The toolkit is for research use. It has not been validated for live grid operations or production blockchain deployment.

## Citation and scope

Nie, Chuanhao and Chengyang Nie (2026). *vpg-abpre-toolkit* (version 0.1.19, VERSIONICS build 1versionics). [GitHub release](https://github.com/VERSIONICS/VERSIONICS-2026-0002/releases/tag/v0.1.19).

The supplied candidate metadata is dated 20 October 2026. VERSIONICS archived the software on 30 December 2026. This curated distribution retains the computational logic, edits internal explanatory text and supplies a focused test set. The wheel contains the Python package. Download the source ZIP for tests, examples and the reference contract.
