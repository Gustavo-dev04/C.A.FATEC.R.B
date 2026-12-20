# C.A.FATEC.R.B — Automação CAMduct → Plasma

Dois módulos:

1. **`pendrive_wifi/`**: pen drive Wi-Fi para a plasma (substitui o SanDisk Connect
   descontinuado). Um Raspberry Pi Zero 2 W ligado na USB da máquina aparece como
   pen drive; pelo celular ou PC os arquivos do CAMduct são enviados pela rede.
2. **`plasma/`**: leitor do PDF de aninhamento do CAMduct (conferência de peças e medidas;
   também gera G-code/DXF e aceita/exporta JSON `fatec-chapa`).

Integração com outros projetos (ex.: scanparts): [`docs/INTEGRACAO_SCANPARTS.md`](docs/INTEGRACAO_SCANPARTS.md).

---

## 1. Pen drive Wi-Fi (`pendrive_wifi/`)

```
CAMduct (PC) ──Wi-Fi──▶ Raspberry Pi Zero 2 W ──USB──▶ plasma (acha que é um pen drive)
   ou celular            http://plasma.local
```

**Material:** Raspberry Pi Zero 2 W, cartão microSD de 8 GB ou mais, cabo micro-USB ↔ USB-A
(dados, não só carga).

**Instalação (uma vez):**
1. Gravar o cartão com o *Raspberry Pi Imager*: Raspberry Pi OS Lite (64-bit). Nas opções,
   configurar o Wi-Fi da fábrica, usuário/senha e ativar SSH.
2. Copiar a pasta `pendrive_wifi/` para o Pi e rodar `sudo bash pendrive_wifi/instalar.sh`.
3. `sudo reboot`, e ligar o cabo na porta **USB de dados** do Pi (a do meio, marcada "USB")
   na USB da plasma.

**Uso:**
- **Celular/PC:** abrir `http://plasma.local`, escolher os arquivos, "Enviar para a plasma".
- **PC, botão direito:** colocar um atalho de `enviar_para_plasma.bat` em `shell:sendto`;
  depois é só clicar com o botão direito no arquivo → Enviar para → Plasma.
- **Linha de comando:** `python enviar.py arquivo.nc --para http://plasma.local`

A cada envio o Pi "tira e põe" o pen drive virtualmente, para a máquina reler o conteúdo.
Para a máquina, o pen drive é **somente leitura** (ela não consegue corromper os arquivos).

**Configuração** (`/etc/default/plasma-pendrive` no Pi):
`PLASMA_8_3=1` usa nomes curtos (NOME8.EXT), que máquinas antigas costumam exigir;
`PLASMA_FAT=16` ou `32` força o formato; `PLASMA_SENHA` protege a página com senha.

**Validar com a Jetson (antes de comprar o Pi):**
1. Na Jetson: `sudo bash pendrive_wifi/instalar.sh`. Ele detecta a Jetson, desliga o modo USB
   padrão do JetPack (`nv-l4t-usb-device-mode`) e sobe o serviço.
2. Cabo **USB-C (Jetson) → USB-A (plasma)**. A Jetson continua ligada na fonte dela.
3. Abrir `http://<nome-da-jetson>.local` ou o IP que o instalador mostrar.
4. Se der problema: `sudo bash pendrive_wifi/diagnostico.sh` e mandar a saída.
5. Para voltar a Jetson ao normal: `sudo bash pendrive_wifi/desinstalar.sh`.

**Testar no PC sem Raspberry:** `PLASMA_SIMULAR=1 PLASMA_BASE=./teste PLASMA_PORTA=8080 python -m pendrive_wifi.app`

---

## 2. Leitor do PDF do CAMduct (`plasma/`)

Lê o PDF de aninhamento gerado pelo CAMduct (o relatório com `Job Name`, `Sheet #`,
`Size` e as peças desenhadas), reconhece cada peça pelo rótulo (ex.: `4569-B`) e grava
um programa de corte por chapa direto na pasta do pen drive da plasma.

```
PDF (vetorial)  →  contornos em mm + rótulos  →  G-code (.nc) / DXF  →  pen drive
```

## Instalação (Windows ou Linux)

```
pip install -r requirements.txt
```

## Uso

```
python -m plasma "3347-4569 #26 #28.pdf" --saida E:\ --svg
```

- `--saida` pasta de destino (a raiz do pen drive, por exemplo)
- `--pos`   configuração da máquina (padrão: `pos/generico.json`)
- `--dxf`   grava também um DXF por chapa
- `--svg`   grava pré-visualização para conferir antes de cortar

Saída no terminal:

```
[OK] 3347-4569_26_28_chapa7671.nc: 6 peças, 1 furos, 13.63 m de corte — 4569-F, 4569-C, ...
```

## Como funciona

1. **Cabeçalho** — lê Job, Sheet #, material, espessura e tamanho da chapa.
2. **Escala** — acha o retângulo da chapa no desenho e calibra pela medida do `Size`
   (2000 x 1200). Não depende da escala de impressão.
3. **Contornos** — junta linhas e curvas em contornos fechados; contorno dentro de peça
   vira furo.
4. **Rótulo** — o texto dentro de cada contorno dá o nome da peça.
5. **G-code** — furos antes do contorno externo; externo horário, furos anti-horário;
   entrada (lead-in) no meio do maior lado, sempre pelo lado da sucata; ordem por
   vizinho mais próximo.

## Pendências (dependem de material real)

- [ ] Testar com um PDF real do CAMduct (hoje usa `exemplos/gerar_pdf_teste.py`, que
      imita o layout da foto). O PDF precisa ser **vetorial** (impressão direta do
      CAMduct ou "Microsoft Print to PDF"), não escaneado.
- [ ] Ajustar `pos/generico.json` ao comando da plasma, comparando com um `.nc` que a
      máquina já aceita (códigos de tocha, cabeçalho, extensão, compensação de kerf).
- [ ] Converter curvas em arcos G2/G3 (hoje viram segmentos de reta curtos).

## Testes

```
python -m pytest
```
