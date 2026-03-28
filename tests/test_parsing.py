"""Unit tests for data parsing functions."""

import json
import pytest
from pathlib import Path
from main import (
    parse_mortality_data,
    parse_care_time_data,
    parse_treatment_data,
    parse_treatment_occurrence_data,
    parse_readmission_data,
    last_available_month,
    yearmonth_range,
    YearMonth,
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

    def test_parse_treatment_occurrence_data_basic(self):
        """Test treatment occurrence data parsing with mock data."""
        mock_response = {
            "DetailedTable": {
                "Rows": [
                    ["Hospital A", "221", "83", "68,4", "100"],
                    ["Hospital B", "116", "21", "27,9", "100"],
                ]
            }
        }

        result = parse_treatment_occurrence_data(mock_response, "invasive_vent")

        assert len(result) == 2
        assert result["Hospital A"]["invasive_vent_occurrences"] == 83
        assert result["Hospital A"]["invasive_vent_avg_duration"] == 68.4
        assert result["Hospital B"]["invasive_vent_occurrences"] == 21
        assert result["Hospital B"]["invasive_vent_avg_duration"] == 27.9

    def test_parse_treatment_occurrence_data_skips_sverige(self):
        """Test that Sverige (national summary) is skipped."""
        mock_response = {
            "DetailedTable": {
                "Rows": [
                    ["Sverige", "1000", "200", "50,0", "100"],
                    ["Hospital A", "221", "83", "68,4", "100"],
                ]
            }
        }

        result = parse_treatment_occurrence_data(mock_response, "crrt")

        assert len(result) == 1
        assert "Sverige" not in result


class TestDateCalculations:
    """Test date-related calculations."""

    @patch("main.date")
    def test_last_available_month(self, mock_date):
        """Test last_available_month accounts for data lag."""
        mock_date.today.return_value = date(2024, 3, 15)
        assert last_available_month() == YearMonth(2024, 2)

    @patch("main.date")
    def test_last_available_month_january(self, mock_date):
        """Test last_available_month wraps around year boundary."""
        mock_date.today.return_value = date(2024, 1, 15)
        assert last_available_month() == YearMonth(2023, 12)

    def test_yearmonth_range(self):
        """Test generating a range of YearMonths."""
        result = yearmonth_range(YearMonth(2024, 11), YearMonth(2025, 2))
        assert result == [
            YearMonth(2024, 11),
            YearMonth(2024, 12),
            YearMonth(2025, 1),
            YearMonth(2025, 2),
        ]

    def test_yearmonth_range_single(self):
        """Test range with same start and end."""
        result = yearmonth_range(YearMonth(2024, 3), YearMonth(2024, 3))
        assert result == [YearMonth(2024, 3)]

    def test_yearmonth_range_empty(self):
        """Test range where start > end returns empty."""
        result = yearmonth_range(YearMonth(2024, 5), YearMonth(2024, 3))
        assert result == []

    def test_yearmonth_ordering(self):
        """Test YearMonth comparison."""
        assert YearMonth(2024, 1) < YearMonth(2024, 2)
        assert YearMonth(2023, 12) < YearMonth(2024, 1)
        assert YearMonth(2024, 6) == YearMonth(2024, 6)

    def test_yearmonth_next(self):
        """Test YearMonth.next()."""
        assert YearMonth(2024, 3).next() == YearMonth(2024, 4)
        assert YearMonth(2024, 12).next() == YearMonth(2025, 1)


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
