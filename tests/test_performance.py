import json

import pytest

from src.paths import METRICS
from training.performance import summarize


def test_snapshot_matches_report():
    stats = json.loads((METRICS / "screen.json").read_text())
    table = json.loads((METRICS / "sensitivity.json").read_text())
    for group in table.values():
        assert len(group) == 1001 and group == sorted(group, reverse=True)
    for item, reference in [(stats, stats["test_results"]), (stats["advisory"], stats["advisory"]["test"])]:
        index = round(item["threshold"] * 1000)
        assert table["positive"][index] == reference["tp"]
        assert table["comparison"][index] == reference["fp"]
        assert table["withheld"][index] == item["unseen_flagged"]


def test_threshold_inclusion_and_inconsistent_scores():
    counts = dict(tp=1, fp=0, fn=0, tn=1)
    stats = dict(test=2, excluded_brands=["a"], unseen_total=1, threshold=0.8,
                 unseen_flagged=1, test_results=counts,
                 advisory=dict(threshold=0.5, unseen_flagged=1, test=counts))
    result = summarize([0.8, 0.49], ["a", "other"], stats)
    assert result["positive"][800:802] == [1, 0]
    assert result["comparison"][490:492] == [1, 0]
    for scores in ([0.4, 0.49], [float("nan"), 0.49], [0.5], [-0.2, 1.1]):
        with pytest.raises(ValueError):
            summarize(scores, ["a", "other"], stats)
