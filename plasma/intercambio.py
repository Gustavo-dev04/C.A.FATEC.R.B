"""Formato de troca em JSON (chapa + peças), usado para integrar com outros projetos (ex.: scanparts).

Especificação completa: docs/INTEGRACAO_SCANPARTS.md
"""
from __future__ import annotations

import json
from pathlib import Path

from .geometria import Contorno, Peca
from .leitor_pdf import Chapa

VERSAO = "1.0"


def chapa_para_dict(ch: Chapa, origem: str = "camduct-pdf") -> dict:
    return {
        "formato": "fatec-chapa",
        "versao": VERSAO,
        "origem": origem,
        "unidade": "mm",
        "job": ch.job,
        "chapa": ch.numero,
        "material": ch.material,
        "espessura": ch.espessura,
        "largura": ch.largura,
        "altura": ch.altura,
        "avisos": list(ch.avisos),
        "pecas": [
            {
                "nome": p.nome,
                "externo": [[round(x, 3), round(y, 3)] for x, y in p.externo.pontos],
                "furos": [[[round(x, 3), round(y, 3)] for x, y in f.pontos] for f in p.furos],
            }
            for p in ch.pecas
        ],
    }


def dict_para_chapa(d: dict) -> Chapa:
    if d.get("formato") != "fatec-chapa":
        raise ValueError("JSON não está no formato 'fatec-chapa'")
    if str(d.get("versao", "")).split(".")[0] != VERSAO.split(".")[0]:
        raise ValueError(f"Versão {d.get('versao')} incompatível (esperado {VERSAO})")
    if d.get("unidade", "mm") != "mm":
        raise ValueError("Unidade precisa ser mm")
    ch = Chapa(job=d.get("job", ""), numero=str(d.get("chapa", "")), material=d.get("material", ""),
               espessura=float(d.get("espessura", 0)), largura=float(d["largura"]), altura=float(d["altura"]),
               avisos=list(d.get("avisos", [])))
    for i, p in enumerate(d["pecas"]):
        externo = [tuple(map(float, q)) for q in p["externo"]]
        if len(externo) < 3:
            raise ValueError(f"Peça {i} ({p.get('nome')}) com menos de 3 pontos")
        furos = [Contorno([tuple(map(float, q)) for q in f]) for f in p.get("furos", [])]
        ch.pecas.append(Peca(p.get("nome") or f"PECA-{i + 1}", Contorno(externo), furos))
    return ch


def salvar_json(ch: Chapa, caminho: Path, origem: str = "camduct-pdf") -> None:
    caminho.write_text(json.dumps(chapa_para_dict(ch, origem), ensure_ascii=False, indent=1), encoding="utf-8")


def carregar_json(caminho: str | Path) -> list[Chapa]:
    """Aceita um objeto (uma chapa) ou uma lista de objetos."""
    dados = json.loads(Path(caminho).read_text(encoding="utf-8"))
    return [dict_para_chapa(d) for d in (dados if isinstance(dados, list) else [dados])]
