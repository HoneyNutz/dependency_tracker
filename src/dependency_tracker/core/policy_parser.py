from __future__ import annotations
import csv
import io
from typing import TextIO, Any
from packaging.specifiers import SpecifierSet, InvalidSpecifier

from dependency_tracker.core.models import AllowableConstraint
from dependency_tracker.core.csv_parser import validate_package_name


def parse_policy_csv(file_path_or_stream: str | TextIO | Any) -> list[AllowableConstraint]:
    """Parse Policy CSV with columns package_name, allowable_specifier (or specifier), and optional notes."""
    constraints = []

    if isinstance(file_path_or_stream, str):
        if '\n' in file_path_or_stream or '\r' in file_path_or_stream:
            content = file_path_or_stream
        else:
            with open(file_path_or_stream, 'r', encoding='utf-8') as f:
                content = f.read()
    elif hasattr(file_path_or_stream, 'read'):
        content = file_path_or_stream.read()
        if isinstance(content, bytes):
            content = content.decode('utf-8')
    else:
        raise ValueError("Invalid input for parsing Policy CSV.")

    reader = csv.reader(io.StringIO(content))
    header = None

    for row in reader:
        if not row or not any(row):
            continue

        if header is None:
            # Check if header row
            first_col = row[0].strip().lower()
            if first_col in ('package_name', 'package'):
                header = [c.strip().lower() for c in row]
                continue
            else:
                header = ['package_name', 'specifier', 'notes']

        name = row[0].strip()
        if not name:
            continue

        if not validate_package_name(name):
            raise ValueError(f"Invalid package name in policy: '{name}'")

        rest = [r.strip() for r in row[1:] if r.strip()]
        spec_str = ""
        notes = ""

        if rest:
            # Intelligently parse specifiers even if unquoted comma-separated constraints exist
            for i in range(len(rest), 0, -1):
                candidate_spec = ",".join(rest[:i])
                try:
                    SpecifierSet(candidate_spec)
                    spec_str = candidate_spec
                    notes = " ".join(rest[i:])
                    break
                except InvalidSpecifier:
                    continue

            if not spec_str and rest:
                spec_str = rest[0]
                notes = " ".join(rest[1:])

        constraints.append(AllowableConstraint(
            package_name=name,
            specifier=spec_str,
            notes=notes
        ))

    return constraints
