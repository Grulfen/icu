"""Integration tests with temporary files."""

import json
import csv
import pytest
import responses
from pathlib import Path
from main import (
    export_to_csv,
    read_existing_csv,
    append_to_csv,
    collect_specific_months_data,
    get_existing_months_for_year,
    YearMonth,
)


@pytest.fixture
def sample_data():
    """Sample data for testing CSV operations."""
    return [
        {
            "hospital": "Test Hospital A",
            "year": 2024,
            "month": 1,
            "mortality_30day_pct": 12.5,
            "mortality_30day_count": 25,
            "total_admissions": 200,
            "icu_total_care_days": 640.0,
            "icu_avg_days": 3.2,
            "icu_sd_days": 2.1,
            "icu_median_days": 2.8,
            "icu_p25_days": 1.5,
            "icu_p75_days": 4.2,
            "icu_max_days": 15.3,
            "invasive_vent_with_treatment": 45,
            "invasive_vent_total_duration": 180.5,
            "noninvasive_vent_with_treatment": 30,
            "noninvasive_vent_total_duration": 120.0,
            "crrt_with_treatment": 15,
            "crrt_total_duration": 75.5,
            "readmission_72h_pct": 4.2,
            "readmission_72h_count": 8,
            "readmission_72h_index_admissions": 190,
        },
        {
            "hospital": "Test Hospital B",
            "year": 2024,
            "month": 1,
            "mortality_30day_pct": 8.7,
            "mortality_30day_count": 18,
            "total_admissions": 180,
            "icu_total_care_days": 504.0,
            "icu_avg_days": 2.8,
            "icu_sd_days": 1.9,
            "icu_median_days": 2.5,
            "icu_p25_days": 1.2,
            "icu_p75_days": 3.8,
            "icu_max_days": 12.1,
            "invasive_vent_with_treatment": 38,
            "invasive_vent_total_duration": 152.3,
            "noninvasive_vent_with_treatment": 25,
            "noninvasive_vent_total_duration": 95.0,
            "crrt_with_treatment": 12,
            "crrt_total_duration": 60.2,
            "readmission_72h_pct": 3.8,
            "readmission_72h_count": 7,
            "readmission_72h_index_admissions": 175,
        },
    ]


class TestCSVOperations:
    """Test CSV file operations with temporary files."""

    def test_export_to_csv_creates_valid_file(self, tmp_path, sample_data):
        """Test that export_to_csv creates a valid CSV file."""
        output_file = tmp_path / "test_export.csv"

        export_to_csv(sample_data, str(output_file))

        # Check file exists
        assert output_file.exists()

        # Read and verify content
        with open(output_file, newline="", encoding="utf-8") as csvfile:
            reader = csv.DictReader(csvfile)
            rows = list(reader)

        assert len(rows) == 2
        assert rows[0]["hospital"] == "Test Hospital A"
        assert rows[0]["mortality_30day_pct"] == "12.5"
        assert rows[1]["hospital"] == "Test Hospital B"
        assert rows[1]["mortality_30day_pct"] == "8.7"

    def test_export_to_csv_has_correct_headers(self, tmp_path, sample_data):
        """Test that CSV has all expected headers."""
        output_file = tmp_path / "test_headers.csv"

        export_to_csv(sample_data, str(output_file))

        with open(output_file, newline="", encoding="utf-8") as csvfile:
            reader = csv.reader(csvfile)
            headers = next(reader)

        expected_headers = [
            "hospital",
            "year",
            "month",
            "mortality_30day_pct",
            "mortality_30day_count",
            "total_admissions",
            "icu_total_care_days",
            "icu_avg_days",
            "icu_sd_days",
            "icu_median_days",
            "icu_p25_days",
            "icu_p75_days",
            "icu_max_days",
            "invasive_vent_with_treatment",
            "invasive_vent_total_duration",
            "noninvasive_vent_with_treatment",
            "noninvasive_vent_total_duration",
            "crrt_with_treatment",
            "crrt_total_duration",
            "readmission_72h_pct",
            "readmission_72h_count",
            "readmission_72h_index_admissions",
        ]

        for header in expected_headers:
            assert header in headers

    def test_read_existing_csv_returns_latest_date(self, tmp_path):
        """Test reading existing CSV returns latest year/month."""
        csv_file = tmp_path / "test_read.csv"

        # Create CSV with test data
        with open(csv_file, "w", newline="", encoding="utf-8") as csvfile:
            writer = csv.writer(csvfile)
            writer.writerow(["hospital", "year", "month"])
            writer.writerow(["Hospital A", "2024", "1"])
            writer.writerow(["Hospital B", "2024", "1"])
            writer.writerow(["Hospital A", "2024", "2"])
            writer.writerow(["Hospital B", "2024", "2"])

        result = read_existing_csv(str(csv_file))
        assert result == YearMonth(2024, 2)

    def test_read_existing_csv_nonexistent_file(self, tmp_path):
        """Test reading non-existent CSV returns None."""
        nonexistent_file = tmp_path / "does_not_exist.csv"
        result = read_existing_csv(str(nonexistent_file))
        assert result is None

    def test_append_to_csv_adds_new_data(self, tmp_path, sample_data):
        """Test appending data to existing CSV."""
        csv_file = tmp_path / "test_append.csv"

        # Create initial CSV
        export_to_csv([sample_data[0]], str(csv_file))

        # Append more data
        append_to_csv(str(csv_file), [sample_data[1]])

        # Read and verify
        with open(csv_file, newline="", encoding="utf-8") as csvfile:
            reader = csv.DictReader(csvfile)
            rows = list(reader)

        assert len(rows) == 2
        assert rows[0]["hospital"] == "Test Hospital A"
        assert rows[1]["hospital"] == "Test Hospital B"

    def test_get_existing_months_for_year(self, tmp_path):
        """Test getting existing months for a specific year."""
        csv_file = tmp_path / "test_months.csv"

        # Create CSV with mixed year data
        with open(csv_file, "w", newline="", encoding="utf-8") as csvfile:
            writer = csv.writer(csvfile)
            writer.writerow(["hospital", "year", "month"])
            writer.writerow(["Hospital A", "2023", "12"])
            writer.writerow(["Hospital A", "2024", "1"])
            writer.writerow(["Hospital A", "2024", "3"])
            writer.writerow(["Hospital A", "2024", "5"])
            writer.writerow(["Hospital A", "2025", "1"])

        result = get_existing_months_for_year(str(csv_file), 2024)
        assert result == {1, 3, 5}

        result_2023 = get_existing_months_for_year(str(csv_file), 2023)
        assert result_2023 == {12}


class TestAPIIntegration:
    """Test API integration with mocked responses."""

    @responses.activate
    def test_collect_specific_months_data_integration(self, tmp_path):
        """Test full data collection workflow with mocked API."""
        fixtures_dir = Path(__file__).parent / "fixtures"

        # Load real API responses
        with open(fixtures_dir / "mortality_response.json") as f:
            mortality_data = json.load(f)
        with open(fixtures_dir / "care_time_response.json") as f:
            care_time_data = json.load(f)

        # Mock all API endpoints
        api_url = "https://portal.icuregswe.org/utdata/api/reports/generateHighChart"

        # Mock all endpoints - simplified approach
        treatment_response = {
            "DetailedTable": {"Rows": [["Hospital A", "50", "25", "150.5"]]}
        }

        readmission_response = {
            "DetailedTable": {"Rows": [["Hospital A", "5.2", "12", "230"]]}
        }

        # Add multiple responses in order they'll be called
        responses.add(
            responses.POST, api_url, json=mortality_data
        )  # mort_mortalitet-30
        responses.add(responses.POST, api_url, json=care_time_data)  # prod_vardtid-sum
        responses.add(responses.POST, api_url, json=treatment_response)  # atgA05-4
        responses.add(responses.POST, api_url, json=treatment_response)  # atgA07-4
        responses.add(responses.POST, api_url, json=treatment_response)  # atgD012-5
        responses.add(
            responses.POST, api_url, json=readmission_response
        )  # kompl_aterin-index

        # Test data collection
        result = collect_specific_months_data([YearMonth(2024, 1)])

        # Verify we got data
        assert len(result) > 0

        # Test export to file
        output_file = tmp_path / "integration_test.csv"
        export_to_csv(result, str(output_file))

        # Verify file was created and has content
        assert output_file.exists()

        with open(output_file, newline="", encoding="utf-8") as csvfile:
            reader = csv.DictReader(csvfile)
            rows = list(reader)

        assert len(rows) > 0

        # Check that all expected columns are present
        first_row = rows[0]
        assert "mortality_30day_pct" in first_row
        assert "icu_avg_days" in first_row
        assert "invasive_vent_with_treatment" in first_row
