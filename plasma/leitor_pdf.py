"""Leitura do PDF de aninhamento do CAMduct.

Extrai de cada página:
  - cabeçalho (Job Name, Sheet #, material, espessura, tamanho da chapa)
  - o retângulo da chapa (usado para calibrar a escala)
  - os contornos das peças, com furos, identificados pelo rótulo (ex.: 4569-B)

Resultado em milímetros, origem no canto inferior esquerdo da chapa, Y para cima.
"""
from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass, field

import pymupdf as fitz

from .geometria import Contorno, Peca, Ponto, bezier, dist, ponto_dentro, simplificar

RE_JOB = re.compile(r"Job\s*Name\s*:\s*(.+?)\s{2,}|Job\s*Name\s*:\s*(.+)$", re.I)
RE_SHEET = re.compile(r"Sheet\s*#\s*:\s*(\d+)", re.I)
RE_MAT = re.compile(r"Mat'?l\s*:\s*(.+?)\s*[x×]\s*([\d.,]+)", re.I)
RE_SIZE = re.compile(r"Size\s*:\s*([\d.,]+)\s*[x×]\s*([\d.,]+)", re.I)
RE_ROTULO = re.compile(r"^\s*([A-Za-z0-9]+-[A-Za-z0-9]+)\s*$")


def _num(s: str) -> float:
    return float(s.replace(",", "."))


@dataclass
class Chapa:
    job: str = ""
    numero: str = ""
    material: str = ""
    espessura: float = 0.0
    largura: float = 0.0  # mm
    altura: float = 0.0  # mm
    pecas: list[Peca] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)


@dataclass
class _Texto:
    texto: str
    x: float
    y: float


# ---------------------------------------------------------------- extração bruta


def _segmentos(pagina: fitz.Page) -> list[list[Ponto]]:
    """Todos os traços vetoriais da página como polilinhas (em pontos PDF)."""
    polis: list[list[Ponto]] = []
    for desenho in pagina.get_drawings():
        atual: list[Ponto] = []

        def fecha():
            nonlocal atual
            if len(atual) >= 2:
                polis.append(atual)
            atual = []

        for item in desenho["items"]:
            tipo = item[0]
            if tipo == "l":
                a, b = (item[1].x, item[1].y), (item[2].x, item[2].y)
                if atual and dist(atual[-1], a) < 1e-3:
                    atual.append(b)
                else:
                    fecha()
                    atual = [a, b]
            elif tipo == "c":
                p = [(q.x, q.y) for q in item[1:5]]
                pts = bezier(*p, passo_max=0.5)
                if atual and dist(atual[-1], pts[0]) < 1e-3:
                    atual.extend(pts[1:])
                else:
                    fecha()
                    atual = pts
            elif tipo == "re":
                fecha()
                r = item[1]
                polis.append([(r.x0, r.y0), (r.x1, r.y0), (r.x1, r.y1), (r.x0, r.y1), (r.x0, r.y0)])
            elif tipo == "qu":
                fecha()
                q = item[1]
                polis.append([(q.ul.x, q.ul.y), (q.ur.x, q.ur.y), (q.lr.x, q.lr.y), (q.ll.x, q.ll.y), (q.ul.x, q.ul.y)])
        if desenho.get("closePath") and atual and dist(atual[0], atual[-1]) > 1e-3:
            atual.append(atual[0])
        fecha()
    return polis


def _textos(pagina: fitz.Page) -> list[_Texto]:
    out = []
    for bloco in pagina.get_text("dict")["blocks"]:
        for linha in bloco.get("lines", []):
            txt = "".join(s["text"] for s in linha["spans"])
            if txt.strip():
                x0, y0, x1, y1 = linha["bbox"]
                out.append(_Texto(txt.strip(), (x0 + x1) / 2, (y0 + y1) / 2))
    return out


def _encadear(polis: list[list[Ponto]], tol: float) -> tuple[list[Contorno], int]:
    """Junta polilinhas soltas em contornos fechados. Retorna (contornos, nº de pontas abertas)."""
    fechados: list[Contorno] = []
    abertos: list[list[Ponto]] = []
    for p in polis:
        if dist(p[0], p[-1]) <= tol and len(p) > 3:
            fechados.append(Contorno(simplificar(p[:-1])))
        else:
            abertos.append(list(p))

    def chave(pt):
        return (round(pt[0] / tol), round(pt[1] / tol))

    usados = [False] * len(abertos)
    indice = defaultdict(list)
    for i, p in enumerate(abertos):
        indice[chave(p[0])].append(i)
        indice[chave(p[-1])].append(i)

    def vizinho(pt):
        cx, cy = chave(pt)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for i in indice.get((cx + dx, cy + dy), []):
                    if not usados[i]:
                        p = abertos[i]
                        if dist(p[0], pt) <= tol:
                            return i, False
                        if dist(p[-1], pt) <= tol:
                            return i, True
        return None

    soltos = 0
    for i in range(len(abertos)):
        if usados[i]:
            continue
        usados[i] = True
        cadeia = list(abertos[i])
        while dist(cadeia[0], cadeia[-1]) > tol:
            v = vizinho(cadeia[-1])
            if v is None:
                break
            j, inverter = v
            usados[j] = True
            seg = abertos[j][::-1] if inverter else abertos[j]
            cadeia.extend(seg[1:])
        if dist(cadeia[0], cadeia[-1]) <= tol and len(cadeia) > 3:
            fechados.append(Contorno(simplificar(cadeia[:-1])))
        else:
            soltos += 1
    return fechados, soltos


# ---------------------------------------------------------------- montagem


def _parece_retangulo(c: Contorno, tol: float) -> bool:
    x0, y0, x1, y1 = c.limites
    return abs(c.area - (x1 - x0) * (y1 - y0)) <= tol * max(x1 - x0, y1 - y0) * 2


def _cabecalhos(textos: list[_Texto]) -> list[dict]:
    """Agrupa o texto de cada bloco de cabeçalho (começa em 'Job Name')."""
    jobs = sorted([t for t in textos if t.texto.lower().startswith("job name")], key=lambda t: t.y)
    blocos = []
    for k, j in enumerate(jobs):
        y_fim = jobs[k + 1].y if k + 1 < len(jobs) else float("inf")
        linhas = [t for t in textos if j.y - 2 <= t.y < y_fim]
        info: dict = {"y": j.y}
        for t in linhas:
            s = t.texto
            if m := RE_JOB.search(s):
                info.setdefault("job", (m.group(1) or m.group(2)).split("Sheet")[0].strip())
            if m := RE_SHEET.search(s):
                info.setdefault("sheet", m.group(1))
            if m := RE_MAT.search(s):
                info.setdefault("material", m.group(1).strip())
                info.setdefault("espessura", _num(m.group(2)))
            if m := RE_SIZE.search(s):
                info.setdefault("size", (_num(m.group(1)), _num(m.group(2))))
        blocos.append(info)
    return blocos


def ler_pdf(caminho: str) -> list[Chapa]:
    doc = fitz.open(caminho)
    chapas: list[Chapa] = []
    for pagina in doc:
        chapas.extend(_ler_pagina(pagina))
    return chapas


def _ler_pagina(pagina: fitz.Page) -> list[Chapa]:
    textos = _textos(pagina)
    contornos, soltos = _encadear(_segmentos(pagina), tol=0.6)
    cabecalhos = _cabecalhos(textos)
    resultado = []

    for cab in cabecalhos:
        if "size" not in cab:
            continue
        larg_mm, alt_mm = cab["size"]
        proporcao = larg_mm / alt_mm
        # retângulo da chapa: o maior retângulo abaixo do cabeçalho com a proporção certa
        candidatos = []
        for c in contornos:
            x0, y0, x1, y1 = c.limites
            if y0 > cab["y"] and _parece_retangulo(c, 0.6) and (y1 - y0) > 0:
                if abs((x1 - x0) / (y1 - y0) - proporcao) / proporcao < 0.03:
                    candidatos.append(c)
        if not candidatos:
            continue
        quadro = min(candidatos, key=lambda c: c.limites[1])  # o primeiro abaixo do cabeçalho
        qx0, qy0, qx1, qy1 = quadro.limites
        escala = larg_mm / (qx1 - qx0)  # mm por ponto PDF

        def para_mm(p: Ponto) -> Ponto:
            return ((p[0] - qx0) * escala, (qy1 - p[1]) * escala)

        internos = [
            c for c in contornos
            if c is not quadro and c.area < quadro.area * 0.98 and all(ponto_dentro(p, quadro.pontos) for p in c.pontos[:: max(1, len(c.pontos) // 6)])
        ]
        # pai = menor contorno que contém; profundidade par = peça, ímpar = furo
        pai: dict[int, int | None] = {}
        for i, c in enumerate(internos):
            donos = [j for j, d in enumerate(internos) if j != i and d.contem(c)]
            pai[i] = min(donos, key=lambda j: internos[j].area) if donos else None

        def profundidade(i):
            n = 0
            while pai[i] is not None:
                i = pai[i]
                n += 1
            return n

        chapa = Chapa(
            job=cab.get("job", ""),
            numero=cab.get("sheet", ""),
            material=cab.get("material", ""),
            espessura=cab.get("espessura", 0.0),
            largura=larg_mm,
            altura=alt_mm,
        )
        indices_peca = [i for i in range(len(internos)) if profundidade(i) % 2 == 0]
        rotulos = [t for t in textos if RE_ROTULO.match(t.texto) and ponto_dentro((t.x, t.y), quadro.pontos)]
        sem_nome = 0
        for i in indices_peca:
            c = internos[i]
            nomes = [t.texto for t in rotulos if ponto_dentro((t.x, t.y), c.pontos)
                     and not any(pai[j] == i and ponto_dentro((t.x, t.y), internos[j].pontos) for j in pai)]
            if nomes:
                nome = nomes[0]
            else:
                sem_nome += 1
                nome = f"SEM-ROTULO-{sem_nome}"
            furos = [Contorno([para_mm(p) for p in internos[j].pontos]) for j in pai if pai[j] == i]
            chapa.pecas.append(Peca(nome, Contorno([para_mm(p) for p in c.pontos]), furos))
        if sem_nome:
            chapa.avisos.append(f"{sem_nome} peça(s) sem rótulo identificado")
        if soltos:
            chapa.avisos.append(f"{soltos} traço(s) aberto(s) ignorado(s) na página — conferir")
        resultado.append(chapa)
    return resultado

