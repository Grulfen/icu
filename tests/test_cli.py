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
        assert "--from" in result.output
        assert "--to" in result.output
        assert "--overwrite" in result.output
        assert "--output" in result.output

    def test_cli_invalid_from(self, runner):
        """Test CLI with invalid --from value."""
        result = runner.invoke(main, ["--from", "not-a-date"])
        assert result.exit_code != 0
        assert "not a valid YYYY-MM date" in result.output

    def test_cli_future_month(self, runner):
        """Test that future months are rejected."""
        with patch("main.date") as mock_date:
            mock_date.today.return_value = Mock()
            mock_date.today.return_value.year = 2024
            mock_date.today.return_value.month = 3

            result = runner.invoke(main, ["--from", "2025-01", "--to", "2025-06"])
            assert "No valid months to fetch" in result.output


class TestCLIWithMockedData:
    """Test CLI with mocked API responses."""

    @responses.activate
    def test_cli_specific_range(self, runner, tmp_path, fixtures_dir):
        """Test CLI with specific from/to range."""
        with open(fixtures_dir / "mortality_response.json") as f:
            mortality_data = json.load(f)
        with open(fixtures_dir / "care_time_response.json") as f:
            care_time_data = json.load(f)

        api_url = "https://portal.icuregswe.org/utdata/api/reports/generateHighChart"

        responses.add(responses.POST, api_url, json=mortality_data)
        responses.add(responses.POST, api_url, json=care_time_data)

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
        responses.add(responses.POST, api_url, json=treatment_4_response)  # atgA05-4
        responses.add(responses.POST, api_url, json=treatment_5_response)  # atgA05-5
        responses.add(responses.POST, api_url, json=treatment_4_response)  # atgA07-4
        responses.add(responses.POST, api_url, json=treatment_5_response)  # atgA07-5
        responses.add(responses.POST, api_url, json=treatment_4_response)  # atgD012-4
        responses.add(responses.POST, api_url, json=treatment_5_response)  # atgD012-5
        responses.add(responses.POST, api_url, json=readmission_response)

        output_file = tmp_path / "cli_test.csv"

        with patch("main.date") as mock_date:
            mock_date.today.return_value = Mock()
            mock_date.today.return_value.year = 2024
            mock_date.today.return_value.month = 3

            result = runner.invoke(
                main,
                ["--from", "2024-01", "--to", "2024-01", "--output", str(output_file)],
            )

        assert result.exit_code == 0
        assert output_file.exists()

        with open(output_file, newline="", encoding="utf-8") as csvfile:
            reader = csv.DictReader(csvfile)
            rows = list(reader)

        assert len(rows) > 0
        first_row = rows[0]
        assert first_row["year"] == "2024"
        assert first_row["month"] == "1"

    @responses.activate
    def test_cli_multiple_months(self, runner, tmp_path):
        """Test CLI with a range spanning multiple months."""
        api_url = "https://portal.icuregswe.org/utdata/api/reports/generateHighChart"
        simple_response = {
            "DetailedTable": {
                "Columns": ["Avdelning", "% 30 dagar", "Antal avlidna"],
                "Rows": [["Hospital A", "10,0", "5"]],
            }
        }

        # 9 endpoints x 2 months
        for _ in range(18):
            responses.add(responses.POST, api_url, json=simple_response)

        output_file = tmp_path / "multi_month_test.csv"

        with patch("main.date") as mock_date:
            mock_date.today.return_value = Mock()
            mock_date.today.return_value.year = 2024
            mock_date.today.return_value.month = 5

            result = runner.invoke(
                main,
                [
                    "--from",
                    "2024-01",
                    "--to",
                    "2024-02",
                    "--output",
                    str(output_file),
                ],
            )

        assert result.exit_code == 0
        assert output_file.exists()

        with open(output_file, newline="", encoding="utf-8") as csvfile:
            reader = csv.DictReader(csvfile)
            rows = list(reader)

        months_found = set(row["month"] for row in rows)
        assert "1" in months_found
        assert "2" in months_found

    def test_cli_overwrite_mode(self, runner, tmp_path):
        """Test CLI with --overwrite flag."""
        output_file = tmp_path / "overwrite_test.csv"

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
                    [
                        "--from",
                        "2024-01",
                        "--to",
                        "2024-02",
                        "--overwrite",
                        "--output",
                        str(output_file),
                    ],
                )

        assert result.exit_code == 0
        mock_collect.assert_called_once_with([YearMonth(2024, 1), YearMonth(2024, 2)])

    def test_cli_incremental_with_existing_data(self, runner, tmp_path):
        """Test CLI in incremental mode with existing data."""
        existing_file = tmp_path / "existing.csv"
        with open(existing_file, "w", newline="", encoding="utf-8") as csvfile:
            writer = csv.writer(csvfile)
            writer.writerow(["hospital", "year", "month"])
            writer.writerow(["Hospital A", "2024", "1"])

        with patch("main.collect_specific_months_data") as mock_collect:
            mock_collect.return_value = [{"hospital": "Test", "year": 2024, "month": 2}]

            with patch("main.date") as mock_date:
                mock_date.today.return_value = Mock()
                mock_date.today.return_value.year = 2024
                mock_date.today.return_value.month = 4

                result = runner.invoke(main, ["--output", str(existing_file)])

        assert result.exit_code == 0
        mock_collect.assert_called_once_with([YearMonth(2024, 2), YearMonth(2024, 3)])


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
                    [
                        "--from",
                        "2024-01",
                        "--to",
                        "2024-01",
                        "--output",
                        str(output_file),
                    ],
                )

        assert result.exit_code != 0 or "Error" in result.output

    def test_cli_invalid_file_path(self, runner):
        """Test CLI with invalid output file path."""
        with patch("main.date") as mock_date:
            mock_date.today.return_value = Mock()
            mock_date.today.return_value.year = 2024
            mock_date.today.return_value.month = 3

            result = runner.invoke(
                main,
                [
                    "--from",
                    "2024-01",
                    "--to",
                    "2024-01",
                    "--output",
                    "/invalid/path/file.csv",
                ],
            )

        assert result.exit_code != 0 or "Error" in result.output
