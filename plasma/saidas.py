"""Saídas auxiliares: DXF (para o software da plasma) e SVG (pré-visualização para conferência)."""
from __future__ import annotations

from pathlib import Path

import ezdxf

from .gcode import PosProcessador, preparar_contorno, ordenar_pecas
from .leitor_pdf import Chapa


def salvar_dxf(chapa: Chapa, caminho: Path) -> None:
    doc = ezdxf.new("R2010", setup=True)
    doc.units = ezdxf.units.MM
    doc.layers.add("CHAPA", color=8)
    doc.layers.add("CORTE_EXTERNO", color=1)
    doc.layers.add("CORTE_FURO", color=3)
    doc.layers.add("ROTULO", color=7)
    msp = doc.modelspace()
    msp.add_lwpolyline([(0, 0), (chapa.largura, 0), (chapa.largura, chapa.altura), (0, chapa.altura)],
                       close=True, dxfattribs={"layer": "CHAPA"})
    for p in chapa.pecas:
        msp.add_lwpolyline(p.externo.pontos, close=True, dxfattribs={"layer": "CORTE_EXTERNO"})
        for h in p.furos:
            msp.add_lwpolyline(h.pontos, close=True, dxfattribs={"layer": "CORTE_FURO"})
        x0, y0, x1, y1 = p.externo.limites
        msp.add_text(p.nome, height=25, dxfattribs={"layer": "ROTULO"}).set_placement(
            ((x0 + x1) / 2, (y0 + y1) / 2), align=ezdxf.enums.TextEntityAlignment.MIDDLE_CENTER)
    doc.saveas(caminho)


def salvar_svg(chapa: Chapa, caminho: Path, pos: PosProcessador) -> None:
    """Desenho da chapa com sentido de corte, perfurações e ordem — para conferir antes de cortar."""
    W, H = chapa.largura, chapa.altura
    m = 40

    def t(p):  # Y para cima -> SVG
        return f"{p[0]:.1f},{H - p[1]:.1f}"

    el = [f'<rect x="0" y="0" width="{W}" height="{H}" fill="#f4f4f4" stroke="#999" stroke-width="2"/>']
    for n, p in enumerate(ordenar_pecas(chapa), 1):
        for c, furo in [(h, True) for h in p.furos] + [(p.externo, False)]:
            perf, cam = preparar_contorno(c, furo, pos.entrada_mm)
            cor = "#2a7" if furo else "#c33"
            el.append(f'<polyline points="{" ".join(t(q) for q in cam)}" fill="none" stroke="{cor}" stroke-width="2.5"/>')
            el.append(f'<line x1="{perf[0]:.1f}" y1="{H - perf[1]:.1f}" x2="{cam[0][0]:.1f}" y2="{H - cam[0][1]:.1f}" stroke="#06c" stroke-width="2"/>')
            el.append(f'<circle cx="{perf[0]:.1f}" cy="{H - perf[1]:.1f}" r="6" fill="#06c"/>')
        x0, y0, x1, y1 = p.externo.limites
        el.append(f'<text x="{(x0 + x1) / 2:.1f}" y="{H - (y0 + y1) / 2:.1f}" font-size="34" text-anchor="middle" '
                  f'font-family="sans-serif">{n}. {p.nome}</text>')
    titulo = f"{chapa.job} — chapa {chapa.numero} — {chapa.material} {chapa.espessura} — {W:.0f}x{H:.0f} mm"
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{-m} {-m - 50} {W + 2 * m} {H + 2 * m + 50}" width="1200">'
           f'<text x="0" y="-20" font-size="40" font-family="sans-serif">{titulo}</text>'
           + "".join(el) + "</svg>")
    caminho.write_text(svg, encoding="utf-8")
