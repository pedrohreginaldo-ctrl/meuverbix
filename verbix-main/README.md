# Verbix

**Agente de Vendas WhatsApp com Inteligência Artificial para AppleCell**

![Python](https://img.shields.io/badge/Python-3.11-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-0.120-green)
![LangGraph](https://img.shields.io/badge/LangGraph-1.0-purple)
![OpenAI](https://img.shields.io/badge/OpenAI-GPT--5-orange)

---

## Sobre o Projeto

O **Verbix** é um agente de vendas automatizado que atende clientes da AppleCell (revendedora de iPhones em Dourados, MS) através do WhatsApp. Utilizando LangGraph e GPT-5, o sistema oferece atendimento humanizado com capacidade de:

- Responder dúvidas sobre produtos e preços
- Recomendar iPhones baseado nas necessidades do cliente
- Gerar tabelas de parcelamento personalizadas
- Calcular valores de troca (trade-in) de dispositivos usados
- Emitir PDFs de reserva com QR Code PIX para pagamento

O agente assume a persona de **"Fernanda"**, uma consultora de 22 anos que mantém conversas naturais e nunca se identifica como IA.

---

## Funcionalidades

### Processamento Multimodal de Mensagens

| Tipo | Processamento |
|------|---------------|
| **Texto** | Processamento direto pelo agente |
| **Áudio** | Transcrição automática via Whisper (OpenAI) |
| **Imagem** | Análise via GPT-5 Vision com descriptografia de mídia WhatsApp |

### Ferramentas do Agente

- **`query_iphones()`** - Busca no catálogo por modelo, armazenamento, condição (novo/seminovo)
- **`build_price_table_text()`** - Gera tabela de parcelamento com taxas de máquina de cartão
- **`calc_tradein_price()`** - Calcula valor de troca considerando bateria, tela, câmera, etc.

### Geração de Mídia

- **Tabelas de Preço**: Screenshots HTML renderizados via Playwright
- **PDFs de Reserva**: Templates Jinja2 com QR Code PIX embutido
- **Imagens de Produtos**: Envio automático de fotos dos iPhones

### Gerenciamento de Conversa

- Debouncing de mensagens (2 segundos) para evitar race conditions
- Persistência de sessão via SQLite (JID → thread LangGraph)
- Comandos especiais: `/reset` (reinicia conversa), `/followup` (mensagem de acompanhamento)

---

## Arquitetura

```
WhatsApp (Evolution API Webhook)
    │
    ▼
┌─────────────────────────────────────────┐
│  FastAPI (app/main.py - porta 8077)     │
│  └─ POST /webhook                       │
└─────────────────────────────────────────┘
    │
    ├─ Áudio ──► Whisper API ──► Texto
    ├─ Imagem ──► GPT-5 Vision ──► Descrição
    └─ Texto ──► Pass through
    │
    ▼
┌─────────────────────────────────────────┐
│  Fila de Debounce (2s por usuário)      │
└─────────────────────────────────────────┘
    │
    ▼
┌─────────────────────────────────────────┐
│  LangGraph Agent (porta 2024)           │
│  ├─ System Prompt (agent/prompt.py)     │
│  ├─ Tools (agent/tools.py)              │
│  └─ Middleware Dinâmico                 │
└─────────────────────────────────────────┘
    │
    ▼
┌─────────────────────────────────────────┐
│  Processamento de Resposta              │
│  ├─ Texto ──► send_text()               │
│  ├─ <IMAGE_JSON> ──► Gera/envia imagem  │
│  └─ <PDF_JSON> ──► Gera PDF + PIX QR    │
└─────────────────────────────────────────┘
    │
    ▼
Evolution API ──► WhatsApp
```

---

## Stack Tecnológico

| Componente | Tecnologia |
|------------|------------|
| **Framework Web** | FastAPI + Uvicorn |
| **Agente IA** | LangGraph, LangChain, OpenAI (GPT-5, Whisper, Vision) |
| **WhatsApp** | Evolution API (webhooks) |
| **Mídia** | Playwright (screenshots), Pillow, cryptography (AES-256-CBC) |
| **PDF** | Jinja2 templates, qrcode (PIX) |
| **Banco de Dados** | SQLite (sessões de conversa) |
| **Configuração** | Pydantic-settings |
| **Gerenciador de Pacotes** | UV |

---

## Início Rápido

### Pré-requisitos

- Python 3.11.x
- [UV](https://docs.astral.sh/uv/) (gerenciador de pacotes)
- Evolution API (servidor WhatsApp) rodando
- Chave de API OpenAI

### Instalação

```bash
# 1. Clone o repositório
git clone <repo-url>
cd verbix_v1

# 2. Instale as dependências (SEMPRE use UV, nunca pip)
uv sync

# 3. Instale o navegador Playwright (necessário para tabelas de preço)
uv run python -m playwright install chromium

# 4. Configure as variáveis de ambiente
cp .env.example .env
# Edite .env com suas credenciais
```

### Executando

**Terminal 1 - Servidor LangGraph:**
```bash
uv run langgraph dev --no-browser
# Roda em http://127.0.0.1:2024
```

**Terminal 2 - Servidor FastAPI:**
```bash
uv run python -m app.main
# Roda em http://0.0.0.0:8077
```

---

## Configuração

### Variáveis de Ambiente Obrigatórias

```env
# API Keys
OPENAI_API_KEY=sk-...

# Evolution API (WhatsApp)
EVOLUTION_API_URL=http://localhost:8080/
EVOLUTION_API_KEY=sua-chave
INSTANCE_ID=sua-instancia
```

### Variáveis Opcionais

```env
# Modelo do Agente
AGENT_MODEL=gpt-5
AGENT_REASONING_EFFORT=low
AGENT_VERBOSITY=medium

# LangSmith (Tracing)
LANGSMITH_TRACING=true
LANGSMITH_API_KEY=ls-...

# Timing
DEBOUNCE_DELAY_SECONDS=2.0
```

### Configuração Aninhada

Use `__` como delimitador para configs aninhadas:

```env
HTTP_TIMEOUT__TOTAL=90.0
HTTP_TIMEOUT__CONNECT=20.0
PRICE_TABLE__VIEWPORT_WIDTH=720
VISION_MODEL__MODEL=gpt-5-mini
```

Consulte `.env.example` para a lista completa.

---

## Estrutura do Projeto

```
verbix_v1/
├── agent/                          # Definição do agente LangGraph
│   ├── agent.py                   # Configuração do agente e middleware
│   ├── prompt.py                  # System prompt com fluxo de vendas
│   └── tools.py                   # Ferramentas (query, preços, troca)
│
├── app/
│   ├── main.py                    # Entrypoint FastAPI com lifespan
│   ├── api/
│   │   ├── routes/
│   │   │   ├── webhook.py         # Handler do webhook WhatsApp
│   │   │   └── health.py          # Endpoint de health check
│   │   └── schemas/
│   │       └── webhook.py         # Modelos Pydantic para payloads
│   ├── core/
│   │   ├── message_processor.py   # Debounce, processamento de mídia
│   │   ├── session.py             # Persistência SQLite (JID→thread)
│   │   └── state.py               # AppState, DebounceState
│   ├── services/
│   │   ├── langgraph/client.py    # Cliente SDK LangGraph
│   │   ├── evolution/             # Cliente Evolution API
│   │   ├── media/                 # Transcrição, descriptografia, visão
│   │   ├── pdf_generator.py       # Geração de PDFs
│   │   └── price_table.py         # Geração de tabelas de preço
│   ├── utils/
│   │   ├── markers.py             # Parser de <IMAGE_JSON>/<PDF_JSON>
│   │   ├── pix.py                 # Geração de QR Code PIX
│   │   └── datetime.py            # Utilitários de data/hora
│   └── config/
│       └── settings.py            # Configuração centralizada Pydantic
│
├── data/
│   ├── db/conversations.db        # SQLite (criado automaticamente)
│   ├── iphone_prices_with_battery.json  # Catálogo de iPhones
│   └── tradein.json               # Tabela de valores de troca
│
├── assets/
│   ├── templates/                 # Templates HTML/Jinja2
│   │   ├── table_template.html    # Tabela de parcelamento
│   │   └── template_reserva.html  # PDF de reserva
│   └── images/iphones/            # Fotos dos produtos
│
├── tests/                         # Suite de testes Pytest
├── langgraph.json                 # Config de deploy LangGraph
├── pyproject.toml                 # Dependências e configuração
└── CLAUDE.md                      # Guia para Claude Code
```

---

## Ferramentas do Agente

### `query_iphones()`

Busca iPhones no catálogo com filtros opcionais.

**Parâmetros:**
- `modelo` - Nome do modelo (ex: "14 pro", "15")
- `armazenamento` - Capacidade sem "GB" (ex: "128", "256", "1TB")
- `estado` - "novo" ou "seminovo"
- `ordenar` - "mais_barato" ou "mais_caro"
- `limite` - Quantidade de resultados

**Retorno:** Lista de dicts com `price`, `price_brl`, `storage`, `battery`, etc.

### `build_price_table_text()`

Gera tabela de parcelamento em texto Markdown.

**Parâmetros:**
- `value` - Valor total (ex: "3500,00" ou "3500")

**Retorno:** Tabela formatada com parcelas de 1x a 21x.

### `calc_tradein_price()`

Calcula valor de troca do iPhone do cliente.

**Parâmetros:**
- `iphone_model` - Modelo exato (ex: "iPhone 11", "iPhone 12 Pro Max")
- `storage_gb` - Capacidade em GB (ex: 64, 128, 256)
- `low_wear_signs` - Sinais leves de uso
- `mild_wear_signs` - Sinais médios/fortes de uso
- `battery_under_85` - Bateria abaixo de 85%
- `screen` - Problema na tela
- `back` - Dano na traseira
- `face_id` - Face ID com defeito
- `charge_dock` - Entrada de carregamento com falha
- `camera` - Câmera com defeito

**Retorno:** Valor inteiro em reais (ex: 1040 = R$ 1.040,00)

---

## Desenvolvimento

### Testes

```bash
# Rodar todos os testes
uv run pytest

# Rodar arquivo específico
uv run pytest tests/test_agent_tools.py

# Rodar testes que correspondem a um padrão
uv run pytest -k "test_query"

# Com cobertura
uv run pytest --cov
```

### Linting e Formatação

```bash
# Verificar problemas
uv run ruff check .

# Formatar código
uv run ruff format .

# Type checking
uv run mypy .
```

### Health Check

```bash
curl http://localhost:8077/health
```

---

## Markers Especiais

O agente pode incluir markers na resposta para envio de mídia:

### Imagem de iPhone
```
<IMAGE_JSON>{"CAT": "IPHONE", "OPT": "15"}</IMAGE_JSON>
```

### Tabela de Preço (Screenshot)
```
<IMAGE_JSON>{"CAT": "PRICE TABLE", "OPT": "3500"}</IMAGE_JSON>
```

### PDF de Reserva
```
<PDF_JSON>{
  "CAT": "PDF",
  "NOME": "João Silva",
  "CPF": "123.456.789-00",
  "TELEFONE": "(67) 99999-9999",
  "NASCIMENTO": "01/01/1990",
  "ENDEREÇO": "Rua Exemplo, 123",
  "CEP": "79800-000",
  "CIDADE": "Dourados",
  "ESTADO": "MS",
  "IPHONE_MODEL": "iPhone 15 Pro 256GB"
}</PDF_JSON>
```

---

## Licença

**All Rights Reserved**


