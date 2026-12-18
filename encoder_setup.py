"""Install the pinned multilingual sentence encoder, verifying both artifacts."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import hashlib
import httpx

BASE="https://huggingface.co/Xenova/paraphrase-multilingual-MiniLM-L12-v2/resolve/main/"
FILES=[
 ("tokenizer.json","tokenizer.json",17082913,"b60b6b43406a48bf3638526314f3d232d97058bc93472ff2de930d43686fa441"),
 ("onnx/model_quantized.onnx","verified.onnx",118308126,"66fc00f5f29afcaff34092e1bdd20008ca3918265a82fb9695a551e510cc4ebc")]


def download():
    root=Path.home()/'.relayvault/encoder'
    root.mkdir(exist_ok=True,parents=True)
    for name,dest,size,digest in FILES:
        target=root/dest
        if target.exists() and hashlib.sha256(target.read_bytes()).hexdigest()==digest: continue
        def get(start):
            end=min(size,start+4000000)-1
            r=httpx.get(BASE+name+'?part='+str(start),headers={'Range':f'bytes={start}-{end}'},
                        trust_env=False,follow_redirects=True,timeout=120)
            if len(r.content)!=end-start+1 or not r.is_success: raise IOError(f"Invalid block {start}")
            return r.content
        with ThreadPoolExecutor(4) as pool:
            data=b''.join(pool.map(get,range(0,size,4000000)))
        if hashlib.sha256(data).hexdigest()!=digest: raise ValueError("Encoder checksum mismatch")
        temp=target.with_suffix('.download')
        temp.write_bytes(data)
        temp.replace(target)

if __name__=='__main__': download()
