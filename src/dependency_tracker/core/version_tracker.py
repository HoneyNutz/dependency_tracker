from __future__ import annotations
from packaging.version import parse as parse_version
from dependency_tracker.core.models import Package
from dependency_tracker.core.pypi_resolver import PyPIResolver

class VersionTracker:
    def __init__(self, resolver: PyPIResolver):
        self.resolver = resolver

    def check_versions(self, packages: list[Package]) -> list[Package]:
        updated_packages = []
        for pkg in packages:
            try:
                versions = self.resolver.get_available_versions(pkg.name)
                if versions:
                    # Sort versions properly
                    valid_versions = [v for v in versions if not parse_version(v).is_prerelease]
                    if valid_versions:
                        latest = max(valid_versions, key=parse_version)
                    else:
                        latest = max(versions, key=parse_version)
                        
                    pkg.latest_version = str(latest)
                    if pkg.version and pkg.version != str(latest):
                        pkg.is_outdated = parse_version(pkg.version) < parse_version(latest)
            except Exception:
                pass
            updated_packages.append(pkg)
        return updated_packages

    def get_version_summary(self, packages: list[Package]) -> dict:
        total = len(packages)
        outdated = sum(1 for p in packages if p.is_outdated)
        unknown = sum(1 for p in packages if not p.version)
        up_to_date = total - outdated - unknown
        
        by_status = {
            'outdated': [p.name for p in packages if p.is_outdated],
            'up_to_date': [p.name for p in packages if not p.is_outdated and p.version],
            'unknown': [p.name for p in packages if not p.version]
        }
        
        return {
            'total_packages': total,
            'outdated_count': outdated,
            'up_to_date_count': up_to_date,
            'unknown_count': unknown,
            'packages_by_status': by_status
        }
