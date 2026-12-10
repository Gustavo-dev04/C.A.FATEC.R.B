"""Página web do pen drive da plasma: enviar, listar e apagar arquivos pelo celular ou PC.

Rodar no Raspberry Pi (como root):   python3 -m pendrive_wifi.app
Testar no PC sem USB:                 PLASMA_SIMULAR=1 python3 -m pendrive_wifi.app
"""
from __future__ import annotations

import os
import threading
import time
from dataclasses import dataclass
from pathlib import Path

from flask import Flask, Response, jsonify, redirect, render_template_string, request, url_for
from werkzeug.utils import secure_filename

from .gadget import PenDriveUSB
from .imagem import montar_imagem


@dataclass
class Config:
    pasta: Path
    imagem: Path
    tamanho_mb: int = 64
    nomes_8_3: bool = True
    fat: int | None = None
    senha: str = ""
    simular: bool = False
    somente_leitura: bool = True

    @classmethod
    def do_ambiente(cls) -> "Config":
        e = os.environ.get
        base = Path(e("PLASMA_BASE", "/srv/plasma"))
        return cls(
            pasta=Path(e("PLASMA_PASTA", base / "arquivos")),
            imagem=Path(e("PLASMA_IMAGEM", base / "pendrive.img")),
            tamanho_mb=int(e("PLASMA_TAMANHO_MB", "64")),
            nomes_8_3=e("PLASMA_8_3", "1") == "1",
            fat=int(e("PLASMA_FAT")) if e("PLASMA_FAT") else None,
            senha=e("PLASMA_SENHA", ""),
            simular=e("PLASMA_SIMULAR", "0") == "1",
            somente_leitura=e("PLASMA_SOMENTE_LEITURA", "1") == "1",
        )


PAGINA = """<!doctype html><html lang="pt-br"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Pen drive da plasma</title>
<style>
body{font-family:system-ui,sans-serif;max-width:640px;margin:0 auto;padding:16px;background:#f5f6f7;color:#222}
h1{font-size:1.3rem;margin:.2rem 0 1rem}
.card{background:#fff;border-radius:10px;padding:16px;margin-bottom:14px;box-shadow:0 1px 3px #0002}
.status{border-left:6px solid {{ 'var(--ok)' if conectado else 'var(--erro)' }}}
:root{--ok:#1a8a3a;--erro:#c0392b}
#zona{border:2px dashed #999;border-radius:10px;padding:28px 10px;text-align:center;cursor:pointer}
#zona.sobre{background:#eef6ff;border-color:#06c}
button{font-size:1rem;padding:12px 16px;border:0;border-radius:8px;background:#06c;color:#fff;width:100%;margin-top:10px}
button.apagar{background:none;color:#c0392b;width:auto;padding:4px 8px;margin:0}
table{width:100%;border-collapse:collapse}td{padding:8px 4px;border-bottom:1px solid #eee;font-size:.95rem}
.peq{color:#666;font-size:.85rem}.msg{padding:10px;border-radius:8px;background:#e8f5e9;margin-bottom:12px}
.msg.erro{background:#fdecea}
</style></head><body>
<h1>Pen drive da plasma</h1>
{% if msg %}<div class="msg {{ 'erro' if erro else '' }}">{{ msg }}</div>{% endif %}
<div class="card status"><b>{{ 'Conectado na máquina' if conectado else 'Desconectado' }}</b>
<div class="peq">{{ arquivos|length }} arquivo(s) · atualizado {{ atualizado }}</div></div>
<form class="card" method="post" action="{{ url_for('enviar') }}" enctype="multipart/form-data" id="form">
<div id="zona" onclick="arq.click()">Toque para escolher os arquivos<br><span class="peq">ou arraste aqui (PC)</span>
<div id="nomes" class="peq"></div></div>
<input type="file" name="arquivos" id="arq" multiple hidden>
<label class="peq"><input type="checkbox" name="limpar" value="1"> Apagar os arquivos antigos antes</label>
<button type="submit">Enviar para a plasma</button></form>
<div class="card"><b>Na máquina</b><table>
{% for a in arquivos %}<tr><td>{{ a.maquina }}{% if a.maquina != a.nome %}<div class="peq">{{ a.nome }}</div>{% endif %}</td>
<td class="peq">{{ a.tamanho }}</td><td class="peq">{{ a.data }}</td>
<td><form method="post" action="{{ url_for('apagar') }}" onsubmit="return confirm('Apagar {{ a.nome }}?')">
<input type="hidden" name="nome" value="{{ a.nome }}"><button class="apagar">apagar</button></form></td></tr>
{% else %}<tr><td class="peq">Nenhum arquivo.</td></tr>{% endfor %}</table></div>
<script>
const z=document.getElementById('zona'),a=document.getElementById('arq'),n=document.getElementById('nomes');
a.onchange=()=>n.textContent=[...a.files].map(f=>f.name).join(', ');
z.ondragover=e=>{e.preventDefault();z.classList.add('sobre')};z.ondragleave=()=>z.classList.remove('sobre');
z.ondrop=e=>{e.preventDefault();z.classList.remove('sobre');a.files=e.dataTransfer.files;a.onchange()};
</script></body></html>"""


def criar_app(cfg: Config, usb: PenDriveUSB | None = None) -> Flask:
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = cfg.tamanho_mb * 1024 * 1024
    cfg.pasta.mkdir(parents=True, exist_ok=True)
    usb = usb or PenDriveUSB(cfg.imagem, simular=cfg.simular, somente_leitura=cfg.somente_leitura)
    trava = threading.Lock()
    estado = {"mapa": {}, "atualizado": "-"}

    def sincronizar():
        """Desconecta, refaz a imagem com o conteúdo da pasta e reconecta."""
        with trava:
            if usb.conectado:
                usb.desconectar()
            try:
                estado["mapa"] = montar_imagem(cfg.pasta, cfg.imagem, cfg.tamanho_mb, cfg.nomes_8_3, fat=cfg.fat)
                estado["atualizado"] = time.strftime("%d/%m %H:%M")
            finally:
                usb.conectar()

    usb.configurar()
    sincronizar()

    @app.before_request
    def autenticar():
        if not cfg.senha:
            return None
        auth = request.authorization
        if auth and auth.password == cfg.senha:
            return None
        return Response("Senha necessária", 401, {"WWW-Authenticate": 'Basic realm="Plasma"'})

    def listar():
        out = []
        for p in sorted(cfg.pasta.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True):
            if p.is_file():
                st = p.stat()
                out.append({"nome": p.name, "maquina": estado["mapa"].get(p.name, p.name),
                            "tamanho": f"{st.st_size / 1024:.1f} KB",
                            "data": time.strftime("%d/%m %H:%M", time.localtime(st.st_mtime))})
        return out

    def salvar_envio() -> list[str]:
        if request.form.get("limpar") == "1":
            for p in cfg.pasta.iterdir():
                if p.is_file():
                    p.unlink()
        salvos = []
        for f in request.files.getlist("arquivos"):
            nome = secure_filename(f.filename or "")
            if nome:
                f.save(cfg.pasta / nome)
                salvos.append(nome)
        return salvos

    @app.get("/")
    def inicio():
        return render_template_string(PAGINA, arquivos=listar(), conectado=usb.conectado,
                                      atualizado=estado["atualizado"], msg=request.args.get("msg"),
                                      erro=request.args.get("erro"))

    @app.post("/enviar")
    def enviar():
        salvos = salvar_envio()
        if not salvos:
            return redirect(url_for("inicio", msg="Nenhum arquivo escolhido.", erro=1))
        try:
            sincronizar()
        except Exception as e:  # noqa: BLE001 - mostrar o motivo para o operador
            return redirect(url_for("inicio", msg=f"Erro: {e}", erro=1))
        return redirect(url_for("inicio", msg=f"Enviado: {', '.join(salvos)}"))

    @app.post("/apagar")
    def apagar():
        alvo = cfg.pasta / secure_filename(request.form.get("nome", ""))
        if alvo.is_file():
            alvo.unlink()
            sincronizar()
        return redirect(url_for("inicio", msg="Arquivo apagado."))

    # ---- API para o script do PC (enviar.py / menu "Enviar para")
    @app.post("/api/enviar")
    def api_enviar():
        salvos = salvar_envio()
        if not salvos:
            return jsonify(ok=False, erro="nenhum arquivo"), 400
        try:
            sincronizar()
        except Exception as e:  # noqa: BLE001
            return jsonify(ok=False, erro=str(e)), 500
        return jsonify(ok=True, enviados={n: estado["mapa"].get(n, n) for n in salvos})

    @app.get("/api/status")
    def api_status():
        return jsonify(conectado=usb.conectado, atualizado=estado["atualizado"], arquivos=listar())

    return app


if __name__ == "__main__":
    criar_app(Config.do_ambiente()).run(host="0.0.0.0", port=int(os.environ.get("PLASMA_PORTA", "80")))
