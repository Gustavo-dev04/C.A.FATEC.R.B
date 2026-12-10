"""Faz o Raspberry Pi aparecer como pen drive na USB da plasma (Linux USB gadget via configfs).

Para "trocar" o conteúdo, o pen drive é desconectado virtualmente, a imagem é
refeita e ele é reconectado — para a máquina é como tirar e pôr o pen drive.
"""
from __future__ import annotations

import os
import time
from pathlib import Path


class PenDriveUSB:
    def __init__(self, imagem: Path, raiz: Path = Path("/sys/kernel/config/usb_gadget/plasma"),
                 udc: str | None = None, somente_leitura: bool = True, pausa: float = 2.0, simular: bool = False):
        self.imagem = imagem
        self.raiz = raiz
        self.udc = udc
        self.somente_leitura = somente_leitura
        self.pausa = pausa
        self.simular = simular
        self.conectado = False

    def _w(self, rel: str, valor: str):
        caminho = self.raiz / rel
        caminho.parent.mkdir(parents=True, exist_ok=True)
        caminho.write_text(valor)

    def _udc_disponivel(self) -> str:
        if self.udc:
            return self.udc
        udcs = sorted(os.listdir("/sys/class/udc")) if os.path.isdir("/sys/class/udc") else []
        if not udcs:
            raise RuntimeError("Nenhum controlador USB em modo dispositivo. Faltou 'dtoverlay=dwc2' no config.txt?")
        return udcs[0]

    def configurar(self):
        """Cria o gadget uma vez (precisa de root e do módulo libcomposite)."""
        if self.simular:
            return
        if (self.raiz / "UDC").exists() and (self.raiz / "configs/c.1/mass_storage.usb0").exists():
            return
        self.raiz.mkdir(parents=True, exist_ok=True)
        self._w("idVendor", "0x1d6b")   # Linux Foundation
        self._w("idProduct", "0x0104")  # Multifunction Composite Gadget
        self._w("bcdUSB", "0x0200")
        self._w("strings/0x409/manufacturer", "FATEC")
        self._w("strings/0x409/product", "PenDrive Plasma")
        self._w("strings/0x409/serialnumber", "PLASMA0001")
        self._w("configs/c.1/strings/0x409/configuration", "Mass Storage")
        self._w("configs/c.1/MaxPower", "250")
        lun = "functions/mass_storage.usb0/lun.0/"
        (self.raiz / lun).mkdir(parents=True, exist_ok=True)
        self._w(lun + "removable", "1")
        self._w(lun + "ro", "1" if self.somente_leitura else "0")
        link = self.raiz / "configs/c.1/mass_storage.usb0"
        if not link.exists():
            link.symlink_to(self.raiz / "functions/mass_storage.usb0")

    def desconectar(self):
        if not self.simular:
            self._w("UDC", "\n")
            self._w("functions/mass_storage.usb0/lun.0/file", "\n")  # solta a imagem antiga
            time.sleep(self.pausa)  # dá tempo da máquina perceber que o pen drive saiu
        self.conectado = False

    def conectar(self):
        if not self.simular:
            self._w("functions/mass_storage.usb0/lun.0/file", str(self.imagem))
            udc = self._udc_disponivel()
            try:
                self._w("UDC", udc)
            except OSError as e:
                ocupado = [g.name for g in self.raiz.parent.iterdir()
                           if g != self.raiz and (g / "UDC").is_file() and (g / "UDC").read_text().strip() == udc]
                raise RuntimeError(f"Porta USB {udc} ocupada por: {', '.join(ocupado) or 'outro gadget'} "
                                   f"(na Jetson: sudo systemctl disable --now nv-l4t-usb-device-mode)") from e
        self.conectado = True
