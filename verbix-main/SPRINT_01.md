# SPRINT 01 - FUNDAÇÃO DE DADOS

**Duração:** 15 dias úteis (3 semanas corridas)
**Desenvolvedor:** Sênior
**Data de início:** [A definir]
**Data de entrega:** [A definir]

---

## 🎯 OBJETIVO DA SPRINT

Migrar o sistema de dados hardcoded (JSON) para PostgreSQL, implementar a lógica crítica **Pedido vs Reserva** baseada em estoque real **e** colocar o robô online 24/7 com infraestrutura mínima (VPS/PM2/Systemd). Além disso, substituir os templates de PDF pelos modelos fornecidos pelo PO e iniciar a integração com o ERP Fone Ninja (fase 1). 

---

## 📊 SPRINT BACKLOG

### **Comprometimento:**

| US | Descrição | Story Points | Status |
|----|-----------|--------------|--------|
| US-001 | Modelagem de Banco de Dados | 8 | 🔴 To Do |
| US-002 | Refatoração de Tools para usar DB | 5 | 🔴 To Do |
| US-003 | Controle de Estoque - Models e Lógica | 5 | 🔴 To Do |
| US-004 | Fluxo de Reserva (Produto em Estoque) | 8 | 🔴 To Do |
| US-005 | Fluxo de Pedido (Produto SEM Estoque) | 13 | 🔴 To Do |
| US-006 | Robô online 24/7 (VPS + deploy) | 8 | 🔴 To Do |
| US-007 | Trocar templates de PDF pelos modelos do PO | 5 | 🔴 To Do |
| US-008 | Integração Fone Ninja (Fase 1 - ingestão) | 8 | 🔴 To Do |
| US-009 | Observabilidade mínima (healthcheck + logs) | 3 | 🔴 To Do |

**Total:** 63 Story Points

**Velocidade esperada (dev sênior, 15 dias):** 45-65 SP ⚠️ (sprint esticada, revisar escopo)

---

## 📋 DETALHAMENTO TÉCNICO

---

### **US-001: Modelagem de Banco de Dados PostgreSQL**

**Prioridade:** P0 (Crítica - Bloqueante para todas as outras)
**Estimativa:** 8 SP (~3 dias)

#### **Contexto:**

Atualmente:
- Preços em `/data/iphone_prices_with_battery.json` (463 itens)
- Trade-in em `/data/tradein.json`
- Sessões em SQLite `/data/db/conversations.db`

Objetivo: Migrar tudo para PostgreSQL com schema normalizado.

#### **Tarefas Técnicas:**

**DIA 1-2: Design e Setup**

- [ ] **1.1 Instalar dependências**
  ```bash
  pip install sqlalchemy alembic psycopg2-binary python-dotenv
  ```
  Atualizar `requirements.txt`

- [ ] **1.2 Configurar PostgreSQL**
  - Opções: Supabase (cloud, grátis), AWS RDS, Docker local
  - Criar database: `verbix_production`
  - Adicionar ao `.env`:
    ```bash
    DATABASE_URL=postgresql://user:password@host:5432/verbix_production
    ```

- [ ] **1.3 Desenhar Schema SQL (Diagrama ER)**

  Criar diagrama com relacionamentos:

  ```
  stores (multi-tenancy)
    ↓
  products (model: "iPhone 15 Pro")
    ↓
  product_variants (storage, condition, battery)
    ↓
  inventory (quantity, reserved_quantity)

  customers (dados coletados)

  reservations (produto em estoque)
  orders (produto encomendado)
  tradein_deductions (tabela de descontos)
  ```

- [ ] **1.4 Criar Models SQLAlchemy**

  Estrutura de arquivos:
  ```
  app/
  ├── models/
  │   ├── __init__.py
  │   ├── base.py           # DeclarativeBase
  │   ├── store.py          # Store model
  │   ├── product.py        # Product, ProductVariant
  │   ├── inventory.py      # Inventory
  │   ├── customer.py       # Customer
  │   ├── reservation.py    # Reservation
  │   ├── order.py          # Order
  │   └── tradein.py        # TradeinDeduction
  ├── database.py           # Engine, SessionLocal
  └── config/settings.py    # DATABASE_URL
  ```

**Exemplo de Model (Product):**

```python
# app/models/product.py
from sqlalchemy import Column, Integer, String, ForeignKey, Enum
from sqlalchemy.orm import relationship
from app.models.base import Base
import enum

class ProductType(enum.Enum):
    IPHONE = "iphone"
    ACCESSORY = "accessory"

class Product(Base):
    __tablename__ = "products"

    id = Column(Integer, primary_key=True, index=True)
    store_id = Column(Integer, ForeignKey("stores.id"), nullable=False)
    type = Column(Enum(ProductType), default=ProductType.IPHONE)
    model = Column(String, nullable=False)  # "iPhone 15 Pro"

    # Relacionamentos
    store = relationship("Store", back_populates="products")
    variants = relationship("ProductVariant", back_populates="product", cascade="all, delete-orphan")

    __table_args__ = (
        Index('idx_product_model', 'model'),
    )

class Condition(enum.Enum):
    NEW = "novo"
    REFURBISHED = "seminovo"

class ProductVariant(Base):
    __tablename__ = "product_variants"

    id = Column(Integer, primary_key=True, index=True)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False)
    storage_gb = Column(Integer, nullable=False)  # 128, 256, 512, 1024
    condition = Column(Enum(Condition), nullable=False)
    battery_health = Column(Integer, default=100)  # 80-100%
    price = Column(Numeric(10, 2), nullable=False)

    # Relacionamentos
    product = relationship("Product", back_populates="variants")
    inventory = relationship("Inventory", back_populates="variant", uselist=False)

    __table_args__ = (
        Index('idx_variant_lookup', 'product_id', 'storage_gb', 'condition'),
    )
```

**Outros Models importantes:**

```python
# app/models/inventory.py
class Inventory(Base):
    __tablename__ = "inventory"

    id = Column(Integer, primary_key=True)
    product_variant_id = Column(Integer, ForeignKey("product_variants.id"), unique=True)
    quantity = Column(Integer, default=0, nullable=False)
    reserved_quantity = Column(Integer, default=0, nullable=False)

    # Computed: quantidade realmente disponível
    @property
    def available_quantity(self):
        return self.quantity - self.reserved_quantity

    # Constraint
    __table_args__ = (
        CheckConstraint('reserved_quantity <= quantity', name='check_reserved_lte_quantity'),
    )

# app/models/reservation.py
class ReservationStatus(enum.Enum):
    PENDING = "pending"
    CONFIRMED = "confirmed"
    EXPIRED = "expired"
    CANCELLED = "cancelled"

class Reservation(Base):
    __tablename__ = "reservations"

    id = Column(Integer, primary_key=True)
    customer_jid = Column(String, ForeignKey("customers.jid"), nullable=False)
    product_variant_id = Column(Integer, ForeignKey("product_variants.id"))
    status = Column(Enum(ReservationStatus), default=ReservationStatus.PENDING)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    expires_at = Column(DateTime(timezone=True))  # +24h from created_at
    confirmed_at = Column(DateTime(timezone=True), nullable=True)

    # Relacionamentos
    customer = relationship("Customer", back_populates="reservations")
    variant = relationship("ProductVariant")

# app/models/order.py
class OrderStatus(enum.Enum):
    PENDING = "pending"
    CONFIRMED = "confirmed"
    IN_TRANSIT = "in_transit"
    DELIVERED = "delivered"
    CANCELLED = "cancelled"

class Order(Base):
    __tablename__ = "orders"

    id = Column(Integer, primary_key=True)
    customer_jid = Column(String, ForeignKey("customers.jid"))
    product_variant_id = Column(Integer, ForeignKey("product_variants.id"))
    status = Column(Enum(OrderStatus), default=OrderStatus.PENDING)
    estimated_delivery_date = Column(Date, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    customer = relationship("Customer", back_populates="orders")
    variant = relationship("ProductVariant")
```

**DIA 2-3: Migrations e Migração de Dados**

- [ ] **1.5 Configurar Alembic**

  ```bash
  alembic init alembic
  ```

  Editar `alembic/env.py`:
  ```python
  from app.models.base import Base
  from app.models import *  # importar todos os models
  from app.config.settings import settings

  config.set_main_option("sqlalchemy.url", settings.DATABASE_URL)
  target_metadata = Base.metadata
  ```

- [ ] **1.6 Criar Migration Inicial**

  ```bash
  alembic revision --autogenerate -m "Initial schema"
  alembic upgrade head
  ```

- [ ] **1.7 Script de Migração JSON → PostgreSQL**

  Criar `scripts/migrate_json_to_db.py`:

  ```python
  import json
  from sqlalchemy.orm import Session
  from app.database import SessionLocal
  from app.models import Product, ProductVariant, Inventory, Store

  def migrate_iphones():
      db: Session = SessionLocal()

      # Criar loja padrão
      default_store = Store(
          id=1,
          name="AppleCell Dourados",
          slug="applecell-dourados",
          settings_json={"address": "Rua Joaquim Teixeira Alves, 2173"}
      )
      db.add(default_store)
      db.commit()

      # Carregar JSON
      with open("data/iphone_prices_with_battery.json") as f:
          iphones = json.load(f)

      products_map = {}  # cache de produtos criados

      for item in iphones:
          model = item["model"]

          # Criar Product se não existe
          if model not in products_map:
              product = Product(
                  store_id=1,
                  type="iphone",
                  model=f"iPhone {model}"
              )
              db.add(product)
              db.flush()  # pegar ID
              products_map[model] = product.id

          # Criar ProductVariant
          variant = ProductVariant(
              product_id=products_map[model],
              storage_gb=item["storage"],
              condition=item["condition"],
              battery_health=item["battery"],
              price=item["price"]
          )
          db.add(variant)
          db.flush()

          # Criar Inventory (10 unidades por padrão)
          inventory = Inventory(
              product_variant_id=variant.id,
              quantity=10,
              reserved_quantity=0
          )
          db.add(inventory)

      db.commit()
      print(f"✅ Migrados {len(iphones)} iPhones para o banco de dados")

  if __name__ == "__main__":
      migrate_iphones()
  ```

  Executar:
  ```bash
  python scripts/migrate_json_to_db.py
  ```

- [ ] **1.8 Validar Integridade dos Dados**

  ```python
  # Script de validação
  def validate_migration():
      db = SessionLocal()

      # Conferir totais
      json_count = len(json.load(open("data/iphone_prices_with_battery.json")))
      db_count = db.query(ProductVariant).count()

      assert json_count == db_count, f"Mismatch: JSON={json_count}, DB={db_count}"

      # Conferir preços aleatórios
      sample = db.query(ProductVariant).limit(10).all()
      for variant in sample:
          print(f"{variant.product.model} {variant.storage_gb}GB {variant.condition.value}: R${variant.price}")

      print("✅ Validação passou!")
  ```

#### **Critérios de Aceitação:**

- [ ] PostgreSQL provisionado e acessível
- [ ] Todos os models criados com relacionamentos corretos
- [ ] Alembic configurado, migration inicial aplicada
- [ ] Script de migração executado sem erros
- [ ] Quantidade de registros no DB == quantidade no JSON
- [ ] Testes unitários: CRUD básico de cada model

#### **Entregáveis:**

1. Arquivo `docs/DATABASE_SCHEMA.md` com diagrama ER
2. Models em `app/models/`
3. Migration em `alembic/versions/`
4. Script de migração em `scripts/migrate_json_to_db.py`
5. Testes em `tests/test_models.py`

---

### **US-002: Refatoração de Tools para usar DB**

**Prioridade:** P0 (Bloqueante para US-004 e US-005)
**Estimativa:** 5 SP (~2 dias)

#### **Contexto:**

Atualmente em `agent/tools.py`:
```python
def query_iphones(...):
    iphone_prices = json.load(open("data/iphone_prices_with_battery.json"))
    # filtra, ordena, retorna
```

Objetivo: Usar SQLAlchemy ORM.

#### **Tarefas Técnicas:**

**DIA 4-5: Refatoração**

- [ ] **2.1 Criar Repository Pattern**

  ```python
  # app/repositories/product_repository.py
  from sqlalchemy.orm import Session, joinedload
  from app.models import Product, ProductVariant, Inventory
  from typing import List, Optional

  class ProductRepository:
      def __init__(self, db: Session):
          self.db = db

      def find_iphones(
          self,
          model: Optional[str] = None,
          storage_gb: Optional[int] = None,
          condition: Optional[str] = None,
          order_by: str = "price_asc",
          limit: int = 10,
          in_stock_only: bool = True
      ) -> List[ProductVariant]:
          """
          Busca iPhones com filtros e ordenação.

          Equivalente à tool query_iphones() mas usando DB.
          """
          query = self.db.query(ProductVariant).join(Product).join(Inventory)

          # Filtros
          if model:
              query = query.filter(Product.model.ilike(f"%{model}%"))
          if storage_gb:
              query = query.filter(ProductVariant.storage_gb == storage_gb)
          if condition:
              query = query.filter(ProductVariant.condition == condition)
          if in_stock_only:
              query = query.filter(Inventory.available_quantity > 0)

          # Ordenação
          if order_by == "price_asc":
              query = query.order_by(ProductVariant.price.asc())
          elif order_by == "price_desc":
              query = query.order_by(ProductVariant.price.desc())

          return query.limit(limit).all()

      def get_variant_stock(self, variant_id: int) -> int:
          """Retorna quantidade disponível de uma variant."""
          inventory = self.db.query(Inventory).filter(
              Inventory.product_variant_id == variant_id
          ).first()
          return inventory.available_quantity if inventory else 0
  ```

- [ ] **2.2 Refatorar `agent/tools.py`**

  ```python
  from langchain.tools import tool
  from app.database import SessionLocal
  from app.repositories.product_repository import ProductRepository

  @tool
  def query_iphones(
      modelo: str = None,
      armazenamento: int = None,
      estado: str = None,
      ordenar_por: str = "mais_barato",
      limite: int = 10
  ) -> str:
      """
      Consulta iPhones disponíveis no estoque.

      Args:
          modelo: Nome do modelo (ex: "15 Pro", "14")
          armazenamento: GB (128, 256, 512, 1024)
          estado: "novo" ou "seminovo"
          ordenar_por: "mais_barato" ou "mais_caro"
          limite: Máximo de resultados (padrão 10)

      Returns:
          JSON string com lista de iPhones encontrados
      """
      db = SessionLocal()
      repo = ProductRepository(db)

      try:
          order_by = "price_asc" if ordenar_por == "mais_barato" else "price_desc"

          variants = repo.find_iphones(
              model=modelo,
              storage_gb=armazenamento,
              condition=estado,
              order_by=order_by,
              limit=limite,
              in_stock_only=True  # Apenas em estoque
          )

          # Formatar resposta (compatível com formato antigo)
          results = []
          for variant in variants:
              stock = repo.get_variant_stock(variant.id)
              results.append({
                  "modelo": variant.product.model,
                  "armazenamento": variant.storage_gb,
                  "estado": variant.condition.value,
                  "bateria": variant.battery_health,
                  "preco": float(variant.price),
                  "preco_formatado": f"R$ {variant.price:,.2f}",
                  "estoque": stock  # NOVO: informar quantidade
              })

          return json.dumps(results, ensure_ascii=False)

      finally:
          db.close()
  ```

- [ ] **2.3 Adicionar Connection Pooling**

  ```python
  # app/database.py
  from sqlalchemy import create_engine
  from sqlalchemy.orm import sessionmaker
  from app.config.settings import settings

  engine = create_engine(
      settings.DATABASE_URL,
      pool_size=10,           # Conexões permanentes
      max_overflow=20,        # Conexões temporárias extras
      pool_pre_ping=True,     # Testa conexão antes de usar
      echo=False              # True para debug SQL
  )

  SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)
  ```

- [ ] **2.4 Implementar Cache (Opcional mas recomendado)**

  ```python
  from functools import lru_cache
  from datetime import datetime, timedelta

  # Cache simples em memória com TTL
  _cache = {}
  _cache_ttl = timedelta(minutes=5)

  def cached_query_iphones(*args, **kwargs):
      cache_key = f"{args}_{kwargs}"

      if cache_key in _cache:
          cached_at, result = _cache[cache_key]
          if datetime.now() - cached_at < _cache_ttl:
              return result  # Cache hit

      # Cache miss: consultar DB
      result = query_iphones(*args, **kwargs)
      _cache[cache_key] = (datetime.now(), result)
      return result
  ```

- [ ] **2.5 Refatorar `calc_tradein_price()`**

  Similar ao anterior: migrar de JSON para tabela `tradein_deductions`.

- [ ] **2.6 Testes de Integração**

  ```python
  # tests/test_tools_db.py
  def test_query_iphones_from_db():
      # Setup: popular DB de teste
      db = SessionLocal()
      product = Product(store_id=1, model="iPhone 15")
      db.add(product)
      db.flush()

      variant = ProductVariant(
          product_id=product.id,
          storage_gb=256,
          condition="novo",
          price=4500
      )
      db.add(variant)
      db.flush()

      inventory = Inventory(product_variant_id=variant.id, quantity=5)
      db.add(inventory)
      db.commit()

      # Teste
      result = query_iphones(modelo="15", armazenamento=256)
      data = json.loads(result)

      assert len(data) == 1
      assert data[0]["modelo"] == "iPhone 15"
      assert data[0]["estoque"] == 5
  ```

#### **Critérios de Aceitação:**

- [ ] Tools usam PostgreSQL ao invés de JSON
- [ ] Performance igual ou melhor (usar índices)
- [ ] Retorno compatível com formato antigo (não quebrar agent)
- [ ] Connection pooling configurado
- [ ] Testes de integração passando
- [ ] Logs de queries SQL em modo debug

#### **Entregáveis:**

1. `app/repositories/product_repository.py`
2. `agent/tools.py` refatorado
3. `app/database.py` com pooling
4. Testes em `tests/test_tools_db.py`

---

### **US-003: Controle de Estoque - Models e Lógica**

**Prioridade:** P0
**Estimativa:** 5 SP (~2 dias)

#### **Tarefas Técnicas:**

**DIA 6-7:**

- [ ] **3.1 Tool `check_stock()`**

  ```python
  @tool
  def check_stock(modelo: str, armazenamento: int, estado: str) -> dict:
      """
      Verifica estoque disponível de um iPhone específico.

      Returns:
          {
              "disponivel": bool,
              "quantidade": int,
              "status": "em_estoque" | "estoque_baixo" | "esgotado" | "encomenda"
          }
      """
      db = SessionLocal()
      repo = ProductRepository(db)

      try:
          variants = repo.find_iphones(
              model=modelo,
              storage_gb=armazenamento,
              condition=estado,
              limit=1
          )

          if not variants:
              return {
                  "disponivel": False,
                  "quantidade": 0,
                  "status": "produto_nao_encontrado"
              }

          variant = variants[0]
          qty = repo.get_variant_stock(variant.id)

          if qty == 0:
              status = "esgotado"
          elif qty <= 2:
              status = "estoque_baixo"
          else:
              status = "em_estoque"

          return {
              "disponivel": qty > 0,
              "quantidade": qty,
              "status": status,
              "variant_id": variant.id  # Para usar em create_reservation()
          }

      finally:
          db.close()
  ```

- [ ] **3.2 Atualizar Prompt do Agent**

  ```python
  # agent/prompt.py (adicionar seção)
  """
  ## Verificação de Estoque

  SEMPRE verificar estoque antes de oferecer um produto:

  1. Use a ferramenta `check_stock(modelo, armazenamento, estado)`
  2. Baseado na resposta:
     - `em_estoque`: Ofereça reserva normalmente
     - `estoque_baixo`: Avise "Últimas unidades!" e ofereça reserva
     - `esgotado`: Ofereça fazer um PEDIDO (encomenda)
     - `produto_nao_encontrado`: Ofereça modelos similares

  NUNCA prometa um produto sem verificar o estoque primeiro.
  """
  ```

- [ ] **3.3 Job de Expiração de Reservas**

  ```python
  # app/jobs/expire_reservations.py
  from datetime import datetime, timezone
  from app.database import SessionLocal
  from app.models import Reservation, Inventory, ReservationStatus

  def expire_old_reservations():
      """
      Job executado periodicamente (ex: a cada 1 hora).
      Expira reservas com expires_at < now e libera estoque.
      """
      db = SessionLocal()

      try:
          expired = db.query(Reservation).filter(
              Reservation.status == ReservationStatus.PENDING,
              Reservation.expires_at < datetime.now(timezone.utc)
          ).all()

          for reservation in expired:
              # Liberar estoque reservado
              inventory = db.query(Inventory).filter(
                  Inventory.product_variant_id == reservation.product_variant_id
              ).first()

              if inventory:
                  inventory.reserved_quantity -= 1

              # Marcar como expirado
              reservation.status = ReservationStatus.EXPIRED

          db.commit()
          print(f"✅ {len(expired)} reservas expiradas")

      finally:
          db.close()
  ```

  Agendar com APScheduler:
  ```python
  # app/main.py
  from apscheduler.schedulers.asyncio import AsyncIOScheduler

  scheduler = AsyncIOScheduler()
  scheduler.add_job(expire_old_reservations, 'interval', hours=1)
  scheduler.start()
  ```

#### **Critérios de Aceitação:**

- [ ] Tool `check_stock()` retorna quantidade correta
- [ ] Agent usa `check_stock()` antes de oferecer produto
- [ ] Job de expiração libera estoque reservado
- [ ] Constraint `reserved_quantity <= quantity` impede over-booking

---

### **US-004: Fluxo de Reserva (Produto em Estoque)**

**Prioridade:** P0
**Estimativa:** 8 SP (~3 dias)

#### **Tarefas Técnicas:**

**DIA 8-10:**

- [ ] **4.1 Tool `create_reservation()`**

  ```python
  @tool
  def create_reservation(
      customer_jid: str,
      variant_id: int,
      customer_data: dict
  ) -> dict:
      """
      Cria uma reserva para um cliente.

      Args:
          customer_jid: WhatsApp JID
          variant_id: ID da ProductVariant
          customer_data: {"nome", "cpf", "telefone", "endereco", ...}

      Returns:
          {"reservation_id": int, "expires_at": datetime, "pdf_data": dict}
      """
      db = SessionLocal()

      try:
          # 1. Verificar estoque disponível
          inventory = db.query(Inventory).filter(
              Inventory.product_variant_id == variant_id
          ).first()

          if not inventory or inventory.available_quantity <= 0:
              raise ValueError("Produto esgotado")

          # 2. Criar/atualizar Customer
          customer = db.query(Customer).filter(Customer.jid == customer_jid).first()
          if not customer:
              customer = Customer(jid=customer_jid, **customer_data)
              db.add(customer)
              db.flush()
          else:
              for key, value in customer_data.items():
                  setattr(customer, key, value)

          # 3. Criar Reservation
          expires_at = datetime.now(timezone.utc) + timedelta(hours=24)
          reservation = Reservation(
              customer_jid=customer_jid,
              product_variant_id=variant_id,
              status=ReservationStatus.PENDING,
              expires_at=expires_at
          )
          db.add(reservation)
          db.flush()

          # 4. Decrementar estoque reservado
          inventory.reserved_quantity += 1

          db.commit()

          # 5. Preparar dados para PDF
          variant = db.query(ProductVariant).get(variant_id)
          pdf_data = {
              "reservation_id": reservation.id,
              "expires_at": expires_at.isoformat(),
              "customer": customer_data,
              "product": {
                  "model": variant.product.model,
                  "storage": variant.storage_gb,
                  "condition": variant.condition.value,
                  "price": float(variant.price)
              }
          }

          return pdf_data

      except Exception as e:
          db.rollback()
          raise

      finally:
          db.close()
  ```

- [ ] **4.2 Atualizar Prompt do Agent**

  ```python
  # agent/prompt.py
  """
  ## Fluxo de Reserva (Produto em Estoque)

  Quando `check_stock()` retorna `disponivel: true`:

  1. Coletar dados do cliente:
     - Nome completo
     - CPF
     - Telefone
     - Endereço completo (rua, número, bairro, CEP, cidade, estado)
     - Data de nascimento

  2. Chamar `create_reservation(customer_jid, variant_id, customer_data)`

  3. Ao receber resposta, retornar marker para gerar PDF:
     <PDF_JSON>
     {
       "type": "booking",
       "reservation_id": 123,
       "customer": {...},
       "product": {...},
       "expires_at": "2026-01-25T10:00:00Z"
     }
     </PDF_JSON>

  4. Informar cliente:
     "Sua reserva está confirmada! Você tem até [data/hora] para buscar o produto na loja.
     Vou te enviar o comprovante agora."
  """
  ```

- [ ] **4.3 Processar Marker de PDF (Reserva)**

  ```python
  # app/core/message_processor.py (modificar função existente)

  async def process_pdf_markers(response_text: str, jid: str):
      markers = parse_pdf_markers(response_text)

      for marker in markers:
          payload = extract_pdf_payload(marker)

          pdf_type = payload.get("type", "booking")  # NOVO: tipo de PDF

          if pdf_type == "booking":
              # Reserva (já existe, só garantir que funciona)
              pdf_path = generate_reserva_pdf(
                  data=payload,
                  output_path=f"/tmp/reserva_{payload['reservation_id']}.pdf"
              )

              await send_media_pdf(jid, pdf_path, caption="Comprovante de Reserva")

              # NOVO: emitir evento
              emit_event("reservation_created", {
                  "reservation_id": payload["reservation_id"],
                  "customer_jid": jid,
                  "product": payload["product"]["model"]
              })
  ```

- [ ] **4.4 Testes E2E**

  ```python
  # tests/test_reservation_flow.py
  def test_full_reservation_flow():
      # Simular conversa do cliente
      messages = [
          "Oi, quero um iPhone 15 Pro 256GB novo",
          # Agent responde com preço e pergunta dados
          "Meu nome é João Silva",
          "CPF 123.456.789-00",
          # ... coletar todos os dados
      ]

      # Verificar:
      # 1. check_stock() foi chamado
      # 2. create_reservation() foi chamado
      # 3. PDF foi gerado
      # 4. Estoque reservado (reserved_quantity += 1)
      # 5. Evento emitido
  ```

#### **Critérios de Aceitação:**

- [ ] Quando estoque > 0, agent oferece reserva
- [ ] Tool `create_reservation()` cria registro e decrementa estoque
- [ ] PDF de reserva gerado com dados corretos
- [ ] Reserva expira em 24h se não confirmada
- [ ] Testes E2E passando

---

### **US-005: Fluxo de Pedido (Produto SEM Estoque)**

**Prioridade:** P0
**Estimativa:** 13 SP (~5 dias)

#### **Tarefas Técnicas:**

**DIA 11-15:**

- [ ] **5.1 Tool `create_order()`**

  ```python
  @tool
  def create_order(
      customer_jid: str,
      variant_id: int,
      customer_data: dict,
      estimated_days: int = 15
  ) -> dict:
      """
      Cria um pedido (encomenda) para produto fora de estoque.

      NÃO decrementa estoque (será decrementado quando chegar).
      """
      db = SessionLocal()

      try:
          # Criar/atualizar Customer (igual reserva)
          customer = db.query(Customer).filter(Customer.jid == customer_jid).first()
          if not customer:
              customer = Customer(jid=customer_jid, **customer_data)
              db.add(customer)
              db.flush()

          # Criar Order
          estimated_delivery = datetime.now() + timedelta(days=estimated_days)
          order = Order(
              customer_jid=customer_jid,
              product_variant_id=variant_id,
              status=OrderStatus.PENDING,
              estimated_delivery_date=estimated_delivery.date()
          )
          db.add(order)
          db.commit()

          # Dados para PDF
          variant = db.query(ProductVariant).get(variant_id)
          pdf_data = {
              "order_id": order.id,
              "estimated_delivery": estimated_delivery.strftime("%d/%m/%Y"),
              "customer": customer_data,
              "product": {
                  "model": variant.product.model,
                  "storage": variant.storage_gb,
                  "condition": variant.condition.value,
                  "price": float(variant.price)
              }
          }

          return pdf_data

      except Exception as e:
          db.rollback()
          raise
      finally:
          db.close()
  ```

- [ ] **5.2 Criar Template de PDF de Pedido**

  ```html
  <!-- assets/templates/template_pedido.html -->
  <!DOCTYPE html>
  <html>
  <head>
      <meta charset="UTF-8">
      <style>
          body {
              font-family: 'Helvetica', Arial, sans-serif;
              padding: 40px;
              background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
          }
          .container {
              background: white;
              border-radius: 16px;
              padding: 40px;
              max-width: 600px;
              margin: 0 auto;
              box-shadow: 0 10px 40px rgba(0,0,0,0.2);
          }
          .header {
              text-align: center;
              border-bottom: 3px solid #667eea;
              padding-bottom: 20px;
              margin-bottom: 30px;
          }
          h1 {
              color: #667eea;
              font-size: 28px;
              margin: 0;
          }
          .badge {
              background: #fbbf24;
              color: #78350f;
              padding: 8px 16px;
              border-radius: 20px;
              font-weight: bold;
              display: inline-block;
              margin-top: 10px;
          }
          .info-section {
              margin: 20px 0;
              padding: 20px;
              background: #f9fafb;
              border-radius: 8px;
          }
          .label {
              color: #6b7280;
              font-size: 12px;
              text-transform: uppercase;
              letter-spacing: 1px;
              margin-bottom: 5px;
          }
          .value {
              color: #111827;
              font-size: 16px;
              font-weight: 600;
          }
          .highlight {
              background: #dbeafe;
              border-left: 4px solid #3b82f6;
              padding: 15px;
              margin: 20px 0;
          }
          .footer {
              text-align: center;
              margin-top: 40px;
              padding-top: 20px;
              border-top: 1px solid #e5e7eb;
              color: #6b7280;
              font-size: 14px;
          }
      </style>
  </head>
  <body>
      <div class="container">
          <div class="header">
              <h1>📦 PEDIDO DE ENCOMENDA</h1>
              <div class="badge">PEDIDO #{{ order_id }}</div>
          </div>

          <div class="highlight">
              <strong>⚠️ Este produto será encomendado especialmente para você!</strong><br>
              Previsão de entrega: <strong>{{ estimated_delivery }}</strong>
          </div>

          <div class="info-section">
              <div class="label">Produto Solicitado</div>
              <div class="value">{{ product.model }} - {{ product.storage }}GB</div>
              <div class="value">Estado: {{ product.condition }}</div>
              <div class="value" style="color: #10b981; font-size: 20px; margin-top: 10px;">
                  R$ {{ "%.2f"|format(product.price) }}
              </div>
          </div>

          <div class="info-section">
              <div class="label">Dados do Cliente</div>
              <div class="value">{{ customer.nome }}</div>
              <div class="value">CPF: {{ customer.cpf }}</div>
              <div class="value">Telefone: {{ customer.telefone }}</div>
          </div>

          <div class="info-section">
              <div class="label">Endereço de Entrega</div>
              <div class="value">{{ customer.endereco }}</div>
              <div class="value">{{ customer.cidade }} - {{ customer.estado }}</div>
              <div class="value">CEP: {{ customer.cep }}</div>
          </div>

          <div class="highlight" style="background: #fef3c7; border-color: #f59e0b;">
              <strong>💳 Forma de Pagamento</strong><br>
              Sinal de R$ 100,00 via PIX para confirmar pedido.<br>
              Restante no ato da retirada/entrega.
          </div>

          <div class="footer">
              <strong>AppleCell - Dourados, MS</strong><br>
              Rua Joaquim Teixeira Alves, 2173<br>
              WhatsApp: (67) 99839-1230<br><br>
              <small>Pedido gerado em {{ now.strftime("%d/%m/%Y às %H:%M") }}</small>
          </div>
      </div>
  </body>
  </html>
  ```

- [ ] **5.3 Criar Função de Geração do PDF de Pedido**

  ```python
  # app/services/pdf_generator.py (adicionar)

  def generate_pedido_pdf(data: dict, output_path: str) -> str:
      """
      Gera PDF de pedido (encomenda) usando template_pedido.html.

      Similar a generate_reserva_pdf() mas sem QR Code PIX
      (PIX será gerado separadamente depois se necessário).
      """
      template_path = "assets/templates/template_pedido.html"

      # Renderizar template
      env = Environment(loader=FileSystemLoader("assets/templates"))
      template = env.get_template("template_pedido.html")

      html_content = template.render(
          order_id=data["order_id"],
          estimated_delivery=data["estimated_delivery"],
          product=data["product"],
          customer=data["customer"],
          now=datetime.now()
      )

      # Converter HTML → PDF com Playwright
      # (mesma lógica de generate_reserva_pdf)
      async def generate():
          async with async_playwright() as p:
              browser = await p.chromium.launch()
              page = await browser.new_page()
              await page.set_content(html_content)
              await page.pdf(path=output_path, format="A4")
              await browser.close()

      asyncio.run(generate())
      return output_path
  ```

- [ ] **5.4 Criar Marker `<PEDIDO_JSON>`**

  ```python
  # app/utils/markers.py (adicionar)

  def parse_pedido_markers(text: str) -> list[str]:
      """Extrai markers <PEDIDO_JSON>...</PEDIDO_JSON>"""
      pattern = r'<PEDIDO_JSON>(.*?)</PEDIDO_JSON>'
      return re.findall(pattern, text, re.DOTALL)

  def extract_pedido_payload(marker: str) -> dict | None:
      """Parse JSON do marker de pedido"""
      try:
          return json.loads(marker)
      except:
          return None
  ```

- [ ] **5.5 Processar Marker em `message_processor.py`**

  ```python
  # app/core/message_processor.py (adicionar)

  async def process_pedido_markers(response_text: str, jid: str):
      markers = parse_pedido_markers(response_text)

      for marker in markers:
          payload = extract_pedido_payload(marker)

          if payload:
              pdf_path = generate_pedido_pdf(
                  data=payload,
                  output_path=f"/tmp/pedido_{payload['order_id']}.pdf"
              )

              await send_media_pdf(
                  jid,
                  pdf_path,
                  caption="📦 Comprovante de Pedido (Encomenda)"
              )

              # Emitir evento
              emit_event("order_created", {
                  "order_id": payload["order_id"],
                  "customer_jid": jid,
                  "product": payload["product"]["model"],
                  "estimated_delivery": payload["estimated_delivery"]
              })

  # Chamar no fluxo principal (após process_pdf_markers)
  await process_pedido_markers(response_text, jid)
  ```

- [ ] **5.6 Atualizar Prompt do Agent**

  ```python
  # agent/prompt.py
  """
  ## Fluxo de Pedido (Produto SEM Estoque)

  Quando `check_stock()` retorna `disponivel: false` ou `status: "esgotado"`:

  1. Informar cliente com empatia:
     "Opa! Esse modelo específico está esgotado no momento 😕

     Mas tenho uma boa notícia: posso fazer um PEDIDO especial pra você!
     Funciona assim:
     - Você reserva o produto agora
     - Pagamento de sinal de R$ 100 via PIX
     - Em aproximadamente 15 dias, o produto chega
     - Te aviso assim que chegar e você finaliza a compra

     Quer que eu faça o pedido?"

  2. Se cliente aceitar, coletar dados (mesmos da reserva)

  3. Chamar `create_order(customer_jid, variant_id, customer_data, estimated_days=15)`

  4. Retornar marker:
     <PEDIDO_JSON>
     {
       "order_id": 456,
       "customer": {...},
       "product": {...},
       "estimated_delivery": "10/02/2026"
     }
     </PEDIDO_JSON>

  5. Informar:
     "Pedido confirmado! 🎉
     Vou te enviar o comprovante agora.
     Previsão de chegada: [data].
     Te aviso assim que chegar!"
  """
  ```

- [ ] **5.7 Testes E2E**

  ```python
  # tests/test_order_flow.py
  def test_full_order_flow():
      # Setup: produto SEM estoque
      variant = create_test_variant(stock=0)

      # Simular conversa
      messages = [
          "Quero iPhone 16 Pro 512GB",
          # Agent verifica estoque (0) e oferece pedido
          "Sim, quero fazer o pedido",
          # Coleta dados...
      ]

      # Verificar:
      # 1. check_stock() retornou disponivel=false
      # 2. create_order() foi chamado
      # 3. Estoque NÃO foi decrementado (reserved_quantity == 0)
      # 4. PDF de pedido gerado (template_pedido.html)
      # 5. Evento "order_created" emitido
      # 6. Status do order == PENDING
  ```

#### **Critérios de Aceitação:**

- [ ] Quando estoque == 0, agent oferece pedido (encomenda)
- [ ] Tool `create_order()` cria registro SEM decrementar estoque
- [ ] Novo template `template_pedido.html` criado e funcionando
- [ ] PDF de pedido diferente visualmente de reserva
- [ ] Marker `<PEDIDO_JSON>` processado corretamente
- [ ] Prompt do agent explica diferença entre Reserva e Pedido
- [ ] Testes E2E passando
- [ ] Evento "order_created" emitido

#### **Entregáveis:**

1. `app/models/order.py` (model Order)
2. `agent/tools.py` com `create_order()`
3. `assets/templates/template_pedido.html`
4. `app/services/pdf_generator.py` com `generate_pedido_pdf()`
5. `app/utils/markers.py` com parsers de pedido
6. `app/core/message_processor.py` processando `<PEDIDO_JSON>`
7. `agent/prompt.py` atualizado
8. Testes em `tests/test_order_flow.py`
9. Documentação em `docs/ORDER_VS_RESERVATION.md`

---

---

### **US-006: Robô online 24/7 (VPS + deploy)**

**Prioridade:** P0  
**Estimativa:** 8 SP (~3 dias)

#### **Contexto:**
O PO precisa do robô online para testar continuamente. O sistema deve ficar ativo em uma VPS com restart automático.

#### **Tarefas Técnicas:**

- [ ] **6.1 Definir stack de deploy**
  - VPS (DigitalOcean/Hetzner/Linode ou similar)
  - Docker + docker-compose (preferível)
  - Serviço gerenciado via `systemd` ou `pm2` (se optar por processo direto)

- [ ] **6.2 Provisionar ambiente**
  - Instalar Docker e Docker Compose
  - Configurar `.env` com variáveis sensíveis
  - Configurar `DATABASE_URL`, `EVOLUTION_API_URL`, `WHATSAPP_TOKEN`, etc.

- [ ] **6.3 Criar/ajustar `docker-compose.yml`**
  - Serviços: `app` (FastAPI), `postgres`, `evolution-api`
  - Healthchecks e restart policy (`restart: always`)

- [ ] **6.4 Estratégia de logs e manutenção**
  - Logrotate (ou retenção via Docker)
  - Pasta de logs persistente

- [ ] **6.5 Validação**
  - Endpoint `/health` respondendo 200
  - Robô reconecta sozinho após queda

#### **Critérios de Aceitação:**

- [ ] Robô online 24/7 com restart automático
- [ ] Deploy documentado em `docs/DEPLOY_VPS.md`
- [ ] Healthcheck funcional

---

### **US-007: Trocar templates de PDF pelos modelos do PO**

**Prioridade:** P0  
**Estimativa:** 5 SP (~2 dias)

#### **Contexto:**
Substituir templates atuais pelos modelos fornecidos pelo PO (Reserva e Pedido).

#### **Tarefas Técnicas:**

- [ ] **7.1 Receber templates fornecidos (HTML/CSS)**
- [ ] **7.2 Substituir templates em `assets/templates/`**
- [ ] **7.3 Validar renderização com Playwright**
- [ ] **7.4 Revisar campos obrigatórios para não quebrar JSON/markers**

#### **Critérios de Aceitação:**

- [ ] PDFs gerados com layout do PO
- [ ] Campos dinâmicos exibidos corretamente
- [ ] Sem regressões nos markers existentes

---

### **US-008: Integração Fone Ninja (Fase 1 - ingestão)**

**Prioridade:** P0  
**Estimativa:** 8 SP (~3 dias)

#### **Contexto:**
Haverá um script externo que ingere dados do Fone Ninja. Precisamos preparar o banco e a interface de ingestão.

#### **Tarefas Técnicas:**

- [ ] **8.1 Definir schema de ingestão**
  - Tabela `fone_ninja_raw` (payload bruto + metadata)
  - Tabela `fone_ninja_products` (normalizada)

- [ ] **8.2 Criar endpoint de ingestão**
  - `POST /integrations/fone-ninja/ingest`
  - Validação Pydantic + assinatura (token/secret)

- [ ] **8.3 Normalização para tabelas principais**
  - Mapear para `products`, `product_variants`, `inventory`
  - Upsert por SKU/identificador externo

- [ ] **8.4 Logs e auditoria**
  - Logar payload recebido e status de processamento

#### **Critérios de Aceitação:**

- [ ] Endpoint de ingestão funcional
- [ ] Dados chegando e populando o DB
- [ ] Documentação em `docs/FONE_NINJA_INGESTION.md`

---

### **US-009: Observabilidade mínima (healthcheck + logs)**

**Prioridade:** P1  
**Estimativa:** 3 SP (~1 dia)

#### **Contexto:**
Precisamos de visibilidade mínima para suporte e debugging.

#### **Tarefas Técnicas:**

- [ ] **9.1 Endpoint `/health`**
- [ ] **9.2 Endpoint `/metrics` (opcional)**
- [ ] **9.3 Padronizar logs estruturados**
- [ ] **9.4 Log de erros críticos no `message_processor`**

#### **Critérios de Aceitação:**

- [ ] Healthcheck disponível e documentado
- [ ] Logs legíveis e persistidos

---

## 📊 DAILY SCRUM

**Formato:** 15 minutos diários (preferencialmente no início do dia)

**3 Perguntas:**
1. O que você fez ontem?
2. O que vai fazer hoje?
3. Tem algum impedimento?

**Canal:** [Slack/WhatsApp/Email]

---

## 🎯 SPRINT REVIEW (Dia 15)

**Agenda:**

1. **Demo ao Product Owner (30min):**
   - Mostrar sistema rodando com PostgreSQL
   - Simular conversa: cliente quer iPhone em estoque → Reserva
   - Simular conversa: cliente quer iPhone esgotado → Pedido
   - Mostrar PDFs gerados (Reserva vs Pedido)
   - Mostrar dados no banco (pgAdmin ou SQL)

2. **Validação dos Critérios de Aceitação (15min):**
   - Revisar checklist de cada US
   - Confirmar que DoD foi atingido

3. **Feedback do PO (15min):**
   - O que ficou bom?
   - O que precisa ajustar?
   - Há novas descobertas/requisitos?

---

## 🔄 SPRINT RETROSPECTIVE (Dia 15 - após Review)

**Formato:** Start/Stop/Continue

**Tópicos:**
- O que funcionou bem nesta sprint?
- O que não funcionou?
- O que devemos começar/parar/continuar fazendo?
- Débito técnico identificado?
- Bloqueios recorrentes?

---

## 📈 MÉTRICAS DA SPRINT

### **Velocity Tracking:**
- Story Points comprometidos: 63 SP
- Story Points entregues: ___ SP
- Velocity: ___ SP

### **Qualidade:**
- Cobertura de testes: > 70%
- Bugs encontrados: ___
- Bugs resolvidos: ___

### **Performance:**
- Tempo médio de consulta ao DB: < 100ms
- Tempo de geração de PDF: < 2s

---

## ⚠️ RISCOS E MITIGAÇÕES

| Risco | Probabilidade | Impacto | Mitigação |
|-------|--------------|---------|-----------|
| PostgreSQL não provisionado a tempo | Média | Alto | Setup no Dia 1 com Supabase (grátis, rápido) |
| Migração JSON→DB com perda de dados | Baixa | Crítico | Validação rigorosa, backup do JSON antes |
| Performance do DB pior que JSON | Baixa | Médio | Índices corretos, connection pooling, cache |
| Templates de PDF não renderizam bem | Média | Médio | Testar Playwright logo no início, ajustar CSS |

---

## 📚 REFERÊNCIAS TÉCNICAS

**Documentação:**
- SQLAlchemy ORM: https://docs.sqlalchemy.org/en/20/orm/
- Alembic Migrations: https://alembic.sqlalchemy.org/
- Playwright Python: https://playwright.dev/python/
- Jinja2 Templates: https://jinja.palletsprojects.com/

**Arquitetura Atual:**
- Ver `docs/ARCHITECTURE.md` (se existir)
- Ver `PRODUCT_BACKLOG.md` para contexto geral

---

## ✅ DEFINITION OF DONE (Relembrar)

Uma User Story está "Done" quando:

- [ ] Código implementado seguindo padrões do projeto
- [ ] Code review feito (auto-review se solo, mas documentar decisões)
- [ ] Testes unitários (> 80% cobertura nas áreas críticas)
- [ ] Testes de integração (quando aplicável)
- [ ] Documentação técnica atualizada (docstrings, README, /docs)
- [ ] Deploy em ambiente de staging/desenvolvimento OK
- [ ] Demo funcional preparada para Review
- [ ] Sem bugs críticos ou bloqueadores
- [ ] Performance dentro dos SLAs

---

## 🚀 PRÓXIMOS PASSOS (Pós-Sprint 01)

**Sprint 02 (esboço):**
- US-006: Integração Fone Ninja
- US-007: Interface de atualização de preços
- Melhorias no fluxo de reserva (confirmação, cancelamento)

**Sprint 03 (esboço):**
- US-008: Multi-tenancy (múltiplas lojas)
- US-009: Histórico de conversas
- Dashboard de métricas

---

**Desenvolvedor:** Confirme leitura e entendimento antes de iniciar.
**Product Owner:** Valide prioridades e esteja disponível para dúvidas.

**Boa sprint! 🚀**
