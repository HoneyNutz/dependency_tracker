from __future__ import annotations
import csv
import io
import re
from typing import TextIO, Any

from dependency_tracker.core.models import Package

def validate_package_name(name: str) -> bool:
    """Check against PEP 508 naming."""
    pattern = re.compile(r'^([A-Z0-9]|[A-Z0-9][A-Z0-9._-]*[A-Z0-9])$', re.IGNORECASE)
    return bool(pattern.match(name))

def parse_csv(file_path_or_stream: str | TextIO | Any) -> list[Package]:
    """Parse CSV with columns package_name and version (optional)."""
    packages = []
    
    # Handle file path, raw content string, or stream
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
        raise ValueError("Invalid input for parsing CSV.")
        
    reader = csv.reader(io.StringIO(content))
    header = None
    for row in reader:
        if not row or not any(row):
            continue
        if header is None:
            # Check if this is a header row
            if row[0].strip().lower() == 'package_name':
                header = [c.strip().lower() for c in row]
                continue
            else:
                header = ['package_name', 'version'] # default
        
        name = row[0].strip()
        if not name:
            continue
            
        if not validate_package_name(name):
            raise ValueError(f"Invalid package name: {name}")
            
        version = None
        if len(row) > 1 and row[1].strip():
            version = row[1].strip()
            
        packages.append(Package(name=name, version=version, is_direct=True))
        
    return packages
