"""Cache frozen CNN embeddings for the audited Phish360 partitions."""
import csv
import hashlib
import numpy as np
from src.paths import DATA, MODELS
from src.preprocessing import model_input

ROOT = DATA / "phish360"


def rows():
    with (ROOT/"audit.csv").open(newline="") as f:
        return [r for r in csv.DictReader(f) if r["similar_earlier"] == "0"]


def stamp():
    return hashlib.sha256((ROOT/"audit.csv").read_bytes()+(MODELS/"screen.keras").read_bytes()).hexdigest()


def extract():
    from tensorflow import keras
    model = keras.models.load_model(MODELS/"screen.keras",compile=False)
    data = rows()
    images = {s:np.load(ROOT/(s+".npy"),mmap_mode="r") for s in ("test","trainval")}
    chunks = []
    for i in range(0,len(data),32):
        pixels = np.stack([images[r["split"]][int(r["index"])] for r in data[i:i+32]])
        batch = model_input(pixels)
        x = model.layers[0](batch,training=False)
        if i == 0:
            np.testing.assert_allclose(model(batch,training=False),model.layers[1](x,training=False),atol=1e-5)
        chunks.append(x.numpy())
        if i%640==0:
            print(i,len(data),flush=True)
    x = np.concatenate(chunks)
    old = model.layers[1](x, training=False).numpy().ravel()
    np.savez(ROOT/"features.npz", x=x, old=old, stamp=stamp())
    print(x.shape)


if __name__ == "__main__":
    extract()
