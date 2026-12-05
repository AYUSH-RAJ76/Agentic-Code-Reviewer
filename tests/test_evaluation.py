from scripts.evaluate import calculate_metrics


def test_calculate_metrics_from_labeled_cases():
    metrics = calculate_metrics([
        {"expected": True, "predicted": True},
        {"expected": True, "predicted": False},
        {"expected": False, "predicted": True},
        {"expected": False, "predicted": False},
    ])
    assert metrics["precision"] == 0.5
    assert metrics["recall"] == 0.5
    assert metrics["f1"] == 0.5
