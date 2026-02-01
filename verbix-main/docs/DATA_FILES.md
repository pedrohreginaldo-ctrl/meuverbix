# Referência dos Arquivos de Dados

Este documento descreve os arquivos JSON e imagens de produtos utilizados pelo sistema Verbix.

## Preços de iPhones (`data/iphone_prices_with_battery.json`)

Array de itens do inventário de iPhones com preços e saúde da bateria.

### Schema

| Campo | Tipo | Descrição |
|-------|------|-----------|
| `model` | string | Nome do modelo **sem** prefixo "iPhone" (ex: `"14 Pro"`, `"XR"`, `"8 Plus"`) |
| `condition` | string | `"novo"` (lacrado) ou `"seminovo"` (usado) |
| `storage` | int | Capacidade em GB: `64`, `128`, `256`, `512` ou `1024` |
| `battery` | int | Porcentagem de saúde da bateria (1-100). Novos são sempre `100` |
| `price` | float | Preço em BRL (já com desconto, preço PIX/à vista) |

### Exemplo de Entrada

```json
{
  "model": "14 Pro",
  "condition": "seminovo",
  "storage": 256,
  "battery": 96,
  "price": 3590.0
}
```

### Observações

- Modelos vão do iPhone 8 Plus ao iPhone 17 Pro Max
- Aparelhos novos (`"novo"`) sempre têm `battery: 100`
- O campo `model` deve corresponder exatamente na consulta (case-sensitive)

---

## Preços de Trade-In (`data/tradein.json`)

Dicionário mapeando modelos de iPhone para valores de trade-in por armazenamento e deduções por condição.

### Schema

```
{
  "<nome_modelo>": {
    "<chave_armazenamento>": {
      "trade_in_price": <int>,
      "deductions": {
        "low_wear_signs": <int>,
        "mild_wear_signs": <int>,
        "battery_under_85": <int>,
        "screen": <int>,
        "back": <int>,
        "face_id": <int>,
        "charge_dock": <int>,
        "camera": <int>
      }
    }
  }
}
```

### Diferenças em Relação ao Arquivo de Preços

| Aspecto | `iphone_prices_with_battery.json` | `tradein.json` |
|---------|-----------------------------------|----------------|
| Formato do modelo | Sem prefixo: `"14 Pro"` | Com prefixo: `"iPhone 14 Pro"` |
| Formato do storage | Inteiro: `128` | String com sufixo: `"128GB"` |
| Capitalização | Varia: `"XR"` | Title case: `"iPhone Xr"` |

### Tipos de Dedução

| Dedução | Descrição |
|---------|-----------|
| `low_wear_signs` | Desgaste cosmético leve (arranhões leves) |
| `mild_wear_signs` | Desgaste cosmético moderado (arranhões/amassados visíveis) |
| `battery_under_85` | Saúde da bateria abaixo de 85% |
| `screen` | Danos ou defeitos na tela |
| `back` | Danos no vidro traseiro/carcaça |
| `face_id` | Face ID não funciona |
| `charge_dock` | Problemas na porta de carregamento |
| `camera` | Defeitos na câmera |

### Exemplo de Entrada

```json
{
  "iPhone 14 Pro": {
    "128GB": {
      "trade_in_price": 2829,
      "deductions": {
        "low_wear_signs": 250,
        "mild_wear_signs": 500,
        "battery_under_85": 350,
        "screen": 700,
        "back": 450,
        "face_id": 750,
        "charge_dock": 300,
        "camera": 950
      }
    },
    "256GB": {
      "trade_in_price": 2970,
      "deductions": { ... }
    }
  }
}
```

### Cálculo do Trade-In

Valor final = `trade_in_price` - soma das deduções aplicáveis

---

## Imagens de Produtos (`assets/images/iphones/`)

Imagens PNG de cada modelo de iPhone, usadas ao enviar fotos de produtos via WhatsApp.

### Convenção de Nomenclatura

Arquivos usam identificadores de modelo em minúsculo sem espaços:

| Modelo | Arquivo |
|--------|---------|
| iPhone 8 Plus | `8plus.png` |
| iPhone X | `x.png` |
| iPhone XR | `xr.png` |
| iPhone 11 | `11.png` |
| iPhone 11 Pro | `11pro.png` |
| iPhone 11 Pro Max | `11promax.png` |
| iPhone 12 | `12.png` |
| iPhone 12 Pro | `12pro.png` |
| iPhone 12 Pro Max | `12promax.png` |
| iPhone 13 | `13.png` |
| iPhone 13 Pro | `13pro.png` |
| iPhone 13 Pro Max | `13promax.png` |
| iPhone 14 | `14.png` |
| iPhone 14 Pro | `14pro.png` |
| iPhone 14 Pro Max | `14promax.png` |
| iPhone 15 | `15.png` |
| iPhone 15 Pro | `15pro.png` |
| iPhone 15 Pro Max | `15promax.png` |
| iPhone 16 | `16.png` |
| iPhone 16 Plus | `16plus.png` |
| iPhone 16 Pro | `16pro.png` |
| iPhone 16 Pro Max | `16promax.png` |
| iPhone 16e | `16e.png` |
| iPhone 17 | `17.png` |
| iPhone 17 Pro | `17pro.png` |
| iPhone 17 Pro Max | `17promax.png` |
| iPhone Air | `air.png` |

### Uso nas Respostas do Agente

O agente referencia imagens usando a chave `OPT` nos marcadores `<IMAGE_JSON>`:

```
<IMAGE_JSON>{"CAT": "IPHONE", "OPT": "14promax"}</IMAGE_JSON>
```

O valor de `OPT` deve corresponder ao nome do arquivo (sem a extensão `.png`).
