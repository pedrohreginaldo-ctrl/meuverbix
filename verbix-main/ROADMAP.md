# ROADMAP - VERBIX

**Produto:** Verbix - Agente de Vendas WhatsApp (AppleCell)
**Horizonte:** 6 meses (6 sprints)
**Última atualização:** 2026-01-24

---

## 🎯 VISÃO DO PRODUTO

Construir um sistema completo de atendimento e vendas automatizado via WhatsApp, escalável para múltiplas lojas, com gestão de estoque em tempo real, integrações externas e analytics avançados.

---

## 📅 CRONOGRAMA DE SPRINTS

### **SPRINT 01: FUNDAÇÃO DE DADOS** ✅ (Atual)
**Duração:** 15 dias
**Objetivo:** Migrar de JSON para PostgreSQL + Implementar lógica Pedido vs Reserva

**Entregas:**
- ✅ Banco de dados PostgreSQL modelado e populado
- ✅ Tools LangGraph usando ORM (SQLAlchemy)
- ✅ Controle de estoque real (quantity, reserved_quantity)
- ✅ Fluxo de Reserva (produto em estoque)
- ✅ Fluxo de Pedido (produto sem estoque)
- ✅ Novo template PDF de encomenda

**Story Points:** 39 SP
**Risco:** Médio (primeira migração grande)

---

### **SPRINT 02: INTEGRAÇÕES E AUTOMAÇÃO**
**Duração:** 15 dias
**Objetivo:** Integrar com Fone Ninja + Automatizar atualização de dados + Interface de admin

**Entregas:**
- 🔄 Integração Fone Ninja (ingestão de dados de estoque/preços)
- 🔄 Endpoint `POST /api/ingest/fone-ninja` com validação
- 🔄 Interface web para lojista atualizar preços manualmente
- 🔄 Sistema de auditoria (logs de alterações de preço/estoque)
- 🔄 Job agendado: sincronização automática Fone Ninja → DB
- 🔄 Notificações: email/WhatsApp quando estoque baixo

**User Stories:**
- US-006: Integração Fone Ninja (8 SP)
- US-007: Interface atualização de preços (5 SP)
- US-016: Sistema de auditoria (5 SP)
- US-017: Notificações de estoque baixo (5 SP)
- US-018: Confirmação e cancelamento de reservas (8 SP)

**Story Points:** 31 SP
**Risco:** Alto (dependência externa: Fone Ninja)

**Pré-requisitos:**
- Documentação da API Fone Ninja
- Schema de dados do Fone Ninja
- Credenciais de acesso

---

### **SPRINT 03: MULTI-TENANCY E ESCALABILIDADE**
**Duração:** 15 dias
**Objetivo:** Suportar múltiplas lojas + Otimizações de performance

**Entregas:**
- 🔄 Multi-tenancy: suporte a N lojas no mesmo sistema
- 🔄 Isolamento total de dados entre lojas
- 🔄 Configurações personalizadas por loja (templates, promoções)
- 🔄 Redis para cache distribuído
- 🔄 Otimização de queries (índices, N+1 queries)
- 🔄 Monitoramento de performance (Prometheus + Grafana)

**User Stories:**
- US-008: Multi-tenancy (13 SP)
- US-012: Cache com Redis (5 SP)
- US-019: Otimização de queries SQL (5 SP)
- US-020: Monitoramento de performance (8 SP)

**Story Points:** 31 SP
**Risco:** Médio

**Pré-requisitos:**
- Definir modelo de cobrança (por loja?)
- Provisionar Redis

---

### **SPRINT 04: DASHBOARD E ANALYTICS**
**Duração:** 15 dias
**Objetivo:** Dashboard para lojista visualizar métricas e gerenciar vendas

**Entregas:**
- 🔄 Dashboard web responsivo (React ou Vue.js)
- 🔄 Visão geral: vendas do dia/semana/mês
- 🔄 Métricas: conversão, ticket médio, produtos mais vendidos
- 🔄 Lista de conversas ativas/pendentes
- 🔄 Gestão de pedidos (marcar como entregue, cancelar)
- 🔄 Gestão de reservas (confirmar, cancelar, estender prazo)
- 🔄 Exportação de relatórios (CSV, PDF)

**User Stories:**
- US-010: Relatórios de vendas (8 SP)
- US-021: Dashboard frontend (13 SP)
- US-022: Gestão de pedidos/reservas (8 SP)
- US-023: Exportação de relatórios (5 SP)

**Story Points:** 34 SP
**Risco:** Baixo

**Pré-requisitos:**
- Definir stack frontend (React/Vue/Svelte)
- Contratar designer (opcional)

---

### **SPRINT 05: EXPERIÊNCIA DO CLIENTE**
**Duração:** 15 dias
**Objetivo:** Melhorias na conversa + Personalização + Novos recursos

**Entregas:**
- 🔄 Histórico de conversas do cliente (contexto persistente)
- 🔄 Personalização baseada em histórico de compras
- 🔄 Recomendação inteligente de produtos (embeddings)
- 🔄 Suporte a acessórios (cases, fones, carregadores)
- 🔄 Sistema de cupons/promoções
- 🔄 Envio de mensagens promocionais (broadcast)

**User Stories:**
- US-009: Histórico de conversas (5 SP)
- US-013: Recomendação inteligente (13 SP)
- US-014: Suporte a acessórios (8 SP)
- US-011: Mensagens broadcast (13 SP)
- US-024: Sistema de cupons (8 SP)

**Story Points:** 47 SP (sprint mais longa: 20 dias)
**Risco:** Médio (complexidade de IA)

---

### **SPRINT 06: QUALIDADE E ESTABILIDADE**
**Duração:** 15 dias
**Objetivo:** Testes automatizados + Refatoração + Preparação para produção

**Entregas:**
- 🔄 Testes E2E completos (Playwright)
- 🔄 Cobertura de testes > 80%
- 🔄 Refatoração de código legado (message_processor)
- 🔄 Logging estruturado (ELK stack ou similar)
- 🔄 Rate limiting global
- 🔄 Documentação completa de API (OpenAPI/Swagger)
- 🔄 Runbook de operações (deploy, rollback, troubleshooting)

**User Stories:**
- US-015: Testes E2E (13 SP)
- US-025: Refatoração message_processor (8 SP)
- US-026: Logging estruturado (5 SP)
- US-027: Rate limiting (3 SP)
- US-028: Documentação completa (8 SP)

**Story Points:** 37 SP
**Risco:** Baixo

---

## 📊 EVOLUÇÃO DO PRODUTO

```
Mês 1 (Sprint 01)       → FUNDAÇÃO
  ├─ PostgreSQL
  ├─ Pedido vs Reserva
  └─ Controle de estoque

Mês 2 (Sprint 02)       → INTEGRAÇÕES
  ├─ Fone Ninja
  ├─ Interface admin
  └─ Automações

Mês 3 (Sprint 03)       → ESCALABILIDADE
  ├─ Multi-tenancy
  ├─ Cache/Redis
  └─ Monitoramento

Mês 4 (Sprint 04)       → ANALYTICS
  ├─ Dashboard
  ├─ Métricas
  └─ Relatórios

Mês 5 (Sprint 05)       → EXPERIÊNCIA
  ├─ Personalização
  ├─ Recomendações
  └─ Promoções

Mês 6 (Sprint 06)       → QUALIDADE
  ├─ Testes E2E
  ├─ Refatoração
  └─ Produção-ready
```

---

## 🎯 OBJETIVOS POR TRIMESTRE

### **Q1 2026 (Sprint 01-02): FUNDAÇÃO**
**Meta:** Sistema funcional com dados centralizados e integração externa
- ✅ Migração completa para PostgreSQL
- ✅ Pedido vs Reserva implementado
- ✅ Integração Fone Ninja funcionando
- ✅ Interface de admin básica

**KPIs:**
- Uptime: > 95%
- Taxa de conversão: > 10%
- Tempo de resposta: < 3s

---

### **Q2 2026 (Sprint 03-04): CRESCIMENTO**
**Meta:** Escalar para múltiplas lojas e ter visibilidade de negócio
- ✅ Suportar 3+ lojas simultaneamente
- ✅ Dashboard com métricas em tempo real
- ✅ Performance otimizada (cache, índices)
- ✅ Monitoramento 24/7

**KPIs:**
- Uptime: > 99%
- Taxa de conversão: > 15%
- Tempo de resposta: < 2s
- Lojas ativas: 3+

---

### **Q3 2026 (Sprint 05-06): MATURIDADE**
**Meta:** Produto estável, personalizável e pronto para escala massiva
- ✅ Experiência personalizada por cliente
- ✅ Recomendações inteligentes funcionando
- ✅ Cobertura de testes > 80%
- ✅ Documentação completa

**KPIs:**
- Uptime: > 99.5%
- Taxa de conversão: > 20%
- NPS: > 8
- Lojas ativas: 10+

---

## 🚀 FEATURES FUTURAS (Pós-6 meses)

### **Fase 2: Expansão**
- Suporte a outros canais (Telegram, Instagram DM, Messenger)
- App mobile para lojista (iOS/Android)
- Marketplace de templates de conversa
- IA para detecção de fraudes
- Chatbot voice (integração com telefonia)

### **Fase 3: Inteligência**
- Previsão de demanda com ML
- Pricing dinâmico baseado em estoque
- Segmentação automática de clientes
- A/B testing de mensagens
- Sentiment analysis

### **Fase 4: Ecossistema**
- API pública para integrações
- Webhooks customizáveis
- SDK para desenvolvedores
- White-label para revendas

---

## 📈 MÉTRICAS DE SUCESSO

### **Técnicas:**
| Métrica | Sprint 01 | Sprint 03 | Sprint 06 |
|---------|-----------|-----------|-----------|
| Uptime | > 95% | > 99% | > 99.5% |
| Tempo resposta | < 3s | < 2s | < 1.5s |
| Cobertura testes | > 60% | > 70% | > 80% |
| Bugs críticos/mês | < 5 | < 3 | < 1 |

### **Negócio:**
| Métrica | Sprint 01 | Sprint 03 | Sprint 06 |
|---------|-----------|-----------|-----------|
| Taxa conversão | > 10% | > 15% | > 20% |
| Ticket médio | R$ 3.000 | R$ 3.500 | R$ 4.000 |
| Lojas ativas | 1 | 3 | 10+ |
| Vendas/mês | 50+ | 200+ | 500+ |

---

## ⚠️ RISCOS GLOBAIS

| Risco | Probabilidade | Impacto | Mitigação |
|-------|--------------|---------|-----------|
| Fone Ninja descontinuado | Baixa | Alto | Criar adaptador genérico para outras fontes |
| WhatsApp bloqueia conta (spam) | Média | Crítico | Rate limiting agressivo, mensagens humanizadas |
| Custos OpenAI explodem | Média | Alto | Implementar modelos locais (Llama, Mixtral) |
| Escalabilidade do LangGraph | Média | Médio | Plano B: migrar para LangChain vanilla |
| Churn de lojas | Média | Médio | Foco em ROI claro, onboarding impecável |

---

## 💰 ESTIMATIVA DE CUSTOS (Mensal)

### **Sprint 01-02 (1 loja):**
- OpenAI API: R$ 200-500/mês
- PostgreSQL (Supabase free tier): R$ 0
- Servidor (DigitalOcean): R$ 80/mês
- **Total:** R$ 280-580/mês

### **Sprint 03-04 (3 lojas):**
- OpenAI API: R$ 600-1.500/mês
- PostgreSQL (Supabase Pro): R$ 100/mês
- Redis: R$ 50/mês
- Servidor (upgrade): R$ 160/mês
- **Total:** R$ 910-1.810/mês

### **Sprint 05-06 (10 lojas):**
- OpenAI API: R$ 2.000-5.000/mês
- PostgreSQL (Supabase Pro+): R$ 300/mês
- Redis: R$ 100/mês
- Servidores (3x): R$ 480/mês
- Monitoramento: R$ 120/mês
- **Total:** R$ 3.000-6.000/mês

**Modelo de monetização:** R$ 500-1.000/loja/mês → **Receita Sprint 06: R$ 5.000-10.000/mês**

---

## 🎓 APRENDIZADOS ESPERADOS

Ao final de 6 sprints, a equipe terá domínio em:

### **Técnico:**
- Arquitetura de agentes LangGraph
- PostgreSQL avançado (índices, particionamento)
- Redis caching patterns
- Multi-tenancy em SaaS
- Testes E2E de sistemas conversacionais

### **Negócio:**
- Métricas de conversão em e-commerce conversacional
- Gestão de estoque em tempo real
- Precificação dinâmica
- Onboarding de clientes B2B

---

## 📋 CHECKLIST DE PRODUÇÃO

Antes de lançar para clientes reais (após Sprint 06):

**Infraestrutura:**
- [ ] Servidor de produção provisionado (não usar dev)
- [ ] Banco de dados com backups automáticos (diários)
- [ ] Redis configurado com persistência
- [ ] SSL/TLS em todas as conexões
- [ ] Domínio próprio configurado

**Segurança:**
- [ ] Secrets em variáveis de ambiente (não hardcoded)
- [ ] Rate limiting ativo (prevenir abuse)
- [ ] Logs sem informações sensíveis (CPF, senhas)
- [ ] Conformidade LGPD (consentimento, direito ao esquecimento)
- [ ] Firewall configurado (apenas portas necessárias)

**Monitoramento:**
- [ ] Alertas configurados (downtime, erros, latência)
- [ ] Dashboard de métricas acessível 24/7
- [ ] Logs centralizados (ELK, Datadog, etc)
- [ ] Rastreamento de custos (OpenAI, infra)

**Processos:**
- [ ] Runbook de operações documentado
- [ ] Plano de rollback testado
- [ ] SLA definido com clientes
- [ ] Suporte 24/7 (ou horário comercial definido)
- [ ] Contrato de confidencialidade assinado

**Qualidade:**
- [ ] Cobertura de testes > 80%
- [ ] Testes E2E passando
- [ ] Performance validada (load testing)
- [ ] Código revisado (code review)

---

## 🎯 PRÓXIMAS DECISÕES

**Antes da Sprint 02:**
- [ ] Definir stack frontend do dashboard (React/Vue/Svelte?)
- [ ] Confirmar integração Fone Ninja (API disponível?)
- [ ] Decidir modelo de cobrança (por loja, por mensagem, híbrido?)

**Antes da Sprint 03:**
- [ ] Validar interesse de outras lojas (há demanda real?)
- [ ] Provisionar Redis (cloud ou self-hosted?)
- [ ] Definir estratégia de multi-tenancy (schema por loja vs row-level?)

**Antes da Sprint 05:**
- [ ] Avaliar necessidade de modelo local (custos OpenAI muito altos?)
- [ ] Pesquisar embeddings para recomendação (OpenAI vs open-source?)
- [ ] Contratar UX designer para dashboard?

---

**Última revisão:** 2026-01-24
**Próxima revisão:** Após Sprint Review 01

**Product Owner:** [Nome]
**Tech Lead:** [Nome]
**Stakeholders:** AppleCell Dourados
