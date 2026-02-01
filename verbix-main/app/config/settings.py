"""Centralized configuration using pydantic-settings.

This module contains all application configuration and nested models.
Configuration is loaded from environment variables and .env file.
"""

from functools import lru_cache
from pathlib import Path
from typing import Dict

from pydantic import BaseModel, Field, SecretStr, computed_field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# =============================================================================
# NESTED CONFIG MODELS
# =============================================================================

# -----------------------------------------------------------------------------
# Timeout & Network
# -----------------------------------------------------------------------------


class HttpTimeoutConfig(BaseModel):
    """HTTP client timeout configuration."""

    connect: float = 20.0
    read: float = 40.0
    write: float = 40.0
    total: float = 90.0
    max_retries: int = 2


class TranscribeTimeoutConfig(BaseModel):
    """Transcription service timeout configuration."""

    total: float = 120.0
    connect: float = 60.0
    read: float = 60.0
    write: float = 60.0


# -----------------------------------------------------------------------------
# Security & Crypto
# -----------------------------------------------------------------------------


class CryptoConfig(BaseModel):
    """WhatsApp media decryption configuration."""

    aes_iv_length: int = 16
    aes_key_length: int = 32
    mac_key_length: int = 32
    hmac_length: int = 10

    @computed_field
    @property
    def hkdf_output_length(self) -> int:
        """Compute HKDF output length from component lengths."""
        return self.aes_iv_length + self.aes_key_length + self.mac_key_length


# -----------------------------------------------------------------------------
# External Services
# -----------------------------------------------------------------------------


class LangGraphConfig(BaseModel):
    """LangGraph server and assistant configuration."""

    url: str = "http://127.0.0.1:2024"
    assistant_name: str = "verbix_assistant"
    graph_id: str = "agent"


class ServerConfig(BaseModel):
    """FastAPI server configuration."""

    host: str = "0.0.0.0"
    port: int = 8077
    typing_indicator_delay_ms: int = 1000
    typing_indicator_presence_delay_ms: int = 1600
    message_block_delay_seconds: float = 1


# -----------------------------------------------------------------------------
# AI Models
# -----------------------------------------------------------------------------


class VisionModelConfig(BaseModel):
    """Vision model configuration for image description."""

    model: str = "gpt-5.2"
    reasoning_effort: str = "medium"
    verbosity: str = "low"
    service_tier: str = "priority"


class WhisperConfig(BaseModel):
    """Whisper transcription model configuration."""

    model: str = "whisper-1"
    media_download_timeout: float = 30.0


# -----------------------------------------------------------------------------
# Price Table
# -----------------------------------------------------------------------------


class PriceTableConfig(BaseModel):
    """Price table generation configuration."""

    round_dp: int = 14
    viewport_width: int = 720
    device_scale_factor: float = 2.0
    default_channel_badge: str = "MÁQUINA FÍSICA"
    machine_rates: Dict[int, str] = Field(
        default_factory=lambda: {
            1: "4,5",
            2: "5",
            3: "5,5",
            4: "6",
            5: "7",
            6: "8",
            7: "9",
            8: "9,5",
            9: "10",
            10: "10,5",
            11: "11",
            12: "12",
            13: "14,5",
            14: "15,5",
            15: "16,5",
            16: "17,5",
            17: "18,5",
            18: "19,5",
            19: "20,5",
            20: "21,5",
            21: "22,5",
        }
    )


# -----------------------------------------------------------------------------
# Payment (PIX)
# -----------------------------------------------------------------------------


class PixConfig(BaseModel):
    """PIX payment configuration."""

    chave: str = "06032981177"
    nome: str = "APPLECELL_DOURADOS"
    cidade: str = "DOURADOS"


# -----------------------------------------------------------------------------
# Company & Address (dependencies for AgentReservationConfig)
# -----------------------------------------------------------------------------


class AddressConfig(BaseModel):
    """Address configuration."""

    street: str = ""
    neighborhood: str = ""
    zip_code: str = ""
    city: str = ""
    state: str = ""


class CompanyConfig(BaseModel):
    """Company information configuration."""

    name: str = "AppleCell Dourados"
    cnpj: str = "32.719.694/0001-08"
    address: AddressConfig = AddressConfig(
        street="Rua Joaquim Teixeira Alves 2002",
        neighborhood="Centro",
        zip_code="79801016",
        city="Dourados",
        state="MS",
    )
    phone: str = "(67) 998391230"
    email: str = "pedro.h.reginaldo@gmail.com"


class ProductConfig(BaseModel):
    """Default product configuration for reservations."""

    sku: str = "98234579807234"
    description: str = "iPhone - A definir"
    notes: str = "Produto reservado via WhatsApp"
    warranty: str = "12 meses"
    quantity: int = 1
    unit_price: str = "R$ 100,00"
    total: str = "R$ 100,00"


class PaymentConfig(BaseModel):
    """Payment configuration."""

    deposit_amount: str = "R$ 100,00"
    payment_display_names: list[str] = Field(
        default_factory=lambda: ["APPLECELL Dourados", "MN Celulares"]
    )


# -----------------------------------------------------------------------------
# Agent Reservation (composite - depends on above configs)
# -----------------------------------------------------------------------------


class AgentReservationConfig(BaseModel):
    """Agent reservation PDF configuration."""

    company: CompanyConfig = CompanyConfig()
    product: ProductConfig = ProductConfig()
    payment: PaymentConfig = PaymentConfig()
    terms: dict = Field(
        default_factory=lambda: {"reserva": {"withdrawal_deadline": "30 dias corridos"}}
    )
    pix_config: PixConfig = PixConfig()


# =============================================================================
# MAIN SETTINGS CLASS
# =============================================================================


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_nested_delimiter="__",
        extra="ignore",
    )

    # -------------------------------------------------------------------------
    # App Metadata
    # -------------------------------------------------------------------------
    app_name: str = "VERBIX"
    app_version_code: str = "v2025.10.31"

    # -------------------------------------------------------------------------
    # API Keys
    # -------------------------------------------------------------------------
    openai_api_key: SecretStr
    anthropic_api_key: SecretStr | None = None
    google_api_key: SecretStr | None = None
    xai_api_key: SecretStr | None = None

    # -------------------------------------------------------------------------
    # Evolution API
    # -------------------------------------------------------------------------
    evolution_api_url: str
    evolution_api_key: SecretStr
    instance_id: str

    # -------------------------------------------------------------------------
    # LangSmith
    # -------------------------------------------------------------------------
    langsmith_tracing: bool = True
    langsmith_endpoint: str = "https://api.smith.langchain.com"
    langsmith_api_key: SecretStr | None = None
    langsmith_project: str = "v"

    # -------------------------------------------------------------------------
    # Agent Model
    # -------------------------------------------------------------------------
    agent_model: str = "gpt-5.2"
    agent_reasoning_effort: str = "medium"
    agent_verbosity: str = "medium"
    agent_summary: str = "detailed"
    model_service_tier: str = "priority"
    use_responses_api: bool = True
    store: str = "true"

    # -------------------------------------------------------------------------
    # Feature Flags
    # -------------------------------------------------------------------------
    raise_on_tool_error: bool = False

    # -------------------------------------------------------------------------
    # Timing
    # -------------------------------------------------------------------------
    debounce_delay_seconds: float = 2.0

    # -------------------------------------------------------------------------
    # Nested Configs
    # -------------------------------------------------------------------------
    http_timeout: HttpTimeoutConfig = HttpTimeoutConfig()
    transcribe_timeout: TranscribeTimeoutConfig = TranscribeTimeoutConfig()
    crypto: CryptoConfig = CryptoConfig()
    price_table: PriceTableConfig = PriceTableConfig()
    vision_model: VisionModelConfig = VisionModelConfig()
    agent_reservation: AgentReservationConfig = AgentReservationConfig()
    langgraph: LangGraphConfig = LangGraphConfig()
    server: ServerConfig = ServerConfig()
    whisper: WhisperConfig = WhisperConfig()

    # -------------------------------------------------------------------------
    # Validators
    # -------------------------------------------------------------------------
    @field_validator("evolution_api_url")
    @classmethod
    def normalize_url(cls, v: str) -> str:
        """Ensure URL ends with a trailing slash."""
        v = v.strip()
        return v if v.endswith("/") else v + "/"

    # -------------------------------------------------------------------------
    # Path Properties
    # -------------------------------------------------------------------------
    @property
    def base_dir(self) -> Path:
        """Get the base directory of the project."""
        # Navigate from app/config/settings.py to project root
        return Path(__file__).resolve().parent.parent.parent

    @property
    def data_dir(self) -> Path:
        """Get the data directory path."""
        return self.base_dir / "data"

    @property
    def db_path(self) -> Path:
        """Get the database file path."""
        return self.data_dir / "db" / "conversations.db"

    @property
    def template_dir(self) -> Path:
        """Get the templates directory path."""
        return self.base_dir / "assets" / "templates"

    # -------------------------------------------------------------------------
    # Data File Properties
    # -------------------------------------------------------------------------
    @property
    def iphone_prices_path(self) -> Path:
        """Get the iPhone prices JSON file path."""
        return self.data_dir / "iphone_prices_with_battery.json"

    @property
    def tradein_path(self) -> Path:
        """Get the trade-in JSON file path."""
        return self.data_dir / "tradein.json"

    @property
    def price_table_template_path(self) -> Path:
        """Get the price table template path."""
        return self.template_dir / "table_template.html"

    @property
    def reserva_template_path(self) -> Path:
        """Get the reservation template path."""
        return self.template_dir / "template_reserva.html"

    # -------------------------------------------------------------------------
    # Computed Properties
    # -------------------------------------------------------------------------
    @property
    def app_version(self) -> str:
        """Get the formatted app version string."""
        return (
            f"{self.app_name} {self.app_version_code} - "
            f"{self.agent_model.upper()}-{self.agent_reasoning_effort.upper()} - "
            f"verbosity: {self.agent_verbosity}"
        )


# =============================================================================
# SINGLETON ACCESSOR
# =============================================================================


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance (singleton pattern)."""
    return Settings()


# Create a module-level settings instance for convenient imports
settings = get_settings()
