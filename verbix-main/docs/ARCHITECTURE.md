# Arquitetura do Sistema Verbix

## 1. Visão Geral

O **Verbix** é um agente de vendas automatizado que opera via WhatsApp para a AppleCell, uma loja de iPhones em Dourados, MS. O sistema utiliza inteligência artificial (GPT-5) para processar mensagens de clientes, responder perguntas sobre produtos, calcular preços e gerar documentos de reserva.

### Stack Tecnológico

| Componente | Tecnologia |
|------------|------------|
| Framework Web | FastAPI + Uvicorn |
| Agente IA | LangGraph + LangChain |
| Modelo de Linguagem | OpenAI GPT-5 |
| Transcrição de Áudio | OpenAI Whisper |
| WhatsApp | Evolution API |
| Geração de Mídia | Playwright (screenshots), Pillow |
| Banco de Dados | SQLite |
| Geração de PDF | Jinja2 + Playwright |

---

## 2. Arquitetura Dual-Process

O Verbix opera com dois processos separados que se comunicam via HTTP:

```
┌─────────────────────────────────────┐     ┌─────────────────────────────────────┐
│       FastAPI Webhook Server        │     │       LangGraph Dev Server          │
│           (porta 8077)              │     │           (porta 2024)              │
├─────────────────────────────────────┤     ├─────────────────────────────────────┤
│  • Recebe webhooks do WhatsApp      │────▶│  • Executa o agente de IA           │
│  • Processa áudio/imagem            │     │  • Gerencia grafo de conversação    │
│  • Gerencia debouncing              │◀────│  • Invoca tools (query, cálculos)   │
│  • Envia respostas via Evolution    │     │  • Mantém contexto de conversa      │
└─────────────────────────────────────┘     └─────────────────────────────────────┘
         app/main.py                              agent/agent.py:agent
```

### Processo 1: FastAPI Webhook Server

**Comando:** `uv run python -m app.main`
**Porta:** 8077

Responsabilidades:
- Receber webhooks da Evolution API (WhatsApp)
- Detectar tipo de mensagem (texto, áudio, imagem)
- Processar mídia (transcrição de áudio, descrição de imagem)
- Gerenciar debouncing de mensagens
- Comunicar com o LangGraph Server via SDK
- Parsear marcadores na resposta do agente
- Enviar mídia e texto via Evolution API

### Processo 2: LangGraph Dev Server

**Comando:** `uv run langgraph dev --no-browser`
**Porta:** 2024

Responsabilidades:
- Carregar o agente definido em `agent/agent.py:agent`
- Gerenciar threads de conversação
- Executar o grafo de decisão do agente
- Invocar tools (consulta de estoque, cálculos, etc.)
- Manter histórico de mensagens por thread

---

## 3. Fluxo de Requisições

```
┌──────────┐    ┌─────────────┐    ┌──────────────┐    ┌─────────────────┐
│ WhatsApp │───▶│ Evolution   │───▶│   Webhook    │───▶│  Processamento  │
│  (User)  │    │    API      │    │   Handler    │    │   de Mídia      │
└──────────┘    └─────────────┘    └──────────────┘    └────────┬────────┘
                                                                 │
                     ┌───────────────────────────────────────────┘
                     ▼
              ┌──────────────┐    ┌─────────────────┐    ┌──────────────┐
              │  Debouncing  │───▶│  LangGraph      │───▶│   Parsing    │
              │    Queue     │    │    Agent        │    │  Marcadores  │
              └──────────────┘    └─────────────────┘    └──────┬───────┘
                                                                 │
                     ┌───────────────────────────────────────────┘
                     ▼
              ┌──────────────┐    ┌─────────────────┐    ┌──────────────┐
              │   Resolver   │───▶│    Envio via    │───▶│  WhatsApp    │
              │    Mídia     │    │  Evolution API  │    │   (User)     │
              └──────────────┘    └─────────────────┘    └──────────────┘
```

### Etapas Detalhadas

1. **Recebimento do Webhook** (`app/api/routes/webhook.py`)
   - Evolution API envia POST para `/webhook`
   - Valida que mensagem não é do próprio bot (`fromMe: false`)
   - Extrai JID (identificador do usuário), texto e push_name

2. **Detecção de Tipo de Mensagem**
   - `message_has_audio()` → Mensagem de áudio
   - `message_has_image()` → Mensagem de imagem
   - `message_text()` → Mensagem de texto

3. **Processamento de Mídia**
   - **Áudio:** Download → Decriptação → Conversão MP3 → Whisper → Texto
   - **Imagem:** Download → Decriptação → GPT-5 Vision → Descrição

4. **Debouncing** (`app/core/message_processor.py`)
   - Mensagem entra na fila do usuário
   - Timer de 2 segundos é iniciado/reiniciado
   - Aguarda conclusão de transcrições pendentes
   - Combina mensagens e envia ao agente

5. **Invocação do LangGraph**
   - Obtém/cria thread para o JID
   - Envia mensagem com contexto (nome, data, hora, promoção)
   - Aguarda resposta do agente

6. **Parsing de Marcadores** (`app/utils/markers.py`)
   - Extrai `<IMAGE_JSON>...</IMAGE_JSON>`
   - Extrai `<PDF_JSON>...</PDF_JSON>`
   - Separa texto dos marcadores

7. **Envio de Respostas** (`app/services/evolution/messaging.py`)
   - Divide resposta em blocos (separados por `\n\n`)
   - Para cada bloco: envia mídia e/ou texto
   - Delay de 0.5s entre blocos

---

## 4. Estrutura de Módulos

```
verbix_v1/
├── app/
│   ├── main.py                    # Entrypoint FastAPI, lifespan
│   ├── config/
│   │   ├── settings.py            # Configurações Pydantic
│   │   └── constants.py           # Constantes do sistema
│   ├── api/
│   │   ├── routes/
│   │   │   ├── webhook.py         # Endpoint do webhook WhatsApp
│   │   │   └── health.py          # Health check
│   │   └── schemas/
│   │       └── webhook.py         # Schemas Pydantic para webhook
│   ├── core/
│   │   ├── message_processor.py   # Lógica de processamento e debouncing
│   │   ├── state.py               # AppState e DebounceState
│   │   └── session.py             # Persistência JID → thread (SQLite)
│   ├── services/
│   │   ├── langgraph/
│   │   │   └── client.py          # Inicialização do cliente LangGraph
│   │   ├── evolution/
│   │   │   ├── client.py          # Cliente HTTP para Evolution API
│   │   │   └── messaging.py       # Funções de envio (texto, mídia)
│   │   ├── media/
│   │   │   ├── transcribe.py      # Transcrição de áudio (Whisper)
│   │   │   ├── describe.py        # Descrição de imagem (GPT-5 Vision)
│   │   │   └── decrypt.py         # Decriptação de mídia WhatsApp
│   │   ├── price_table.py         # Geração de tabela de preços (HTML→PNG)
│   │   └── pdf_generator.py       # Geração de PDF de reserva
│   └── utils/
│       ├── markers.py             # Parsing de IMAGE_JSON e PDF_JSON
│       ├── pix.py                 # Geração de QR code PIX
│       └── datetime.py            # Utilitários de data/hora
├── agent/
│   ├── agent.py                   # Definição do grafo LangGraph
│   ├── tools.py                   # Tools do agente (query, cálculos)
│   └── prompt.py                  # System prompt do agente
├── data/
│   ├── db/
│   │   └── conversations.db       # SQLite (JID → thread_id)
│   ├── iphone_prices_with_battery.json  # Estoque de iPhones
│   └── tradein.json               # Tabela de trade-in
└── assets/
    ├── templates/                 # Templates Jinja2 (preços, reserva)
    └── images/iphones/            # Imagens dos produtos
```

---

## 5. Gerenciamento de Estado

### Estado Global (`AppState`)

Definido em `app/core/state.py`:

```python
@dataclass
class AppState:
    http_client: httpx.AsyncClient      # Cliente HTTP compartilhado
    langgraph_client: Any               # Cliente SDK do LangGraph
    langgraph_assistant_id: str | None  # ID do assistant no LangGraph
    jid_to_thread: Dict[str, str]       # Cache: JID → thread_id
    jid_state: Dict[str, DebounceState] # Estado de debounce por usuário
    lock: asyncio.Lock                  # Lock para acesso concorrente
```

### Estado por Usuário (`DebounceState`)

```python
@dataclass
class DebounceState:
    queue: list[str]                    # Fila de mensagens pendentes
    debounce_task: asyncio.Task | None  # Task de debounce ativa
    processing_task: asyncio.Task | None # Task de processamento ativa
    inflight_payload: list[str]         # Mensagens em processamento
    pending_audio_count: int            # Áudios em transcrição
    pending_image_count: int            # Imagens em descrição
    push_name: str | None               # Nome do usuário
    image_processing_tasks: list[asyncio.Task] # Tasks de imagem ativas
```

### Persistência (SQLite)

Arquivo: `data/db/conversations.db`
Módulo: `app/core/session.py`

```sql
CREATE TABLE IF NOT EXISTS jid_sessions (
    jid TEXT PRIMARY KEY,
    session_id TEXT NOT NULL,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
)
```

**Fluxo de Persistência:**
1. Mensagem chega → verifica cache em memória (`jid_to_thread`)
2. Se não encontrado → consulta SQLite
3. Se não encontrado → cria novo thread no LangGraph
4. Salva mapeamento no SQLite e cache

---

## 6. Processamento de Mídia

### Transcrição de Áudio

Módulo: `app/services/media/transcribe.py`

```
┌────────────┐    ┌─────────────┐    ┌────────────┐    ┌─────────────┐
│  Webhook   │───▶│  Download   │───▶│ Decriptar  │───▶│  Converter  │
│ audioMsg   │    │ Criptogr.   │    │  AES-256   │    │  para MP3   │
└────────────┘    └─────────────┘    └────────────┘    └──────┬──────┘
                                                              │
                       ┌──────────────────────────────────────┘
                       ▼
                ┌──────────────┐    ┌─────────────┐
                │   Whisper    │───▶│    Texto    │
                │   (OpenAI)   │    │ Transcrito  │
                └──────────────┘    └─────────────┘
```

### Descrição de Imagem

Módulo: `app/services/media/describe.py`

```
┌────────────┐    ┌─────────────┐    ┌────────────┐    ┌─────────────┐
│  Webhook   │───▶│  Download   │───▶│ Decriptar  │───▶│  GPT-5      │
│ imageMsg   │    │  Full Qual  │    │  AES-256   │    │   Vision    │
└────────────┘    └─────────────┘    └────────────┘    └──────┬──────┘
                                                              │
                       ┌──────────────────────────────────────┘
                       ▼
                ┌───────────────────────────────────────┐
                │ [IMAGEM_DO_USUÁRIO, descrição: ...]   │
                └───────────────────────────────────────┘
```

**Fallbacks para Download de Imagem:**
1. Download direto + decriptação (qualidade total)
2. Evolution API `mediaBase64` endpoint
3. Thumbnail base64 do webhook (baixa qualidade)

### Decriptação WhatsApp

Módulo: `app/services/media/decrypt.py`

O WhatsApp criptografa toda mídia com AES-256-CBC:

```
┌──────────────┐
│   mediaKey   │ (32 bytes do webhook)
└──────┬───────┘
       │
       ▼
┌──────────────┐    ┌───────────────────────────────────────────────┐
│  HKDF-SHA256 │───▶│  IV (16B) + CipherKey (32B) + MacKey (32B)    │
│   Expand     │    │                   112 bytes                    │
└──────────────┘    └───────────────────────────────────────────────┘
       │
       ▼
┌──────────────┐    ┌─────────────┐    ┌─────────────┐
│ Verificar    │───▶│ Decriptar   │───▶│  Remover    │
│ HMAC (10B)   │    │  AES-CBC    │    │   PKCS7     │
└──────────────┘    └─────────────┘    └─────────────┘
```

---

## 7. Marcadores de Mídia

O agente insere marcadores especiais na resposta para indicar mídia a ser enviada.

### IMAGE_JSON

**Sintaxe:**
```
<IMAGE_JSON>{"CAT": "categoria", "OPT": "opção"}</IMAGE_JSON>
```

**Categorias:**

| Categoria | Descrição | Exemplo |
|-----------|-----------|---------|
| `IPHONE` | Imagem de produto | `{"CAT": "IPHONE", "OPT": "15pro"}` |
| `PRICE TABLE` | Tabela de preços | `{"CAT": "PRICE TABLE", "OPT": 3990.00}` |

**Resolução de Imagem:**
- **IPHONE:** Busca em `assets/images/iphones/{opt}.png`
- **PRICE TABLE:** Gera via Playwright (HTML → PNG)

### PDF_JSON

**Sintaxe:**
```
<PDF_JSON>{
  "CAT": "PDF",
  "NOME": "Nome do Cliente",
  "NASCIMENTO": "01/01/1990",
  "TELEFONE": "67999999999",
  "CPF": "123.456.789-00",
  "ENDEREÇO": "Rua Exemplo, 123",
  "CEP": "79800-000",
  "CIDADE": "Dourados",
  "ESTADO": "MS",
  "IPHONE_MODEL": "iPhone 15 Pro 256GB"
}</PDF_JSON>
```

**Geração:**
1. Extrai dados do cliente do payload
2. Gera ID de reserva único (`#R-YYYYMMDD-HHMMSS`)
3. Renderiza template Jinja2 com dados
4. Gera QR code PIX para pagamento
5. Converte HTML para PDF via Playwright

---

## 8. Sistema de Debouncing

### Motivação

O WhatsApp frequentemente envia múltiplas mensagens em sequência rápida:
- Usuário digita em várias linhas
- Correções rápidas
- Áudios seguidos de texto

Sem debouncing, cada mensagem geraria uma requisição separada ao agente, causando:
- Respostas fragmentadas
- Contexto perdido entre mensagens
- Consumo excessivo de tokens

### Fluxo de Debouncing

```
┌─────────────────────────────────────────────────────────────────────┐
│                        Tempo (segundos)                             │
│  0s        1s        2s        3s        4s        5s               │
│  │         │         │         │         │         │                │
│  ▼         ▼         ▼         ▼         ▼         ▼                │
│  [Msg1]────┐                                                        │
│            │ Timer 2s                                               │
│            ▼                                                        │
│       [Msg2]────┐    (reinicia timer)                               │
│                 │ Timer 2s                                          │
│                 ▼                                                   │
│            [Msg3]────┐ (reinicia timer)                             │
│                      │ Timer 2s                                     │
│                      ▼                                              │
│                      ────────▶ [Enviar: Msg1 + Msg2 + Msg3]         │
└─────────────────────────────────────────────────────────────────────┘
```

### Estados do Debouncing

1. **Mensagem chega** → Entra na fila (`queue`)
2. **Timer inicia** → `debounce_task` criada (2 segundos)
3. **Nova mensagem** → Timer reinicia
4. **Áudio/imagem pendente** → Timer re-debounce após conclusão
5. **Timer expira** → Combina mensagens → Envia ao agente

### Código-Chave

```python
async def process_debounced_messages(state: AppState, jid: str):
    await asyncio.sleep(settings.debounce_delay_seconds)  # 2s

    async with state.lock:
        st = state.jid_state.get(jid)

        # Aguarda transcrições/descrições pendentes
        if st.pending_audio_count > 0 or st.pending_image_count > 0:
            st.debounce_task = asyncio.create_task(
                process_debounced_messages(state, jid)
            )
            return

        # Combina e processa
        messages = st.queue[:]
        st.queue.clear()
        combined_text = "\n".join(messages).strip()

        st.processing_task = asyncio.create_task(
            process_and_respond(state, jid, combined_text)
        )
```

---

## 9. Comunicação com LangGraph

### Inicialização

Módulo: `app/services/langgraph/client.py`

```python
async def init_langgraph_client() -> Tuple[Any, str]:
    client = get_client(url=settings.langgraph.url)

    # Busca assistant existente ou cria novo
    search_results = await client.assistants.search(
        graph_id=settings.langgraph.graph_id
    )

    for assistant in search_results:
        if assistant.get("name") == settings.langgraph.assistant_name:
            return client, assistant["assistant_id"]

    # Cria novo assistant
    assistant = await client.assistants.create(
        graph_id=settings.langgraph.graph_id,
        name=settings.langgraph.assistant_name,
    )
    return client, assistant["assistant_id"]
```

### Invocação do Agente

```python
result = await state.langgraph_client.runs.wait(
    thread_id=thread_id,
    assistant_id=state.langgraph_assistant_id,
    input={"messages": [{"role": "user", "content": text}]},
    context={
        "user_name": push_name,      # Nome do cliente
        "date": current_date_str,    # Data atual
        "time": current_time_str,    # Hora atual
        "sale_name": current_sale,   # Promoção ativa
    }
)
```

### Recuperação de Thread 404

Se o LangGraph server reinicia, threads em memória são perdidos:

```python
except httpx.HTTPStatusError as http_err:
    if http_err.response.status_code == 404:
        # Thread não encontrado - criar novo
        reset_thread(jid, state)
        new_thread = await state.langgraph_client.threads.create()
        save_thread_id(jid, new_thread["thread_id"], state)

        # Retry com novo thread
        result = await state.langgraph_client.runs.wait(...)
```

---

## 10. Envio de Respostas

### Processamento da Resposta do Agente

```python
# Extrai última mensagem do assistant
for msg in reversed(result.get("messages", [])):
    if msg.get("type") in ("ai", "assistant"):
        response_text = msg.get("content", "").strip()
        break

# Divide em blocos
blocks = [b.strip() for b in response_text.split("\n\n") if b.strip()]

for block in blocks:
    image_markers = parse_image_markers(block)
    pdf_markers = parse_pdf_markers(block)

    if image_markers:
        # Envia imagens e texto restante
        for marker in image_markers:
            await send_image_marker(state, jid, marker)
        text_only = remove_markers(block)
        if text_only:
            await send_text(state, jid, text_only)

    elif pdf_markers:
        # Gera e envia PDFs
        for marker in pdf_markers:
            await send_pdf_marker(state, jid, marker)

    else:
        # Envia texto puro
        await send_text(state, jid, block)

    await asyncio.sleep(0.5)  # Delay entre blocos
```

### Endpoints da Evolution API

| Endpoint | Método | Descrição |
|----------|--------|-----------|
| `message/sendText` | POST | Enviar mensagem de texto |
| `message/sendMedia` | POST | Enviar imagem ou documento (base64) |
| `chat/sendPresence` | POST | Indicador de digitação |
| `message/mediaBase64` | POST | Download de mídia (fallback) |

---

## Apêndice: Arquivos de Referência Rápida

| Componente | Arquivo |
|------------|---------|
| Entrypoint FastAPI | `app/main.py` |
| Webhook Handler | `app/api/routes/webhook.py` |
| Message Processor | `app/core/message_processor.py` |
| Estado da Aplicação | `app/core/state.py` |
| Sessão/SQLite | `app/core/session.py` |
| Cliente LangGraph | `app/services/langgraph/client.py` |
| Mensagens Evolution | `app/services/evolution/messaging.py` |
| Transcrição | `app/services/media/transcribe.py` |
| Descrição de Imagem | `app/services/media/describe.py` |
| Decriptação | `app/services/media/decrypt.py` |
| Tabela de Preços | `app/services/price_table.py` |
| Gerador de PDF | `app/services/pdf_generator.py` |
| Parser de Marcadores | `app/utils/markers.py` |
| Utilitários PIX | `app/utils/pix.py` |
| Definição do Agente | `agent/agent.py` |
| Tools do Agente | `agent/tools.py` |
| System Prompt | `agent/prompt.py` |
