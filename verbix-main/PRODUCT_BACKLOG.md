# PRODUCT BACKLOG - VERBIX

**Produto:** Verbix - Agente de Vendas WhatsApp (AppleCell)
**Product Owner:** [Nome do Proprietário]
**Tech Lead:** [Nome do Desenvolvedor]
**Data de criação:** 2026-01-24
**Última atualização:** 2026-01-24

---

## 📋 VISÃO DO PRODUTO

**Objetivo:** Sistema de atendimento automatizado via WhatsApp para vendas de iPhones, com gestão de estoque, pedidos e reservas, integrado com fontes externas de dados.

**Diferenciais:**
- Inteligência artificial conversacional (GPT-5.2)
- Multimodalidade (texto, áudio, imagens)
- Gestão de estoque em tempo real
- Fluxo de Reserva (estoque disponível) vs Pedido (encomenda)
- Integração com sistemas externos (Fone Ninja)

---

## 🎯 ÉPICOS

### **ÉPICO 1: Infraestrutura de Dados**
Migrar de dados hardcoded (JSON) para banco de dados PostgreSQL estruturado.

### **ÉPICO 2: Gestão de Estoque**
Implementar controle real de quantidade de produtos, reservas e pedidos.

### **ÉPICO 3: Lógica de Negócio (Pedido vs Reserva)**
Diferenciar fluxo quando produto está em estoque (reserva) vs quando precisa ser encomendado (pedido).

### **ÉPICO 4: Integrações Externas**
Integrar com Fone Ninja para ingestão automática de dados de estoque/preços.

### **ÉPICO 5: Experiência do Cliente**
Melhorias na conversa, novos tipos de documentos, personalização.

### **ÉPICO 6: Dashboard e Gestão**
Interface para lojista gerenciar produtos, preços, pedidos e visualizar métricas.

### **ÉPICO 7: Otimizações e Escalabilidade**
Performance, testes, monitoramento e preparação para crescimento.

---

## 📊 BACKLOG PRIORIZADO

### **SPRINT 01 - FUNDAÇÃO DE DADOS** (P0 - Crítico)

#### **US-001: Modelagem de Banco de Dados**
**Como** desenvolvedor,
**Eu quero** uma estrutura de banco de dados PostgreSQL bem modelada,
**Para que** possamos substituir JSONs hardcoded e ter dados centralizados.

**Critérios de Aceitação:**
- [ ] Models SQLAlchemy criados: `Product`, `Variant`, `Inventory`, `Store`
- [ ] Schema normalizado (3NF) com relacionamentos corretos
- [ ] Alembic configurado com migration inicial
- [ ] Database criada e populada com dados migrados dos JSONs
- [ ] Testes unitários dos models (CRUD básico)

**Story Points:** 8
**Prioridade:** P0
**Épico:** ÉPICO 1

**Tarefas Técnicas:**
- [ ] Instalar dependências: `sqlalchemy`, `alembic`, `psycopg2-binary`
- [ ] Criar `app/models/` com arquivos separados por entidade
- [ ] Configurar Alembic (`alembic.ini`, `env.py`)
- [ ] Desenhar schema SQL (diagrama ER)
- [ ] Criar migration inicial (`alembic revision --autogenerate`)
- [ ] Script de migração: JSON → PostgreSQL (`scripts/migrate_json_to_db.py`)
- [ ] Validar integridade dos dados migrados

---

#### **US-002: Refatoração de Tools para usar DB**
**Como** agente de IA,
**Eu quero** consultar produtos do banco de dados PostgreSQL,
**Para que** os dados sejam sempre atualizados e centralizados.

**Critérios de Aceitação:**
- [ ] Tool `query_iphones()` refatorada para usar SQLAlchemy ORM
- [ ] Tool `calc_tradein_price()` refatorada para usar tabela `tradein_deductions`
- [ ] Performance igual ou melhor que JSON (usar índices)
- [ ] Logs de queries SQL em desenvolvimento
- [ ] Fallback gracioso se DB estiver indisponível
- [ ] Testes de integração das tools com DB real

**Story Points:** 5
**Prioridade:** P0
**Épico:** ÉPICO 1

**Tarefas Técnicas:**
- [ ] Criar `app/repositories/product_repository.py` (abstração de queries)
- [ ] Refatorar `agent/tools.py` → usar repository pattern
- [ ] Adicionar connection pooling (SQLAlchemy engine)
- [ ] Implementar cache em memória (Redis ou local) com TTL
- [ ] Criar testes: comparar resultados JSON vs DB

---

#### **US-003: Controle de Estoque - Models e Lógica Básica**
**Como** lojista,
**Eu quero** que o sistema controle quantidade de produtos disponíveis,
**Para que** não sejam vendidos produtos fora de estoque.

**Critérios de Aceitação:**
- [ ] Tabela `inventory` com colunas: `product_variant_id`, `quantity`, `reserved_quantity`, `available_quantity` (computed)
- [ ] Constraint: `reserved_quantity <= quantity`
- [ ] Trigger/função: atualizar `available_quantity` automaticamente
- [ ] Tool `check_stock(model, storage, condition)` retorna quantidade disponível
- [ ] Documentação de como atualizar estoque manualmente (SQL)

**Story Points:** 5
**Prioridade:** P0
**Épico:** ÉPICO 2

**Tarefas Técnicas:**
- [ ] Criar model `Inventory` com relacionamento para `ProductVariant`
- [ ] Migration para adicionar tabela `inventory`
- [ ] Criar tool `check_stock()` em `agent/tools.py`
- [ ] Adicionar índice em `(product_variant_id, quantity)`
- [ ] Script de população inicial de estoque (exemplo com 10 unidades cada)

---

#### **US-004: Fluxo de Reserva (Produto em Estoque)**
**Como** cliente,
**Eu quero** reservar um produto que está em estoque,
**Para que** eu possa finalizar a compra com garantia de disponibilidade.

**Critérios de Aceitação:**
- [ ] Quando `available_quantity > 0`: agente oferece "Reserva"
- [ ] Tabela `reservations` criada: `id`, `customer_jid`, `product_variant_id`, `status`, `created_at`, `expires_at`
- [ ] Tool `create_reservation()` decrementa `reserved_quantity`
- [ ] PDF de Reserva gerado com dados corretos (template já existe)
- [ ] Reserva expira em 24h se não confirmada
- [ ] Status da reserva: `pending`, `confirmed`, `expired`, `cancelled`

**Story Points:** 8
**Prioridade:** P0
**Épico:** ÉPICO 3

**Tarefas Técnicas:**
- [ ] Criar model `Reservation` com FK para `ProductVariant`
- [ ] Migration para tabela `reservations`
- [ ] Criar tool `create_reservation(jid, variant_id)` → retorna `reservation_id`
- [ ] Atualizar prompt do agente: reconhecer quando tem estoque
- [ ] Processar marker `<PDF_JSON>` com `type: "booking"`
- [ ] Job assíncrono (Celery ou APScheduler): expirar reservas antigas
- [ ] Testes: criar reserva → validar decremento de `reserved_quantity`

---

#### **US-005: Fluxo de Pedido (Produto SEM Estoque)**
**Como** cliente,
**Eu quero** fazer um pedido de encomenda quando o produto não está em estoque,
**Para que** eu possa garantir a compra assim que chegar.

**Critérios de Aceitação:**
- [ ] Quando `available_quantity == 0`: agente oferece "Pedido (encomenda)"
- [ ] Tabela `orders` criada: `id`, `customer_jid`, `product_variant_id`, `status`, `estimated_delivery_date`
- [ ] Novo template PDF: `template_pedido.html` (visual diferente de Reserva)
- [ ] Tool `create_order()` NÃO decrementa estoque (é encomenda)
- [ ] Marker `<PEDIDO_JSON>` criado e processado
- [ ] PDF de Pedido enviado ao cliente com estimativa de entrega

**Story Points:** 13
**Prioridade:** P0
**Épico:** ÉPICO 3

**Tarefas Técnicas:**
- [ ] Criar model `Order` com FK para `ProductVariant`
- [ ] Migration para tabela `orders`
- [ ] Criar tool `create_order(jid, variant_id, estimated_days=15)`
- [ ] Criar template `/assets/templates/template_pedido.html` (Jinja2)
- [ ] Adicionar função `generate_pedido_pdf()` em `pdf_generator.py`
- [ ] Criar marker parser `parse_pedido_markers()` em `markers.py`
- [ ] Processar em `message_processor.py` (linha ~430)
- [ ] Atualizar prompt do agente: explicar diferença Reserva vs Pedido
- [ ] Testes E2E: conversa até pedido → validar PDF gerado

---

### **SPRINT 02 - INTEGRAÇÕES E DADOS EXTERNOS** (P1 - Alta)

#### **US-006: Integração com Fone Ninja - Ingestão de Dados**
**Como** sistema,
**Eu quero** receber dados de estoque/preços do Fone Ninja automaticamente,
**Para que** os dados estejam sempre atualizados sem intervenção manual.

**Critérios de Aceitação:**
- [ ] Endpoint `POST /api/ingest/fone-ninja` criado
- [ ] Valida schema dos dados recebidos (Pydantic)
- [ ] Atualiza tabelas `products`, `variants`, `inventory` transacionalmente
- [ ] Log de todas as ingestões (timestamp, qtd registros, status)
- [ ] Webhook de confirmação enviado ao Fone Ninja (se necessário)
- [ ] Documentação de contrato de dados (schema esperado)

**Story Points:** 8
**Prioridade:** P1
**Épico:** ÉPICO 4

**Tarefas Técnicas:**
- [ ] Criar `app/api/routes/ingest.py` com endpoint `POST /ingest/fone-ninja`
- [ ] Criar Pydantic schema: `FoneNinjaPayload`
- [ ] Implementar lógica de upsert: atualizar se existe, inserir se novo
- [ ] Criar tabela `ingestion_logs` para auditoria
- [ ] Tratamento de erros: dados inválidos, produtos duplicados
- [ ] Testes: mock payload → validar DB atualizado

---

#### **US-007: Interface de Atualização de Preços (Lojista)**
**Como** lojista,
**Eu quero** uma interface web simples para atualizar preços manualmente,
**Para que** eu possa corrigir/ajustar valores sem depender do desenvolvedor.

**Critérios de Aceitação:**
- [ ] Página web `/static/admin/prices.html` com tabela editável
- [ ] Autenticação via token de admin (header)
- [ ] Endpoints: `GET /api/prices`, `PUT /api/prices/{id}`
- [ ] Validação: preço > 0, formato correto
- [ ] Log de quem/quando alterou (auditoria)
- [ ] Interface responsiva (funciona em celular)

**Story Points:** 5
**Prioridade:** P1
**Épico:** ÉPICO 6

**Tarefas Técnicas:**
- [ ] Criar `app/static/admin/prices.html` (HTML/CSS/JS vanilla)
- [ ] Criar `app/api/routes/admin/prices.py` com CRUD
- [ ] Adicionar middleware de autenticação (token no header)
- [ ] Criar tabela `price_changes_log` para auditoria
- [ ] Documentação: como acessar, como usar

---

#### **US-008: Multi-Tenancy - Suporte a Múltiplas Lojas**
**Como** sistema,
**Eu quero** suportar múltiplas lojas na mesma infraestrutura,
**Para que** possamos escalar para outros clientes futuramente.

**Critérios de Aceitação:**
- [ ] Tabela `stores` criada: `id`, `name`, `slug`, `settings_json`
- [ ] Todos os models têm FK `store_id`
- [ ] Thread LangGraph associado a uma store
- [ ] Configurações por loja: nome, endereço, promoções, templates personalizados
- [ ] Isolamento total de dados entre lojas

**Story Points:** 13
**Prioridade:** P1
**Épico:** ÉPICO 1

**Tarefas Técnicas:**
- [ ] Criar model `Store`
- [ ] Adicionar `store_id` em: `Product`, `Inventory`, `Reservation`, `Order`
- [ ] Migration com backfill (loja padrão: AppleCell)
- [ ] Refatorar tools: receber `store_id` do contexto
- [ ] Middleware: extrair `store_id` do JID ou configuração
- [ ] Testes: 2 lojas diferentes, validar isolamento

---

### **SPRINT 03 - EXPERIÊNCIA E OTIMIZAÇÕES** (P2 - Média)

#### **US-009: Histórico de Conversas do Cliente**
**Como** agente,
**Eu quero** acessar o histórico completo de conversas de um cliente,
**Para que** eu possa personalizar atendimento e retomar contextos antigos.

**Critérios de Aceitação:**
- [ ] Tabela `conversations` com mensagens arquivadas
- [ ] Tool `get_customer_history(jid)` retorna últimas N conversas
- [ ] Contexto injetado no prompt quando cliente retorna
- [ ] Dados sensíveis mascarados (CPF parcial, etc)

**Story Points:** 5
**Prioridade:** P2
**Épico:** ÉPICO 5

---

#### **US-010: Relatório de Vendas - Dashboard**
**Como** lojista,
**Eu quero** visualizar métricas de vendas (conversões, ticket médio, produtos mais vendidos),
**Para que** eu possa tomar decisões baseadas em dados.

**Critérios de Aceitação:**
- [ ] Endpoint `GET /api/reports/sales?start_date=X&end_date=Y`
- [ ] Métricas: total de vendas, conversões, ticket médio, produtos top
- [ ] Visualização: página HTML com gráficos (Chart.js)
- [ ] Exportação CSV/PDF

**Story Points:** 8
**Prioridade:** P2
**Épico:** ÉPICO 6

---

#### **US-011: Processamento em Batch - Mensagens de Broadcast**
**Como** lojista,
**Eu quero** enviar mensagens promocionais para múltiplos clientes,
**Para que** eu possa divulgar ofertas especiais.

**Critérios de Aceitação:**
- [ ] Endpoint `POST /api/broadcast` com lista de JIDs
- [ ] Template de mensagem personalizável
- [ ] Envio assíncrono (não bloqueia API)
- [ ] Rate limiting (WhatsApp tem limites)
- [ ] Log de entregas e falhas

**Story Points:** 13
**Prioridade:** P2
**Épico:** ÉPICO 5

---

#### **US-012: Otimização de Performance - Caching**
**Como** sistema,
**Eu quero** cache de queries frequentes (preços, estoque),
**Para que** as respostas sejam mais rápidas e o DB menos sobrecarregado.

**Critérios de Aceitação:**
- [ ] Redis configurado como cache layer
- [ ] Cache de `query_iphones()` com TTL de 5 minutos
- [ ] Invalidação de cache ao atualizar preços/estoque
- [ ] Métricas: cache hit rate

**Story Points:** 5
**Prioridade:** P2
**Épico:** ÉPICO 7

---

### **SPRINT 04 - AVANÇADO** (P3 - Baixa)

#### **US-013: Recomendação Inteligente de Produtos**
**Como** cliente,
**Eu quero** receber sugestões personalizadas de iPhones,
**Para que** eu encontre o modelo ideal para mim.

**Critérios de Aceitação:**
- [ ] Tool `recommend_iphone(budget, use_case)` usa embeddings/similaridade
- [ ] Histórico de compras influencia recomendação
- [ ] Agente oferece 3 opções ordenadas por relevância

**Story Points:** 13
**Prioridade:** P3
**Épico:** ÉPICO 5

---

#### **US-014: Suporte a Outros Produtos (além de iPhones)**
**Como** lojista,
**Eu quero** vender acessórios (cases, fones, carregadores),
**Para que** eu aumente o ticket médio.

**Critérios de Aceitação:**
- [ ] Tabela `product_categories` generalizada
- [ ] Agente reconhece e consulta acessórios
- [ ] Combo/bundle de produtos (iPhone + case)

**Story Points:** 8
**Prioridade:** P3
**Épico:** ÉPICO 5

---

#### **US-015: Testes Automatizados E2E**
**Como** desenvolvedor,
**Eu quero** testes end-to-end completos (conversa → venda),
**Para que** regressões sejam detectadas automaticamente.

**Critérios de Aceitação:**
- [ ] Pytest + Playwright para simular WhatsApp
- [ ] Testes de fluxos críticos: reserva, pedido, trade-in
- [ ] CI/CD executando testes em cada PR
- [ ] Cobertura > 80%

**Story Points:** 13
**Prioridade:** P3
**Épico:** ÉPICO 7

---

## 📈 MÉTRICAS DE SUCESSO

### **Técnicas:**
- Uptime: > 99.5%
- Tempo de resposta médio: < 2s
- Taxa de erro: < 0.5%
- Cobertura de testes: > 70%

### **Negócio:**
- Taxa de conversão: > 15%
- Ticket médio: R$ 3.500
- Satisfação do cliente (NPS): > 8
- Redução de atendimento humano: > 60%

---

## 🔄 DEFINITION OF DONE (DoD)

Uma User Story está "Done" quando:

- [ ] Código implementado e revisado (code review)
- [ ] Testes unitários escritos e passando
- [ ] Testes de integração (se aplicável) passando
- [ ] Documentação técnica atualizada
- [ ] Deploy em ambiente de staging realizado
- [ ] Validação do Product Owner concluída
- [ ] Métricas de performance dentro do esperado
- [ ] Sem bugs críticos ou bloqueadores

---

## 📌 NOTAS

### **Dependências Externas:**
- **Fone Ninja:** Aguardando documentação da API e schema de dados
- **PostgreSQL:** Provisionar servidor (Supabase, AWS RDS ou local)
- **Redis:** Para cache (opcional na Sprint 01, obrigatório na Sprint 03)

### **Riscos Identificados:**
- **Migração de dados:** Perda de integridade ao migrar JSON → DB
- **Performance:** Queries lentas se índices não forem criados
- **Integração Fone Ninja:** Dados podem chegar em formato inesperado

### **Débito Técnico:**
- Refatorar `message_processor.py` (muito acoplado)
- Adicionar logging estruturado (não apenas prints)
- Implementar rate limiting global

---

**Última revisão:** 2026-01-24
**Próxima revisão:** Após Sprint 01
