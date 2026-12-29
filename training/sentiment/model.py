import tensorflow as tf

from training.common import Adapter

keras = tf.keras


@keras.utils.register_keras_serializable(package="resolveai")
class Pool(keras.layers.Layer):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.supports_masking = True

    def build(self, input_shape):
        self.query = self.add_weight(
            shape=(input_shape[-1], 1), initializer="glorot_uniform", name="query"
        )

    def call(self, values, mask=None):
        logits = tf.squeeze(tf.matmul(values, self.query), -1)
        if mask is not None:
            logits = tf.where(mask, logits, tf.cast(-1e9, logits.dtype))
        weights = tf.nn.softmax(logits, axis=1)
        if mask is not None:
            weights = tf.where(mask, weights, 0.0)
        return tf.reduce_sum(values * weights[:, :, None], axis=1)

    def compute_mask(self, inputs, mask=None):
        return None


def build(texts):
    vector = keras.layers.TextVectorization(max_tokens=12000, output_sequence_length=96)
    vector.adapt(tf.constant(texts))
    tokens = keras.Input(shape=(None,), dtype="int64")
    mask = keras.ops.not_equal(tokens, 0)
    embedded = keras.layers.Embedding(vector.vocabulary_size(), 64)(tokens)
    encoded = keras.layers.Bidirectional(keras.layers.LSTM(32, return_sequences=True))(
        embedded, mask=mask
    )
    pooled = Pool()(encoded, mask=mask)
    outputs = keras.layers.Dense(3, activation="softmax")(
        keras.layers.Dropout(0.3)(pooled)
    )
    core = keras.Model(tokens, outputs)
    inputs = keras.Input(shape=(), dtype="string")
    return keras.Model(inputs, core(vector(inputs))), core


class Sentiment(Adapter):
    def __init__(self, folder):
        super().__init__(folder)
        self.model = keras.models.load_model(folder / "sentiment.keras", compile=False)
        self.forward = tf.function(
            lambda texts: self.model(texts, training=False),
            input_signature=[tf.TensorSpec([None], tf.string)],
        )

    def scores(self, value):
        return self.forward(tf.constant([value])).numpy()[0]
