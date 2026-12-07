import numpy as np

from app import embedder


def test_short_text_is_one_chunk():
    assert embedder.split_chunks("python sql") == ["python sql"]


def test_empty_text_still_gives_one_chunk():
    assert embedder.split_chunks("   ") == [""]


def test_long_text_is_split_and_capped():
    text = " ".join("word" + str(i) for i in range(1000))
    chunks = embedder.split_chunks(text, chunk_words=100, max_chunks=4)
    assert len(chunks) == 4
    assert chunks[0].startswith("word0 ")
    assert chunks[1].startswith("word100 ")


def test_every_text_gets_one_unit_vector():
    long_text = " ".join("python" for _ in range(500))
    vectors = embedder.embed_documents(["sql", long_text])
    assert vectors.shape[0] == 2
    assert np.allclose(np.linalg.norm(vectors, axis=1), 1.0)


def test_the_end_of_a_long_text_changes_its_vector():
    start = " ".join("python" for _ in range(150))
    plain = embedder.embed_documents([start])[0]
    longer = embedder.embed_documents([start + " " + " ".join("tableau" for _ in range(150))])[0]
    assert float(plain @ longer) < 0.99


def test_no_texts_gives_no_vectors():
    assert embedder.embed_documents([]).shape[0] == 0


def test_cache_key_changes_with_the_text():
    assert embedder.cache_key("a") == embedder.cache_key("a")
    assert embedder.cache_key("a") != embedder.cache_key("b")
