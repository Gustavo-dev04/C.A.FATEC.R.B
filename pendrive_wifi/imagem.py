"""Monta a imagem FAT que a plasma enxerga como pen drive."""
from __future__ import annotations

import os
import re
import subprocess
import tempfile
from pathlib import Path


def nome_8_3(nome: str, usados: set[str]) -> str:
    """Converte para o padrão antigo NOME8.EXT (muitas máquinas antigas só leem assim)."""
    base, _, ext = nome.rpartition(".") if "." in nome else (nome, "", "")
    limpa = lambda s: re.sub(r"[^A-Z0-9_-]", "", s.upper())
    base, ext = limpa(base) or "ARQUIVO", limpa(ext)[:3]
    candidato = base[:8]
    n = 1
    while (candidato + ("." + ext if ext else "")) in usados:
        sufixo = f"~{n}"
        candidato = base[: 8 - len(sufixo)] + sufixo
        n += 1
    final = candidato + ("." + ext if ext else "")
    usados.add(final)
    return final


def montar_imagem(pasta: Path, imagem: Path, tamanho_mb: int = 64, nomes_8_3: bool = True,
                  rotulo: str = "PLASMA", fat: int | None = None) -> dict[str, str]:
    """Cria a imagem do zero com os arquivos da pasta. Retorna {nome original: nome na máquina}.

    Monta num arquivo temporário e troca no fim, para nunca deixar uma imagem pela metade.
    """
    arquivos = sorted(p for p in pasta.iterdir() if p.is_file())
    total = sum(p.stat().st_size for p in arquivos)
    if total > (tamanho_mb - 2) * 1024 * 1024:
        raise ValueError(f"Arquivos somam {total / 1e6:.1f} MB; o pen drive virtual tem {tamanho_mb} MB")

    imagem.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=imagem.parent, suffix=".img")
    os.close(fd)
    os.unlink(tmp)  # mkfs.vfat -C exige que o arquivo não exista
    cmd = ["mkfs.vfat", "-C", "-n", rotulo[:11]]
    if fat:
        cmd += ["-F", str(fat)]
    subprocess.run(cmd + [tmp, str(tamanho_mb * 1024)], check=True, capture_output=True)

    mapa: dict[str, str] = {}
    usados: set[str] = set()
    for p in arquivos:
        destino = nome_8_3(p.name, usados) if nomes_8_3 else p.name
        subprocess.run(["mcopy", "-i", tmp, "-o", str(p), f"::{destino}"], check=True, capture_output=True,
                       env={**os.environ, "MTOOLS_SKIP_CHECK": "1"})
        mapa[p.name] = destino
    os.replace(tmp, imagem)
    return mapa


def listar_imagem(imagem: Path) -> list[str]:
    """Nomes que estão dentro da imagem (para conferência)."""
    r = subprocess.run(["mdir", "-b", "-i", str(imagem), "::"], capture_output=True, text=True,
                       env={**os.environ, "MTOOLS_SKIP_CHECK": "1"})
    return sorted(linha.removeprefix("::/").strip() for linha in r.stdout.splitlines() if linha.strip())
