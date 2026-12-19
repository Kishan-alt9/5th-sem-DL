"""Score the frozen pipeline on held-out screenshots. Never infer site labels."""
import json
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image, ImageDraw
from sklearn.metrics import classification_report, confusion_matrix, ConfusionMatrixDisplay

from src.brand_classifier import load_classifier
from src.paths import DATA, METRICS, GRAPHS
from training.train_model import features


def plot_history():
    history = json.loads((METRICS / "history.json").read_text())
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.5), layout="constrained")
    for ax, key in zip(axes, ["accuracy", "loss"]):
        epochs = range(1, len(history[key]) + 1)
        ax.plot(epochs, history[key], color="#1454b8", label="Training")
        ax.plot(epochs, history["val_" + key], color="#008a85", label="Validation")
        ax.set(xlabel="Epoch", ylabel=key.title())
        ax.legend()
    fig.savefig(GRAPHS / "learning.png", dpi=145)
    plt.close(fig)


def evaluate():
    model, names, cutoff = load_classifier()
    if names != json.loads((DATA / "classes.json").read_text()):
        raise ValueError("Class map changed. Use the matching data and weights.")
    test = np.load(DATA / "test.npz")
    x, y = test["x"], test["y"]
    scores = features(model, x)
    predicted = scores.argmax(1)
    confidence = scores.max(1)
    keep = confidence >= cutoff
    unknown = np.load(DATA / "unknown_test.npz")["x"]
    rejected = features(model, unknown).max(1) < cutoff
    labels = list(range(len(names)))
    report = classification_report(y, predicted, labels=labels, target_names=names,
                                   output_dict=True, zero_division=0)
    matrix = confusion_matrix(y, predicted, labels=labels)
    mistakes = np.flatnonzero(y != predicted)
    errors = [dict(manifest_index=int(test["ids"][i]), actual=names[y[i]],
                   top_brand=names[predicted[i]], score=float(confidence[i]),
                   abstained=not bool(keep[i])) for i in mistakes]
    stats = dict(accuracy=report["accuracy"], macro=report["macro avg"], labels=names,
                 n=len(y), correct=int((predicted == y).sum()), threshold=cutoff,
                 accepted=int(keep.sum()), accepted_correct=int(((predicted == y) & keep).sum()),
                 unknown_n=len(unknown), unknown_rejected=int(rejected.sum()),
                 matrix=matrix.tolist(), phishing_accuracy=None)
    for name, payload in [("evaluation", stats), ("classification_report", report),
                          ("mistakes", errors)]:
        (METRICS / f"{name}.json").write_text(json.dumps(payload, indent=2))
    fig, ax = plt.subplots(figsize=(5.2, 4.1), layout="constrained")
    ConfusionMatrixDisplay(matrix, display_labels=names).plot(
        ax=ax, cmap="Blues", colorbar=False, values_format="d")
    ax.set_title("Top brand before abstention")
    fig.savefig(GRAPHS / "confusion.png", dpi=145)
    plt.close(fig)
    plot_history()
    if len(errors):
        # Keep research images locally in the ignored data directory.
        preview = Image.new("RGB", (224 * min(4, len(errors)), 258), "white")
        draw = ImageDraw.Draw(preview)
        for col, i in enumerate(mistakes[:4]):
            preview.paste(Image.fromarray(x[i]), (224 * col, 0))
            draw.text((224 * col + 5, 230), f"Actual: {names[y[i]]} / Top: {names[predicted[i]]}",
                      fill="black")
        preview.save(DATA / "mistakes.png")
    print(stats)


if __name__ == "__main__":
    evaluate()
