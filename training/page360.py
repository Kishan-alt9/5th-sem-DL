"""Train offline from inert tags and headings. Never execute HTML or export strings."""
import getpass
from html.parser import HTMLParser
import re
import json
from pathlib import Path
import numpy as np
import pyzipper
from training.prepare_phish360 import pairs
from training.features360 import rows, ROOT
from src.paths import MODELS, METRICS

class Features(HTMLParser):
    def __init__(self):
        super().__init__()
        self.counts = [0]*10
        self.text = []
        self.heading = False
        self.skip = False
        self.n = 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        for i, name in enumerate(("form","input","password","hidden","iframe","script","a","button","img","textarea")):
            if (name in ("password","hidden") and tag=="input" and (a.get("type") or "").lower()==name) or (
                    name not in ("password","hidden") and tag==name and (name!="a" or "href" in a)):
                self.counts[i] = min(30,self.counts[i]+1)
        if tag in ("h1","h2","h3") or a.get("role")=="heading":
            self.heading = self.n < 24
            self.n += 1
        if tag in ("script","style","textarea"): self.skip = True

    def handle_endtag(self,tag):
        if tag in ("h1","h2","h3","div","section"): self.heading = False
        if tag in ("script","style","textarea"): self.skip = False

    def handle_data(self,text):
        if self.heading and not self.skip and len(self.text)<128: self.text.append(text[:250])

def features(raw):
    parser = Features()
    try:
        parser.feed(raw.decode("utf-8","replace"))
    except (ValueError,AssertionError,RecursionError):
        return [],[]
    buckets = set()
    for word in re.findall("[a-z]{2,24}", " ".join(parser.text).lower()[:6000]):
        h = 0
        for c in word: h = (31*h+ord(c))%1024
        buckets.add(h)
    return parser.counts, sorted(buckets)

def prepare(password):
    import concurrent.futures
    with pyzipper.AESZipFile(ROOT.parents[1]/"raw"/"phish360.zip") as z:
        z.setpassword(password)
        paths = {}
        names = {s.lower():s for s in z.namelist()}
        for split,label,_ in pairs(z):
            paths.setdefault(split,[]).append(names.get(label.filename.rsplit("/",2)[0].lower()+"/raw-html/index.html"))
        data = rows()
        counts = np.zeros((len(data),10),dtype=np.uint8)
        text = np.zeros((len(data),1024),dtype=np.uint8)
        def read(r):
            p = paths[r["split"]][int(r["index"])]
            return z.read(p) if p and z.getinfo(p).file_size<=2_000_000 else b""
        with concurrent.futures.ProcessPoolExecutor(4) as pool:
            for start in range(0,len(data),256):
                batch = (read(r) for r in data[start:start+256])
                for i,(c,t) in enumerate(pool.map(features,batch,chunksize=8),start):
                    if c: counts[i] = c
                    if t: text[i,t] = 1
                if start%1024==0: print(start,flush=True)
    from training.features360 import stamp
    np.savez_compressed(ROOT/"pages.npz",dom=counts,text=text,stamp=stamp())

def train():
    from sklearn.neural_network import MLPClassifier
    from training.compare360 import load,threshold
    from training.phish360 import metrics
    from training.features360 import stamp
    from threadpoolctl import threadpool_limits
    y,_,ids,_ = load()
    cache = np.load(ROOT/"pages.npz")
    if cache["stamp"]!=stamp(): raise ValueError("Stale page features")
    report, weights = {}, {}
    for key in ("dom","text"):
        x = cache[key].astype(float)
        if key=="dom": x = np.log1p(x)
        a,b,c = [p[x[p].any(axis=1)] for p in ids]
        model = MLPClassifier(hidden_layer_sizes=(32,12),random_state=42,early_stopping=True,
                              max_iter=60,alpha=.1, batch_size=64)
        with threadpool_limits(1):
            model.fit(x[a],y[a])
            val = model.predict_proba(x[b])[:,1]
            cutoff = threshold(y[b],val,.05)
            test = model.predict_proba(x[c])[:,1]
        report[key] = dict(counts=[len(a),len(b),len(c)],cutoff=cutoff,
                           validation=metrics(y[b],val,cutoff),test=metrics(y[c],test,cutoff))
        print(key,report[key],flush=True)
        weights[key] = dict(cutoff=cutoff, layers=[dict(w=w.tolist(),b=bias.tolist())
                             for w,bias in zip(model.coefs_,model.intercepts_)])
    (MODELS/"page360.json").write_text(json.dumps(weights,separators=(",",":")))
    (METRICS/"page360.json").write_text(json.dumps(report,indent=2))

if __name__=="__main__":
    import sys
    if "--reuse" not in sys.argv: prepare(getpass.getpass("Dataset password: ").encode())
    train()
