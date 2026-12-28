"""Automated VR eye vs flat-screen reference gamma & shadow-lift parity verifier.

Catches BUG-005 class double-gamma dark posterization (x^(1/2.2), where shadows
are lifted 2.5x-6x brighter and effective gamma drops to ~0.45) as well as
inverse-gamma black crush (x^2.2, effective gamma ~2.2) without needing a human
in the headset.

Exit codes follow vr-mod-test-harness conventions:
  0 -> VERDICT PASS
  1 -> VERDICT FAIL
  2 -> VERDICT INCONCLUSIVE / ERROR
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image


def _load_cropped_luma(path: Path, crop_fraction: float, work_size: tuple[int, int] = (320, 180)) -> np.ndarray:
    img = Image.open(path).convert("RGB")
    w, h = img.size
    cf = max(0.2, min(1.0, float(crop_fraction)))
    cw = max(16, int(round(w * cf)))
    ch = max(16, int(round(h * cf)))
    x0 = (w - cw) // 2
    y0 = (h - ch) // 2
    cropped = img.crop((x0, y0, x0 + cw, y0 + ch)).resize(work_size, Image.Resampling.BILINEAR)
    arr = np.asarray(cropped, dtype=np.float64) / 255.0
    return 0.2126 * arr[:, :, 0] + 0.7152 * arr[:, :, 1] + 0.0722 * arr[:, :, 2]


def evaluate_gamma_parity(
    vr_image: Path,
    ref_image: Path,
    *,
    crop_fraction: float = 0.70,
    min_gamma_eff: float = 0.72,
    max_gamma_eff: float = 1.45,
    max_shadow_lift: float = 1.90,
) -> dict[str, Any]:
    """Compare VR eye capture luminance distribution against flat/desktop reference."""
    vr_p = vr_image.resolve()
    ref_p = ref_image.resolve()
    if not vr_p.is_file():
        raise FileNotFoundError(f"VR image not found: {vr_p}")
    if not ref_p.is_file():
        raise FileNotFoundError(f"Reference image not found: {ref_p}")

    vr_luma = _load_cropped_luma(vr_p, crop_fraction)
    ref_luma = _load_cropped_luma(ref_p, crop_fraction)

    checks: list[dict[str, str]] = []

    def add(status: str, name: str, detail: str) -> None:
        checks.append({"status": status, "name": name, "detail": detail})

    ref_p10, ref_p15, ref_p50, ref_p90 = [float(x) for x in np.percentile(ref_luma, [10, 15, 50, 90])]
    vr_p10, vr_p15, vr_p50, vr_p90 = [float(x) for x in np.percentile(vr_luma, [10, 15, 50, 90])]

    # Dynamic range sanity check
    if (ref_p90 - ref_p10) < 0.04 or ref_p90 < 0.05:
        add(
            "INCONCLUSIVE",
            "reference_dynamic_range",
            f"reference image too dark/flat (p10={ref_p10:.3f}, p90={ref_p90:.3f}) to estimate gamma reliably",
        )
        return {
            "vr_image": str(vr_p),
            "ref_image": str(ref_p),
            "verdict": "INCONCLUSIVE",
            "exit_code": 2,
            "metrics": {
                "ref_p15": round(ref_p15, 4),
                "vr_p15": round(vr_p15, 4),
                "ref_p50": round(ref_p50, 4),
                "vr_p50": round(vr_p50, 4),
            },
            "checks": checks,
        }

    # Quantile-matched effective gamma exponent: vr ~= ref^gamma_eff
    # Double-gamma (x^(1/2.2)) -> gamma_eff ~= 0.455; crushed blacks (x^2.2) -> gamma_eff ~= 2.20
    quantiles = [10, 20, 30, 40, 50, 65, 80]
    ref_qs = np.percentile(ref_luma, quantiles)
    vr_qs = np.percentile(vr_luma, quantiles)
    gamma_samples: list[float] = []
    for rq, vq in zip(ref_qs, vr_qs):
        r = float(rq)
        v = float(vq)
        if 0.015 <= r <= 0.90 and 0.015 <= v <= 0.98:
            gamma_samples.append(math.log(v) / math.log(r))

    gamma_eff: float | None = None
    if len(gamma_samples) < 2:
        add(
            "INCONCLUSIVE",
            "effective_gamma_parity",
            f"only {len(gamma_samples)} mid-tone quantile(s) in usable range [0.015, 0.90]",
        )
    else:
        gamma_eff = float(np.median(gamma_samples))
        if min_gamma_eff <= gamma_eff <= max_gamma_eff:
            add(
                "PASS",
                "effective_gamma_parity",
                f"gamma_eff={gamma_eff:.3f} across {len(gamma_samples)} quantile(s) (expected {min_gamma_eff:.2f}..{max_gamma_eff:.2f})",
            )
        elif gamma_eff < min_gamma_eff:
            add(
                "FAIL",
                "effective_gamma_parity",
                f"DOUBLE-GAMMA / WASHED-OUT HAZARD: gamma_eff={gamma_eff:.3f} < {min_gamma_eff:.2f} (1/2.2=0.455; check TYPELESS swapchain dstRtv->GetDesc() sRGB parity!)",
            )
        else:
            add(
                "FAIL",
                "effective_gamma_parity",
                f"CRUSHED-BLACKS / INVERSE-GAMMA HAZARD: gamma_eff={gamma_eff:.3f} > {max_gamma_eff:.2f} (2.20=missing sRGB encode)",
            )

    # Dark-shadow lift check (catches dark contour banding even if highlights match)
    shadow_lift: float | None = None
    if 0.015 <= ref_p15 <= 0.30:
        shadow_lift = vr_p15 / max(ref_p15, 1e-4)
        if shadow_lift <= max_shadow_lift:
            add(
                "PASS",
                "dark_shadow_lift",
                f"p15 shadow ratio={shadow_lift:.2f}x (vr={vr_p15:.3f} vs ref={ref_p15:.3f}, max {max_shadow_lift:.2f}x)",
            )
        else:
            add(
                "FAIL",
                "dark_shadow_lift",
                f"shadows washed out {shadow_lift:.2f}x brighter than reference (vr p15={vr_p15:.3f} vs ref p15={ref_p15:.3f}, max {max_shadow_lift:.2f}x)",
            )
    else:
        add(
            "SKIP",
            "dark_shadow_lift",
            f"ref p15={ref_p15:.3f} outside dark-shadow band [0.015, 0.30]",
        )

    has_fail = any(c["status"] == "FAIL" for c in checks)
    has_inc = any(c["status"] == "INCONCLUSIVE" for c in checks)
    if has_fail:
        verdict, code = "FAIL", 1
    elif has_inc:
        verdict, code = "INCONCLUSIVE", 2
    else:
        verdict, code = "PASS", 0

    return {
        "vr_image": str(vr_p),
        "ref_image": str(ref_p),
        "verdict": verdict,
        "exit_code": code,
        "metrics": {
            "gamma_eff": round(gamma_eff, 4) if gamma_eff is not None else None,
            "shadow_lift": round(shadow_lift, 4) if shadow_lift is not None else None,
            "ref_p15": round(ref_p15, 4),
            "vr_p15": round(vr_p15, 4),
            "ref_p50": round(ref_p50, 4),
            "vr_p50": round(vr_p50, 4),
        },
        "checks": checks,
    }


def format_gamma_report(report: dict[str, Any]) -> str:
    """Format a compact verdict-first gamma parity report."""
    lines = [
        f"verify-gamma: vr={report['vr_image']} vs ref={report['ref_image']}",
    ]
    for c in report["checks"]:
        lines.append(f"  {c['status']:<12} {c['name']:<30} {c['detail']}")
    lines.append(f"VERDICT {report['verdict']}")
    return "\n".join(lines)
