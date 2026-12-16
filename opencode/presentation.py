"""Make table headings unique and CSV exports safe for spreadsheets."""

import csv
import io

from databricks_service import Result


def unique_columns(columns: list[str]) -> list[str]:
    names = []
    used = set()
    for column in columns:
        name = column
        counter = 2
        while name in used:
            name = f"{column}_{counter}"
            counter += 1
        used.add(name)
        names.append(name)
    return names


def safe_csv(result: Result) -> str:
    def cell(value):
        if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
            return "'" + value
        return value

    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow([cell(name) for name in unique_columns(result.columns)])
    writer.writerows([[cell(value) for value in row] for row in result.rows])
    return output.getvalue()
