import requests
import csv
import click
import os
from datetime import date
from typing import List, Dict, Any, Tuple, Optional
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
    """Parse comprehensive ICU care time data and return hospital -> metrics dict."""
    if not data or "DetailedTable" not in data:
        return {}

    results = {}
    for row in data["DetailedTable"]["Rows"]:
        hospital = row[0]
        if hospital == "Sverige":  # Skip national summary
            continue

        try:
            # Parse all ICU time fields from prod_vardtid-sum
            total_admissions = int(row[1]) if row[1] else 0
            total_care_days_str = row[2].replace(",", ".").replace("\u00a0", "")
            total_care_days = float(total_care_days_str) if total_care_days_str else 0.0

            avg_days_str = row[3].replace(",", ".").replace("\u00a0", "")
            avg_days = float(avg_days_str) if avg_days_str else 0.0

            sd_days_str = row[4].replace(",", ".").replace("\u00a0", "")
            sd_days = float(sd_days_str) if sd_days_str else 0.0

            median_days_str = row[5].replace(",", ".").replace("\u00a0", "")
            median_days = float(median_days_str) if median_days_str else 0.0

            p25_days_str = row[6].replace(",", ".").replace("\u00a0", "")
            p25_days = float(p25_days_str) if p25_days_str else 0.0

            p75_days_str = row[7].replace(",", ".").replace("\u00a0", "")
            p75_days = float(p75_days_str) if p75_days_str else 0.0

            max_days_str = row[8].replace(",", ".").replace("\u00a0", "")
            max_days = float(max_days_str) if max_days_str else 0.0

            results[hospital] = {
                "total_admissions": total_admissions,
                "icu_total_care_days": total_care_days,
                "icu_avg_days": avg_days,
                "icu_sd_days": sd_days,
                "icu_median_days": median_days,
                "icu_p25_days": p25_days,
                "icu_p75_days": p75_days,
                "icu_max_days": max_days,
            }
        except (ValueError, IndexError):
            continue

    return results


def parse_average_data(
    data: Dict[str, Any], metric_name: str
) -> Dict[str, Dict[str, float]]:
    """Parse average data and return hospital -> metrics dict."""
    if not data or "DetailedTable" not in data:
        return {}

    results = {}
    for row in data["DetailedTable"]["Rows"]:
        hospital = row[0]
        if hospital == "Sverige":  # Skip national summary
            continue

        try:
            # Column 3 is average duration for ventilation/treatment reports
            avg_hours_str = row[3].replace(",", ".").replace("\u00a0", "")
            avg_hours = float(avg_hours_str) if avg_hours_str else 0.0

            results[hospital] = {metric_name: avg_hours}
        except (ValueError, IndexError):
            continue

    return results


def parse_treatment_data(
    data: Dict[str, Any], treatment_prefix: str
) -> Dict[str, Dict[str, float]]:
    """Parse treatment data (invasive/non-invasive vent, CRRT) and return hospital -> metrics dict."""
    if not data or "DetailedTable" not in data:
        return {}

    results = {}
    for row in data["DetailedTable"]["Rows"]:
        hospital = row[0]
        if hospital == "Sverige":  # Skip national summary
            continue

        try:
            # Column 2: Antal vtf. med åtg. (Number with treatment)
            with_treatment = int(row[2]) if row[2] else 0

            # Column 3: Total duration åtg. (Total duration)
            total_duration_str = row[3].replace(",", ".").replace("\u00a0", "")
            total_duration = float(total_duration_str) if total_duration_str else 0.0

            results[hospital] = {
                f"{treatment_prefix}_with_treatment": with_treatment,
                f"{treatment_prefix}_total_duration": total_duration,
            }
        except (ValueError, IndexError):
            continue

    return results


def parse_readmission_data(data: Dict[str, Any]) -> Dict[str, Dict[str, float]]:
    """Parse readmission data and return hospital -> metrics dict."""
    if not data or "DetailedTable" not in data:
        return {}

    results = {}
    for row in data["DetailedTable"]["Rows"]:
        hospital = row[0]
        if hospital == "Sverige":  # Skip national summary
            continue

        try:
            # Parse readmission fields from kompl_aterin-index
            readmission_pct_str = row[1].replace(",", ".").replace("\u00a0", "")
            readmission_pct = float(readmission_pct_str) if readmission_pct_str else 0.0

            readmission_count = int(row[2]) if row[2] else 0
            index_admissions = int(row[3]) if row[3] else 0

            results[hospital] = {
                "readmission_72h_pct": readmission_pct,
                "readmission_72h_count": readmission_count,
                "readmission_72h_index_admissions": index_admissions,
            }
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
    invasive_vent_data = parse_treatment_data(invasive_vent_response, "invasive_vent")
    for hospital, metrics in invasive_vent_data.items():
        hospital_data[hospital].update(metrics)

    # Fetch non-invasive ventilation data
    noninvasive_vent_response = fetch_report_data("atgA07-4", start_date, end_date)
    noninvasive_vent_data = parse_treatment_data(
        noninvasive_vent_response, "noninvasive_vent"
    )
    for hospital, metrics in noninvasive_vent_data.items():
        hospital_data[hospital].update(metrics)

    # Fetch CRRT data
    crrt_response = fetch_report_data("atgD012-5", start_date, end_date)
    crrt_data = parse_treatment_data(crrt_response, "crrt")
    for hospital, metrics in crrt_data.items():
        hospital_data[hospital].update(metrics)

    # Fetch readmission data
    readmission_response = fetch_report_data("kompl_aterin-index", start_date, end_date)
    readmission_data = parse_readmission_data(readmission_response)
    for hospital, metrics in readmission_data.items():
        hospital_data[hospital].update(metrics)

    return dict(hospital_data)


def collect_all_data(year: int) -> List[Dict[str, Any]]:
    """Collect data for all months and hospitals."""
    all_records = []

    for month in range(1, 13):
        # Skip future months (accounting for data lag)
        if not validate_month_not_future(year, month):
            continue

        month_data = fetch_month_data(year, month)

        for hospital, metrics in month_data.items():
            record = {
                "hospital": hospital,
                "year": year,
                "month": month,
                # Mortality fields
                "mortality_30day_pct": metrics.get("mortality_30day_pct", 0.0),
                "mortality_30day_count": metrics.get("mortality_30day_count", 0),
                # ICU time fields
                "total_admissions": metrics.get("total_admissions", 0),
                "icu_total_care_days": metrics.get("icu_total_care_days", 0.0),
                "icu_avg_days": metrics.get("icu_avg_days", 0.0),
                "icu_sd_days": metrics.get("icu_sd_days", 0.0),
                "icu_median_days": metrics.get("icu_median_days", 0.0),
                "icu_p25_days": metrics.get("icu_p25_days", 0.0),
                "icu_p75_days": metrics.get("icu_p75_days", 0.0),
                "icu_max_days": metrics.get("icu_max_days", 0.0),
                # Invasive ventilation fields
                "invasive_vent_with_treatment": metrics.get(
                    "invasive_vent_with_treatment", 0
                ),
                "invasive_vent_total_duration": metrics.get(
                    "invasive_vent_total_duration", 0.0
                ),
                # Non-invasive ventilation fields
                "noninvasive_vent_with_treatment": metrics.get(
                    "noninvasive_vent_with_treatment", 0
                ),
                "noninvasive_vent_total_duration": metrics.get(
                    "noninvasive_vent_total_duration", 0.0
                ),
                # CRRT fields
                "crrt_with_treatment": metrics.get("crrt_with_treatment", 0),
                "crrt_total_duration": metrics.get("crrt_total_duration", 0.0),
                # Readmission fields
                "readmission_72h_pct": metrics.get("readmission_72h_pct", 0.0),
                "readmission_72h_count": metrics.get("readmission_72h_count", 0),
                "readmission_72h_index_admissions": metrics.get(
                    "readmission_72h_index_admissions", 0
                ),
            }
            all_records.append(record)

    return all_records


def read_existing_csv(filename: str) -> Optional[Tuple[int, int]]:
    """Read existing CSV and return the latest (year, month) tuple."""
    if not os.path.exists(filename):
        return None

    try:
        latest_year = 0
        latest_month = 0

        with open(filename, "r", encoding="utf-8") as csvfile:
            # Skip comment lines
            for line in csvfile:
                if not line.startswith("#"):
                    break

            # Reset file pointer and skip comments again
            csvfile.seek(0)
            lines = csvfile.readlines()
            data_lines = [line for line in lines if not line.startswith("#")]

            if len(data_lines) < 2:  # No data lines (only header or empty)
                return None

            reader = csv.DictReader(data_lines)
            for row in reader:
                try:
                    year = int(row["year"])
                    month = int(row["month"])
                    if (year, month) > (latest_year, latest_month):
                        latest_year = year
                        latest_month = month
                except (ValueError, KeyError):
                    continue

        return (latest_year, latest_month) if latest_year > 0 else None

    except Exception as e:
        print(f"Error reading existing CSV: {e}")
        return None


def get_existing_months_for_year(filename: str, year: int) -> set[int]:
    """Read existing CSV and return set of months that exist for specified year."""
    if not os.path.exists(filename):
        return set()

    try:
        existing_months = set()

        with open(filename, "r", encoding="utf-8") as csvfile:
            lines = csvfile.readlines()
            data_lines = [line for line in lines if not line.startswith("#")]

            if len(data_lines) < 2:  # No data lines (only header or empty)
                return set()

            reader = csv.DictReader(data_lines)
            for row in reader:
                try:
                    row_year = int(row["year"])
                    row_month = int(row["month"])
                    if row_year == year:
                        existing_months.add(row_month)
                except (ValueError, KeyError):
                    continue

        return existing_months

    except Exception as e:
        print(f"Error reading existing CSV for year {year}: {e}")
        return set()


def calculate_missing_months(
    latest_date: Optional[Tuple[int, int]],
    target_year: Optional[int],
    filename: str,
) -> List[Tuple[int, int]]:
    """Calculate missing months from latest data to current date, accounting for data lag."""
    current_date = date.today()
    current_year = current_date.year
    current_month = current_date.month

    # Account for data lag - don't fetch the current month (it may be incomplete)
    # Calculate the last month we should fetch (previous month)
    if current_month == 1:
        last_available_year = current_year - 1
        last_available_month = 12
    else:
        last_available_year = current_year
        last_available_month = current_month - 1

    # If target_year is specified, use year-specific logic
    if target_year:
        # Get existing months for the target year
        existing_months = get_existing_months_for_year(filename, target_year)

        # Determine end month for target year (considering data lag)
        if target_year > last_available_year:
            # Future year - cap at last available
            target_end_month = last_available_month
        elif target_year == last_available_year:
            # Same year - cap at last available month
            target_end_month = min(12, last_available_month)
        else:
            # Past year - use full year
            target_end_month = 12

        # Return missing months for target year
        missing_months = []
        for month in range(1, target_end_month + 1):
            if month not in existing_months:
                missing_months.append((target_year, month))

        return missing_months

    # Original chronological logic for when no target_year is specified
    target_end_year = last_available_year
    target_end_month = last_available_month

    # If no existing data, fetch from start of current year
    if latest_date is None:
        return [(target_end_year, month) for month in range(1, target_end_month + 1)]

    latest_year, latest_month = latest_date
    missing_months = []

    # Start from the month after the latest
    start_year = latest_year
    start_month = latest_month + 1

    # Handle month overflow
    if start_month > 12:
        start_month = 1
        start_year += 1

    # Generate list of missing months up to last available month
    current_year_month = start_year * 12 + start_month - 1
    end_year_month = target_end_year * 12 + target_end_month - 1

    for ym in range(current_year_month, end_year_month + 1):
        year = ym // 12
        month = ym % 12 + 1
        missing_months.append((year, month))

    return missing_months


def validate_month_not_future(year: int, month: int) -> bool:
    """Validate that the requested month is not in the future (accounting for data lag)."""
    current_date = date.today()
    current_year = current_date.year
    current_month = current_date.month

    # Account for data lag - don't allow current month
    if current_month == 1:
        last_available_year = current_year - 1
        last_available_month = 12
    else:
        last_available_year = current_year
        last_available_month = current_month - 1

    requested_date = (year, month)
    available_date = (last_available_year, last_available_month)

    return requested_date <= available_date


def is_data_all_zeros(records: List[Dict[str, Any]]) -> bool:
    """Check if all data records contain only zero values (indicating missing/incomplete data)."""
    if not records:
        return True

    # Check numeric fields that should have non-zero values if data exists
    numeric_fields = [
        "mortality_30day_pct",
        "mortality_30day_count",
        "care_time_avg_days",
        "invasive_vent_avg_hours",
        "noninvasive_vent_avg_hours",
        "crrt_avg_hours",
        "readmission_72h_pct",
    ]

    total_values = 0
    zero_values = 0

    for record in records:
        for field in numeric_fields:
            value = record.get(field, 0)
            if isinstance(value, (int, float)):
                total_values += 1
                if value == 0.0 or value == 0:
                    zero_values += 1

    # Consider data "all zeros" if more than 95% of values are zero
    if total_values == 0:
        return True

    zero_percentage = zero_values / total_values
    return zero_percentage > 0.95


def find_zero_months_to_refetch(
    filename: str, months_to_check: List[Tuple[int, int]]
) -> List[Tuple[int, int]]:
    """Find months in the CSV that have all-zero data and should be refetched."""
    if not os.path.exists(filename):
        return []

    refetch_months = []

    try:
        with open(filename, "r", encoding="utf-8") as csvfile:
            lines = csvfile.readlines()
            data_lines = [line for line in lines if not line.startswith("#")]

            if len(data_lines) < 2:
                return []

            reader = csv.DictReader(data_lines)

            for year, month in months_to_check:
                # Get all records for this specific month
                csvfile.seek(0)
                lines = csvfile.readlines()
                data_lines = [line for line in lines if not line.startswith("#")]
                reader = csv.DictReader(data_lines)

                month_records = []
                for row in reader:
                    try:
                        if int(row["year"]) == year and int(row["month"]) == month:
                            month_records.append(
                                {
                                    "mortality_30day_pct": float(
                                        row["mortality_30day_pct"]
                                    ),
                                    "mortality_30day_count": int(
                                        row["mortality_30day_count"]
                                    ),
                                    "care_time_avg_days": float(
                                        row["care_time_avg_days"]
                                    ),
                                    "invasive_vent_avg_hours": float(
                                        row["invasive_vent_avg_hours"]
                                    ),
                                    "noninvasive_vent_avg_hours": float(
                                        row["noninvasive_vent_avg_hours"]
                                    ),
                                    "crrt_avg_hours": float(row["crrt_avg_hours"]),
                                }
                            )
                    except (ValueError, KeyError):
                        continue

                if month_records and is_data_all_zeros(month_records):
                    refetch_months.append((year, month))

    except Exception as e:
        print(f"Error checking for zero data: {e}")
        return []

    return refetch_months


def remove_duplicate_records(
    filename: str, months_to_replace: List[Tuple[int, int]]
) -> None:
    """Remove existing records for specific months before adding new data."""
    if not os.path.exists(filename) or not months_to_replace:
        return

    try:
        # Read existing data
        with open(filename, "r", encoding="utf-8") as csvfile:
            lines = csvfile.readlines()

        # Separate header/comments from data
        header_lines = []
        data_lines = []

        for line in lines:
            if line.startswith("#") or line.startswith("hospital,"):
                header_lines.append(line)
            else:
                data_lines.append(line)

        # Filter out records for months being replaced
        months_to_remove = set(months_to_replace)
        filtered_lines = []

        if data_lines:
            reader = csv.DictReader(data_lines)
            fieldnames = reader.fieldnames

            for row in reader:
                try:
                    year = int(row["year"])
                    month = int(row["month"])
                    if (year, month) not in months_to_remove:
                        filtered_lines.append(row)
                except (ValueError, KeyError):
                    # Keep rows with invalid data
                    filtered_lines.append(row)

        # Write back the filtered data
        with open(filename, "w", newline="", encoding="utf-8") as csvfile:
            # Write headers/comments
            for line in header_lines:
                csvfile.write(line)

            # Write filtered data
            if filtered_lines and fieldnames:
                writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
                for row in filtered_lines:
                    writer.writerow(row)

        print(
            f"Removed existing records for months: {[f'{y}-{m:02d}' for y, m in months_to_replace]}"
        )

    except Exception as e:
        print(f"Error removing duplicate records: {e}")


def append_to_csv(filename: str, new_data: List[Dict[str, Any]]) -> None:
    """Append new data to existing CSV file."""
    if not new_data:
        return

    # Check if file exists and has data
    file_exists = os.path.exists(filename)

    fieldnames = [
        "hospital",
        "year",
        "month",
        # Mortality fields
        "mortality_30day_pct",
        "mortality_30day_count",
        # ICU time fields
        "total_admissions",
        "icu_total_care_days",
        "icu_avg_days",
        "icu_sd_days",
        "icu_median_days",
        "icu_p25_days",
        "icu_p75_days",
        "icu_max_days",
        # Invasive ventilation fields
        "invasive_vent_with_treatment",
        "invasive_vent_total_duration",
        # Non-invasive ventilation fields
        "noninvasive_vent_with_treatment",
        "noninvasive_vent_total_duration",
        # CRRT fields
        "crrt_with_treatment",
        "crrt_total_duration",
        # Readmission fields
        "readmission_72h_pct",
        "readmission_72h_count",
        "readmission_72h_index_admissions",
    ]

    if file_exists:
        # Append to existing file
        with open(filename, "a", newline="", encoding="utf-8") as csvfile:
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            for row in new_data:
                writer.writerow(row)
        print(f"Appended {len(new_data)} new records to {filename}")
    else:
        # Create new file with header
        export_to_csv(new_data, filename)


def collect_specific_months_data(
    months_to_fetch: List[Tuple[int, int]],
) -> List[Dict[str, Any]]:
    """Collect data for specific months."""
    all_records = []

    for year, month in months_to_fetch:
        month_data = fetch_month_data(year, month)

        for hospital, metrics in month_data.items():
            record = {
                "hospital": hospital,
                "year": year,
                "month": month,
                # Mortality fields
                "mortality_30day_pct": metrics.get("mortality_30day_pct", 0.0),
                "mortality_30day_count": metrics.get("mortality_30day_count", 0),
                # ICU time fields
                "total_admissions": metrics.get("total_admissions", 0),
                "icu_total_care_days": metrics.get("icu_total_care_days", 0.0),
                "icu_avg_days": metrics.get("icu_avg_days", 0.0),
                "icu_sd_days": metrics.get("icu_sd_days", 0.0),
                "icu_median_days": metrics.get("icu_median_days", 0.0),
                "icu_p25_days": metrics.get("icu_p25_days", 0.0),
                "icu_p75_days": metrics.get("icu_p75_days", 0.0),
                "icu_max_days": metrics.get("icu_max_days", 0.0),
                # Invasive ventilation fields
                "invasive_vent_with_treatment": metrics.get(
                    "invasive_vent_with_treatment", 0
                ),
                "invasive_vent_total_duration": metrics.get(
                    "invasive_vent_total_duration", 0.0
                ),
                # Non-invasive ventilation fields
                "noninvasive_vent_with_treatment": metrics.get(
                    "noninvasive_vent_with_treatment", 0
                ),
                "noninvasive_vent_total_duration": metrics.get(
                    "noninvasive_vent_total_duration", 0.0
                ),
                # CRRT fields
                "crrt_with_treatment": metrics.get("crrt_with_treatment", 0),
                "crrt_total_duration": metrics.get("crrt_total_duration", 0.0),
                # Readmission fields
                "readmission_72h_pct": metrics.get("readmission_72h_pct", 0.0),
                "readmission_72h_count": metrics.get("readmission_72h_count", 0),
                "readmission_72h_index_admissions": metrics.get(
                    "readmission_72h_index_admissions", 0
                ),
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
        # Mortality fields
        "mortality_30day_pct",
        "mortality_30day_count",
        # ICU time fields
        "total_admissions",
        "icu_total_care_days",
        "icu_avg_days",
        "icu_sd_days",
        "icu_median_days",
        "icu_p25_days",
        "icu_p75_days",
        "icu_max_days",
        # Invasive ventilation fields
        "invasive_vent_with_treatment",
        "invasive_vent_total_duration",
        # Non-invasive ventilation fields
        "noninvasive_vent_with_treatment",
        "noninvasive_vent_total_duration",
        # CRRT fields
        "crrt_with_treatment",
        "crrt_total_duration",
        # Readmission fields
        "readmission_72h_pct",
        "readmission_72h_count",
        "readmission_72h_index_admissions",
    ]

    with open(filename, "w", newline="", encoding="utf-8") as csvfile:
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)

        writer.writeheader()
        for row in data:
            writer.writerow(row)

    print(f"Data exported to {filename} ({len(data)} records)")


@click.command()
@click.option(
    "--mode",
    default="incremental",
    type=click.Choice(["incremental", "full"]),
    help="Data collection mode: incremental (default) or full refresh",
)
@click.option(
    "--month",
    type=int,
    multiple=True,
    help="Months to fetch (e.g., --month 1 --month 2 --month 3)",
)
@click.option(
    "--year", type=int, help="Specific year to fetch (defaults to current year)"
)
@click.option("--output", default="icu.csv", help="Output CSV file")
def main(mode: str, month: tuple[int, ...], year: int, output: str):
    """ICU Registry Data Collection Tool

    Default behavior: Incrementally fetch missing data from latest CSV date to current date.
    Use --mode=full to refresh all data.
    """

    # Parse specific months if provided
    specific_months = None
    if month:
        if not year:
            year = date.today().year

        # Validate months are not in the future
        valid_months = []
        invalid_months = []

        for m in month:
            if 1 <= m <= 12:
                if validate_month_not_future(year, m):
                    valid_months.append((year, m))
                else:
                    invalid_months.append(f"{year}-{m:02d}")
            else:
                click.echo(f"Error: Month {m} is not valid (must be 1-12)")
                return

        if invalid_months:
            click.echo(
                f"Warning: Skipping future months (accounting for data lag): {', '.join(invalid_months)}"
            )

        specific_months = valid_months
        if not specific_months:
            click.echo(
                "Error: No valid months to fetch (all months are in the future or invalid)."
            )
            return

    # Handle different modes
    if mode == "full":
        # Full refresh mode
        target_year = year if year else date.today().year

        # Calculate how many valid months we have
        valid_months = []
        for month in range(1, 13):
            if validate_month_not_future(target_year, month):
                valid_months.append(month)

        click.echo(f"Starting full data collection for {target_year}...")
        if valid_months:
            click.echo(
                f"This will make {len(valid_months) * 6} API calls ({len(valid_months)} months × 6 report types)"
            )
        else:
            click.echo("No valid months to fetch (all months are in the future)")
            return

        data = collect_all_data(target_year)

        if data:
            export_to_csv(data, output)
            click.echo(f"Successfully exported {len(data)} records to {output}")
        else:
            click.echo("No data collected")

    elif specific_months:
        # Specific months mode
        click.echo(
            f"Fetching data for specific months: {[f'{y}-{m:02d}' for y, m in specific_months]}"
        )
        click.echo(
            f"This will make {len(specific_months) * 6} API calls ({len(specific_months)} months × 6 report types)"
        )

        data = collect_specific_months_data(specific_months)

        if data:
            append_to_csv(output, data)
            click.echo(f"Successfully processed {len(data)} records")
        else:
            click.echo("No data collected")

    else:
        # Incremental mode (default)
        click.echo("Starting incremental data collection...")

        # Read existing CSV to find latest date
        latest_date = read_existing_csv(output)

        if latest_date:
            click.echo(f"Latest data found: {latest_date[0]}-{latest_date[1]:02d}")
        else:
            click.echo("No existing data found")

        # Calculate missing months
        missing_months = calculate_missing_months(latest_date, year, output)

        # Check for months with all-zero data that need refetching
        refetch_months = []
        if latest_date and os.path.exists(output):
            # Check the last few months for zero data
            # Check up to the last 3 months of data for zero values
            months_to_check = []
            for i in range(1, 4):  # Check last 3 months
                check_year = latest_date[0]
                check_month = latest_date[1] - i + 1

                if check_month <= 0:
                    check_month += 12
                    check_year -= 1

                months_to_check.append((check_year, check_month))

            refetch_candidates = find_zero_months_to_refetch(output, months_to_check)
            # Filter out future months from refetch candidates
            refetch_months = [
                (y, m) for y, m in refetch_candidates if validate_month_not_future(y, m)
            ]

            skipped_future = [
                (y, m)
                for y, m in refetch_candidates
                if not validate_month_not_future(y, m)
            ]
            if skipped_future:
                click.echo(
                    f"Skipping zero-data refetch for future months: {[f'{y}-{m:02d}' for y, m in skipped_future]}"
                )

            if refetch_months:
                click.echo(
                    f"Found months with zero data to refetch: {[f'{y}-{m:02d}' for y, m in refetch_months]}"
                )

        # Combine missing months and refetch months
        all_months_to_fetch = missing_months + refetch_months

        # Remove duplicates while preserving order
        seen = set()
        unique_months = []
        for month_tuple in all_months_to_fetch:
            if month_tuple not in seen:
                seen.add(month_tuple)
                unique_months.append(month_tuple)

        if not unique_months:
            click.echo("No missing data - all up to date!")
            return

        new_months = [m for m in unique_months if m not in (refetch_months or [])]
        refetch_count = len(refetch_months) if refetch_months else 0

        if new_months:
            click.echo(
                f"New months to fetch: {[f'{y}-{m:02d}' for y, m in new_months]}"
            )
        if refetch_months:
            click.echo(
                f"Months to refetch (zero data): {[f'{y}-{m:02d}' for y, m in refetch_months]}"
            )

        click.echo(
            f"This will make {len(unique_months) * 6} API calls ({len(unique_months)} months × 6 report types)"
        )

        # Fetch data
        data = collect_specific_months_data(unique_months)

        if data:
            # For refetch months, we need to remove the old zero data first
            if refetch_months:
                click.echo("Removing existing zero-data records...")
                remove_duplicate_records(output, refetch_months)

            append_to_csv(output, data)
            click.echo(f"Successfully processed {len(data)} records")

            if refetch_count > 0:
                click.echo(
                    f"Refetched {refetch_count} months with previously zero data"
                )

            # Print summary statistics
            hospitals = set(record["hospital"] for record in data)
            click.echo(
                f"Data collected for {len(hospitals)} hospitals across {len(unique_months)} months"
            )
        else:
            click.echo("No data collected")


if __name__ == "__main__":
    main()
