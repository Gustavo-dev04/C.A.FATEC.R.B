# C.A.FATEC.R.B — PDF do CAMduct → Plasma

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
