"""Fast synthetic regression independent of downloaded datasets."""

import tempfile
from pathlib import Path

import numpy as np
import tensorflow as tf

from training.sentiment.model import build, keras


def main():
    keras.utils.set_random_seed(42)
    model, core = build(["fast service", "late parcel", "thanks"])
    for length in [1, 3, 9]:
        fixed = tf.constant([[1, 2, 3]])
        padded = tf.pad(fixed, [[0, 0], [0, length]])
        np.testing.assert_allclose(core(fixed), core(padded), atol=1e-6)
    samples = tf.constant(["late", "thanks", ""])
    with tempfile.TemporaryDirectory() as temporary:
        path = Path(temporary) / "example.keras"
        model.save(path)
        restored = keras.models.load_model(path, compile=False)
        np.testing.assert_allclose(model(samples), restored(samples), atol=1e-6)
    print("Padding and checkpoint checks passed")


if __name__ == "__main__":
    main()
