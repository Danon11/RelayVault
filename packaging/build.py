"""Build the redistributable Windows installer with an explicit file allowlist."""
import base64, io, zipfile
from pathlib import Path
root=Path(__file__).resolve().parents[1]
files="LICENSE requirements.txt opencode.mjs RelayVault.cmd start_windows.ps1 brain.py dashboard.py encoder_setup.py gateway.py install.py lifecycle.py server.py setup_auto.py storage.py worker.py".split()
buf=io.BytesIO()
with zipfile.ZipFile(buf,"w",compression=zipfile.ZIP_DEFLATED) as z:
    for name in files:
        z.writestr(zipfile.ZipInfo(name,(2026,1,1,0,0,0)),(root/name).read_bytes(),compress_type=zipfile.ZIP_DEFLATED)
template=(root/"packaging/setup.template").read_text(encoding="ascii")
(root.parent/"RelayVault-Setup.cmd").write_bytes((template.rstrip()+"\n"+base64.encodebytes(buf.getvalue()).decode()).replace("\n","\r\n").encode("ascii"))
