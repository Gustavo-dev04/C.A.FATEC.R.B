"""Geração de G-code para a plasma a partir das peças de uma chapa.

O formato (códigos de liga/desliga tocha, cabeçalho, velocidades) vem de um
arquivo de configuração JSON — o "pós-processador". Ajustar quando tivermos
um arquivo .nc real que a máquina já aceita.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from .geometria import Contorno, Ponto, dist
from .leitor_pdf import Chapa


@dataclass
class PosProcessador:
    extensao: str = ".nc"
    casas_decimais: int = 2
    inicio: list[str] = field(default_factory=lambda: ["G21", "G90", "G40"])
    fim: list[str] = field(default_factory=lambda: ["G40", "M05", "G0 X0 Y0", "M30"])
    tocha_liga: str = "M03"
    tocha_desliga: str = "M05"
    velocidade_corte: float = 3000.0  # mm/min
    entrada_mm: float = 4.0  # comprimento da entrada (lead-in)
    compensacao: str = ""  # "" = nenhuma, "G41" ou "G42" (kerf compensado pelo comando)
    comentario: str = "({})"  # formato de comentário aceito pelo comando

    @classmethod
    def carregar(cls, caminho: str | Path | None) -> "PosProcessador":
        if not caminho:
            return cls()
        dados = json.loads(Path(caminho).read_text(encoding="utf-8"))
        return cls(**dados)


def _comecar_no_maior_lado(pts: list[Ponto]) -> list[Ponto]:
    """Reordena o contorno para começar no meio do maior lado (entrada longe de cantos)."""
    n = len(pts)
    i = max(range(n), key=lambda k: dist(pts[k], pts[(k + 1) % n]))
    a, b = pts[i], pts[(i + 1) % n]
    meio = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    return [meio] + pts[i + 1 :] + pts[: i + 1]


def preparar_contorno(c: Contorno, furo: bool, entrada_mm: float) -> tuple[Ponto, list[Ponto]]:
    """Retorna (ponto de perfuração, caminho fechado).

    Externo: sentido horário. Furo: anti-horário. Nos dois casos a sucata fica à
    esquerda do sentido de corte, então a entrada é feita pelo lado esquerdo.
    """
    pts = _comecar_no_maior_lado(c.orientado(anti_horario=furo))
    p0, p1 = pts[0], pts[1]
    d = dist(p0, p1) or 1.0
    nx, ny = -(p1[1] - p0[1]) / d, (p1[0] - p0[0]) / d  # normal à esquerda
    x0, y0, x1, y1 = c.limites
    entrada = min(entrada_mm, 0.3 * min(x1 - x0, y1 - y0))
    perfuracao = (p0[0] + nx * entrada, p0[1] + ny * entrada)
    return perfuracao, pts + [pts[0]]


def ordenar_pecas(chapa: Chapa):
    """Vizinho mais próximo a partir da origem, para reduzir deslocamento em vazio."""
    restantes = list(chapa.pecas)
    atual = (0.0, 0.0)
    ordem = []
    while restantes:
        prox = min(restantes, key=lambda p: dist(atual, p.externo.pontos[0]))
        restantes.remove(prox)
        ordem.append(prox)
        atual = prox.externo.pontos[0]
    return ordem


def gerar_gcode(chapa: Chapa, pos: PosProcessador) -> str:
    f = f"{{:.{pos.casas_decimais}f}}"

    def xy(p):
        return f"X{f.format(p[0])} Y{f.format(p[1])}"

    linhas = [pos.comentario.format(f"JOB {chapa.job} CHAPA {chapa.numero}"),
              pos.comentario.format(f"{chapa.material} {chapa.espessura} MM - {chapa.largura:.0f}X{chapa.altura:.0f}")]
    linhas += pos.inicio
    for peca in ordenar_pecas(chapa):
        linhas.append(pos.comentario.format(f"PECA {peca.nome}"))
        # furos primeiro, contorno externo por último (a peça não se solta antes da hora)
        for contorno, furo in [(h, True) for h in peca.furos] + [(peca.externo, False)]:
            perf, caminho = preparar_contorno(contorno, furo, pos.entrada_mm)
            linhas.append(f"G0 {xy(perf)}")
            linhas.append(pos.tocha_liga)
            if pos.compensacao:
                linhas.append(f"{pos.compensacao} G1 {xy(caminho[0])} F{pos.velocidade_corte:.0f}")
            else:
                linhas.append(f"G1 {xy(caminho[0])} F{pos.velocidade_corte:.0f}")
            linhas += [f"G1 {xy(p)}" for p in caminho[1:]]
            if pos.compensacao:
                linhas.append("G40")
            linhas.append(pos.tocha_desliga)
    linhas += pos.fim
    return "\n".join(linhas) + "\n"


def comprimento_corte(chapa: Chapa) -> float:
    total = 0.0
    for p in chapa.pecas:
        for c in [p.externo, *p.furos]:
            pts = c.pontos
            total += sum(dist(pts[i], pts[(i + 1) % len(pts)]) for i in range(len(pts)))
    return total


def nome_arquivo(chapa: Chapa, pos: PosProcessador) -> str:
    base = f"{chapa.job}_chapa{chapa.numero}".replace("#", "").replace(" ", "_")
    seguro = "".join(ch for ch in base if ch.isalnum() or ch in "-_")
    return seguro + pos.extensao

