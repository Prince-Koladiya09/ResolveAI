import json
from pathlib import Path
from time import perf_counter

import numpy as np
import tensorflow as tf

from training.common import SEED, corpus, report
from training.sentiment.model import Sentiment, build, keras


def main():
    keras.utils.set_random_seed(SEED)
    tf.config.experimental.enable_op_determinism()
    train, val, meta = corpus("sentiment")
    x, y = zip(*train, strict=True)
    vx, vy = zip(*val, strict=True)
    model, core = build(list(x))
    model.compile(optimizer="adam", loss="sparse_categorical_crossentropy")

    def batches(texts, labels, shuffle=False):
        ds = tf.data.Dataset.from_tensor_slices(
            (tf.constant(texts), tf.constant(labels))
        )
        if shuffle:
            ds = ds.shuffle(len(labels), seed=SEED)
        return ds.batch(32)

    start = perf_counter()
    history = model.fit(
        batches(x, y, True),
        validation_data=batches(vx, vy),
        epochs=15,
        callbacks=[
            keras.callbacks.EarlyStopping(patience=3, restore_best_weights=True)
        ],
        verbose=2,
    )
    meta.update(
        seconds=perf_counter() - start,
        validation_loss=history.history["val_loss"],
        batch_size=32,
        framework=tf.__version__,
    )
    np.testing.assert_allclose(
        core(tf.constant([[1, 2, 3]])), core(tf.constant([[1, 2, 3, 0, 0]])), atol=1e-6
    )
    meta["padding_invariance"] = True
    expected = model(tf.constant(vx), training=False).numpy().argmax(1)
    folder = Path("artifacts/bilstm")
    folder.mkdir(exist_ok=True)
    model.save(folder / "sentiment.keras")
    (folder / "metadata.json").write_text(json.dumps(meta), encoding="utf8")
    report(folder, meta, val, Sentiment(folder), expected)


if __name__ == "__main__":
    main()
