import numpy as np
import pytest

from training.phase32 import partition, source
from training.phase32_eval import evaluate


def test_reserved_data_rejected():
    with pytest.raises(ValueError, match="development"):
        source("external_test")


def test_split_by_domain():
    groups = np.repeat(np.arange(100), 2)
    labels = groups % 2
    fit, stop = partition(labels, groups, [101])
    assert not set(groups[fit]).intersection(groups[stop])
    assert len(fit) + len(stop) == len(labels)
    with pytest.raises(ValueError, match="Shared"):
        partition(labels, groups, [1])


def test_disjoint_calibration():
    groups = np.repeat(np.arange(100), 2)
    y = groups % 2
    result = evaluate(y, groups, np.where(y, .9, .1))
    for level in ("review", "strong"):
        assert result[level]["tp"] == 100 and result[level]["fp"] == 0
    with pytest.raises(ValueError, match="Invalid scores"):
        evaluate(y, groups, np.full(len(y), np.nan))
