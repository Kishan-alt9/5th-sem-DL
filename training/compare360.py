"""Compare screen, hostname and equal-weight fusion with domain-separated splits."""
import json
import numpy as np
from sklearn.model_selection import StratifiedGroupKFold
from src.paths import MODELS, METRICS
from training.features360 import ROOT, rows, stamp
from training.phish360 import metrics

DEST = MODELS / "phish360"
SEED = 42


def partitions(y, groups, official):
    usable = groups != ""
    test = np.flatnonzero(official & usable)
    overlap = np.isin(groups,groups[test]) & usable & ~official
    dev = np.flatnonzero(~official & usable & ~overlap)
    split = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=SEED)
    a,b = next(split.split(dev,y[dev],groups[dev]))
    ids = dev[a],dev[b],test
    for part in ids:
        if len(np.unique(y[part])) != 2:
            raise ValueError("Both classes required")
    return ids, dict(missing=int(sum(~usable)),removed_development=int(sum(overlap)),
                     shared_domains=len(set(groups[overlap])))


def load():
    data = rows()
    y = np.array([int(r["label"]=="phish") for r in data])
    with np.load(ROOT/"hosts.npz") as hosts:
        if hosts["stamp"] != stamp():
            raise ValueError("Refresh hostname cache")
        ids,audit = partitions(y,hosts["groups"],np.array([r["split"]=="test" for r in data]))
        return y,hosts["tokens"],ids,audit


def threshold(y, score, limit):
    # Maximize validation recall subject to the false alarm budget.
    ordered = np.sort(score[y==0])[::-1]
    return float(np.nextafter(float(ordered[int(limit*len(ordered))]),1.))


def fit(name, x, y, ids):
    from tensorflow import keras
    keras.utils.set_random_seed(SEED)
    L = keras.layers
    if name=="hostname":
        layers = [keras.Input((253,),dtype="int32"),L.Embedding(128,24),
                  L.Conv1D(48,4,activation="relu"),L.MaxPooling1D(2),
                  L.Conv1D(48,3,activation="relu"),L.GlobalMaxPooling1D(),L.Dropout(.3)]
    else:
        layers = [keras.Input((1280,)),L.Dropout(.35),L.Dense(128,activation="relu"),L.Dropout(.3)]
    model = keras.Sequential(layers+[L.Dense(1,activation="sigmoid")])
    model.compile(optimizer="adam",loss="binary_crossentropy")
    train,val,_ = ids
    history = model.fit(x[train],y[train],validation_data=(x[val],y[val]),batch_size=64,
                        epochs=20,verbose=2,callbacks=[keras.callbacks.EarlyStopping(
                            patience=3,restore_best_weights=True)])
    DEST.mkdir(exist_ok=True)
    model.save(DEST/(name+".keras"))
    return int(np.argmin(history.history["val_loss"]))+1


def predict(name,x):
    from tensorflow import keras
    model = keras.models.load_model(DEST/(name+".keras"),compile=False)
    return model.predict(x,batch_size=128,verbose=0).ravel().astype(float)


def main():
    y,h,ids,audit = load()
    train,val,test = ids
    print(audit,[(len(i),int(y[i].sum())) for i in ids],flush=True)
    epochs = {"hostname":fit("hostname",h,y,ids)}
    with np.load(ROOT/"features.npz") as f:
        if f["stamp"] != stamp():
            raise ValueError("Refresh image features")
        x,old = f["x"],f["old"].astype(float)
    epochs["visual"] = fit("visual",x,y,ids)
    scores = dict(original=old,visual=predict("visual",x),hostname=predict("hostname",h))
    scores["hybrid"] = (scores["visual"]+scores["hostname"])/2
    frozen = json.loads((MODELS/"screen.json").read_text())
    results = dict(audit=audit,epochs=epochs,seed=SEED,counts={
        name:dict(total=len(i),phishing=int(y[i].sum())) for name,i in zip(("train","validation","test"),ids)})
    for name,s in scores.items():
        results[name] = {}
        for mode,limit in (("review",.10),("strong",.05)):
            t = threshold(y[val],s[val],limit)
            results[name][mode] = dict(cutoff=t,validation=metrics(y[val],s[val],t),test=metrics(y[test],s[test],t))
            if name=="original":
                live = frozen["advisory"]["threshold"] if mode=="review" else frozen["threshold"]
                results[name][mode]["live_cutoff_test"] = metrics(y[test],s[test],live)
    for folder in (DEST,METRICS):
        (folder/"comparison360.json").write_text(json.dumps(results,indent=2)+"\n")
    print("Saved comparison")


if __name__ == "__main__":
    main()
