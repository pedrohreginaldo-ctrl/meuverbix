"""Tests for config module."""

from app.config import (
    MESES,
    PROMOS,
    TIMEZONE,
    VALID_DDD9,
    CryptoConfig,
    HttpTimeoutConfig,
    PixConfig,
    PriceTableConfig,
)


class TestConstants:
    """Tests for config constants."""

    def test_timezone_is_campo_grande(self):
        """Timezone should be America/Campo_Grande."""
        assert str(TIMEZONE) == "America/Campo_Grande"

    def test_meses_has_12_months(self):
        """MESES should have 12 months."""
        assert len(MESES) == 12

    def test_meses_first_is_janeiro(self):
        """First month should be janeiro."""
        assert MESES[0] == "janeiro"

    def test_meses_last_is_dezembro(self):
        """Last month should be dezembro."""
        assert MESES[11] == "dezembro"

    def test_promos_has_12_months(self):
        """PROMOS should have entries for all 12 months."""
        assert len(PROMOS) == 12
        for month in range(1, 13):
            assert month in PROMOS

    def test_promos_each_has_two_values(self):
        """Each PROMOS entry should be a tuple of 2 strings."""
        for month, promos in PROMOS.items():
            assert isinstance(promos, tuple)
            assert len(promos) == 2
            assert isinstance(promos[0], str)
            assert isinstance(promos[1], str)

    def test_valid_ddd9_not_empty(self):
        """VALID_DDD9 should not be empty."""
        assert len(VALID_DDD9) > 0

    def test_valid_ddd9_contains_expected_ddds(self):
        """VALID_DDD9 should contain expected DDDs (with 9)."""
        # São Paulo area codes
        assert 119 in VALID_DDD9
        # Rio de Janeiro
        assert 219 in VALID_DDD9
        # Mato Grosso do Sul (where AppleCell is)
        assert 679 in VALID_DDD9


class TestHttpTimeoutConfig:
    """Tests for HttpTimeoutConfig."""

    def test_default_values(self):
        """Default values should be set."""
        config = HttpTimeoutConfig()
        assert config.connect == 20.0
        assert config.read == 40.0
        assert config.write == 40.0
        assert config.total == 90.0
        assert config.max_retries == 2

    def test_custom_values(self):
        """Custom values should override defaults."""
        config = HttpTimeoutConfig(connect=5.0, total=30.0)
        assert config.connect == 5.0
        assert config.total == 30.0


class TestCryptoConfig:
    """Tests for CryptoConfig."""

    def test_default_values(self):
        """Default WhatsApp crypto values."""
        config = CryptoConfig()
        assert config.aes_iv_length == 16
        assert config.aes_key_length == 32
        assert config.mac_key_length == 32
        assert config.hmac_length == 10

    def test_computed_hkdf_output_length(self):
        """HKDF output length should be sum of component lengths."""
        config = CryptoConfig()
        expected = config.aes_iv_length + config.aes_key_length + config.mac_key_length
        assert config.hkdf_output_length == expected
        assert config.hkdf_output_length == 80


class TestPriceTableConfig:
    """Tests for PriceTableConfig."""

    def test_default_machine_rates(self):
        """Default machine rates should be populated."""
        config = PriceTableConfig()
        assert len(config.machine_rates) > 0
        assert 1 in config.machine_rates
        assert 12 in config.machine_rates

    def test_machine_rates_values_are_strings(self):
        """Machine rate values should be strings (Brazilian format)."""
        config = PriceTableConfig()
        for installment, rate in config.machine_rates.items():
            assert isinstance(rate, str)

    def test_default_viewport_width(self):
        """Default viewport width for screenshots."""
        config = PriceTableConfig()
        assert config.viewport_width == 720

    def test_default_device_scale_factor(self):
        """Default device scale factor for screenshots."""
        config = PriceTableConfig()
        assert config.device_scale_factor == 2.0


class TestPixConfig:
    """Tests for PixConfig."""

    def test_default_values(self):
        """Default PIX config values."""
        config = PixConfig()
        assert config.chave == "06032981177"
        assert config.nome == "APPLECELL_DOURADOS"
        assert config.cidade == "DOURADOS"


class TestSettings:
    """Tests for Settings class."""

    def test_settings_loads(self):
        """Settings should load from environment."""
        from app.config import settings

        assert settings is not None

    def test_settings_has_required_fields(self):
        """Settings should have required API keys."""
        from app.config import settings

        assert settings.openai_api_key is not None
        assert settings.evolution_api_url is not None
        assert settings.evolution_api_key is not None
        assert settings.instance_id is not None

    def test_evolution_url_has_trailing_slash(self):
        """Evolution API URL should have trailing slash."""
        from app.config import settings

        assert settings.evolution_api_url.endswith("/")

    def test_base_dir_is_path(self):
        """base_dir should return a Path."""
        from pathlib import Path

        from app.config import settings

        assert isinstance(settings.base_dir, Path)
        assert settings.base_dir.exists()

    def test_data_dir_is_path(self):
        """data_dir should return a Path."""
        from pathlib import Path

        from app.config import settings

        assert isinstance(settings.data_dir, Path)

    def test_db_path_is_path(self):
        """db_path should return a Path."""
        from pathlib import Path

        from app.config import settings

        assert isinstance(settings.db_path, Path)
        assert str(settings.db_path).endswith(".db")

    def test_iphone_prices_path(self):
        """iphone_prices_path should point to JSON file."""
        from app.config import settings

        path = settings.iphone_prices_path
        assert str(path).endswith(".json")

    def test_tradein_path(self):
        """tradein_path should point to JSON file."""
        from app.config import settings

        path = settings.tradein_path
        assert str(path).endswith(".json")

    def test_nested_configs_are_accessible(self):
        """Nested configs should be accessible."""
        from app.config import settings

        assert settings.http_timeout is not None
        assert settings.crypto is not None
        assert settings.price_table is not None
        assert settings.vision_model is not None
        assert settings.langgraph is not None

    def test_app_version_format(self):
        """App version should be formatted string."""
        from app.config import settings

        version = settings.app_version
        assert isinstance(version, str)
        assert settings.app_name in version
