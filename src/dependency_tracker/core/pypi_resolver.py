from __future__ import annotations
import re
from typing import TYPE_CHECKING
import requests
from packaging.requirements import Requirement
from packaging.markers import default_environment

from dependency_tracker.core.models import Package, Dependency

if TYPE_CHECKING:
    from dependency_tracker.db.database import Database

class PyPIResolver:
    def __init__(self, db: Database):
        self.db = db
        self.session = requests.Session()

    def _normalize_name(self, name: str) -> str:
        """Normalize per PEP 503."""
        return re.sub(r'[-_.]+', '-', name).lower()

    def _fetch_from_pypi(self, name: str, version: str | None) -> dict:
        norm_name = self._normalize_name(name)
        cached = self.db.get_cached_response(norm_name, version)
        if cached:
            return cached

        if version:
            url = f"https://pypi.org/pypi/{norm_name}/{version}/json"
        else:
            url = f"https://pypi.org/pypi/{norm_name}/json"

        response = self.session.get(url, timeout=10)
        if response.status_code == 404:
            return {}
        response.raise_for_status()
        data = response.json()
        
        self.db.cache_response(norm_name, version, data)
        return data

    def resolve_package(self, name: str, version: str | None = None) -> tuple[Package, list[Dependency]]:
        data = self._fetch_from_pypi(name, version)
        if not data:
            return Package(name=name, version=version, is_direct=True), []

        info = data.get('info', {})
        pkg_version = info.get('version', version)
        summary = info.get('summary', '')
        
        pkg = Package(name=name, version=pkg_version, summary=summary, is_direct=True)
        deps = []

        requires_dist = info.get('requires_dist') or []
        env = default_environment()
        env['extra'] = ''

        for req_str in requires_dist:
            try:
                req = Requirement(req_str)
                if req.marker:
                    if not req.marker.evaluate(env):
                        continue
                deps.append(Dependency(
                    parent_name=name,
                    parent_version=pkg_version,
                    child_name=req.name,
                    version_specifier=str(req.specifier),
                    is_optional=False
                ))
            except Exception:
                continue

        return pkg, deps

    def resolve_full_tree(self, packages: list[Package]) -> tuple[list[Package], list[Dependency]]:
        queue = packages.copy()
        visited = set()
        all_packages = {}
        all_dependencies = []

        for p in packages:
            all_packages[self._normalize_name(p.name)] = p

        while queue:
            current = queue.pop(0)
            norm_name = self._normalize_name(current.name)
            
            if norm_name in visited:
                continue
            visited.add(norm_name)

            pkg, deps = self.resolve_package(current.name, current.version)
            if norm_name in all_packages:
                pkg.is_direct = all_packages[norm_name].is_direct
            else:
                pkg.is_direct = False
            
            all_packages[norm_name] = pkg

            for dep in deps:
                all_dependencies.append(dep)
                dep_norm = self._normalize_name(dep.child_name)
                if dep_norm not in visited and dep_norm not in [self._normalize_name(q.name) for q in queue]:
                    queue.append(Package(name=dep.child_name, is_direct=False))

        return list(all_packages.values()), all_dependencies

    def get_available_versions(self, name: str) -> list[str]:
        data = self._fetch_from_pypi(name, None)
        releases = data.get('releases', {})
        return list(releases.keys())
