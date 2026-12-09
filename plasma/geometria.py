"""Funções geométricas básicas: contornos, área, contenção, bezier."""
from __future__ import annotations

import math
from dataclasses import dataclass, field

Ponto = tuple[float, float]


def dist(a: Ponto, b: Ponto) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def bezier(p0: Ponto, p1: Ponto, p2: Ponto, p3: Ponto, passo_max: float) -> list[Ponto]:
    """Aproxima uma curva de Bezier cúbica por segmentos de reta."""
    comprimento = dist(p0, p1) + dist(p1, p2) + dist(p2, p3)
    n = max(4, math.ceil(comprimento / passo_max))
    pts = []
    for i in range(n + 1):
        t = i / n
        u = 1 - t
        x = u**3 * p0[0] + 3 * u**2 * t * p1[0] + 3 * u * t**2 * p2[0] + t**3 * p3[0]
        y = u**3 * p0[1] + 3 * u**2 * t * p1[1] + 3 * u * t**2 * p2[1] + t**3 * p3[1]
        pts.append((x, y))
    return pts


def area_assinada(pts: list[Ponto]) -> float:
    """Positiva = anti-horário (com eixo Y para cima)."""
    a = 0.0
    for i in range(len(pts)):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % len(pts)]
        a += x1 * y2 - x2 * y1
    return a / 2


def ponto_dentro(p: Ponto, pts: list[Ponto]) -> bool:
    x, y = p
    dentro = False
    j = len(pts) - 1
    for i in range(len(pts)):
        xi, yi = pts[i]
        xj, yj = pts[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            dentro = not dentro
        j = i
    return dentro


def limites(pts: list[Ponto]) -> tuple[float, float, float, float]:
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    return min(xs), min(ys), max(xs), max(ys)


def simplificar(pts: list[Ponto], tol: float = 1e-6) -> list[Ponto]:
    """Remove pontos repetidos e pontos colineares."""
    limpo: list[Ponto] = []
    for p in pts:
        if not limpo or dist(p, limpo[-1]) > tol:
            limpo.append(p)
    if len(limpo) > 1 and dist(limpo[0], limpo[-1]) <= tol:
        limpo.pop()
    i = 0
    while len(limpo) > 3 and i < len(limpo):
        a, b, c = limpo[i - 1], limpo[i], limpo[(i + 1) % len(limpo)]
        cruz = (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])
        if abs(cruz) <= tol * max(dist(a, b), dist(b, c), 1.0):
            limpo.pop(i)
        else:
            i += 1
    return limpo


@dataclass
class Contorno:
    pontos: list[Ponto]  # fechado (último ponto != primeiro)

    @property
    def area(self) -> float:
        return abs(area_assinada(self.pontos))

    @property
    def limites(self):
        return limites(self.pontos)

    def contem(self, outro: "Contorno") -> bool:
        return self.area > outro.area and all(ponto_dentro(p, self.pontos) for p in outro.pontos[:: max(1, len(outro.pontos) // 8)])

    def orientado(self, anti_horario: bool) -> list[Ponto]:
        pts = list(self.pontos)
        if (area_assinada(pts) > 0) != anti_horario:
            pts.reverse()
        return pts


@dataclass
class Peca:
    nome: str
    externo: Contorno
    furos: list[Contorno] = field(default_factory=list)

    @property
    def largura(self) -> float:
        x0, _, x1, _ = self.externo.limites
        return x1 - x0

    @property
    def altura(self) -> float:
        _, y0, _, y1 = self.externo.limites
        return y1 - y0
