"""CLI tests using Click's testing utilities."""

import json
import csv
import pytest
import responses
from click.testing import CliRunner
from pathlib import Path
from unittest.mock import patch, Mock
from main import main, YearMonth


@pytest.fixture
def runner():
    """Click CLI test runner."""
    return CliRunner()


@pytest.fixture
def fixtures_dir():
    """Return path to test fixtures directory."""
    return Path(__file__).parent / "fixtures"


class TestCLIBasics:
    """Test basic CLI functionality."""

    def test_cli_help(self, runner):
        """Test that --help works."""
        result = runner.invoke(main, ["--help"])
        assert result.exit_code == 0
        assert "ICU Registry Data Collection Tool" in result.output
        assert "--mode" in result.output
        assert "--month" in result.output
        assert "--year" in result.output
        assert "--output" in result.output

    def test_cli_invalid_month(self, runner):
        """Test CLI with invalid month."""
        result = runner.invoke(main, ["--month", "13", "--year", "2024"])
        assert "13 is not in the range 1<=x<=12" in result.output

    def test_cli_month_validation(self, runner):
        """Test month validation with current date."""
        with patch("main.date") as mock_date:
            # Mock current date to March 2024
            mock_date.today.return_value = Mock()
            mock_date.today.return_value.year = 2024
            mock_date.today.return_value.month = 3

            # Future month should be filtered out
            result = runner.invoke(main, ["--month", "4", "--year", "2024"])
            assert "No valid months to fetch" in result.output


class TestCLIWithMockedData:
    """Test CLI with mocked API responses."""

    @responses.activate
    def test_cli_specific_months(self, runner, tmp_path, fixtures_dir):
        """Test CLI with specific months specified."""
        # Load real fixtures
        with open(fixtures_dir / "mortality_response.json") as f:
            mortality_data = json.load(f)
        with open(fixtures_dir / "care_time_response.json") as f:
            care_time_data = json.load(f)

        # Mock all API endpoints
        api_url = "https://portal.icuregswe.org/utdata/api/reports/generateHighChart"

        # Mock mortality
        responses.add(responses.POST, api_url, json=mortality_data)
        # Mock care time
        responses.add(responses.POST, api_url, json=care_time_data)

        # Mock treatment endpoints
        treatment_response = {
            "DetailedTable": {"Rows": [["Hospital A", "50", "25", "150.5"]]}
        }
        responses.add(responses.POST, api_url, json=treatment_response)
        responses.add(responses.POST, api_url, json=treatment_response)
        responses.add(responses.POST, api_url, json=treatment_response)

        # Mock readmission
        readmission_response = {
            "DetailedTable": {"Rows": [["Hospital A", "5.2", "12", "230"]]}
        }
        responses.add(responses.POST, api_url, json=readmission_response)

        output_file = tmp_path / "cli_test.csv"

        with patch("main.date") as mock_date:
            # Mock current date to allow January 2024
            mock_date.today.return_value = Mock()
            mock_date.today.return_value.year = 2024
            mock_date.today.return_value.month = 3

            result = runner.invoke(
                main, ["--month", "1", "--year", "2024", "--output", str(output_file)]
            )

        assert result.exit_code == 0
        assert output_file.exists()

        # Verify CSV content
        with open(output_file, newline="", encoding="utf-8") as csvfile:
            reader = csv.DictReader(csvfile)
            rows = list(reader)

        assert len(rows) > 0
        first_row = rows[0]
        assert first_row["year"] == "2024"
        assert first_row["month"] == "1"

    @responses.activate
    def test_cli_multiple_months(self, runner, tmp_path):
        """Test CLI with multiple months."""
        # Mock API responses
        api_url = "https://portal.icuregswe.org/utdata/api/reports/generateHighChart"
        simple_response = {"DetailedTable": {"Rows": [["Hospital A", "10", "5", "50"]]}}

        # Add enough responses for all API calls (6 endpoints × 2 months)
        for _ in range(12):
            responses.add(responses.POST, api_url, json=simple_response)

        output_file = tmp_path / "multi_month_test.csv"

        with patch("main.date") as mock_date:
            mock_date.today.return_value = Mock()
            mock_date.today.return_value.year = 2024
            mock_date.today.return_value.month = 5

            result = runner.invoke(
                main,
                [
                    "--month",
                    "1",
                    "--month",
                    "2",
                    "--year",
                    "2024",
                    "--output",
                    str(output_file),
                ],
            )

        assert result.exit_code == 0
        assert output_file.exists()

        # Should have data for both months
        with open(output_file, newline="", encoding="utf-8") as csvfile:
            reader = csv.DictReader(csvfile)
            rows = list(reader)

        # Should have at least 2 rows (one per month minimum)
        months_found = set(row["month"] for row in rows)
        assert "1" in months_found
        assert "2" in months_found

    def test_cli_full_mode_without_existing_data(self, runner, tmp_path):
        """Test CLI in full mode when no existing data."""
        output_file = tmp_path / "full_mode_test.csv"

        with patch("main.collect_specific_months_data") as mock_collect:
            mock_collect.return_value = [
                {
                    "hospital": "Test",
                    "year": 2024,
                    "month": 1,
                    "mortality_30day_pct": 10.0,
                    "mortality_30day_count": 5,
                }
            ]

            with patch("main.date") as mock_date:
                mock_date.today.return_value = Mock()
                mock_date.today.return_value.year = 2024
                mock_date.today.return_value.month = 3

                result = runner.invoke(
                    main,
                    ["--mode", "full", "--year", "2024", "--output", str(output_file)],
                )

        assert result.exit_code == 0
        mock_collect.assert_called_once_with([YearMonth(2024, 1), YearMonth(2024, 2)])

    def test_cli_incremental_mode_with_existing_data(self, runner, tmp_path):
        """Test CLI in incremental mode with existing data."""
        # Create existing CSV file
        existing_file = tmp_path / "existing.csv"
        with open(existing_file, "w", newline="", encoding="utf-8") as csvfile:
            writer = csv.writer(csvfile)
            writer.writerow(["hospital", "year", "month"])
            writer.writerow(["Hospital A", "2024", "1"])

        with patch("main.calculate_missing_months") as mock_calc:
            with patch("main.collect_specific_months_data") as mock_collect:
                mock_calc.return_value = [YearMonth(2024, 2)]
                mock_collect.return_value = [
                    {"hospital": "Test", "year": 2024, "month": 2}
                ]

                result = runner.invoke(
                    main, ["--mode", "incremental", "--output", str(existing_file)]
                )

        assert result.exit_code == 0
        mock_calc.assert_called_once()
        mock_collect.assert_called_once_with([YearMonth(2024, 2)])


class TestCLIErrorHandling:
    """Test CLI error handling."""

    def test_cli_network_error(self, runner, tmp_path):
        """Test CLI behavior with network errors."""
        output_file = tmp_path / "network_error_test.csv"

        with patch("main.fetch_report_data") as mock_fetch:
            mock_fetch.side_effect = Exception("Network error")

            with patch("main.date") as mock_date:
                mock_date.today.return_value = Mock()
                mock_date.today.return_value.year = 2024
                mock_date.today.return_value.month = 3

                result = runner.invoke(
                    main,
                    ["--month", "1", "--year", "2024", "--output", str(output_file)],
                )

        # Should handle error gracefully
        assert result.exit_code != 0 or "Error" in result.output

    def test_cli_invalid_file_path(self, runner):
        """Test CLI with invalid output file path."""
        result = runner.invoke(
            main,
            ["--month", "1", "--year", "2024", "--output", "/invalid/path/file.csv"],
        )

        # Should handle file permission error
        assert result.exit_code != 0 or "Error" in result.output


class TestCLIFullModeWithMonthFlag:
    """Test CLI full mode with month flag combination."""

    def test_full_mode_with_month_flag_should_work(self, runner, tmp_path):
        """Test that mode=full with --month flag works correctly."""
        output_file = tmp_path / "full_month_test.csv"

        with patch("main.collect_specific_months_data") as mock_collect:
            mock_collect.return_value = [
                {
                    "hospital": "Test Hospital",
                    "year": 2024,
                    "month": 1,
                    "mortality_30day_pct": 15.5,
                    "mortality_30day_count": 8,
                    "total_admissions": 0,
                    "icu_total_care_days": 0.0,
                    "icu_avg_days": 0.0,
                    "icu_sd_days": 0.0,
                    "icu_median_days": 0.0,
                    "icu_p25_days": 0.0,
                    "icu_p75_days": 0.0,
                    "icu_max_days": 0.0,
                    "invasive_vent_with_treatment": 0,
                    "invasive_vent_total_duration": 0.0,
                    "noninvasive_vent_with_treatment": 0,
                    "noninvasive_vent_total_duration": 0.0,
                    "crrt_with_treatment": 0,
                    "crrt_total_duration": 0.0,
                    "readmission_72h_pct": 0.0,
                    "readmission_72h_count": 0,
                    "readmission_72h_index_admissions": 0,
                }
            ]

            with patch("main.date") as mock_date:
                mock_date.today.return_value = Mock()
                mock_date.today.return_value.year = 2024
                mock_date.today.return_value.month = 3

                result = runner.invoke(
                    main,
                    [
                        "--mode",
                        "full",
                        "--month",
                        "1",
                        "--year",
                        "2024",
                        "--output",
                        str(output_file),
                    ],
                )

        # Should succeed and collect only January data
        assert result.exit_code == 0, f"Command failed with: {result.output}"
        assert "Fetching:" in result.output
        mock_collect.assert_called_once_with([YearMonth(2024, 1)])
        assert output_file.exists()

    def test_full_mode_with_multiple_month_flags_should_work(self, runner, tmp_path):
        """Test that mode=full with multiple --month flags works correctly."""
        output_file = tmp_path / "full_multi_month_test.csv"

        with patch("main.collect_specific_months_data") as mock_collect:
            mock_collect.return_value = []

            with patch("main.date") as mock_date:
                mock_date.today.return_value = Mock()
                mock_date.today.return_value.year = 2024
                mock_date.today.return_value.month = 5

                result = runner.invoke(
                    main,
                    [
                        "--mode",
                        "full",
                        "--month",
                        "1",
                        "--month",
                        "2",
                        "--month",
                        "3",
                        "--year",
                        "2024",
                        "--output",
                        str(output_file),
                    ],
                )

        # Should succeed and collect data for Jan, Feb, Mar
        assert result.exit_code == 0, f"Command failed with: {result.output}"
        mock_collect.assert_called_once_with(
            [YearMonth(2024, 1), YearMonth(2024, 2), YearMonth(2024, 3)]
        )
