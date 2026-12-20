import importlib.util
from pathlib import Path

import pytest

from plasma.__main__ import main
from plasma.gcode import PosProcessador, gerar_gcode
from plasma.geometria import area_assinada
from plasma.leitor_pdf import ler_pdf

RAIZ = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def pdf_teste(tmp_path_factory):
    spec = importlib.util.spec_from_file_location("gerar", RAIZ / "exemplos" / "gerar_pdf_teste.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    caminho = tmp_path_factory.mktemp("pdf") / "teste.pdf"
    mod.main(str(caminho))
    return caminho


def _bbox(peca):
    return tuple(round(v) for v in peca.externo.limites)


def test_cabecalho(pdf_teste):
    chapas = ler_pdf(str(pdf_teste))
    assert [c.numero for c in chapas] == ["7671", "7672"]
    c = chapas[0]
    assert c.job == "3347-4569 #26 #28"
    assert c.material == "Galvanised" and c.espessura == 0.6
    assert (c.largura, c.altura) == (2000, 1200)
    assert not c.avisos


def test_pecas_e_medidas_em_mm(pdf_teste):
    c = ler_pdf(str(pdf_teste))[0]
    nomes = sorted(p.nome for p in c.pecas)
    assert nomes == sorted(["4569-F", "4569-C", "4569-B", "4569-E", "4569-E", "4569-E"])
    f = next(p for p in c.pecas if p.nome == "4569-F")
    assert _bbox(f) == (10, 620, 460, 1180)  # posição exata do gerador, em mm
    curva = next(p for p in c.pecas if p.nome == "4569-E" and p.largura > 500)
    assert curva.largura == pytest.approx(560, abs=0.5)
    assert curva.altura == pytest.approx(560, abs=0.5)


def test_furo_redondo(pdf_teste):
    b = next(p for p in ler_pdf(str(pdf_teste))[0].pecas if p.nome == "4569-B")
    assert len(b.furos) == 1
    x0, y0, x1, y1 = b.furos[0].limites
    assert ((x0 + x1) / 2, (y0 + y1) / 2) == (pytest.approx(255, abs=0.5), pytest.approx(300, abs=0.5))
    assert x1 - x0 == pytest.approx(150, abs=0.5)


def test_gcode_furo_antes_do_externo_e_sentidos(pdf_teste):
    c = ler_pdf(str(pdf_teste))[0]
    g = gerar_gcode(c, PosProcessador())
    assert g.count("M03") == g.count("M05") - 1  # M05 extra no fim
    trecho = g.split("(PECA 4569-B)")[1].split("(PECA")[0]
    blocos = trecho.split("M03")[1:]
    assert len(blocos) == 2  # furo, depois externo

    def pontos(bloco):
        return [tuple(float(v[1:]) for v in l.split()[1:3]) for l in bloco.splitlines() if l.startswith("G1")]

    assert area_assinada(pontos(blocos[0])) > 0  # furo anti-horário
    assert area_assinada(pontos(blocos[1])) < 0  # externo horário


def test_cli_grava_arquivos(pdf_teste, tmp_path):
    assert main([str(pdf_teste), "--saida", str(tmp_path), "--dxf", "--svg",
                 "--pos", str(RAIZ / "pos" / "generico.json")]) == 0
    nomes = sorted(p.name for p in tmp_path.iterdir())
    assert "3347-4569_26_28_chapa7671.nc" in nomes
    assert "3347-4569_26_28_chapa7672.dxf" in nomes
    assert "3347-4569_26_28_chapa7672.svg" in nomes


def test_json_ida_e_volta(pdf_teste, tmp_path):
    from plasma.intercambio import carregar_json, salvar_json

    original = ler_pdf(str(pdf_teste))[0]
    salvar_json(original, tmp_path / "c.json")
    volta = carregar_json(tmp_path / "c.json")[0]
    assert [p.nome for p in volta.pecas] == [p.nome for p in original.pecas]
    for a, b in zip(original.pecas, volta.pecas):
        assert len(a.furos) == len(b.furos)
        for ca, cb in zip([a.externo, *a.furos], [b.externo, *b.furos]):
            assert len(ca.pontos) == len(cb.pontos)
            assert all(abs(p[0] - q[0]) < 1e-3 and abs(p[1] - q[1]) < 1e-3 for p, q in zip(ca.pontos, cb.pontos))


def test_cli_aceita_json(tmp_path):
    import json
    entrada = tmp_path / "scan.json"
    entrada.write_text(json.dumps({
        "formato": "fatec-chapa", "versao": "1.0", "origem": "scanparts", "unidade": "mm",
        "job": "SCAN-1", "chapa": "1", "material": "Galvanised", "espessura": 0.6,
        "largura": 2000, "altura": 1200,
        "pecas": [{"nome": "FLANGE", "externo": [[10, 10], [310, 10], [310, 210], [10, 210]],
                   "furos": [[[100, 100], [120, 100], [120, 120], [100, 120]]]}],
    }))
    assert main([str(entrada), "--saida", str(tmp_path / "out")]) == 0
    nc = (tmp_path / "out" / "SCAN-1_chapa1.nc").read_text()
    assert "(PECA FLANGE)" in nc and nc.count("M03") == 2
