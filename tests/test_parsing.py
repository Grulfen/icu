"""Unit tests for data parsing functions."""

import json
import pytest
from pathlib import Path
from main import (
    parse_mortality_data,
    parse_care_time_data,
    parse_treatment_data,
    parse_readmission_data,
    calculate_missing_months,
    validate_month_not_future,
)
from datetime import date
from unittest.mock import patch


@pytest.fixture
def fixtures_dir():
    """Return path to test fixtures directory."""
    return Path(__file__).parent / "fixtures"


@pytest.fixture
def mortality_response(fixtures_dir):
    """Load real mortality API response."""
    with open(fixtures_dir / "mortality_response.json") as f:
        return json.load(f)


@pytest.fixture
def care_time_response(fixtures_dir):
    """Load real care time API response."""
    with open(fixtures_dir / "care_time_response.json") as f:
        return json.load(f)


class TestMortalityDataParsing:
    """Test mortality data parsing."""

    def test_parse_mortality_data_with_real_response(self, mortality_response):
        """Test parsing with real API response."""
        result = parse_mortality_data(mortality_response)

        # Check that we got data
        assert isinstance(result, dict)
        assert len(result) > 0

        # Check structure of first hospital
        first_hospital = next(iter(result.values()))
        assert "mortality_30day_pct" in first_hospital
        assert "mortality_30day_count" in first_hospital

        # Check data types
        assert isinstance(first_hospital["mortality_30day_pct"], float)
        assert isinstance(first_hospital["mortality_30day_count"], int)

    def test_parse_mortality_data_empty_response(self):
        """Test parsing with empty response."""
        empty_response = {"DetailedTable": {"Columns": [], "Rows": []}}
        result = parse_mortality_data(empty_response)
        assert result == {}

    def test_parse_mortality_data_missing_detailedtable(self):
        """Test parsing when DetailedTable is missing."""
        invalid_response = {"SomeOtherKey": "value"}
        result = parse_mortality_data(invalid_response)
        assert result == {}


class TestCareTimeDataParsing:
    """Test care time data parsing."""

    def test_parse_care_time_data_with_real_response(self, care_time_response):
        """Test parsing with real API response."""
        result = parse_care_time_data(care_time_response)

        # Check that we got data
        assert isinstance(result, dict)
        assert len(result) > 0

        # Check structure of first hospital
        first_hospital = next(iter(result.values()))
        expected_keys = [
            "total_admissions",
            "icu_total_care_days",
            "icu_avg_days",
            "icu_sd_days",
            "icu_median_days",
            "icu_p25_days",
            "icu_p75_days",
            "icu_max_days",
        ]
        for key in expected_keys:
            assert key in first_hospital

        # Check data types
        assert isinstance(first_hospital["total_admissions"], int)
        assert isinstance(first_hospital["icu_avg_days"], float)


class TestTreatmentDataParsing:
    """Test treatment data parsing."""

    def test_parse_treatment_data_basic(self):
        """Test treatment data parsing with mock data."""
        mock_response = {
            "DetailedTable": {
                "Rows": [
                    ["Hospital A", "50", "25", "150.5"],
                    ["Hospital B", "30", "15", "75.2"],
                ]
            }
        }

        result = parse_treatment_data(mock_response, "invasive_vent")

        assert len(result) == 2
        assert result["Hospital A"]["invasive_vent_with_treatment"] == 25
        assert result["Hospital A"]["invasive_vent_total_duration"] == 150.5
        assert result["Hospital B"]["invasive_vent_with_treatment"] == 15
        assert result["Hospital B"]["invasive_vent_total_duration"] == 75.2


class TestDateCalculations:
    """Test date-related calculations."""

    @patch("main.date")
    def test_collect_all_data_skips_future_months(self, mock_date):
        """Test that collect_all_data skips future months."""
        from main import collect_all_data

        # Mock current date to March 2024
        mock_date.today.return_value = date(2024, 3, 15)

        # Mock fetch_month_data to track which months are called
        with patch("main.fetch_month_data") as mock_fetch:
            mock_fetch.return_value = {"Hospital A": {"mortality_30day_pct": 10.0}}

            # Test with future year
            collect_all_data(2026)

            # Should only call fetch_month_data for valid months (accounting for data lag)
            # In March 2024, no months of 2026 should be valid
            assert mock_fetch.call_count == 0

    @patch("main.date")
    def test_collect_all_data_partial_year(self, mock_date):
        """Test that collect_all_data works correctly for partial years."""
        from main import collect_all_data

        # Mock current date to March 2024
        mock_date.today.return_value = date(2024, 3, 15)

        # Mock fetch_month_data to track which months are called
        with patch("main.fetch_month_data") as mock_fetch:
            mock_fetch.return_value = {"Hospital A": {"mortality_30day_pct": 10.0}}

            # Test with current year - should only fetch Jan and Feb (March is current month, accounting for lag)
            collect_all_data(2024)

            # Should call fetch_month_data for 2 valid months (Jan, Feb)
            assert mock_fetch.call_count == 2

    @patch("main.date")
    def test_calculate_missing_months_basic(self, mock_date):
        """Test basic missing months calculation."""
        mock_date.today.return_value = date(2024, 3, 15)

        # Test with latest date in January
        latest_date = (2024, 1)
        result = calculate_missing_months(latest_date, None, "test.csv")

        # Should return February (March is current month, accounting for lag)
        assert result == [(2024, 2)]

    @patch("main.date")
    def test_calculate_missing_months_no_existing_data(self, mock_date):
        """Test missing months when no existing data."""
        mock_date.today.return_value = date(2024, 3, 15)

        result = calculate_missing_months(None, None, "test.csv")

        # Should return January and February
        assert result == [(2024, 1), (2024, 2)]

    @patch("main.date")
    def test_validate_month_not_future(self, mock_date):
        """Test month validation against current date."""
        mock_date.today.return_value = date(2024, 3, 15)

        # Past months should be valid
        assert validate_month_not_future(2024, 1)
        assert validate_month_not_future(2024, 2)
        assert validate_month_not_future(2023, 12)

        # Current and future months should be invalid (due to data lag)
        assert not validate_month_not_future(2024, 3)
        assert not validate_month_not_future(2024, 4)
        assert not validate_month_not_future(2025, 1)


class TestReadmissionDataParsing:
    """Test readmission data parsing."""

    def test_parse_readmission_data_basic(self):
        """Test readmission data parsing with mock data."""
        mock_response = {
            "DetailedTable": {
                "Rows": [
                    ["Hospital A", "5.2", "12", "230"],
                    ["Hospital B", "3.8", "8", "210"],
                ]
            }
        }

        result = parse_readmission_data(mock_response)

        assert len(result) == 2
        assert result["Hospital A"]["readmission_72h_pct"] == 5.2
        assert result["Hospital A"]["readmission_72h_count"] == 12
        assert result["Hospital A"]["readmission_72h_index_admissions"] == 230
