# Archive checks for vpg-abpre-toolkit 0.1.19

VERSIONICS-2026-0002 · 30 December 2026 · Linux x86-64 · CPython 3.12.16 · NumPy 2.3.5 · SciPy 1.17.0 · Matplotlib 3.10.8 · pytest 8.4.2

| Check | Outcome |
| --- | --- |
| Supplied software, selected tests | 51 passed |
| VERSIONICS source archive, same tests | 51 passed |
| Installed VERSIONICS wheel, same tests | 51 passed |
| Synthetic dispatch grid | All 30 cases reproduced |
| Example JSON and comparison image | Byte-identical to the reference outputs in this environment |

Of the 51 checks, 48 cover numerical routines, serialization, basic timing and a mock provider interface. Three inspect Solidity source text. These counts describe repeated runs of the same cases.

The four Python package files have unchanged executable logic after excluding docstrings. In the reference contract, only comments and whitespace changed. The example generator creates its output directory if absent. Packaging metadata, citation and documentation were prepared for this archive. The wheel carries the build tag `1versionics`.

The checks used the available numerical dependencies and an offline wheel installation without resolving new dependencies. They exclude live py_ecc measurements, a real ABE/PRE provider, contract compilation and deployment, gas measurements, other operating systems and security auditing. No earlier release measurements are reported here.

To verify the downloaded wheel, source ZIP and sample JSON together, put them in one directory with the supplied checksum file and run `sha256sum -c SHA256SUMS.txt`. The checksums apply to the named release files. GitHub also generates separate source archives.
