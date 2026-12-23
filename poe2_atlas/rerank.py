"""An opt-in multilingual cross-encoder for the local evaluation profile."""
from functools import lru_cache
import hashlib
import math
import os
from pathlib import Path
import tempfile

from .settings import HOME, location

DIRECTORY = location("ATLAS_RERANKER", HOME / "reranker")
REPO = "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1"
REV = "1427fd652930e4ba29e8149678df786c240d8825"
FILES = {
    "tokenizer.json": "62c24cdc13d4c9952d63718d6c9fa4c287974249e16b7ade6d5a85e7bbb75626",
    "onnx/model_quint8_avx2.onnx": "6c2513767fb63d008a4377bef7a7a3555433d9436342bb53e35a3a72ffc52d4b",
}


def verified(path, digest):
    if not path.is_file():
        return False
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest() == digest


def install():
    """Only invoked by the explicit CLI download command."""
    import requests
    os.environ.pop("SSLKEYLOGFILE", None)
    DIRECTORY.mkdir(parents=True, exist_ok=True)
    for name, digest in FILES.items():
        local = DIRECTORY / Path(name).name
        if verified(local, digest):
            continue
        with tempfile.TemporaryDirectory(dir=DIRECTORY) as tmp:
            candidate = Path(tmp) / local.name
            url = f"https://huggingface.co/{REPO}/resolve/{REV}/{name}"
            with requests.get(url, stream=True, timeout=90) as response:
                response.raise_for_status()
                with candidate.open("wb") as stream:
                    for part in response.iter_content(1024 * 1024):
                        stream.write(part)
            if not verified(candidate, digest):
                raise ValueError(f"Checksum mismatch for {name}")
            candidate.replace(local)


@lru_cache(maxsize=1)
def runtime():
    import onnxruntime as ort
    from tokenizers import Tokenizer
    for name, digest in FILES.items():
        if not verified(DIRECTORY / Path(name).name, digest):
            raise ValueError("Missing or invalid model. Run poe2-atlas fetch-reranker.")
    tokenizer = Tokenizer.from_file(str(DIRECTORY / "tokenizer.json"))
    tokenizer.enable_padding(pad_id=tokenizer.token_to_id("<pad>"), pad_token="<pad>")
    tokenizer.enable_truncation(max_length=256)
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 2
    opts.inter_op_num_threads = 1
    opts.add_session_config_entry("session.intra_op.allow_spinning", "0")
    session = ort.InferenceSession(str(DIRECTORY / "model_quint8_avx2.onnx"),
                                   sess_options=opts, providers=["CPUExecutionProvider"])
    return tokenizer, session


def reorder(question, candidates):
    if not candidates:
        return []
    import numpy as np
    tokenizer, session = runtime()
    pairs = [(question, hit["name"] + " " + hit["evidence"]) for hit in candidates]
    encoded = tokenizer.encode_batch(pairs)
    inputs = {"input_ids": np.asarray([p.ids for p in encoded], dtype=np.int64),
              "attention_mask": np.asarray([p.attention_mask for p in encoded], dtype=np.int64)}
    logits = session.run(["logits"], inputs)[0].ravel()
    if len(logits) != len(candidates) or not all(map(math.isfinite, logits)):
        raise ValueError("Invalid reranker scores")
    return [candidates[i] for i in sorted(range(len(candidates)), key=lambda i: -logits[i])]
