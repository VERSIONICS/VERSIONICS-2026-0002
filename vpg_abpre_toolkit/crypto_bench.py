"""Re-measurable *labelled* atomic cryptographic-operation benchmarks (v0.1.19).

E = py_ecc BN128 G1 scalar multiplication (additive analogue of exponentiation).
P = py_ecc BN128 pairing; M = BN128 GT multiplication.
H = SHA-256 digest ONLY by default.  The v0.1.18 H operation, SHA-256 plus
G1 scalar multiplication, remains explicitly available as ``legacy_hash_to_g1``;
it is **not** a standard hash-to-curve algorithm.  Changing H semantics changes
scheme totals and means that v0.1.18 saved timings must not be relabelled as
v0.1.19 measurements.  An actual RFC 9380 mapping should be benchmarked on an
identified curve/library before being called hash-to-curve.

Benchmarks precompute randomized operands outside timed regions, warm up each
operation, keep raw samples, and describe the runtime environment. They remain
implementation-specific, not constant-time security validations.
"""
from __future__ import annotations
from dataclasses import dataclass, asdict, field
import hashlib
import platform
import random
import statistics
import sys
import time
from typing import Callable, Dict, List


@dataclass
class OpTiming:
    op: str
    mean_ms: float
    stdev_ms: float
    n_trials: int
    backend: str = ""
    median_ms: float = 0.0
    p95_ms: float = 0.0
    min_ms: float = 0.0
    max_ms: float = 0.0
    warmup: int = 0
    samples_ms: List[float] = field(default_factory=list)
    python: str = ""
    platform: str = ""
    algorithm_id: str = ""

    def as_dict(self) -> Dict:
        return asdict(self)


def _time_op(fn: Callable[[int], object], n_trials: int, *, warmup: int = 3,
             batch_size: int = 1) -> OpTiming:
    if not isinstance(n_trials, int) or n_trials < 1:
        raise ValueError("n_trials must be a positive integer")
    if warmup < 0 or batch_size < 1:
        raise ValueError("warmup must be nonnegative and batch_size positive")
    for j in range(warmup):
        fn(j % n_trials)
    samples = []
    for i in range(n_trials):
        begin = time.perf_counter_ns()
        for _ in range(batch_size):
            fn(i)
        samples.append((time.perf_counter_ns() - begin) / (1_000_000 * batch_size))
    ss = sorted(samples)
    p95 = ss[max(0, min(len(ss)-1, (95*len(ss)+99)//100 - 1))]
    return OpTiming("", statistics.mean(samples), statistics.pstdev(samples) if n_trials > 1 else 0.0,
                    n_trials, median_ms=statistics.median(samples), p95_ms=p95,
                    min_ms=ss[0], max_ms=ss[-1], warmup=warmup, samples_ms=samples,
                    python=sys.version.split()[0], platform=platform.platform())


def _bn128():
    try:
        from py_ecc import optimized_bn128 as b
        import py_ecc
    except ImportError as exc:
        raise ImportError("BN128 benchmark requires py_ecc; install with pip install -e .") from exc
    return b, getattr(py_ecc, '__version__', 'unknown')


def bench_exponentiation(n_trials: int = 300, *, seed: int = 1729) -> OpTiming:
    b, version = _bn128()
    rng = random.Random(seed)
    operands = [rng.randrange(1, b.curve_order) for _ in range(n_trials)]
    result = _time_op(lambda i: b.multiply(b.G1, operands[i]), n_trials)
    result.op, result.algorithm_id = "E (BN128 G1 scalar multiplication)", "bn128-g1-scalar-mul"
    result.backend = "py_ecc.optimized_bn128 / " + version
    return result


def bench_pairing(n_trials: int = 30, *, seed: int = 1729) -> OpTiming:
    b, version = _bn128()
    rng = random.Random(seed)
    # Construct input points outside timed region; tiny scalars avoid costly setup.
    inputs = [(b.multiply(b.G2, rng.randrange(1, 12)), b.multiply(b.G1, rng.randrange(1, 12)))
              for _ in range(n_trials)]
    result = _time_op(lambda i: b.pairing(*inputs[i]), n_trials, warmup=1)
    result.op, result.algorithm_id = "P (BN128 bilinear pairing)", "bn128-pairing"
    result.backend = "py_ecc.optimized_bn128 / " + version
    return result


def bench_multiplication(n_trials: int = 1200, *, seed: int = 1729) -> OpTiming:
    b, version = _bn128()
    a = b.pairing(b.G2, b.G1)
    z = b.pairing(b.G2, b.multiply(b.G1, 7))
    result = _time_op(lambda i: a * z if i % 2 else z * a, n_trials, batch_size=10)
    result.op, result.algorithm_id = "M (BN128 GT multiplication)", "bn128-gt-mul"
    result.backend = "py_ecc.optimized_bn128 / " + version
    return result


def bench_hash(n_trials: int = 300, *, mode: str = "sha256", seed: int = 1729) -> OpTiming:
    """SHA-256 digest (default) OR explicitly-labelled historical nonstandard H.

    ``legacy_hash_to_g1`` intentionally reproduces the old 'SHA-256 then
    digest-as-scalar * G1' *construction class*, not its random-input timing.
    It must not be described as an RFC 9380 hash-to-curve implementation.
    """
    if mode not in ("sha256", "legacy_hash_to_g1"):
        raise ValueError("mode must be sha256 or legacy_hash_to_g1")
    rng = random.Random(seed)
    inputs = [rng.getrandbits(256).to_bytes(32, "big") for _ in range(n_trials)]
    if mode == "sha256":
        result = _time_op(lambda i: hashlib.sha256(inputs[i]).digest(), n_trials, batch_size=10)
        result.op, result.algorithm_id, result.backend = "H (SHA-256 digest only)", "sha256", "hashlib/OpenSSL"
    else:
        b, version = _bn128()
        # Hashing stays inside the timed operation; randomness does not.
        def op(i):
            k = int.from_bytes(hashlib.sha256(inputs[i]).digest(), "big") % b.curve_order
            return b.multiply(b.G1, k or 1)
        result = _time_op(op, n_trials)
        result.op, result.algorithm_id = "H_legacy (SHA-256 + BN128 G1 scalar multiplication; nonstandard)", "legacy-sha256-mul-g1"
        result.backend = "py_ecc.optimized_bn128 / " + version
    return result



def bench_hash_rfc9380_g2(n_trials: int = 100, *, seed: int = 1729) -> OpTiming:
    """Optional IETF hash-to-curve timing on **BLS12-381 G2**, not BN128.

    This is an independent RFC 9380-compatible BLS12-381 ciphersuite path
    supplied by py_ecc. The BLS12-381 measurements MUST NOT be used as BN128
    H costs in the default operation-count comparison without a clearly
    justified cross-curve/security-level analysis.
    """
    try:
        from py_ecc.bls.hash_to_curve import hash_to_G2
        import py_ecc
        pe_version = getattr(py_ecc, '__version__', 'unknown')
    except (ImportError, AttributeError) as e:
        raise ImportError("Standardized hash-to-G2 requires a py_ecc build with py_ecc.bls.hash_to_curve") from e
    rng = random.Random(seed)
    messages = [rng.getrandbits(256).to_bytes(32, 'big') for _ in range(n_trials)]
    dst = b'BLS_SIG_BLS12381G2_XMD:SHA-256_SSWU_RO_NUL_'
    r = _time_op(lambda i: hash_to_G2(messages[i], dst, hashlib.sha256), n_trials, warmup=1)
    r.op, r.algorithm_id = 'H_RFC9380 (BLS12-381 hash_to_G2)', 'rfc9380-bls12381-g2-sha256-sswu-ro'
    r.backend = 'py_ecc.bls.hash_to_curve / ' + str(pe_version)
    return r


def run_full_benchmark(n_trials_cheap: int = 300, n_trials_pairing: int = 30, *,
                       hash_mode: str = "sha256", seed: int = 1729) -> Dict[str, OpTiming]:
    """Measure E/P/M/H with explicit H semantics and deterministic input generation."""
    return {
        "E": bench_exponentiation(n_trials_cheap, seed=seed),
        "P": bench_pairing(n_trials_pairing, seed=seed),
        "M": bench_multiplication(n_trials_cheap * 4, seed=seed),
        "H": bench_hash(n_trials_cheap, mode=hash_mode, seed=seed),
    }


if __name__ == "__main__":
    for k, v in run_full_benchmark().items():
        print(f"{k}: {v.mean_ms:.6f} ms +/- {v.stdev_ms:.6f} ({v.algorithm_id}, n={v.n_trials})")
