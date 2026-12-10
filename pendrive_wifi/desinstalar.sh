#!/bin/bash
# Remove o pen drive da plasma e (na Jetson) devolve a porta USB-C ao modo padrão do JetPack.
set -uo pipefail
[ "$(id -u)" -eq 0 ] || { echo "Rode com sudo"; exit 1; }
systemctl disable --now plasma-pendrive 2>/dev/null
G=/sys/kernel/config/usb_gadget/plasma
if [ -d "$G" ]; then
  echo "" > "$G/UDC" 2>/dev/null
  rm -f "$G/configs/c.1/mass_storage.usb0"
  rmdir "$G/configs/c.1/strings/0x409" "$G/configs/c.1" "$G/functions/mass_storage.usb0" "$G/strings/0x409" "$G" 2>/dev/null
fi
rm -f /etc/systemd/system/plasma-pendrive.service /etc/modules-load.d/plasma.conf
systemctl daemon-reload
if [ -f /etc/nv_tegra_release ]; then
  systemctl enable --now nv-l4t-usb-device-mode.service 2>/dev/null && echo "Modo USB padrão da Jetson reativado."
fi
echo "Removido. Os arquivos enviados continuam em /srv/plasma (apague se quiser)."
