"""Train an experimental page-level signal from the local Phish-IRIS archive."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from sklearn.metrics import confusion_matrix, precision_score, recall_score, roc_auc_score
from sklearn.model_selection import train_test_split
from tensorflow import keras

from src.paths import DATA, MODELS, METRICS
from src.preprocessing import resize, decode_screenshot
from training.train_model import features

UNSEEN = {"amazon", "facebook", "dhl"}
SEED = 42


def evaluate(y, scores, cutoff):
    pred = scores >= cutoff
    tn, fp, fn, tp = confusion_matrix(y, pred, labels=[0, 1]).ravel().tolist()
    return dict(tn=tn, fp=fp, fn=fn, tp=tp, precision=float(precision_score(y, pred, zero_division=0)),
                recall=float(recall_score(y, pred)), false_positive_rate=fp/(tn+fp),
                auc=float(roc_auc_score(y, scores)))


def train(archive, rescore=False):
    keras.utils.set_random_seed(SEED)
    with (DATA / "manifest.csv").open(newline="") as f:
        rows = [r for r in csv.DictReader(f) if r["split"] in
                {"train", "validation", "test", "unknown_val", "unknown_test", "review"}]
    assert len({r["group"] for r in rows}) == len(rows)
    labels = np.array([r["label"] for r in rows])
    y = (labels != "other").astype(int)
    pool = [i for i,r in enumerate(rows) if r["original"] == "train" and labels[i] not in UNSEEN]
    test = np.array([i for i,r in enumerate(rows) if r["original"] == "val"])
    train_idx, val = train_test_split(pool, test_size=.22, stratify=labels[pool], random_state=SEED)
    print("Train / tune / test",len(train_idx),len(val),len(test),flush=True)
    if rescore:
        return check_sensitivity(archive,rows,labels,y,val,test)
    base = keras.models.load_model(MODELS/"brand.keras", compile=False, safe_mode=True).layers[0]
    base.trainable = False
    x = np.zeros((len(rows),1280),dtype=np.float32)
    ids = list(train_idx)+list(val)+list(test)
    with ZipFile(archive) as z:
        for pos in range(0,len(ids),32):
            batch = ids[pos:pos+32]
            images = []
            for i in batch:
                raw = z.read(rows[i]["path"])
                if hashlib.sha256(raw).hexdigest() != rows[i]["sha256"]:
                    raise ValueError("Source differs from audited manifest")
                images.append(resize(decode_screenshot(raw)))
            x[batch] = features(base, np.stack(images))
            if pos % 320 == 0:
                print("Processed",pos+len(batch),flush=True)
    head = keras.Sequential([keras.Input((1280,)),keras.layers.Dropout(.35),
                             keras.layers.Dense(1,activation="sigmoid")])
    head.compile(optimizer=keras.optimizers.Adam(.002),loss="binary_crossentropy")
    head.fit(x[train_idx],y[train_idx],epochs=30,batch_size=32,verbose=0,
             validation_data=(x[val],y[val]),
             callbacks=[keras.callbacks.EarlyStopping(patience=4,restore_best_weights=True)])
    scores = head(x,training=False).numpy().ravel()
    # Highest recall at <=5% flagged comparison pages on validation only.
    cutoff = next(float(t) for t in np.linspace(.5,1,501)
                  if np.mean(scores[val][y[val]==0]>=t)<=.05)
    unseen = test[np.isin(labels[test],list(UNSEEN))]
    stats = dict(source="Phish-IRIS v1 (2018). Named folders vs other. Visual proxy only.",
                 train=len(train_idx),validation=len(val),test=len(test),threshold=cutoff,
                 validation_results=evaluate(y[val],scores[val],cutoff),
                 test_results=evaluate(y[test],scores[test],cutoff),
                 excluded_brands=sorted(UNSEEN),unseen_flagged=int(sum(scores[unseen]>=cutoff)),
                 unseen_total=len(unseen),seed=SEED)
    print(json.dumps(stats,indent=2))
    model = keras.Sequential([keras.Input((224,224,3)),base,head])
    model.save(MODELS/"screen.keras")
    (MODELS/"screen.json").write_text(json.dumps(stats,indent=2))
    (METRICS/"screen.json").write_text(json.dumps(stats,indent=2))


def check_sensitivity(archive,rows,labels,y,val,test):
    """Exploratory rescore. Select a second, advisory threshold on validation only."""
    from src.preprocessing import model_input
    model = keras.models.load_model(MODELS/"screen.keras",compile=False,safe_mode=True)
    stats = json.loads((MODELS/"screen.json").read_text())
    scores = np.zeros(len(rows))
    with ZipFile(archive) as z:
        for group in (val,test):
            for pos in range(0,len(group),32):
                ids = group[pos:pos+32]
                pixels = []
                for i in ids:
                    raw = z.read(rows[i]["path"])
                    if hashlib.sha256(raw).hexdigest() != rows[i]["sha256"]:
                        raise ValueError("Source differs from audited manifest")
                    pixels.append(resize(decode_screenshot(raw)))
                scores[ids] = model(model_input(np.stack(pixels)),training=False).numpy().ravel()
                if pos%320 == 0:
                    print("Rescoring",pos,len(group),flush=True)
            if group is val:
                def balanced(t):
                    return (np.mean(scores[val][y[val]==1]>=t)+np.mean(scores[val][y[val]==0]<t))/2
                threshold = max((float(t) for t in np.arange(.1,stats["threshold"],.001)),
                                key=lambda t:(balanced(t),t))
                print("Advisory threshold",threshold, flush=True)
    unseen = test[np.isin(labels[test],list(UNSEEN))]
    stats["advisory"] = dict(threshold=threshold,validation=evaluate(y[val],scores[val],threshold),
                             test=evaluate(y[test],scores[test],threshold),
                             unseen_flagged=int(sum(scores[unseen]>=threshold)))
    print(stats["advisory"])
    for path in (MODELS,METRICS):
        (path/"screen.json").write_text(json.dumps(stats,indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("archive",type=Path)
    parser.add_argument("--rescore",action="store_true")
    args = parser.parse_args()
    train(args.archive, args.rescore)
