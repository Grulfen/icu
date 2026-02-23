import requests
import csv
from datetime import datetime
from typing import List, Dict, Any
from collections import defaultdict


def fetch_report_data(
    report_name: str, start_date: str, stop_date: str, grouping: str = "Avdelning"
) -> Dict[str, Any]:
    """Fetch data from ICU registry API for a specific report."""
    url = "https://portal.icuregswe.org/utdata/api/reports/generateHighChart"

    data = {
        "language": "sv",
        "startdat": start_date,
        "stopdat": stop_date,
        "currentYear": "true",
        "reportName": report_name,
        "apiBaseUrl": "/utdata",
        "tableUrl": "/api/reports/generateExcel",
        "grouping": grouping,
    }

    headers = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:147.0) Gecko/20100101 Firefox/147.0"
    }

    try:
        response = requests.post(url, data=data, headers=headers)
        response.raise_for_status()
        return response.json()
    except requests.RequestException as e:
        print(f"Error fetching data for {report_name}: {e}")
        return {}


def parse_mortality_data(data: Dict[str, Any]) -> Dict[str, Dict[str, float]]:
    """Parse mortality data and return hospital -> metrics dict."""
    if not data or "DetailedTable" not in data:
        return {}

    results = {}
    for row in data["DetailedTable"]["Rows"]:
        hospital = row[0]
        if hospital == "Sverige":  # Skip national summary
            continue

        percentage_str = row[1].replace(",", ".")
        count_str = row[2]

        try:
            percentage = float(percentage_str) if percentage_str else 0.0
            count = int(count_str) if count_str else 0

            results[hospital] = {
                "mortality_30day_pct": percentage,
                "mortality_30day_count": count,
            }
        except (ValueError, IndexError):
            continue

    return results


def parse_care_time_data(data: Dict[str, Any]) -> Dict[str, Dict[str, float]]:
    """Parse care time data and return hospital -> metrics dict."""
    if not data or "DetailedTable" not in data:
        return {}

    results = {}
    for row in data["DetailedTable"]["Rows"]:
        hospital = row[0]
        if hospital == "Sverige":  # Skip national summary
            continue

        try:
            total_days_str = row[2].replace(",", ".").replace("\u00a0", "")
            total_days = float(total_days_str) if total_days_str else 0.0

            results[hospital] = {"care_time_days": total_days}
        except (ValueError, IndexError):
            continue

    return results


def parse_ventilation_data(
    data: Dict[str, Any], metric_name: str
) -> Dict[str, Dict[str, float]]:
    """Parse ventilation data and return hospital -> metrics dict."""
    if not data or "DetailedTable" not in data:
        return {}

    results = {}
    for row in data["DetailedTable"]["Rows"]:
        hospital = row[0]
        if hospital == "Sverige":  # Skip national summary
            continue

        try:
            # Column 3 is total duration for ventilation reports
            total_hours_str = row[3].replace(",", ".").replace("\u00a0", "")
            total_hours = float(total_hours_str) if total_hours_str else 0.0

            results[hospital] = {metric_name: total_hours}
        except (ValueError, IndexError):
            continue

    return results


def fetch_month_data(year: int, month: int) -> Dict[str, Dict[str, float]]:
    """Fetch all report data for a specific month and return combined hospital data."""
    start_date = f"{year}-{month:02d}-01"

    # Calculate end date for the month
    if month == 12:
        end_date = f"{year}-12-31"
    else:
        next_month = month + 1
        if next_month > 12:
            next_month = 1

        # Get last day of current month

        if month in [1, 3, 5, 7, 8, 10, 12]:
            last_day = 31
        elif month in [4, 6, 9, 11]:
            last_day = 30
        else:  # February
            last_day = (
                29 if year % 4 == 0 and (year % 100 != 0 or year % 400 == 0) else 28
            )

        end_date = f"{year}-{month:02d}-{last_day}"

    print(f"Fetching data for {year}-{month:02d} ({start_date} to {end_date})")

    # Initialize combined data structure
    hospital_data = defaultdict(dict)

    # Fetch mortality data
    mortality_response = fetch_report_data("mort_mortalitet-30", start_date, end_date)
    mortality_data = parse_mortality_data(mortality_response)
    for hospital, metrics in mortality_data.items():
        hospital_data[hospital].update(metrics)

    # Fetch care time data
    care_time_response = fetch_report_data("prod_vardtid-sum", start_date, end_date)
    care_time_data = parse_care_time_data(care_time_response)
    for hospital, metrics in care_time_data.items():
        hospital_data[hospital].update(metrics)

    # Fetch invasive ventilation data
    invasive_vent_response = fetch_report_data("atgA05-4", start_date, end_date)
    invasive_vent_data = parse_ventilation_data(
        invasive_vent_response, "invasive_vent_hours"
    )
    for hospital, metrics in invasive_vent_data.items():
        hospital_data[hospital].update(metrics)

    # Fetch non-invasive ventilation data
    noninvasive_vent_response = fetch_report_data("atgA07-4", start_date, end_date)
    noninvasive_vent_data = parse_ventilation_data(
        noninvasive_vent_response, "noninvasive_vent_hours"
    )
    for hospital, metrics in noninvasive_vent_data.items():
        hospital_data[hospital].update(metrics)

    # Fetch CRRT data
    crrt_response = fetch_report_data("atgD012-4", start_date, end_date)
    crrt_data = parse_ventilation_data(crrt_response, "crrt_hours")
    for hospital, metrics in crrt_data.items():
        hospital_data[hospital].update(metrics)

    return dict(hospital_data)


def collect_all_data(year: int) -> List[Dict[str, Any]]:
    """Collect data for all months and hospitals."""
    all_records = []

    for month in range(1, 13):
        month_data = fetch_month_data(year, month)

        for hospital, metrics in month_data.items():
            record = {
                "hospital": hospital,
                "year": year,
                "month": month,
                "mortality_30day_pct": metrics.get("mortality_30day_pct", 0.0),
                "mortality_30day_count": metrics.get("mortality_30day_count", 0),
                "care_time_days": metrics.get("care_time_days", 0.0),
                "invasive_vent_hours": metrics.get("invasive_vent_hours", 0.0),
                "noninvasive_vent_hours": metrics.get("noninvasive_vent_hours", 0.0),
                "crrt_hours": metrics.get("crrt_hours", 0.0),
            }
            all_records.append(record)

    return all_records


def export_to_csv(data: List[Dict[str, Any]], filename: str) -> None:
    """Export data to CSV in wide format."""
    if not data:
        print("No data to export")
        return

    fieldnames = [
        "hospital",
        "year",
        "month",
        "mortality_30day_pct",
        "mortality_30day_count",
        "care_time_days",
        "invasive_vent_hours",
        "noninvasive_vent_hours",
        "crrt_hours",
    ]

    with open(filename, "w", newline="", encoding="utf-8") as csvfile:
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)

        # Write metadata header
        csvfile.write("# ICU Registry Data Export - Hospital-level Monthly Data\n")
        csvfile.write(f"# Generated on: {datetime.now().isoformat()}\n")
        csvfile.write("# Source: Swedish Intensive Care Registry\n")
        csvfile.write(f"# Records: {len(data)}\n")
        csvfile.write("# Format: Wide table with hospital-level monthly metrics\n")
        csvfile.write("#\n")

        writer.writeheader()
        for row in data:
            writer.writerow(row)

    print(f"Data exported to {filename} ({len(data)} records)")


def main():
    year = 2025
    output_file = "icu_data_wide.csv"

    print(f"Starting ICU data collection for {year}...")
    print("This will make 60 API calls (12 months × 5 report types)")

    data = collect_all_data(year)

    if data:
        export_to_csv(data, output_file)
        print(f"Successfully exported {len(data)} records to {output_file}")

        # Print summary statistics
        hospitals = set(record["hospital"] for record in data)
        months_per_hospital = len(data) // len(hospitals) if hospitals else 0
        print(
            f"Data collected for {len(hospitals)} hospitals across {months_per_hospital} months"
        )
    else:
        print("No data collected")


if __name__ == "__main__":
    main()
