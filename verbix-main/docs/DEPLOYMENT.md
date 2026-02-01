# Guia de Deployment

Este documento cobre configuração, deployment e troubleshooting da aplicação Verbix.

## Variáveis de Ambiente

A configuração é gerenciada via `app/config/settings.py` usando pydantic-settings. Variáveis podem ser definidas em um arquivo `.env` ou como variáveis de ambiente do sistema.

### Variáveis Obrigatórias

| Variável | Descrição |
|----------|-----------|
| `OPENAI_API_KEY` | Chave da API OpenAI para GPT-5 e Whisper |
| `EVOLUTION_API_URL` | URL base da Evolution API (ex: `http://localhost:8080/`) |
| `EVOLUTION_API_KEY` | Chave de autenticação da Evolution API |
| `INSTANCE_ID` | ID da instância WhatsApp na Evolution API |

### Variáveis Opcionais

| Variável | Padrão | Descrição |
|----------|--------|-----------|
| `APP_NAME` | `VERBIX` | Nome da aplicação |
| `APP_VERSION_CODE` | `v2025.10.31` | Identificador de versão |
| `ANTHROPIC_API_KEY` | - | Chave da API Anthropic (se usar Claude) |
| `GOOGLE_API_KEY` | - | Chave da API Google (se usar Gemini) |
| `XAI_API_KEY` | - | Chave da API xAI (se usar Grok) |

### Rastreamento LangSmith

| Variável | Padrão | Descrição |
|----------|--------|-----------|
| `LANGSMITH_TRACING` | `true` | Habilitar rastreamento LangSmith |
| `LANGSMITH_ENDPOINT` | `https://api.smith.langchain.com` | Endpoint da API LangSmith |
| `LANGSMITH_API_KEY` | - | Chave da API LangSmith |
| `LANGSMITH_PROJECT` | `v` | Nome do projeto no LangSmith |

### Configuração do Modelo do Agente

| Variável | Padrão | Descrição |
|----------|--------|-----------|
| `AGENT_MODEL` | `gpt-5` | Modelo LLM para o agente |
| `AGENT_REASONING_EFFORT` | `low` | Nível de esforço de raciocínio |
| `AGENT_VERBOSITY` | `medium` | Verbosidade das respostas |
| `AGENT_SUMMARY` | `detailed` | Nível de detalhe dos resumos |
| `MODEL_SERVICE_TIER` | `priority` | Tier de serviço OpenAI |
| `USE_RESPONSES_API` | `true` | Usar API de responses da OpenAI |

### Feature Flags

| Variável | Padrão | Descrição |
|----------|--------|-----------|
| `RAISE_ON_TOOL_ERROR` | `false` | Lançar exceções em erros de tools |
| `DEBOUNCE_DELAY_SECONDS` | `2.0` | Delay de debounce de mensagens |

---

## Configuração Aninhada

Use sublinhado duplo (`__`) como delimitador para configurações aninhadas. Exemplos:

```bash
# Timeout HTTP
HTTP_TIMEOUT__CONNECT=20.0
HTTP_TIMEOUT__READ=40.0
HTTP_TIMEOUT__WRITE=40.0
HTTP_TIMEOUT__TOTAL=90.0
HTTP_TIMEOUT__MAX_RETRIES=2

# Timeout de Transcrição
TRANSCRIBE_TIMEOUT__TOTAL=120.0
TRANSCRIBE_TIMEOUT__CONNECT=60.0

# Tabela de Preços
PRICE_TABLE__ROUND_DP=14
PRICE_TABLE__VIEWPORT_WIDTH=720
PRICE_TABLE__DEVICE_SCALE_FACTOR=2.0

# Modelo de Visão
VISION_MODEL__MODEL=gpt-5-mini
VISION_MODEL__REASONING_EFFORT=low

# Crypto (descriptografia de mídia WhatsApp)
CRYPTO__AES_IV_LENGTH=16
CRYPTO__AES_KEY_LENGTH=32
```

---

## Arquitetura Dual-Process

Verbix requer **dois processos** rodando simultaneamente:

### 1. Servidor LangGraph

Executa o agente LangGraph com gerenciamento de estado:

```bash
uv run langgraph dev --no-browser
```

- URL padrão: `http://127.0.0.1:2024`
- Configurável via `LANGGRAPH__URL`

### 2. Servidor Webhook FastAPI

Recebe webhooks do WhatsApp e orquestra respostas:

```bash
uv run python -m app.main
```

- Padrão: `0.0.0.0:8077`
- Configurável via `SERVER__HOST` e `SERVER__PORT`

---

## Configuração da Evolution API

### Configuração do Webhook

Configure a Evolution API para enviar webhooks ao seu servidor FastAPI:

1. Definir URL do webhook: `http://<seu-servidor>:8077/webhook`
2. Habilitar eventos: `messages.upsert`
3. Configurar instância com seu `INSTANCE_ID`

### Eventos Necessários

O endpoint de webhook processa:
- Mensagens de texto
- Mensagens de áudio (transcritas via Whisper)
- Mensagens de imagem (descritas via GPT-5 Vision)

---

## Banco de Dados

Banco SQLite armazena mapeamentos de JID para threads do LangGraph:

- **Localização:** `data/db/conversations.db`
- **Schema:** Mapeia JIDs do WhatsApp para IDs de threads do LangGraph
- **Criado automaticamente** na primeira execução

---

## Health Check

O servidor FastAPI expõe um endpoint de health:

```
GET /health
```

Retorna o status da aplicação.

---

## Configuração do Playwright

Screenshots de tabelas de preço requerem Playwright com Chromium:

```bash
uv run python -m playwright install chromium
```

Necessário para gerar imagens de tabelas de preço a partir de templates HTML.

---

## Estrutura de Diretórios (Runtime)

```
verbix_v1/
├── data/
│   ├── db/
│   │   └── conversations.db    # SQLite (criado automaticamente)
│   ├── iphone_prices_with_battery.json
│   └── tradein.json
├── assets/
│   ├── images/
│   │   └── iphones/            # Imagens de produtos
│   └── templates/
│       ├── table_template.html # HTML da tabela de preços
│       └── template_reserva.html # HTML do PDF de reserva
└── .env                        # Configuração de ambiente
```

---

## Troubleshooting

### Conexão Recusada ao LangGraph

- Verificar se o servidor LangGraph está rodando (`uv run langgraph dev --no-browser`)
- Conferir se `LANGGRAPH__URL` corresponde ao endereço real do servidor
- Verificar se a porta 2024 não está bloqueada

### Webhooks Não Recebidos

- Verificar se a URL do webhook da Evolution API aponta para seu servidor
- Conferir se o firewall permite conexões de entrada na porta 8077
- Confirmar que `INSTANCE_ID` corresponde à configuração da Evolution API

### Falha na Transcrição de Áudio

- Verificar se `OPENAI_API_KEY` é válida
- Verificar se `TRANSCRIBE_TIMEOUT__TOTAL` é suficiente para a duração do áudio
- Garantir que o download da mídia completa (verificar `WHISPER__MEDIA_DOWNLOAD_TIMEOUT`)

### Imagens de Tabela de Preços Não Geradas

- Executar `uv run python -m playwright install chromium`
- Verificar se `assets/templates/table_template.html` existe
- Verificar se `PRICE_TABLE__VIEWPORT_WIDTH` é razoável (padrão: 720)

### Banco de Dados Travado

- Garantir que apenas uma instância FastAPI está rodando
- Verificar permissões do diretório `data/db/`
- Considerar aumentar timeout do SQLite para cenários de alta concorrência
