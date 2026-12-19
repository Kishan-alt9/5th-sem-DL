"""Optional Grad-CAM for the visual prediction only."""
import numpy as np
from PIL import Image

from src.preprocessing import model_input, resize


def grad_cam(image, classifier, brand):
    import tensorflow as tf
    from matplotlib import colormaps

    model, labels, _ = classifier
    backbone, head = model.layers
    maps_model = tf.keras.Model(backbone.input, backbone.get_layer("out_relu").output)
    maps = maps_model(model_input(resize(image)[None]), training=False)
    with tf.GradientTape() as tape:
        tape.watch(maps)
        pooled = tf.reduce_mean(maps, axis=(1, 2))
        score = head(pooled, training=False)[0, labels.index(brand)]
    gradients = tape.gradient(score, maps)
    weights = tf.reduce_mean(gradients, axis=(1, 2), keepdims=True)
    heat = tf.nn.relu(tf.reduce_sum(weights * maps, axis=-1))[0].numpy()
    if not np.isfinite(heat).all() or heat.max() <= 0:
        return None
    heat /= heat.max()
    preview = image.copy()
    preview.thumbnail((800, 500))
    strength = np.asarray(Image.fromarray(heat).resize(preview.size, Image.Resampling.BILINEAR))
    colors = colormaps["inferno"](strength)[..., :3] * 255
    alpha = strength[..., None] * .65
    return Image.fromarray((np.asarray(preview) * (1 - alpha) + colors * alpha).astype(np.uint8))
