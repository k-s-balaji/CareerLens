import hashlib

import numpy as np
import pytest

from app import embedder
SIZE = 4096


def fake_embed(texts, batch_size=32):
    vectors = []
    for text in texts:
        vector = np.zeros(SIZE)
        for word in text.lower().split():
            spot = int(hashlib.md5(word.encode()).hexdigest(), 16) % SIZE
            vector[spot] += 1
        length = np.linalg.norm(vector)
        if length > 0:
            vector = vector / length
        vectors.append(vector)
    if not vectors:
        return np.empty((0, SIZE))
    return np.array(vectors)


@pytest.fixture(autouse=True)
def no_real_model(monkeypatch):
    monkeypatch.setattr(embedder, "embed_texts", fake_embed)

