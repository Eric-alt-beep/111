"""Read-only checks for daily OHLCV and wide daily price CSV files."""

import csv
import re
from collections import Counter
from datetime import date
from decimal import Decimal, InvalidOperation
from os import PathLike


PRICE_COLUMNS = ("open", "high", "low", "close")
REQUIRED_COLUMNS = ("date", *PRICE_COLUMNS, "volume")
SINGLE_SYMBOL = "(single)"
ISO_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
NUMBER = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?")


class _Scanner:
    """Track ordering per symbol, and preserve source locations in diagnostics."""

    def __init__(self, wide: bool):
        self.wide = wide
        self.rows = 0
        self.symbols = set()
        self.issues = []
        self.previous = {}
        self.seen = {}
        self.columns = {}
        self.wide_symbols = []

    def issue(self, code, line, message, *, field="", symbol="", severity="error"):
        self.issues.append({
            "code": code, "severity": severity, "line": line,
            "symbol": symbol, "field": field, "message": message,
        })

    def read_header(self, row, line):
        names = [value.strip().casefold() for value in row]
        counts = Counter(names)
        if "" in counts:
            self.issue("invalid_header", line, "A column has an empty name.")
        for name, count in counts.items():
            if count > 1:
                self.issue("invalid_header", line, f"Column {name!r} appears {count} times.", field=name)
        self.columns = {name: i for i, name in enumerate(names)}
        for required in (("date",) if self.wide else REQUIRED_COLUMNS):
            if required not in self.columns:
                self.issue("missing_column", line, f"Required column {required!r} is missing.", field=required)
        if self.wide:
            self.wide_symbols = [(i, value.strip().upper()) for i, value in enumerate(row) if names[i] != "date"]
            if not self.wide_symbols:
                self.issue("missing_column", line, "Wide format needs at least one symbol column.")
            for _, symbol in self.wide_symbols:
                if symbol and not symbol.isprintable():
                    self.issue("invalid_header", line, "Symbol column contains control characters.", field=symbol)
        return not self.issues

    def read_date(self, value, line, symbol):
        if not value:
            self.issue("missing_value", line, "Date is empty.", field="date", symbol=symbol)
            return None
        if ISO_DATE.fullmatch(value):
            try:
                return date.fromisoformat(value)
            except ValueError:
                pass
        self.issue("invalid_date", line, "Expected a valid YYYY-MM-DD date.", field="date", symbol=symbol)
        return None

    def check_order(self, day, line, symbol):
        self.symbols.add(symbol)
        if day is None:
            return
        key = (symbol, day)
        if key in self.seen:
            self.issue("duplicate_bar", line, f"{day} first appeared on line {self.seen[key]}.",
                       field="date", symbol=symbol)
        else:
            self.seen[key] = line
        previous = self.previous.get(symbol)
        if previous is not None and day < previous:
            self.issue("out_of_order", line, f"{day} precedes the previous record ({previous}).",
                       field="date", symbol=symbol, severity="warning")
        self.previous[symbol] = day

    def read_number(self, value, field, line, symbol, *, volume=False):
        value = value.strip()
        if not value:
            self.issue("missing_value", line, f"{field} is empty.", field=field, symbol=symbol)
            return None
        if NUMBER.fullmatch(value):
            try:
                number = Decimal(value)
                if volume:
                    if number >= 0 and number == number.to_integral_value():
                        return number
                elif number > 0:
                    return number
            except InvalidOperation:
                pass
        if volume:
            self.issue("invalid_volume", line, "Volume must be a nonnegative integer.", field=field, symbol=symbol)
        else:
            self.issue("invalid_price", line, "Price must be positive and finite.", field=field, symbol=symbol)
        return None

    def read_row(self, row, line):
        if len(row) != len(self.columns):
            self.issue("column_count", line, f"Expected {len(self.columns)} fields and found {len(row)}.")
            return
        date_text = row[self.columns["date"]].strip()
        if self.wide:
            day = self.read_date(date_text, line, "")
            for index, symbol in self.wide_symbols:
                self.check_order(day, line, symbol)
                self.read_number(row[index], symbol, line, symbol)
            return

        symbol = row[self.columns["symbol"]].strip().upper() if "symbol" in self.columns else SINGLE_SYMBOL
        day = self.read_date(date_text, line, symbol)
        if not symbol:
            self.issue("missing_value", line, "Symbol is empty.", field="symbol")
        elif not symbol.isprintable():
            self.issue("invalid_symbol", line, "Symbol contains control characters.", field="symbol")
        else:
            self.check_order(day, line, symbol)

        prices = {name: self.read_number(row[self.columns[name]], name, line, symbol) for name in PRICE_COLUMNS}
        self.read_number(row[self.columns["volume"]], "volume", line, symbol, volume=True)
        if all(value is not None for value in prices.values()):
            if prices["low"] != min(prices.values()) or prices["high"] != max(prices.values()):
                self.issue("ohlc_range", line, "Low must be the minimum OHLC price and high the maximum.",
                           field="ohlc", symbol=symbol)

    def result(self):
        counts = Counter(issue["severity"] for issue in self.issues)
        return {
            "rows": self.rows,
            "symbols": sorted(self.symbols),
            "counts": {severity: counts[severity] for severity in ("error", "warning")},
            "issues": self.issues,
        }


def audit(path: str | PathLike[str], *, wide: bool = False) -> dict:
    """Audit a UTF-8 CSV, optionally with BOM. Lines are 1-based physical lines.

    Completely blank lines are skipped. A structurally invalid header prevents
    cell checks, but complete data records are still counted. A CSV syntax
    error ends the scan where the logical record boundary becomes uncertain.
    File and Unicode decoding errors propagate to the caller.
    """
    scanner = _Scanner(wide)
    header_line = None
    valid_header = False
    with open(path, encoding="utf-8-sig", newline="") as source:
        reader = csv.reader(source, strict=True)
        while True:
            line = reader.line_num + 1
            try:
                row = next(reader)
            except StopIteration:
                break
            except csv.Error as exc:
                scanner.issue("csv_syntax", line, str(exc))
                return scanner.result()
            if not row:
                continue
            if header_line is None:
                header_line = line
                valid_header = scanner.read_header(row, line)
                continue
            scanner.rows += 1
            if valid_header:
                scanner.read_row(row, line)
    if header_line is None:
        scanner.issue("empty_file", 1, "The file has no header or records.")
    elif scanner.rows == 0:
        scanner.issue("no_rows", header_line, "The file has a header but no data records.")
    return scanner.result()
