"""Tests for agent/tools.py module."""

from unittest.mock import patch

import pytest

# We need to mock the JSON file loading before importing the tools
from tests.conftest import SAMPLE_IPHONE_PRICES, SAMPLE_TRADEIN_DATA


class TestQueryIphones:
    """Tests for query_iphones tool."""

    @patch("agent.tools.IPHONE_PRICES", SAMPLE_IPHONE_PRICES)
    def test_no_filter_returns_all(self):
        """Should return all items when no filters applied."""
        from agent.tools import query_iphones

        result = query_iphones.invoke({})
        assert len(result) == len(SAMPLE_IPHONE_PRICES)

    @patch("agent.tools.IPHONE_PRICES", SAMPLE_IPHONE_PRICES)
    def test_filter_by_model(self):
        """Should filter by model name."""
        from agent.tools import query_iphones

        result = query_iphones.invoke({"modelo": "14 Pro"})
        assert all("14 Pro" in item["model"] for item in result)
        assert len(result) == 3  # novo 128, seminovo 128, novo 256

    @patch("agent.tools.IPHONE_PRICES", SAMPLE_IPHONE_PRICES)
    def test_filter_by_model_case_insensitive(self):
        """Model filter should be case-insensitive."""
        from agent.tools import query_iphones

        result = query_iphones.invoke({"modelo": "14 pro"})
        assert all("14 Pro" in item["model"] for item in result)

    @patch("agent.tools.IPHONE_PRICES", SAMPLE_IPHONE_PRICES)
    def test_filter_by_storage(self):
        """Should filter by storage capacity."""
        from agent.tools import query_iphones

        result = query_iphones.invoke({"armazenamento": "128"})
        assert all(item["storage"] == 128 for item in result)

    @patch("agent.tools.IPHONE_PRICES", SAMPLE_IPHONE_PRICES)
    def test_filter_by_storage_with_gb_suffix(self):
        """Should handle storage with GB suffix."""
        from agent.tools import query_iphones

        result = query_iphones.invoke({"armazenamento": "256GB"})
        assert all(item["storage"] == 256 for item in result)

    @patch("agent.tools.IPHONE_PRICES", SAMPLE_IPHONE_PRICES)
    def test_filter_by_condition_novo(self):
        """Should filter by novo condition."""
        from agent.tools import query_iphones

        result = query_iphones.invoke({"estado": "novo"})
        assert all(item["condition"].lower() == "novo" for item in result)

    @patch("agent.tools.IPHONE_PRICES", SAMPLE_IPHONE_PRICES)
    def test_filter_by_condition_seminovo(self):
        """Should filter by seminovo condition."""
        from agent.tools import query_iphones

        result = query_iphones.invoke({"estado": "seminovo"})
        assert all(item["condition"].lower() == "seminovo" for item in result)

    @patch("agent.tools.IPHONE_PRICES", SAMPLE_IPHONE_PRICES)
    def test_sort_cheapest(self):
        """Should sort by cheapest first."""
        from agent.tools import query_iphones

        result = query_iphones.invoke({"ordenar": "mais_barato", "limite": 3})
        assert len(result) <= 3
        prices = [item["price"] for item in result]
        assert prices == sorted(prices)

    @patch("agent.tools.IPHONE_PRICES", SAMPLE_IPHONE_PRICES)
    def test_sort_most_expensive(self):
        """Should sort by most expensive first."""
        from agent.tools import query_iphones

        result = query_iphones.invoke({"ordenar": "mais_caro", "limite": 3})
        assert len(result) <= 3
        prices = [item["price"] for item in result]
        assert prices == sorted(prices, reverse=True)

    @patch("agent.tools.IPHONE_PRICES", SAMPLE_IPHONE_PRICES)
    def test_limit_results(self):
        """Should limit number of results."""
        from agent.tools import query_iphones

        result = query_iphones.invoke({"ordenar": "mais_barato", "limite": 2})
        assert len(result) == 2

    @patch("agent.tools.IPHONE_PRICES", SAMPLE_IPHONE_PRICES)
    def test_combined_filters(self):
        """Should apply multiple filters together."""
        from agent.tools import query_iphones

        result = query_iphones.invoke(
            {"modelo": "14 Pro", "armazenamento": "128", "estado": "novo"}
        )
        assert len(result) == 1
        assert result[0]["model"] == "14 Pro"
        assert result[0]["storage"] == 128
        assert result[0]["condition"] == "novo"

    @patch("agent.tools.IPHONE_PRICES", SAMPLE_IPHONE_PRICES)
    def test_result_includes_price_brl(self):
        """Results should include formatted price_brl."""
        from agent.tools import query_iphones

        result = query_iphones.invoke({"limite": 1, "ordenar": "mais_barato"})
        assert "price_brl" in result[0]
        assert "R$" in result[0]["price_brl"]

    @patch("agent.tools.IPHONE_PRICES", SAMPLE_IPHONE_PRICES)
    def test_result_includes_storage_label(self):
        """Results should include storage_label."""
        from agent.tools import query_iphones

        result = query_iphones.invoke({"modelo": "15 Pro Max"})
        assert len(result) > 0
        # 15 Pro Max has 1024GB (1TB)
        assert result[0]["storage_label"] == "1 TB"

    @patch("agent.tools.IPHONE_PRICES", SAMPLE_IPHONE_PRICES)
    def test_result_includes_battery(self):
        """Results should include battery health."""
        from agent.tools import query_iphones

        result = query_iphones.invoke({})
        for item in result:
            assert "battery" in item
            assert isinstance(item["battery"], int)

    @patch("agent.tools.IPHONE_PRICES", SAMPLE_IPHONE_PRICES)
    def test_no_matches_returns_empty(self):
        """Should return empty list when no matches."""
        from agent.tools import query_iphones

        result = query_iphones.invoke({"modelo": "nonexistent"})
        assert result == []

    @patch("agent.tools.IPHONE_PRICES", SAMPLE_IPHONE_PRICES)
    def test_tb_storage_filter(self):
        """Should handle TB storage filtering."""
        from agent.tools import query_iphones

        result = query_iphones.invoke({"armazenamento": "1TB"})
        assert len(result) >= 1
        assert all(item["storage"] == 1024 for item in result)


class TestCalcTradeinPrice:
    """Tests for calc_tradein_price tool."""

    @patch("agent.tools.TRADEIN_TABLE", SAMPLE_TRADEIN_DATA)
    def test_no_damage_base_price(self):
        """Should return base price with no damage."""
        from agent.tools import calc_tradein_price

        result = calc_tradein_price.invoke(
            {"iphone_model": "iPhone 11", "storage_gb": 64}
        )
        assert result == 1000  # Base price from SAMPLE_TRADEIN_DATA

    @patch("agent.tools.TRADEIN_TABLE", SAMPLE_TRADEIN_DATA)
    def test_with_low_wear_signs(self):
        """Should deduct for low wear signs."""
        from agent.tools import calc_tradein_price

        result = calc_tradein_price.invoke(
            {"iphone_model": "iPhone 11", "storage_gb": 64, "low_wear_signs": True}
        )
        # 1000 - 100 (low_wear_signs) = 900
        assert result == 900

    @patch("agent.tools.TRADEIN_TABLE", SAMPLE_TRADEIN_DATA)
    def test_with_mild_wear_signs(self):
        """Should deduct for mild wear signs."""
        from agent.tools import calc_tradein_price

        result = calc_tradein_price.invoke(
            {"iphone_model": "iPhone 11", "storage_gb": 64, "mild_wear_signs": True}
        )
        # 1000 - 250 (mild_wear_signs) = 750
        assert result == 750

    @patch("agent.tools.TRADEIN_TABLE", SAMPLE_TRADEIN_DATA)
    def test_mild_takes_priority_over_low(self):
        """When both wear signs are True, mild should take priority."""
        from agent.tools import calc_tradein_price

        result = calc_tradein_price.invoke(
            {
                "iphone_model": "iPhone 11",
                "storage_gb": 64,
                "low_wear_signs": True,
                "mild_wear_signs": True,
            }
        )
        # 1000 - 250 (mild takes priority) = 750
        assert result == 750

    @patch("agent.tools.TRADEIN_TABLE", SAMPLE_TRADEIN_DATA)
    def test_with_battery_under_85(self):
        """Should deduct for low battery."""
        from agent.tools import calc_tradein_price

        result = calc_tradein_price.invoke(
            {"iphone_model": "iPhone 11", "storage_gb": 64, "battery_under_85": True}
        )
        # 1000 - 100 (battery) = 900
        assert result == 900

    @patch("agent.tools.TRADEIN_TABLE", SAMPLE_TRADEIN_DATA)
    def test_with_screen_damage(self):
        """Should deduct for screen damage."""
        from agent.tools import calc_tradein_price

        result = calc_tradein_price.invoke(
            {"iphone_model": "iPhone 11", "storage_gb": 64, "screen": True}
        )
        # 1000 - 200 (screen) = 800
        assert result == 800

    @patch("agent.tools.TRADEIN_TABLE", SAMPLE_TRADEIN_DATA)
    def test_with_back_damage(self):
        """Should deduct for back damage."""
        from agent.tools import calc_tradein_price

        result = calc_tradein_price.invoke(
            {"iphone_model": "iPhone 11", "storage_gb": 64, "back": True}
        )
        # 1000 - 150 (back) = 850
        assert result == 850

    @patch("agent.tools.TRADEIN_TABLE", SAMPLE_TRADEIN_DATA)
    def test_with_face_id_issue(self):
        """Should deduct for Face ID issues."""
        from agent.tools import calc_tradein_price

        result = calc_tradein_price.invoke(
            {"iphone_model": "iPhone 11", "storage_gb": 64, "face_id": True}
        )
        # 1000 - 200 (face_id) = 800
        assert result == 800

    @patch("agent.tools.TRADEIN_TABLE", SAMPLE_TRADEIN_DATA)
    def test_with_charge_dock_issue(self):
        """Should deduct for charge dock issues."""
        from agent.tools import calc_tradein_price

        result = calc_tradein_price.invoke(
            {"iphone_model": "iPhone 11", "storage_gb": 64, "charge_dock": True}
        )
        # 1000 - 150 (charge_dock) = 850
        assert result == 850

    @patch("agent.tools.TRADEIN_TABLE", SAMPLE_TRADEIN_DATA)
    def test_with_camera_issue(self):
        """Should deduct for camera issues."""
        from agent.tools import calc_tradein_price

        result = calc_tradein_price.invoke(
            {"iphone_model": "iPhone 11", "storage_gb": 64, "camera": True}
        )
        # 1000 - 300 (camera) = 700
        assert result == 700

    @patch("agent.tools.TRADEIN_TABLE", SAMPLE_TRADEIN_DATA)
    def test_multiple_deductions(self):
        """Should apply multiple deductions."""
        from agent.tools import calc_tradein_price

        result = calc_tradein_price.invoke(
            {
                "iphone_model": "iPhone 11",
                "storage_gb": 64,
                "battery_under_85": True,
                "screen": True,
                "back": True,
            }
        )
        # 1000 - 100 (battery) - 200 (screen) - 150 (back) = 550
        assert result == 550

    @patch("agent.tools.TRADEIN_TABLE", SAMPLE_TRADEIN_DATA)
    def test_minimum_zero(self):
        """Price should never go below 0."""
        from agent.tools import calc_tradein_price

        # Apply all possible deductions
        result = calc_tradein_price.invoke(
            {
                "iphone_model": "iPhone 11",
                "storage_gb": 64,
                "mild_wear_signs": True,  # 250
                "battery_under_85": True,  # 100
                "screen": True,  # 200
                "back": True,  # 150
                "face_id": True,  # 200
                "charge_dock": True,  # 150
                "camera": True,  # 300
            }
        )
        # Total deductions: 1350, base: 1000
        # Should be max(1000 - 1350, 0) = 0
        assert result == 0

    @patch("agent.tools.TRADEIN_TABLE", SAMPLE_TRADEIN_DATA)
    def test_invalid_model_raises(self):
        """Should raise ValueError for invalid model."""
        from agent.tools import calc_tradein_price

        with pytest.raises(ValueError, match="não encontrado"):
            calc_tradein_price.invoke({"iphone_model": "iPhone 99", "storage_gb": 64})

    @patch("agent.tools.TRADEIN_TABLE", SAMPLE_TRADEIN_DATA)
    def test_invalid_storage_raises(self):
        """Should raise ValueError for invalid storage."""
        from agent.tools import calc_tradein_price

        with pytest.raises(ValueError, match="não encontrado"):
            calc_tradein_price.invoke({"iphone_model": "iPhone 11", "storage_gb": 512})

    @patch("agent.tools.TRADEIN_TABLE", SAMPLE_TRADEIN_DATA)
    def test_different_storage_different_price(self):
        """Different storage should have different base prices."""
        from agent.tools import calc_tradein_price

        result_64 = calc_tradein_price.invoke(
            {"iphone_model": "iPhone 11", "storage_gb": 64}
        )
        result_128 = calc_tradein_price.invoke(
            {"iphone_model": "iPhone 11", "storage_gb": 128}
        )
        assert result_64 == 1000
        assert result_128 == 1200


class TestBuildPriceTableText:
    """Tests for build_price_table_text function."""

    def test_returns_string(self):
        """Should return a string."""
        from agent.tools import build_price_table_text

        result = build_price_table_text.invoke({"value": "1000"})
        assert isinstance(result, str)

    def test_contains_value(self):
        """Should contain the value in output."""
        from agent.tools import build_price_table_text

        result = build_price_table_text.invoke({"value": "2500"})
        assert "2.500" in result or "2500" in result

    def test_contains_table_structure(self):
        """Should contain markdown table structure."""
        from agent.tools import build_price_table_text

        result = build_price_table_text.invoke({"value": "3000"})
        assert "|" in result  # Markdown table delimiter

    def test_accepts_comma_decimal(self):
        """Should accept Brazilian decimal format."""
        from agent.tools import build_price_table_text

        result = build_price_table_text.invoke({"value": "3500,00"})
        assert "3.500" in result or "3500" in result
