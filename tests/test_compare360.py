import numpy as np
from training.compare360 import partitions, threshold
from training.hosts360 import hostname, encode


def test_only_host():
    a = hostname(b"https://Example.org/private?q=secret")
    assert a == "example.org" and a == hostname(b"example.org")
    assert hostname(b"https://a:b@example.org") == ""
    assert len(encode(a)) == 253 and bytes(encode(a)).lstrip(b"\0") == a.encode()


def test_domain_separation():
    y = np.array([0,1]*51)
    groups = np.array([str(i//2) for i in range(len(y))])
    groups[0] = groups[-1]
    ids, audit = partitions(y,groups,np.arange(len(y))>=100)
    assert audit["removed_development"] == 1
    assert audit["shared_domains"] == 1
    for i in range(3):
        for j in range(i):
            assert set(groups[ids[i]]).isdisjoint(groups[ids[j]])


def test_budget_handles_ties():
    s = np.array([.1,.2,.3,.3,.4,.8])
    y = np.array([0,0,0,0,0,1])
    t = threshold(y,s,.2)
    assert (s[y==0]>=t).sum()==1 and s[-1]>=t
