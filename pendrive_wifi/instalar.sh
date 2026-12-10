#!/bin/bash
# Instala o pen drive Wi-Fi da plasma.
#   Raspberry Pi Zero 2 W (Raspberry Pi OS Lite) ou NVIDIA Jetson (JetPack) para validação.
# Uso:  sudo bash instalar.sh
set -euo pipefail
[ "$(id -u)" -eq 0 ] || { echo "Rode com sudo"; exit 1; }
ORIGEM="$(cd "$(dirname "$0")" && pwd)"

echo "== pacotes"
apt-get update
apt-get install -y python3-flask dosfstools mtools

if [ -f /etc/nv_tegra_release ]; then
  PLACA=jetson
  echo "== Jetson detectada: liberando a porta USB-C (desliga o modo USB padrão do JetPack)"
  systemctl disable --now nv-l4t-usb-device-mode.service 2>/dev/null || true
  # desmonta qualquer gadget que ainda esteja ocupando o controlador
  for g in /sys/kernel/config/usb_gadget/*/; do
    [ "$(basename "$g")" = plasma ] && continue
    [ -f "$g/UDC" ] && echo "" > "$g/UDC" 2>/dev/null || true
  done
  printf 'libcomposite\n' > /etc/modules-load.d/plasma.conf
else
  PLACA=raspberry
  echo "== modo USB dispositivo (dwc2)"
  CFG=/boot/firmware/config.txt; [ -f "$CFG" ] || CFG=/boot/config.txt
  grep -q '^dtoverlay=dwc2' "$CFG" || printf '\n[all]\ndtoverlay=dwc2\n' >> "$CFG"
  printf 'dwc2\nlibcomposite\n' > /etc/modules-load.d/plasma.conf
fi

echo "== programa"
mkdir -p /opt/plasma /srv/plasma/arquivos
rm -rf /opt/plasma/pendrive_wifi
cp -r "$ORIGEM" /opt/plasma/pendrive_wifi
[ -f /etc/default/plasma-pendrive ] || cat > /etc/default/plasma-pendrive <<'CONF'
# Configuração do pen drive da plasma (reinicie o serviço após mudar)
PLASMA_BASE=/srv/plasma
PLASMA_TAMANHO_MB=64
# 1 = nomes no padrão antigo NOME8.EXT (máquinas antigas costumam exigir)
PLASMA_8_3=1
# Força FAT16 ou FAT32 se a máquina não ler (vazio = automático)
PLASMA_FAT=
# Senha da página (vazio = sem senha)
PLASMA_SENHA=
CONF

cat > /etc/systemd/system/plasma-pendrive.service <<'UNIT'
[Unit]
Description=Pen drive Wi-Fi da plasma
After=network-online.target sys-kernel-config.mount
Wants=network-online.target

[Service]
EnvironmentFile=/etc/default/plasma-pendrive
WorkingDirectory=/opt/plasma
ExecStartPre=-/sbin/modprobe libcomposite
ExecStart=/usr/bin/python3 -m pendrive_wifi.app
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
UNIT
systemctl daemon-reload
systemctl enable plasma-pendrive

if [ "$PLACA" = raspberry ]; then
  echo "== nome na rede: plasma.local"
  hostnamectl set-hostname plasma
  sed -i 's/127.0.1.1.*/127.0.1.1\tplasma/' /etc/hosts
  echo "Pronto. Reinicie (sudo reboot) e ligue o cabo na porta USB de DADOS do Pi (a do meio, 'USB')."
  echo "Depois abra http://plasma.local no celular ou PC (mesma rede Wi-Fi)."
else
  systemctl restart plasma-pendrive
  echo "Pronto (Jetson). Ligue um cabo USB-C (Jetson) -> USB-A (plasma)."
  echo "A Jetson continua com a fonte dela. Página: http://$(hostname).local  ou  http://$(hostname -I | awk '{print $1}')"
  echo "Para devolver a Jetson ao normal: sudo bash desinstalar.sh"
fi
