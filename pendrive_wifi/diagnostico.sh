#!/bin/bash
# Mostra se a placa está pronta para virar pen drive. Rode com sudo e mande a saída se der problema.
echo "Placa:        $( [ -f /etc/nv_tegra_release ] && head -1 /etc/nv_tegra_release || tr -d '\0' < /proc/device-tree/model 2>/dev/null)"
echo "Kernel:       $(uname -r)"
echo "Controlador USB (modo dispositivo): $(ls /sys/class/udc 2>/dev/null | tr '\n' ' ' || true)"
[ -n "$(ls /sys/class/udc 2>/dev/null)" ] || echo "  !! nenhum. Raspberry: falta dtoverlay=dwc2 + reboot."
mountpoint -q /sys/kernel/config && echo "configfs:     ok" || echo "configfs:     !! não montado"
lsmod | grep -q libcomposite && echo "libcomposite: módulo carregado" || echo "libcomposite: não listado (pode ser embutido no kernel)"
echo "Gadgets USB existentes:"
for g in /sys/kernel/config/usb_gadget/*/; do
  [ -d "$g" ] && echo "  $(basename "$g")  UDC=[$(cat "$g/UDC" 2>/dev/null)]"
done
systemctl is-active nv-l4t-usb-device-mode >/dev/null 2>&1 && echo "  !! nv-l4t-usb-device-mode ATIVO, ocupando a USB-C (o instalar.sh desliga)"
for c in mkfs.vfat mcopy python3; do command -v $c >/dev/null && echo "$c: ok" || echo "$c: !! faltando"; done
python3 -c "import flask" 2>/dev/null && echo "flask: ok" || echo "flask: !! faltando"
echo "Serviço plasma-pendrive: $(systemctl is-active plasma-pendrive 2>/dev/null)"
journalctl -u plasma-pendrive -n 15 --no-pager 2>/dev/null
