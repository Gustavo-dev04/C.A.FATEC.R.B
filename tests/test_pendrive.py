import io
import threading
from pathlib import Path

import pytest

from pendrive_wifi.app import Config, criar_app
from pendrive_wifi.gadget import PenDriveUSB
from pendrive_wifi.imagem import listar_imagem, montar_imagem, nome_8_3


def test_nome_8_3():
    usados = set()
    assert nome_8_3("3347-4569 #26 #28_chapa7671.nc", usados) == "3347-456.NC"
    assert nome_8_3("3347-4569 outra.nc", usados) == "3347-4~1.NC"
    assert nome_8_3("peça.cnc", usados) == "PEA.CNC"


def test_montar_imagem(tmp_path):
    pasta = tmp_path / "arq"
    pasta.mkdir()
    (pasta / "chapa7671.nc").write_text("G21\nM30\n")
    (pasta / "chapa7672.nc").write_text("G21\nM30\n")
    mapa = montar_imagem(pasta, tmp_path / "p.img", tamanho_mb=16)
    assert listar_imagem(tmp_path / "p.img") == sorted(mapa.values())
    assert set(mapa.values()) == {"CHAPA767.NC", "CHAPA7~1.NC"}


def test_gadget_configfs_falso(tmp_path):
    raiz = tmp_path / "gadget"
    usb = PenDriveUSB(tmp_path / "p.img", raiz=raiz, udc="fake-udc", pausa=0)
    usb.configurar()
    usb.conectar()
    assert (raiz / "UDC").read_text() == "fake-udc"
    assert (raiz / "functions/mass_storage.usb0/lun.0/ro").read_text() == "1"
    assert (raiz / "configs/c.1/mass_storage.usb0").is_symlink()
    usb.desconectar()
    assert (raiz / "UDC").read_text().strip() == ""


@pytest.fixture
def cliente(tmp_path):
    cfg = Config(pasta=tmp_path / "arq", imagem=tmp_path / "p.img", tamanho_mb=16, simular=True)
    return criar_app(cfg).test_client(), cfg


def test_enviar_listar_apagar(cliente):
    c, cfg = cliente
    r = c.post("/api/enviar", data={"arquivos": [(io.BytesIO(b"G21\n"), "3347-4569 #26_chapa7671.nc")]},
               content_type="multipart/form-data")
    assert r.json["ok"]
    nome = next(iter(r.json["enviados"]))
    assert listar_imagem(cfg.imagem) == [r.json["enviados"][nome]]
    assert "Na máquina" in c.get("/").get_data(as_text=True)
    c.post("/apagar", data={"nome": nome})
    assert listar_imagem(cfg.imagem) == []


def test_limpar_antes(cliente):
    c, cfg = cliente
    for n in ["a.nc", "b.nc"]:
        c.post("/api/enviar", data={"arquivos": [(io.BytesIO(b"x"), n)]}, content_type="multipart/form-data")
    c.post("/api/enviar", data={"limpar": "1", "arquivos": [(io.BytesIO(b"x"), "c.nc")]},
           content_type="multipart/form-data")
    assert listar_imagem(cfg.imagem) == ["C.NC"]


def test_senha(tmp_path):
    cfg = Config(pasta=tmp_path / "a", imagem=tmp_path / "p.img", tamanho_mb=16, simular=True, senha="123")
    c = criar_app(cfg).test_client()
    assert c.get("/").status_code == 401
    assert c.get("/", auth=("x", "123")).status_code == 200


def test_script_do_pc(tmp_path):
    """enviar.py falando com o servidor de verdade (HTTP)."""
    from werkzeug.serving import make_server
    from pendrive_wifi.enviar import enviar

    cfg = Config(pasta=tmp_path / "a", imagem=tmp_path / "p.img", tamanho_mb=16, simular=True)
    srv = make_server("127.0.0.1", 0, criar_app(cfg))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        arq = tmp_path / "chapa7671.nc"
        arq.write_text("G21\nM30\n")
        r = enviar([arq], f"http://127.0.0.1:{srv.server_port}")
        assert r == {"ok": True, "enviados": {"chapa7671.nc": "CHAPA767.NC"}}
    finally:
        srv.shutdown()
