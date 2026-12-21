import numpy as np

from training.content33 import tokens, WIDTH, BUCKETS
from training.phase33 import folds, counts, classify


def test_ignore_private_and_inactive_text():
    html = """<p>Hello <input value="secret"><script>secret</script>
    <textarea>secret</textarea><span hidden>secret</span>
    <span aria-hidden="true">secret</span><em contenteditable>secret</em>
    user@example.org https://example.org/private 123456</p>"""
    np.testing.assert_array_equal(tokens(html), tokens("<h2>Hello</h2>"))
    assert not tokens("<input value='secret'><script>hidden</script>").any()


def test_order_unicode_and_bounds():
    assert not np.array_equal(tokens("<p>verify account</p>"), tokens("<p>account verify</p>"))
    assert tokens("<button>確認する</button>").any()
    words = tokens("<p>test </p>" * 200)
    assert len(words) == WIDTH and words.min() > 0 and words.max() < BUCKETS


def test_folds_connect_copies_and_keep_each_example_once():
    y = np.arange(200) % 2
    domains = np.arange(200).astype(str)
    domains[1] = domains[0]
    seq = np.arange(1, 201).reshape(-1, 1)
    seq[2] = seq[1]
    splits = list(folds(y, domains, seq))
    checked = []
    for fit, cal, check in splits:
        checked.extend(check)
        assert len(set(fit) | set(cal) | set(check)) == len(y)
        for part in (fit, cal, check):
            assert len(set(part) & {0, 1, 2}) in (0, 3)
    assert sorted(checked) == list(range(len(y)))


def test_check_labels_do_not_influence_threshold():
    y = np.arange(200) % 2
    x = y[:, None].astype(float)
    cal, check = np.arange(150), np.arange(150, 200)
    first = classify(y, x, cal, check)
    y[check] = 1 - y[check]
    np.testing.assert_array_equal(first, classify(y, x, cal, check))
    result = counts(y[check], first)
    assert result["missed"] == 25 and result["false_alarms"] == 25


def test_export_preserves_word_pair_scores():
    from training.export33 import fit_linear, pack, score
    seq = np.array([[1, 2, 2], [1, 2, 2], [2, 1, 0], [2, 1, 0], [0, 0, 0]])
    y = np.array([1, 1, 0, 0, 0])
    vec, clf, docs = fit_linear(seq, y, np.arange(len(y)))
    model = pack(vec, clf)
    assert score(model, seq[-1]) is None
    np.testing.assert_allclose([score(model, row) for row in seq[:4]],
                               clf.predict_proba(vec.transform(docs[:4]))[:, 1])
