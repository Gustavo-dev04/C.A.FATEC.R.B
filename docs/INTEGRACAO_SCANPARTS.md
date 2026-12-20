# Integração: scanparts ↔ C.A.FATEC.R.B (CAMduct → Plasma)

> Documento para o projeto **scanparts** (escaneia peças e gera desenho técnico) se adaptar
> ao projeto **C.A.FATEC.R.B**. Ele explica o que o C.A.FATEC.R.B faz, os formatos que ele aceita
> e onde o scanparts se encaixa.
>
> Repositório: `gustavo-dev04/c.a.fatec.r.b`, branch `ccr-29994e92-ppemi9`.
> Formato de troca: **`fatec-chapa` v1.0**.

---

## 1. Contexto

Fábrica de **dutos de ar-condicionado em chapa galvanizada** (cliente: Enebras). O fluxo hoje:

```
Ficha em papel        →   CAMduct 2016            →   arquivo de corte   →  pen drive  →  Plasma CNC
(croquis à mão:           (alguém digita cada         + PDF de              (levado       (máquina antiga,
 redução, curva,           peça: Width/Depth In/Out,   aninhamento           à mão)        só lê pen drive)
 colarinho, plenum)        Length, Extension...)       por chapa)
```

Os dois problemas que o projeto ataca:

1. **Levar o arquivo para a plasma.** Antes usavam um pen drive Wi-Fi da SanDisk com app, que foi descontinuado.
2. **Erros de medida.** Peças saem erradas por leitura ruim da ficha ou erro de digitação.

---

## 2. O que já existe no C.A.FATEC.R.B

| Módulo | O que faz | Situação |
|---|---|---|
| `plasma/` | Lê o **PDF de aninhamento do CAMduct** e extrai cabeçalho, escala, contornos, furos e rótulo de cada peça. Gera G-code (`.nc`), DXF, SVG de conferência e **JSON `fatec-chapa`**. Também **aceita o JSON como entrada**. | Testado só com PDF sintético. Falta testar com PDF real e com o formato real da máquina. |
| `pendrive_wifi/` | Raspberry Pi Zero 2 W (ou Jetson, para validação) ligado na USB da plasma, fingindo ser um pen drive. Tem página web e **API HTTP** para enviar arquivos. | Testado em modo simulado. Falta o teste com hardware na máquina. |

O CAMduct **já gera** o arquivo de corte da plasma. O G-code do módulo `plasma/` serve para **peças que não passam pelo CAMduct**, que é onde o scanparts entra, e para conferência.

---

## 3. Onde o scanparts entra

### Caso A — Peça escaneada → corte na plasma (prioridade)

É para peça de reposição, gabarito ou peça especial que não tem desenho no CAMduct.

```
scanparts  ──JSON fatec-chapa──▶  python -m plasma scan.json  ──.nc──▶  pendrive_wifi /api/enviar  ──▶  plasma
```

O scanparts só precisa **exportar o JSON da seção 4**. O G-code (ordem de corte, entrada da tocha, furos antes do contorno de fora) e o envio já existem.

### Caso B — Conferência da peça cortada (ataca os erros de medida)

```
PDF do CAMduct ──python -m plasma x.pdf --json──▶ contorno ESPERADO (fatec-chapa)
                                                        │
peça cortada ──scanparts──▶ contorno MEDIDO (fatec-chapa)┴──▶ comparação ──▶ OK / fora da tolerância
```

**A comparação ainda não existe.** Proposta: o scanparts implementa a comparação, porque já trata alinhamento de contornos medidos. Ele recebe os dois JSONs, alinha (translação e rotação) e devolve o desvio máximo por peça. Tolerância sugerida: **±1 mm** (a confirmar com a fábrica).

### Caso C — Envio direto para a plasma

O scanparts pode mandar o `.nc` direto pela API do pen drive (seção 5), sem passar por pessoa nenhuma.

---

## 4. Contrato: JSON `fatec-chapa` v1.0

Representa **uma chapa plana** com as peças **planificadas** (2D) a cortar.

```json
{
  "formato": "fatec-chapa",
  "versao": "1.0",
  "origem": "scanparts",
  "unidade": "mm",
  "job": "SCAN-0001",
  "chapa": "1",
  "material": "Galvanised",
  "espessura": 0.6,
  "largura": 2000,
  "altura": 1200,
  "avisos": [],
  "pecas": [
    {
      "nome": "FLANGE-A",
      "externo": [[10, 10], [310, 10], [310, 210], [10, 210]],
      "furos":   [[[100, 100], [120, 100], [120, 120], [100, 120]]]
    }
  ]
}
```

O arquivo pode ter **um objeto** (uma chapa) ou **uma lista** de objetos (várias chapas).

### Campos

| Campo | Tipo | Obrigatório | Regra |
|---|---|---|---|
| `formato` | string | sim | Sempre `"fatec-chapa"` |
| `versao` | string | sim | `"1.x"`. Muda o número principal só se quebrar compatibilidade |
| `origem` | string | não | `"scanparts"`, `"camduct-pdf"`… (só informativo) |
| `unidade` | string | sim | Sempre `"mm"` |
| `job` | string | não | Identificação do pedido. Vira parte do nome do arquivo `.nc` |
| `chapa` | string | não | Número da chapa. Também vai no nome do arquivo |
| `material` | string | não | Ex.: `"Galvanised"` (nome igual ao do CAMduct) |
| `espessura` | número | não | mm (ex.: `0.6`) |
| `largura`, `altura` | número | sim | Tamanho da chapa em mm (ex.: 2000 × 1200) |
| `avisos` | string[] | não | Alertas para o operador (ex.: baixa confiança no scan) |
| `pecas[].nome` | string | não | Rótulo da peça. Se faltar, vira `PECA-n` |
| `pecas[].externo` | `[[x,y],…]` | sim | Contorno externo, ≥ 3 pontos |
| `pecas[].furos` | `[[[x,y],…],…]` | não | Contornos internos (furos), cada um ≥ 3 pontos |

### Regras de geometria (importante)

1. **Milímetros, origem no canto inferior esquerdo da chapa, Y para cima.**
2. **Contorno fechado sem repetir o primeiro ponto no fim.** O fechamento é implícito.
3. **O sentido não importa.** O C.A.FATEC.R.B reorienta sozinho: contorno externo horário, furo anti-horário.
4. **Curvas como polilinha.** Erro de corda ≤ 0,1 mm, segmentos de até ~1 mm em curvas fechadas. Ainda não existe suporte a arco (`G2/G3`) nem a spline.
5. **Sem auto-interseção e sem pontos duplicados seguidos.**
6. **Cada furo fica inteiro dentro do `externo` da sua peça.** As peças não se sobrepõem e cabem inteiras na chapa (0 ≤ x ≤ largura, 0 ≤ y ≤ altura).
7. **Deixar ≥ 10 mm entre peças e da borda.** A entrada da tocha (lead-in, padrão 4 mm) é feita pelo lado de fora da peça.
8. **A medida é a da peça final, sem compensação de kerf.** A largura do corte da tocha é tratada no pós-processador ou no comando da máquina.

### ⚠️ Peça planificada, não a peça dobrada

A plasma corta **chapa plana**. Se o scanparts escaneia uma peça **já dobrada** (curva, redução, colarinho), o desenho para a plasma tem que ser a **planificação**, com as sobras de **encaixe/costura e dobra** que o CAMduct normalmente acrescenta. Escanear uma peça **plana** (já cortada, ou um gabarito) funciona direto.

**Precisa decidir:** o scanparts faz a planificação ou só trabalha com peça plana?

---

## 5. API do pen drive Wi-Fi (`pendrive_wifi`)

Endereço padrão: `http://plasma.local` (porta 80), na rede Wi-Fi da fábrica.

### `POST /api/enviar`

- `multipart/form-data`
- Campo **`arquivos`** (pode repetir, para mandar vários arquivos de uma vez)
- Campo opcional **`limpar=1`**: apaga os arquivos antigos antes

Resposta:

```json
{ "ok": true, "enviados": { "SCAN-0001_chapa1.nc": "SCAN-0~1.NC" } }
```

- A chave é o nome salvo. O nome original passa pelo `secure_filename`: espaço vira `_`, `#` e acentos são removidos.
- O valor é o **nome que a máquina vê**. Com `PLASMA_8_3=1` (padrão), o nome é encurtado para o formato 8.3.
- Erro: `{ "ok": false, "erro": "..." }` com HTTP 400 ou 500.

Cada envio desconecta o pen drive virtual, refaz a imagem FAT e reconecta (cerca de 2 s), para a máquina reler o conteúdo.

### `GET /api/status`

```json
{ "conectado": true, "atualizado": "10/12 14:05",
  "arquivos": [ { "nome": "...", "maquina": "...", "tamanho": "6.3 KB", "data": "10/12 14:05" } ] }
```

### Autenticação

Se `PLASMA_SENHA` estiver definida, a API usa **HTTP Basic**. O usuário pode ser qualquer um; só a senha é conferida.

### Exemplos

```bash
curl -F "arquivos=@SCAN-0001_chapa1.nc" http://plasma.local/api/enviar
python pendrive_wifi/enviar.py SCAN-0001_chapa1.nc --para http://plasma.local
```

---

## 6. Usar o C.A.FATEC.R.B como biblioteca (Python)

```python
from plasma.intercambio import dict_para_chapa, carregar_json, salvar_json
from plasma.gcode import PosProcessador, gerar_gcode, nome_arquivo
from pendrive_wifi.enviar import enviar
from pathlib import Path

chapa = dict_para_chapa(meu_dict_fatec_chapa)   # valida formato/versão/unidade
pos = PosProcessador.carregar("pos/generico.json")
arq = Path("saida") / nome_arquivo(chapa, pos)
arq.write_text(gerar_gcode(chapa, pos))
print(enviar([arq], "http://plasma.local"))
```

Ou pela linha de comando:

```bash
python -m plasma scan.json --saida saida --svg      # JSON → .nc (+ SVG para conferir)
python -m plasma nesting.pdf --saida saida --json   # PDF do CAMduct → JSON (contorno esperado)
```

Dependências: `pymupdf`, `ezdxf`, `flask` (só no Pi) e Python ≥ 3.10.

---

## 7. Checklist para o scanparts se adaptar

- [ ] Exportar **JSON `fatec-chapa` v1.0** (seção 4), em mm, Y para cima, origem no canto inferior esquerdo.
- [ ] Converter curvas em polilinha com erro ≤ 0,1 mm.
- [ ] Garantir contornos fechados, sem auto-interseção, com furos dentro da peça.
- [ ] Posicionar as peças dentro da chapa, com folga de 10 mm (aninhamento simples). Se o scanparts não aninhar, avisar: aí precisa criar um aninhador aqui.
- [ ] Gravar em `avisos` qualquer incerteza do scan (borda mal detectada, baixa confiança).
- [ ] Validar a escala com uma referência conhecida no scan. Meta: erro < ±0,5 mm.
- [ ] Testar: `python -m plasma saida_scanparts.json --svg` e conferir o SVG.
- [ ] (Caso B) Implementar a comparação **medido × esperado** e devolver o desvio máximo por peça.
- [ ] (Caso C) Enviar pela `POST /api/enviar`.

---

## 8. Perguntas para o time do scanparts

1. Como é o scan (câmera, scanner de mesa, 3D)? Qual a precisão real em mm?
2. Ele escaneia **peça plana** ou **peça dobrada**? Faz planificação?
3. Em que formato ele exporta hoje (DXF, SVG, JSON)? Se já for DXF, dá pra criar aqui um leitor de DXF em vez de exigir o JSON.
4. Ele reconhece **tipo de peça** (redução, curva, colarinho, plenum) e medidas paramétricas (A, B, C, D, E do CAMduct)? Se reconhecer, tem um caminho ainda melhor: gerar os parâmetros para o CAMduct, que já faz planificação e aninhamento.
5. Em que linguagem e plataforma ele roda? Consegue chamar Python ou HTTP?

---

## 9. Limitações conhecidas do C.A.FATEC.R.B

- O leitor de PDF foi validado **só com PDF sintético**. O layout real do CAMduct pode exigir ajustes.
- O pós-processador (`pos/generico.json`) usa **códigos genéricos** (`M03`/`M05`). Ainda não se sabe o modelo do comando da plasma.
- As curvas saem como segmentos de reta (não `G2/G3`). Não tem compensação de kerf no arquivo.
- O pen drive Wi-Fi ainda **não foi testado na máquina**. Falta ver se a plasma relê o pen drive sem reiniciar e se aceita nomes longos.
