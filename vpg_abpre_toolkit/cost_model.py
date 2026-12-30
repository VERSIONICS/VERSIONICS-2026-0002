# -*- coding: utf-8 -*-
"""
cost_model.py
=============
Generalises the operation-count cost formulas used to compare ABE/PRE
schemes (e.g. "Encryption = 2E + P + H") into re-computable code, so that
the resulting comparison table can be regenerated against *any* measured
atomic-operation timings (see crypto_bench.py) rather than a single
hard-coded set of constants.

The baseline profiles are illustrative operation counts. Substitute
measured timings and protocol-specific counts for a new comparison.
"""
from __future__ import annotations
import math
from dataclasses import dataclass
from typing import Dict, List

# Operation counts per phase: (num_E, num_P, num_M, num_H)
SCHEME_OPCOUNTS: Dict[str, Dict[str, tuple]] = {
    "Baseline A (dual-encryption revocation)":        {"Encrypt": (2, 2, 0, 2), "ReEncrypt": (1, 2, 0, 1), "Decrypt": (0, 2, 1, 0), "Extra": (1, 2, 1, 0)},
    "Baseline B (time-bound semi-trusted authority)":  {"Encrypt": (2, 1, 0, 2), "ReEncrypt": (2, 2, 0, 1), "Decrypt": (0, 1, 2, 0), "Extra": (1, 1, 2, 0)},
    "Baseline C (blockchain-assisted on-chain revocation)": {"Encrypt": (2, 0, 0, 1), "ReEncrypt": (0, 2, 0, 1), "Decrypt": (1, 2, 0, 0), "Extra": (1, 1, 1, 0)},
    "Baseline D (hierarchical elliptic-curve attributes)":  {"Encrypt": (1, 1, 0, 1), "ReEncrypt": (0, 1, 1, 0), "Decrypt": (0, 1, 1, 0), "Extra": (1, 1, 1, 0)},
    "Proposed scheme":        {"Encrypt": (2, 1, 0, 1), "ReEncrypt": (1, 1, 0, 1), "Decrypt": (0, 1, 1, 0), "Extra": (1, 0, 1, 1)},
}

PHASES = ["Encrypt", "ReEncrypt", "Decrypt", "Extra"]


@dataclass
class PhaseCost:
    scheme: str
    phase: str
    n_E: int
    n_P: int
    n_M: int
    n_H: int
    time_ms: float


def phase_time_ms(counts: tuple, atomic_ms: Dict[str, float]) -> float:
    nE, nP, nM, nH = counts
    if any(not isinstance(v, int) or v < 0 for v in counts):
        raise ValueError("operation counts must be nonnegative integers")
    if any(k not in atomic_ms or not isinstance(atomic_ms[k], (int, float)) or not math.isfinite(atomic_ms[k]) or atomic_ms[k] < 0 for k in ("E", "P", "M", "H")):
        raise ValueError("atomic costs must contain finite nonnegative E/P/M/H values")
    return nE * atomic_ms["E"] + nP * atomic_ms["P"] + nM * atomic_ms["M"] + nH * atomic_ms["H"]


def compute_comparison_table(atomic_ms: Dict[str, float],
                              scheme_opcounts: Dict[str, Dict[str, tuple]] = None) -> List[PhaseCost]:
    """Recompute phase costs from the E, P, M and H timings in milliseconds."""
    scheme_opcounts = SCHEME_OPCOUNTS if scheme_opcounts is None else scheme_opcounts
    rows = []
    for scheme, phases in scheme_opcounts.items():
        for phase in PHASES:
            counts = phases[phase]
            t = phase_time_ms(counts, atomic_ms)
            rows.append(PhaseCost(scheme, phase, *counts, time_ms=t))
    return rows


def scheme_totals_ms(atomic_ms: Dict[str, float],
                      scheme_opcounts: Dict[str, Dict[str, tuple]] = None) -> Dict[str, float]:
    """Total time per scheme (sum of Encrypt+ReEncrypt+Decrypt+Extra)."""
    rows = compute_comparison_table(atomic_ms, scheme_opcounts)
    totals: Dict[str, float] = {}
    for r in rows:
        totals[r.scheme] = totals.get(r.scheme, 0.0) + r.time_ms
    return totals


# Independent illustrative data. These entries are not derived from SCHEME_OPCOUNTS.
SCHEME_COMM_BITS: Dict[str, Dict[str, int]] = {
    "Baseline A (dual-encryption revocation)":        {"Encrypt": 960, "ReEncrypt": 960, "Decrypt": 120, "Extra": 120},
    "Baseline B (time-bound semi-trusted authority)":  {"Encrypt": 960, "ReEncrypt": 840, "Decrypt": 120, "Extra": 60},
    "Baseline C (blockchain-assisted on-chain revocation)": {"Encrypt": 840, "ReEncrypt": 660, "Decrypt": 120, "Extra": 60},
    "Baseline D (hierarchical elliptic-curve attributes)":  {"Encrypt": 840, "ReEncrypt": 660, "Decrypt": 100, "Extra": 60},
    "Proposed scheme":        {"Encrypt": 720, "ReEncrypt": 540, "Decrypt": 100, "Extra": 40},
}


def compute_comm_bits_from_opcounts(
    scheme_opcounts: Dict[str, Dict[str, tuple]] = None,
    g1_bits: int = 512,
    gt_bits: int = 3072,
) -> Dict[str, Dict[str, int]]:
    """ILLUSTRATIVE ONLY: infer transmitted elements from operation counts.
    No general implication from E/H to transmitted group elements exists;
    real measurements must use compute_wire_bytes() and a message manifest.
    Defaults now match 64-byte uncompressed BN128 G1 and 384-byte GT
    canonical field-element representations (exact on-wire formats vary).

    This estimate is derived from the counts that scheme_totals_ms
    uses for timing, unlike the hand-authored SCHEME_COMM_BITS table
    above. Modelling choice, stated plainly rather than left implicit:
    each exponentiation (E) and each hash-to-group (H) operation's result
    is assumed to become one transmitted G1 element; each pairing (P)'s
    inputs are assumed already covered by the G1/G2 elements that produced
    them, so pairing itself does not add a further transmitted element in
    this accounting; each target-group multiplication (M) is treated as a
    local combination step during decryption, not a transmitted element.
    This is one plausible, clearly-labelled convention -- not a claim
    that it reproduces any specific published scheme's actual wire
    format, and it is expected to (and does) disagree numerically with
    the illustrative SCHEME_COMM_BITS table above, which is independent
    hand-authored data, not a target this function is trying to match."""
    scheme_opcounts = SCHEME_OPCOUNTS if scheme_opcounts is None else scheme_opcounts
    result = {}
    for scheme, phases in scheme_opcounts.items():
        result[scheme] = {}
        for phase in PHASES:
            n_E, n_P, n_M, n_H = phases[phase]
            g1_elements = n_E + n_H
            gt_elements = 0  # pairing outputs are not counted as transmitted here; see docstring
            result[scheme][phase] = g1_elements * g1_bits + gt_elements * gt_bits
    return result


if __name__ == "__main__":
    demo_atomic = {"E": 1.32, "P": 0.74, "M": 0.0036, "H": 2.94}
    totals = scheme_totals_ms(demo_atomic)
    for scheme, t in totals.items():
        print(f"{scheme}: {t:.2f} ms")


# v0.1.19: protocol-message communication accounting.  Counts of crypto
# operations do NOT imply transmissions. Use a manifest of actual objects.
from dataclasses import dataclass as _wire_dataclass
from typing import Mapping as _Mapping


@_wire_dataclass(frozen=True)
class SerializationProfile:
    curve: str = "bn128"
    g1_bytes: int = 64     # x/y in Fq, uncompressed (2 x 32 bytes)
    g2_bytes: int = 128    # 2 x Fq2 = 4 x 32 bytes
    gt_bytes: int = 384    # Fq12 = 12 x 32 bytes
    scalar_bytes: int = 32

    def __post_init__(self):
        if self.curve != "bn128" or any(getattr(self, f) <= 0 for f in ("g1_bytes", "g2_bytes", "gt_bytes", "scalar_bytes")):
            raise ValueError("use an explicitly supported curve and strictly positive lengths")


@_wire_dataclass(frozen=True)
class WireBreakdown:
    cryptographic_bytes: int
    metadata_bytes: int
    payload_bytes: int
    total_bytes: int
    total_bits: int


def compute_wire_bytes(elements: _Mapping[str, int], *, metadata_bytes: int = 0,
                       payload_bytes: int = 0, profile: SerializationProfile = None) -> WireBreakdown:
    """Measure an explicitly specified message's encoded objects.

    ``elements`` must name the objects *actually transmitted*: g1/g2/gt/
    scalar. Non-cryptographic payload and encoding/metadata lengths are
    supplied separately.  This is a byte-accounting model, not a wire capture.
    """
    profile = SerializationProfile() if profile is None else profile
    if not isinstance(metadata_bytes, int) or metadata_bytes < 0 or not isinstance(payload_bytes, int) or payload_bytes < 0:
        raise ValueError("metadata_bytes and payload_bytes must be nonnegative integers")
    size_map = {"g1": profile.g1_bytes, "g2": profile.g2_bytes, "gt": profile.gt_bytes, "scalar": profile.scalar_bytes}
    result = 0
    for element, count in elements.items():
        if element not in size_map or not isinstance(count, int) or count < 0:
            raise ValueError("element names must be g1/g2/gt/scalar with nonnegative integer counts")
        result += count * size_map[element]
    total = result + metadata_bytes + payload_bytes
    return WireBreakdown(result, metadata_bytes, payload_bytes, total, total * 8)


def compute_wire_by_phase(message_manifest: _Mapping[str, _Mapping[str, dict]], *,
                          profile: SerializationProfile = None) -> dict:
    """A scheme->phase manifest explicitly identifying transmitted objects.

    No default manifest is supplied: operation-count profiles alone cannot
    determine communication traffic. Missing scheme/phase declarations
    must not be fabricated.
    """
    return {scheme: {phase: compute_wire_bytes(spec.get("elements", {}),
                                              metadata_bytes=spec.get("metadata_bytes", 0),
                                              payload_bytes=spec.get("payload_bytes", 0),
                                              profile=profile)
                     for phase, spec in phases.items()}
            for scheme, phases in message_manifest.items()}
