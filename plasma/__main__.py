"""Uso:

    python -m plasma ARQUIVO.pdf|ARQUIVO.json [--saida E:\\] [--pos pos/generico.json] [--dxf] [--svg] [--json]

Lê o PDF de aninhamento do CAMduct (ou um JSON 'fatec-chapa', ex.: vindo do scanparts)
e grava um programa de corte por chapa na pasta de saída (ex.: a raiz do pen drive da plasma).
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .gcode import PosProcessador, comprimento_corte, gerar_gcode, nome_arquivo
from .intercambio import carregar_json, salvar_json
from .leitor_pdf import ler_pdf
from .saidas import salvar_dxf, salvar_svg


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="plasma", description="PDF do CAMduct / JSON -> programa da plasma")
    ap.add_argument("pdf", nargs="+")
    ap.add_argument("--saida", default="saida", help="pasta de destino (ex.: pen drive)")
    ap.add_argument("--pos", help="arquivo JSON do pós-processador")
    ap.add_argument("--dxf", action="store_true", help="gerar também DXF de cada chapa")
    ap.add_argument("--svg", action="store_true", help="gerar pré-visualização SVG de cada chapa")
    ap.add_argument("--json", action="store_true", help="gerar também o JSON fatec-chapa de cada chapa")
    a = ap.parse_args(argv)

    pos = PosProcessador.carregar(a.pos)
    saida = Path(a.saida)
    saida.mkdir(parents=True, exist_ok=True)
    erro = 0
    for arq in a.pdf:
        try:
            chapas = carregar_json(arq) if arq.lower().endswith(".json") else ler_pdf(arq)
        except (ValueError, KeyError) as e:
            print(f"[ERRO] {arq}: {e}")
            erro = 1
            continue
        if not chapas:
            print(f"[ERRO] {arq}: nenhuma chapa reconhecida (o PDF é vetorial? tem 'Job Name' e 'Size'?)")
            erro = 1
            continue
        for ch in chapas:
            nome = nome_arquivo(ch, pos)
            (saida / nome).write_text(gerar_gcode(ch, pos), encoding="ascii", errors="replace")
            if a.dxf:
                salvar_dxf(ch, saida / Path(nome).with_suffix(".dxf").name)
            if a.json:
                salvar_json(ch, saida / Path(nome).with_suffix(".json").name)
            if a.svg:
                salvar_svg(ch, saida / Path(nome).with_suffix(".svg").name, pos)
            furos = sum(len(p.furos) for p in ch.pecas)
            print(f"[OK] {nome}: {len(ch.pecas)} peças, {furos} furos, "
                  f"{comprimento_corte(ch) / 1000:.2f} m de corte — {', '.join(p.nome for p in ch.pecas)}")
            for av in ch.avisos:
                print(f"     [AVISO] {av}")
    return erro


if __name__ == "__main__":
    sys.exit(main())
