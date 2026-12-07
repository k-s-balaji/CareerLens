import hashlib
import threading

import numpy as np

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
VECTOR_SIZE = 384

# The model reads at most 256 tokens at once, so long texts are cut into pieces of about 150 words.
CHUNK_WORDS = 150
MAX_CHUNKS = 6

loaded = {}
lock = threading.Lock()


def load_model():
    with lock:
        if "net" not in loaded:
            from transformers import AutoModel, AutoTokenizer

            loaded["tok"] = AutoTokenizer.from_pretrained(MODEL_NAME)
            loaded["net"] = AutoModel.from_pretrained(MODEL_NAME)
            loaded["net"].eval()
    return loaded["tok"], loaded["net"]


def embed_texts(texts, batch_size=32):
    texts = list(texts)
    if not texts:
        return np.empty((0, VECTOR_SIZE))

    tok, net = load_model()

    import torch

    pieces = []
    for start in range(0, len(texts), batch_size):
        chunk = texts[start:start + batch_size]
        inputs = tok(chunk, padding=True, truncation=True, max_length=256, return_tensors="pt")
        with torch.no_grad():
            output = net(**inputs)
        mask = inputs["attention_mask"].unsqueeze(-1).float()
        total = (output.last_hidden_state * mask).sum(dim=1)
        count = mask.sum(dim=1).clamp(min=1e-9)
        vectors = torch.nn.functional.normalize(total / count, p=2, dim=1)
        pieces.append(vectors.numpy())
    return np.vstack(pieces)


def split_chunks(text, chunk_words=None, max_chunks=None):
    chunk_words = chunk_words or CHUNK_WORDS
    max_chunks = max_chunks or MAX_CHUNKS
    words = str(text).split()
    if not words:
        return [""]
    pieces = [" ".join(words[start:start + chunk_words]) for start in range(0, len(words), chunk_words)]
    return pieces[:max_chunks]


def embed_documents(texts, batch_size=32):
    """One vector per text. Long texts are embedded in pieces and the pieces are averaged."""
    texts = list(texts)
    if not texts:
        return np.empty((0, VECTOR_SIZE))

    pieces = []
    owner = []
    for number, text in enumerate(texts):
        for piece in split_chunks(text):
            pieces.append(piece)
            owner.append(number)

    vectors = embed_texts(pieces, batch_size)
    total = np.zeros((len(texts), vectors.shape[1]))
    np.add.at(total, np.array(owner), vectors)
    length = np.linalg.norm(total, axis=1, keepdims=True)
    return total / np.clip(length, 1e-9, None)


def cache_key(text):
    """Changes when the text or the model changes, so a saved vector is never used for the wrong text."""
    return hashlib.sha1((MODEL_NAME + "|" + str(text)).encode("utf-8")).hexdigest()
