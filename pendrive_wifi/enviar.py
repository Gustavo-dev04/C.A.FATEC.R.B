"""Envia arquivos do PC para o pen drive da plasma. Só usa Python padrão (nada para instalar).

    python enviar.py ARQUIVO.nc [mais arquivos] [--para http://plasma.local] [--limpar]

No Windows dá para colocar no menu do botão direito -> "Enviar para" -> "Plasma"
(ver enviar_para_plasma.bat).
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import sys
import urllib.error
import urllib.request
import uuid
from pathlib import Path


def enviar(arquivos: list[Path], url: str, limpar: bool = False, senha: str = "") -> dict:
    limite = uuid.uuid4().hex
    corpo = bytearray()
    if limpar:
        corpo += f'--{limite}\r\nContent-Disposition: form-data; name="limpar"\r\n\r\n1\r\n'.encode()
    for a in arquivos:
        corpo += (f'--{limite}\r\nContent-Disposition: form-data; name="arquivos"; filename="{a.name}"\r\n'
                  f"Content-Type: application/octet-stream\r\n\r\n").encode()
        corpo += a.read_bytes() + b"\r\n"
    corpo += f"--{limite}--\r\n".encode()
    req = urllib.request.Request(url.rstrip("/") + "/api/enviar", data=bytes(corpo), method="POST",
                                 headers={"Content-Type": f"multipart/form-data; boundary={limite}"})
    if senha:
        req.add_header("Authorization", "Basic " + base64.b64encode(f"plasma:{senha}".encode()).decode())
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        return {"ok": False, "erro": f"HTTP {e.code}: {e.read().decode(errors='replace')}"}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Enviar arquivos para o pen drive da plasma")
    ap.add_argument("arquivos", nargs="+", type=Path)
    ap.add_argument("--para", default=os.environ.get("PLASMA_URL", "http://plasma.local"))
    ap.add_argument("--limpar", action="store_true", help="apaga os arquivos antigos antes")
    ap.add_argument("--senha", default=os.environ.get("PLASMA_SENHA", ""))
    a = ap.parse_args(argv)
    faltando = [str(p) for p in a.arquivos if not p.is_file()]
    if faltando:
        print("Arquivo não encontrado:", ", ".join(faltando))
        return 1
    try:
        r = enviar(a.arquivos, a.para, a.limpar, a.senha)
    except OSError as e:
        print(f"Não consegui falar com a plasma em {a.para}: {e}")
        return 1
    if r.get("ok"):
        for orig, maq in r["enviados"].items():
            print(f"OK  {orig}  ->  {maq}")
        return 0
    print("ERRO:", r.get("erro"))
    return 1


if __name__ == "__main__":
    sys.exit(main())
