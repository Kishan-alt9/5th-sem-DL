import numpy as np
import pytest

from training.phase31 import select, signatures
from training.phase31_probe import weights
from training.phresh import convert, archive


def test_inert_page():
    row = convert(("benign", "https://shop.example/login",
                   "<h1>Welcome</h1><input type=password><script>throw Error()</script>", "en"))
    assert row[0] == 0 and row[2][2] == 1 and row[3].sum() == 1
    assert convert(("phish", "https://shop.example", "", "en")) == "no_features"
    assert convert(("phish", "https://shop.example", "a" * 2000001, "en")) == "oversize"
    with pytest.raises(ValueError):
        convert(("unknown", "", "", ""))


def test_exclusions():
    p = dict(dom=np.arange(8, dtype=np.uint8).reshape(-1, 1),
             text=np.zeros((8, 1024), dtype=np.uint8),
             groups=list("abcdefgh"), digest=list("abcddeff"), y=[0, 0, 0, 0, 0, 1, 0, 1])
    keep, removed = select(p, {"a"}, {signatures(p)[1]}, {"c"})
    assert keep.tolist() == [3, 5]
    assert removed == dict(domain_overlap=1, page_overlap=2, duplicate=1, conflicting_html=2)


def test_class_mass():
    y = np.repeat([0, 1], 10)
    password = np.array([True] + [False] * 10 + [True] * 9)
    w = weights(y, password)
    assert w[0] > w[1] and w[10] > w[11]
    for label in (0, 1):
        assert w[y == label].sum() == pytest.approx(10)


def test_reject_wrong_archive(monkeypatch, tmp_path):
    monkeypatch.setattr("training.phresh.DATA", tmp_path / "processed")
    (tmp_path / "raw").mkdir()
    (tmp_path / "raw/phresh_train.parquet").write_bytes(b"wrong")
    with pytest.raises(ValueError, match="checksum"):
        archive("train", False)
