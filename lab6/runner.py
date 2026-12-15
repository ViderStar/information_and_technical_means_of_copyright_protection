"""Lab 6: obfuscation of the lab 3 signature program.

The demo runs the original program and the three obfuscated variants, checks that
every variant prints the same result (behaviour is preserved), traces the
flattened dispatcher to show it visits the predicted number of states, and prints
the table of static obfuscation metrics.
"""

import io
import logging
import runpy
from contextlib import redirect_stdout
from pathlib import Path
from typing import Dict, List

from lab6 import metrics

logger = logging.getLogger(__name__)

HERE = Path(__file__).parent
VARIANTS = metrics.VARIANTS


def _capture(name: str, argv: List[str]) -> str:
    """Run ecp_<name>.py as a script with the given argv and capture its stdout."""
    import sys
    saved = sys.argv
    sys.argv = [f"ecp_{name}.py"] + argv
    buffer = io.StringIO()
    try:
        with redirect_stdout(buffer):
            runpy.run_path(str(HERE / f"ecp_{name}.py"), run_name="__main__")
    finally:
        sys.argv = saved
    return buffer.getvalue()


def _equivalence() -> None:
    logger.info("=== Behaviour is preserved ===\n")
    reference = _capture("original", [])
    logger.info("Output of every variant (the manual's example):\n%s", reference.rstrip())
    all_equal = True
    for name in VARIANTS[1:]:
        same = _capture(name, []) == reference
        all_equal &= same
        logger.info("  %-12s identical to original: %s", name, "yes" if same else "NO")
    # also on an independent message, through the `sign` entry point
    probe = "Лебедевич"
    signs = {name: _capture(name, ["sign", probe]).strip() for name in VARIANTS}
    logger.info("\n  sign(%s): %s", probe,
                ", ".join(f"{n}={s}" for n, s in signs.items()))
    all_equal &= len(set(signs.values())) == 1
    logger.info("\nAll five programs agree: %s\n", "yes" if all_equal else "NO")


def _flatten_trace() -> None:
    """Instrument the flattened dispatcher and count how often each state is visited."""
    logger.info("=== Control-flow flattening: dispatcher trace ===\n")
    from lab6 import ecp_flow as flow

    labels = {flow.HEAD: "HEAD", flow.BIT: "BIT", flow.MUL: "MUL",
              flow.SQR: "SQR", flow.DONE: "DONE"}

    def traced(base: int, power: int, modulus: int) -> int:
        result = 1 % modulus
        base = base % modulus
        state = flow.HEAD
        visits: Dict[int, int] = {s: 0 for s in labels}
        while True:
            visits[state] += 1
            if state == flow.HEAD:
                state = flow.BIT if power > 0 else flow.DONE
            elif state == flow.BIT:
                state = flow.MUL if power % 2 == 1 else flow.SQR
            elif state == flow.MUL:
                result = result * base % modulus
                state = flow.SQR
            elif state == flow.SQR:
                base = base * base % modulus
                power = power // 2
                state = flow.HEAD
            elif state == flow.DONE:
                total = sum(visits.values())
                order = (flow.HEAD, flow.BIT, flow.MUL, flow.SQR, flow.DONE)
                shown = ", ".join(f"{labels[s]}={visits[s]}" for s in order)
                logger.info("  fast_exp(base, %d, 323): %d visits (%s); result = %d",
                            power_arg, total, shown, result)
                return result

    for power_arg in (67, 43):
        traced(93 if power_arg == 67 else 206, power_arg, 323)
    bits = lambda z: (z, bin(z).count("1"), z.bit_length())
    logger.info("\n  d = 67 -> %d one-bits of %d; verify e = 43 -> %d one-bits of %d",
                bits(67)[1], bits(67)[2], bits(43)[1], bits(43)[2])
    logger.info("  predicted visits 3*bits + ones + 2: 3*7+3+2 = 26 and 3*6+4+2 = 24\n")


def _metrics_table() -> None:
    logger.info("=== Static obfuscation metrics ===\n")
    rows = metrics.collect_all(HERE)
    for line in metrics.table(rows):
        logger.info("%s", line)
    base = rows[0]
    logger.info("\nPotency against the original:")
    for row in rows[1:]:
        logger.info("  %-12s names x%.1f, readable %d%%->%d%%, comments %d->%d, CCexp %d->%d",
                    row.name,
                    row.mean_len / base.mean_len if base.mean_len else 0,
                    round(base.readable * 100), round(row.readable * 100),
                    base.comments, row.comments, base.cc_exp, row.cc_exp)
    logger.info("")


def run_lab6() -> None:
    logger.info("=== Lab 6: obfuscation of the RSA signature program ===\n")
    _equivalence()
    _flatten_trace()
    _metrics_table()
