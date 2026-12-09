"""Gera um PDF de teste no formato do relatório de aninhamento do CAMduct.

Só serve até termos um PDF real: imita o layout da foto (cabeçalho em Courier,
duas chapas por página, rótulo dentro de cada peça).
"""
import math
import sys

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

W_PG, H_PG = A4
ESC = 0.22  # pontos PDF por mm (chapa 2000 mm -> 440 pt)


def peca_entalhada(x, y, w, h, e=15):
    """Retângulo com entalhes nos cantos (como as peças do CAMduct)."""
    return [(x + e, y), (x + w - e, y), (x + w - e, y + e), (x + w, y + e), (x + w, y + h - e),
            (x + w - e, y + h - e), (x + w - e, y + h), (x + e, y + h), (x + e, y + h - e),
            (x, y + h - e), (x, y + e), (x + e, y + e)]


def boca_curva(x, y, r, n=24):
    """Lateral de curva (radius bend): quarto de círculo com pé reto."""
    pts = [(x, y), (x + r, y)]
    for i in range(1, n + 1):
        a = i / n * math.pi / 2
        pts.append((x + r * math.cos(a), y + r * math.sin(a)))
    return pts


def chapa(c, topo, sheet, pecas):
    c.setFont("Courier-Bold", 11)
    c.drawString(40, topo, "Job Name: 3347-4569 #26 #28")
    c.drawString(300, topo, f"Sheet #: {sheet}")
    c.setFont("Courier", 9)
    linhas = ["Mat'l: Galvanised x 0,6", "Size: 2000 x 1200", "Req'd: 1970 x 1137", "Cut Area: 2,2", "% Used: 82,0"]
    for i, s in enumerate(linhas):
        c.drawString(40, topo - 16 - 13 * i, s)
    c.drawString(300, topo - 16, "M Time: 2:40 (mins)")
    ox, oy = 60, topo - 100 - 1200 * ESC  # canto inferior esquerdo da chapa

    def P(p):
        return ox + p[0] * ESC, oy + p[1] * ESC

    c.setLineWidth(0.5)
    c.rect(ox, oy, 2000 * ESC, 1200 * ESC)
    for nome, pts, furo in pecas:
        path = c.beginPath()
        path.moveTo(*P(pts[0]))
        for q in pts[1:]:
            path.lineTo(*P(q))
        path.close()
        c.drawPath(path)
        if furo:  # círculo (vira Bezier no PDF)
            cx, cy, r = furo
            c.circle(*P((cx, cy)), r * ESC)
        xs, ys = [q[0] for q in pts], [q[1] for q in pts]
        lx, ly = P(((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2))
        if furo:
            ly += (furo[2] + 40) * ESC
        c.setFont("Helvetica", 7)
        c.drawCentredString(lx, ly - 3, nome)


def main(saida):
    c = canvas.Canvas(saida, pagesize=A4)
    chapa(c, H_PG - 50, 7671, [
        ("4569-F", peca_entalhada(10, 620, 450, 560), None),
        ("4569-C", peca_entalhada(480, 650, 420, 530), None),
        ("4569-B", peca_entalhada(10, 20, 500, 580), (255, 300, 75)),
        ("4569-E", boca_curva(940, 600, 560), None),
        ("4569-E", [(1650, 20), (1760, 20), (1760, 1180), (1650, 1180)], None),
        ("4569-E", [(1800, 20), (1910, 20), (1910, 1180), (1800, 1180)], None),
    ])
    chapa(c, H_PG / 2 - 30, 7672, [
        ("4569-C", peca_entalhada(10, 600, 600, 560), None),
        ("4569-E", boca_curva(700, 20, 600), None),
        ("4569-A", peca_entalhada(10, 20, 600, 540), None),
    ])
    c.showPage()
    c.save()


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "exemplos/teste_camduct.pdf")
