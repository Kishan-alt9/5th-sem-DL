"""Export the fixed Phish360 architecture for the offline extension bundle."""
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZipFile

import h5py
import tldextract

from src.paths import MODELS


def export():
    folder = MODELS / "phish360"
    # Read only the expected tensors. Fail if the CNN architecture changed.
    with ZipFile(folder / "hostname.keras") as archive:
        layers = json.loads(archive.read("config.json"))["config"]["layers"]
        if [layer["class_name"] for layer in layers] != [
            "InputLayer", "Embedding", "Conv1D", "MaxPooling1D", "Conv1D",
            "GlobalMaxPooling1D", "Dropout", "Dense"
        ]:
            raise ValueError("Unexpected hostname network")
        tensors = {}
        with h5py.File(BytesIO(archive.read("model.weights.h5")), "r") as weights:
            for name, shapes in (("embedding", [(128, 24)]), ("conv1d", [(4, 24, 48), (48,)]),
                                 ("conv1d_1", [(3, 48, 48), (48,)]), ("dense", [(48, 1), (1,)])):
                tensors[name] = []
                for i, shape in enumerate(shapes):
                    data = weights[f"layers/{name}/vars/{i}"]
                    if data.shape != shape:
                        raise ValueError(f"Incompatible weights for {name}")
                    tensors[name].append(data[...].tolist())
    cutoffs = json.loads((folder / "comparison360.json").read_text())["hostname"]
    rules = Path(tldextract.__file__).with_name(".tld_set_snapshot").read_text(encoding="utf-8")
    payload = dict(cnn=tensors, suffixes=rules,
                   hostname={k: cutoffs[k]["cutoff"] for k in ("review", "strong")},
                   page=json.loads((MODELS / "page360.json").read_text()),
                   fusion=json.loads((MODELS / "fusion360.json").read_text())["page"])
    path = MODELS / "browser.json"
    path.write_text(json.dumps(payload, separators=(",", ":"), allow_nan=False), encoding="utf-8")


if __name__ == "__main__":
    export()
