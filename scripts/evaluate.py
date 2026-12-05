"""Calculate review-detection metrics from a labeled JSON case file.

The input must contain ``expected`` and ``predicted`` booleans per case. This
script intentionally does not embed benchmark claims; it reports only the
values in the supplied labeled dataset.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


def calculate_metrics(cases: list[dict[str, Any]]) -> dict[str, float | int]:
    tp = sum(case["expected"] and case["predicted"] for case in cases)
    fp = sum(not case["expected"] and case["predicted"] for case in cases)
    fn = sum(case["expected"] and not case["predicted"] for case in cases)
    tn = sum(not case["expected"] and not case["predicted"] for case in cases)
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if precision + recall else 0.0
    return {
        "cases": len(cases),
        "true_positive": tp,
        "false_positive": fp,
        "false_negative": fn,
        "true_negative": tn,
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "false_positive_rate": fp / (fp + tn) if fp + tn else 0.0,
        "false_negative_rate": fn / (fn + tp) if fn + tp else 0.0,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("dataset", type=Path)
    args = parser.parse_args()
    cases = json.loads(args.dataset.read_text(encoding="utf-8"))
    print(json.dumps(calculate_metrics(cases), indent=2))


if __name__ == "__main__":
    main()
