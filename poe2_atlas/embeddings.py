"""Local multilingual E5, quantised ONNX, pooled with the attention mask."""
from functools import lru_cache
import hashlib
import os
from .poedb import WORK
from .settings import location

MODEL=location("ATLAS_MODEL", WORK/"atlas-model")
REV="761b726dd34fb83930e26aab4e9ac3899aa1fa78"
FILES={"tokenizer.json":"0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39",
       "onnx/model_quantized.onnx":"f80102d3f2a1229f387d3c81909990d8945513e347b0eab049f7de3c6f98c193"}


def install():
    import requests
    os.environ.pop("SSLKEYLOGFILE",None)
    MODEL.mkdir(exist_ok=True,parents=True)
    for name,digest in FILES.items():
        file=MODEL/name.split("/")[-1]
        if file.exists() and hashlib.sha256(file.read_bytes()).hexdigest()==digest:
            continue
        res=requests.get(f"https://huggingface.co/Xenova/multilingual-e5-small/resolve/{REV}/{name}",timeout=100)
        if not res.ok or hashlib.sha256(res.content).hexdigest()!=digest:
            raise ValueError("Не удалось проверить "+name)
        file.write_bytes(res.content)


@lru_cache(maxsize=1)
def runtime():
    if not all((MODEL/key.split("/")[-1]).is_file() for key in FILES):
        raise ValueError("Missing model files. Run poe2-atlas sync-db.")
    import onnxruntime as ort
    from tokenizers import Tokenizer
    tok=Tokenizer.from_file(str(MODEL/"tokenizer.json"))
    tok.enable_padding(pad_id=1,pad_token="<pad>")
    tok.enable_truncation(max_length=192)
    opts=ort.SessionOptions()
    opts.intra_op_num_threads=3
    opts.inter_op_num_threads=1
    opts.add_session_config_entry("session.intra_op.allow_spinning","0")
    sess=ort.InferenceSession(str(MODEL/"model_quantized.onnx"),sess_options=opts,providers=["CPUExecutionProvider"])
    return tok,sess


def encode(texts,query=False):
    import numpy as np
    tok,sess=runtime()
    prefix="query: " if query else "passage: "
    batch=tok.encode_batch([prefix+s for s in texts])
    mask=np.array([e.attention_mask for e in batch],dtype=np.int64)
    ids=np.array([e.ids for e in batch],dtype=np.int64)
    out=sess.run(None,{"input_ids":ids,"attention_mask":mask,"token_type_ids":np.zeros_like(ids)})[0]
    pooled=(out*mask[:,:,None].astype(np.float32)).sum(1)
    return pooled/np.maximum(np.linalg.norm(pooled,axis=1,keepdims=True),1e-10)


def vectors(records,db):
    """Keep vector cache independent of the atomically replaced search index."""
    cache={}
    keys=[]
    todo={}
    db.execute("CREATE TABLE IF NOT EXISTS embeddings (key TEXT PRIMARY KEY, vec BLOB)")
    for text in records:
        key=hashlib.sha256((REV+":192:"+text).encode()).hexdigest()
        keys.append(key)
        prior=db.execute("SELECT vec FROM embeddings WHERE key=?",(key,)).fetchone()
        if prior:
            cache[key]=prior[0]
        else:
            todo[key]=text
    pending=sorted(todo,key=lambda k:len(todo[k]))
    for n in range(0,len(pending),16):
        batch=pending[n:n+16]
        for key,vec in zip(batch,encode([todo[k] for k in batch])):
            cache[key]=vec.astype("<f4").tobytes()
            db.execute("INSERT OR REPLACE INTO embeddings VALUES (?,?)",(key,cache[key]))
        if n%320==0:
            db.commit()
            print("vectors",n+len(batch),"/",len(pending),flush=True)
    db.commit()
    return [cache[k] for k in keys]
