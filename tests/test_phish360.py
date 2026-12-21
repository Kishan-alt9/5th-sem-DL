import pytest
from training.phish360 import metrics, samples


def test_reader(tmp_path):
    folder = tmp_path/"test"/"001"
    (folder/"Label").mkdir(parents=True)
    (folder/"SCREEN-SHOT").mkdir()
    label = folder/"Label"/"label.txt"
    label.write_text("phish\n")
    (folder/"SCREEN-SHOT"/"screen_shoot.png").write_bytes(b"fixture")
    assert list(samples(tmp_path/"test")) == [(1,b"fixture")]
    label.write_text("unknown")
    with pytest.raises(ValueError):
        list(samples(tmp_path/"test"))


def test_rates():
    m = metrics([1,1,0,0,0], [.5,.1,.7,.2,.3], .5)
    assert (m["tp"],m["fn"],m["fp"],m["tn"]) == (1,1,1,2)
    assert m["accuracy"] == .6 and m["f1"] == .5 and m["false_alarm_rate"] == 1/3
    assert metrics([0,1],[.1,.2],.9)["precision"] is None
    with pytest.raises(ValueError):
        metrics([0,1],[.1,float("nan")],.5)


def test_prepared_omits_duplicates_and_missing_labels(tmp_path):
    import numpy as np
    from training.phish360 import prepared
    np.save(tmp_path/"test.npy", np.zeros((4,224,224,3), dtype=np.uint8))
    (tmp_path/"audit.csv").write_text("split,index,label,similar_earlier\n"
        "test,0,legitimate,0\ntest,1,phish,1\ntest,2,uncertain,excluded\ntest,3,phish,0\n")
    _, ids, y = prepared(tmp_path)
    assert ids == [0,3] and y == [0,1]
