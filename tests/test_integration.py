"""Integration tests with temporary files."""

import json
import csv
import pytest
import responses
from pathlib import Path
from unittest.mock import patch, Mock
from main import (
    export_to_csv,
    last_month_in_file,
    append_to_csv,
    collect_specific_months_data,
    determine_months_to_fetch,
    get_existing_yearmonths,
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
            "invasive_vent_occurrences": 52,
            "invasive_vent_avg_duration": 68.4,
            "noninvasive_vent_occurrences": 35,
            "noninvasive_vent_avg_duration": 24.0,
            "crrt_occurrences": 18,
            "crrt_avg_duration": 75.1,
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
            "invasive_vent_occurrences": 44,
            "invasive_vent_avg_duration": 56.0,
            "noninvasive_vent_occurrences": 28,
            "noninvasive_vent_avg_duration": 20.5,
            "crrt_occurrences": 14,
            "crrt_avg_duration": 62.3,
            "readmission_72h_pct": 3.8,
            "readmission_72h_count": 7,
            "readmission_72h_index_admissions": 175,
        },
    ]


@pytest.fixture
def data_with_empty_month():
    """Empty data for testing refetching data."""
    return [
        {
            "hospital": "Test Hospital A",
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
            "invasive_vent_occurrences": 44,
            "invasive_vent_avg_duration": 56.0,
            "noninvasive_vent_occurrences": 28,
            "noninvasive_vent_avg_duration": 20.5,
            "crrt_occurrences": 14,
            "crrt_avg_duration": 62.3,
            "readmission_72h_pct": 3.8,
            "readmission_72h_count": 7,
            "readmission_72h_index_admissions": 175,
        },
        {
            "hospital": "Test Hospital A",
            "year": 2024,
            "month": 2,
            "mortality_30day_pct": 0,
            "mortality_30day_count": 0,
            "total_admissions": 0,
            "icu_total_care_days": 0,
            "icu_avg_days": 0,
            "icu_sd_days": 0,
            "icu_median_days": 0,
            "icu_p25_days": 0,
            "icu_p75_days": 0,
            "icu_max_days": 0,
            "invasive_vent_with_treatment": 0,
            "invasive_vent_total_duration": 0,
            "noninvasive_vent_with_treatment": 0,
            "noninvasive_vent_total_duration": 0,
            "crrt_with_treatment": 0,
            "crrt_total_duration": 0,
            "invasive_vent_occurrences": 0,
            "invasive_vent_avg_duration": 0,
            "noninvasive_vent_occurrences": 0,
            "noninvasive_vent_avg_duration": 0,
            "crrt_occurrences": 0,
            "crrt_avg_duration": 0,
            "readmission_72h_pct": 0,
            "readmission_72h_count": 0,
            "readmission_72h_index_admissions": 0,
        },
    ]


class TestCSVOperations:
    """Test CSV file operations with temporary files."""

    def test_export_to_csv_creates_valid_file(self, tmp_path, sample_data):
        """Test that export_to_csv creates a valid CSV file."""
        output_file = tmp_path / "test_export.csv"

        export_to_csv(sample_data, output_file)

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

        export_to_csv(sample_data, output_file)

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
            "invasive_vent_occurrences",
            "invasive_vent_avg_duration",
            "noninvasive_vent_occurrences",
            "noninvasive_vent_avg_duration",
            "crrt_occurrences",
            "crrt_avg_duration",
            "readmission_72h_pct",
            "readmission_72h_count",
            "readmission_72h_index_admissions",
        ]

        for header in expected_headers:
            assert header in headers

    def test_last_month_in_file_returns_latest_date(self, tmp_path):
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

        result = last_month_in_file(csv_file)
        assert result == YearMonth(2024, 2)

    def test_last_month_in_file_nonexistent_file(self, tmp_path):
        """Test reading non-existent CSV returns None."""
        nonexistent_file = tmp_path / "does_not_exist.csv"
        result = last_month_in_file(nonexistent_file)
        assert result is None

    def test_append_to_csv_adds_new_data(self, tmp_path, sample_data):
        """Test appending data to existing CSV."""
        csv_file = tmp_path / "test_append.csv"

        # Create initial CSV
        export_to_csv([sample_data[0]], csv_file)

        # Append more data
        append_to_csv(csv_file, [sample_data[1]])

        # Read and verify
        with open(csv_file, newline="", encoding="utf-8") as csvfile:
            reader = csv.DictReader(csvfile)
            rows = list(reader)

        assert len(rows) == 2
        assert rows[0]["hospital"] == "Test Hospital A"
        assert rows[1]["hospital"] == "Test Hospital B"

    def test_get_existing_yearmonths(self, tmp_path):
        """Test getting existing year-months from CSV."""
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

        result = get_existing_yearmonths(csv_file)
        assert result == {
            YearMonth(2023, 12),
            YearMonth(2024, 1),
            YearMonth(2024, 3),
            YearMonth(2024, 5),
            YearMonth(2025, 1),
        }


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

        treatment_4_response = {
            "DetailedTable": {
                "Columns": [
                    "Avdelning",
                    "Antal vårdtillfällen",
                    "Antal vtf. med åtg.",
                    "Total duration åtg.",
                ],
                "Rows": [["Hospital A", "50", "25", "150.5"]],
            }
        }
        treatment_5_response = {
            "DetailedTable": {
                "Columns": [
                    "Avdelning",
                    "Antal vårdtillfällen",
                    "Antal förekomster av åtg.",
                    "Medelduration åtg.",
                ],
                "Rows": [["Hospital A", "50", "30", "68,4"]],
            }
        }
        readmission_response = {
            "DetailedTable": {
                "Columns": [
                    "Avdelning",
                    "Andel Åter-in i %",
                    "Antal Åter-in",
                    "Antal indexvtf",
                ],
                "Rows": [["Hospital A", "5.2", "12", "230"]],
            }
        }

        responses.add(
            responses.POST, api_url, json=mortality_data
        )  # mort_mortalitet-30
        responses.add(responses.POST, api_url, json=care_time_data)  # prod_vardtid-sum
        responses.add(responses.POST, api_url, json=treatment_4_response)  # atgA05-4
        responses.add(responses.POST, api_url, json=treatment_5_response)  # atgA05-5
        responses.add(responses.POST, api_url, json=treatment_4_response)  # atgA07-4
        responses.add(responses.POST, api_url, json=treatment_5_response)  # atgA07-5
        responses.add(responses.POST, api_url, json=treatment_4_response)  # atgD012-4
        responses.add(responses.POST, api_url, json=treatment_5_response)  # atgD012-5
        responses.add(
            responses.POST, api_url, json=readmission_response
        )  # kompl_aterin-index

        # Test data collection
        result = collect_specific_months_data([YearMonth(2024, 1)])

        # Verify we got data
        assert len(result) > 0

        # Test export to file
        output_file = tmp_path / "integration_test.csv"
        export_to_csv(result, output_file)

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


class TestDetermineMonthsToFetchOverwrite:
    def test_entire_year(self):
        with patch("main.date") as mock_date:
            mock_date.today.return_value = Mock()
            mock_date.today.return_value.year = 2025
            mock_date.today.return_value.month = 3
            result = determine_months_to_fetch(
                from_month=YearMonth(2024, 1),
                to_month=YearMonth(2024, 12),
                overwrite=True,
                output=Path(),
            )

        assert result == [YearMonth(2024, m) for m in range(1, 13)]

    def test_one_month(self):
        with patch("main.date") as mock_date:
            mock_date.today.return_value = Mock()
            mock_date.today.return_value.year = 2025
            mock_date.today.return_value.month = 3
            result = determine_months_to_fetch(
                from_month=YearMonth(2024, 2),
                to_month=YearMonth(2024, 2),
                overwrite=True,
                output=Path(),
            )

        assert result == [YearMonth(2024, 2)]

    def test_skip_months_in_future(self):
        with patch("main.date") as mock_date:
            mock_date.today.return_value = Mock()
            mock_date.today.return_value.year = 2025
            mock_date.today.return_value.month = 3
            result = determine_months_to_fetch(
                from_month=YearMonth(2025, 1),
                to_month=YearMonth(2025, 12),
                overwrite=True,
                output=Path(),
            )

        assert result == [YearMonth(2025, 1), YearMonth(2025, 2)]

    def test_skip_all_months_in_future(self):
        with patch("main.date") as mock_date:
            mock_date.today.return_value = Mock()
            mock_date.today.return_value.year = 2024
            mock_date.today.return_value.month = 3
            result = determine_months_to_fetch(
                from_month=YearMonth(2025, 1),
                to_month=YearMonth(2025, 12),
                overwrite=True,
                output=Path(),
            )
        assert result == []


class TestDetermineMonthsToFetchNoFile:

    def test_defaults_to_current_year(self, tmp_path: Path):
        nonexisting_file = tmp_path / "bla.csv"
        with patch("main.date") as mock_date:
            mock_date.today.return_value = Mock()
            mock_date.today.return_value.year = 2025
            mock_date.today.return_value.month = 3
            result = determine_months_to_fetch(
                from_month=None,
                to_month=None,
                overwrite=False,
                output=nonexisting_file,
            )

        assert result == [YearMonth(2025, 1), YearMonth(2025, 2)]

    def test_from_to_range(self, tmp_path):
        nonexisting_file = tmp_path / "bla.csv"
        with patch("main.date") as mock_date:
            mock_date.today.return_value = Mock()
            mock_date.today.return_value.year = 2025
            mock_date.today.return_value.month = 3
            result = determine_months_to_fetch(
                from_month=YearMonth(2024, 10),
                to_month=YearMonth(2025, 2),
                overwrite=False,
                output=nonexisting_file,
            )

        assert result == [
            YearMonth(2024, 10),
            YearMonth(2024, 11),
            YearMonth(2024, 12),
            YearMonth(2025, 1),
            YearMonth(2025, 2),
        ]

    def test_skip_future(self, tmp_path: Path):
        nonexisting_file = tmp_path / "bla.csv"
        with patch("main.date") as mock_date:
            mock_date.today.return_value = Mock()
            mock_date.today.return_value.year = 2025
            mock_date.today.return_value.month = 3
            result = determine_months_to_fetch(
                from_month=YearMonth(2025, 1),
                to_month=YearMonth(2025, 12),
                overwrite=False,
                output=nonexisting_file,
            )

        assert result == [YearMonth(2025, 1), YearMonth(2025, 2)]

    def test_all_future(self, tmp_path: Path):
        nonexisting_file = tmp_path / "bla.csv"
        with patch("main.date") as mock_date:
            mock_date.today.return_value = Mock()
            mock_date.today.return_value.year = 2024
            mock_date.today.return_value.month = 3
            result = determine_months_to_fetch(
                from_month=YearMonth(2025, 1),
                to_month=YearMonth(2025, 12),
                overwrite=False,
                output=nonexisting_file,
            )
        assert result == []


class TestDetermineMonthsToFetchExistingFile:

    @pytest.fixture()
    def existing_csv(self, tmp_path, sample_data):
        """Return a file with data from 2024-01."""
        csv_file = tmp_path / "bla.csv"
        export_to_csv(sample_data, csv_file)
        yield csv_file

    @pytest.fixture()
    def missing_data_csv(self, tmp_path, data_with_empty_month):
        """Return a file with data from 2024-01 and zero-data 2024-02."""
        csv_file = tmp_path / "bla.csv"
        export_to_csv(data_with_empty_month, csv_file)
        yield csv_file

    def test_incremental_from_file(self, existing_csv: Path):
        """No --from: picks up after latest in file (2024-01), fetches up to last available."""
        with patch("main.date") as mock_date:
            mock_date.today.return_value = Mock()
            mock_date.today.return_value.year = 2024
            mock_date.today.return_value.month = 4
            result = determine_months_to_fetch(
                from_month=None,
                to_month=None,
                overwrite=False,
                output=existing_csv,
            )

        assert result == [YearMonth(2024, 2), YearMonth(2024, 3)]

    def test_incremental_across_years(self, existing_csv: Path):
        """No --from: picks up after 2024-01 and spans into 2025."""
        with patch("main.date") as mock_date:
            mock_date.today.return_value = Mock()
            mock_date.today.return_value.year = 2025
            mock_date.today.return_value.month = 4
            result = determine_months_to_fetch(
                from_month=None,
                to_month=None,
                overwrite=False,
                output=existing_csv,
            )

        assert result == [
            YearMonth(2024, 2),
            YearMonth(2024, 3),
            YearMonth(2024, 4),
            YearMonth(2024, 5),
            YearMonth(2024, 6),
            YearMonth(2024, 7),
            YearMonth(2024, 8),
            YearMonth(2024, 9),
            YearMonth(2024, 10),
            YearMonth(2024, 11),
            YearMonth(2024, 12),
            YearMonth(2025, 1),
            YearMonth(2025, 2),
            YearMonth(2025, 3),
        ]

    def test_explicit_range_with_existing_data(self, existing_csv: Path):
        """--from/--to with existing file: skips months already in file."""
        with patch("main.date") as mock_date:
            mock_date.today.return_value = Mock()
            mock_date.today.return_value.year = 2026
            mock_date.today.return_value.month = 3
            result = determine_months_to_fetch(
                from_month=YearMonth(2024, 1),
                to_month=YearMonth(2024, 3),
                overwrite=False,
                output=existing_csv,
            )

        # 2024-01 already exists, so only 2024-02 and 2024-03
        assert result == [YearMonth(2024, 2), YearMonth(2024, 3)]

    def test_overwrite_ignores_existing(self, existing_csv: Path):
        """--overwrite: fetches everything in range regardless of file."""
        with patch("main.date") as mock_date:
            mock_date.today.return_value = Mock()
            mock_date.today.return_value.year = 2026
            mock_date.today.return_value.month = 3
            result = determine_months_to_fetch(
                from_month=YearMonth(2024, 1),
                to_month=YearMonth(2024, 3),
                overwrite=True,
                output=existing_csv,
            )

        assert result == [
            YearMonth(2024, 1),
            YearMonth(2024, 2),
            YearMonth(2024, 3),
        ]

    def test_refetch_empty_month(self, missing_data_csv: Path):
        """Incremental mode refetches zero-data months."""
        with patch("main.date") as mock_date:
            mock_date.today.return_value = Mock()
            mock_date.today.return_value.year = 2024
            mock_date.today.return_value.month = 5
            result = determine_months_to_fetch(
                from_month=None,
                to_month=None,
                overwrite=False,
                output=missing_data_csv,
            )

        # 2024-02 has zero data so should be refetched, plus 2024-03 and 2024-04 are new
        assert result == [
            YearMonth(2024, 2),
            YearMonth(2024, 3),
            YearMonth(2024, 4),
        ]
