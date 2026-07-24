from __future__ import annotations
import re
import networkx as nx
from packaging.specifiers import SpecifierSet, InvalidSpecifier
from packaging.version import Version, InvalidVersion

from dependency_tracker.core.models import ImpactReport, VersionChangeReport, VersionConflict
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from dependency_tracker.core.pypi_resolver import PyPIResolver


class ImpactAnalyzer:
    def __init__(self, graph: nx.DiGraph):
        self.graph = graph

    def _normalize_name(self, name: str) -> str:
        return re.sub(r'[-_.]+', '-', name).lower()

    def analyze_removal(self, package_name: str) -> ImpactReport:
        if package_name not in self.graph:
            return ImpactReport(package_name, [], [], 0, 'low')

        # Packages that depend on this one
        affected = list(nx.ancestors(self.graph, package_name))
        
        # Determine orphaned packages
        # If we remove package_name and all its ancestors
        removed_nodes = set(affected) | {package_name}
        
        # Remaining direct packages
        remaining_direct = [n for n, attr in self.graph.nodes(data=True) 
                            if attr.get('is_direct', False) and n not in removed_nodes]
        
        # Reachable from remaining direct packages
        reachable_after_removal = set()
        for dp in remaining_direct:
            reachable_after_removal.add(dp)
            reachable_after_removal.update(nx.descendants(self.graph, dp))
            
        orphaned = []
        for node in nx.descendants(self.graph, package_name):
            if node not in reachable_after_removal and node not in removed_nodes:
                orphaned.append(node)
                
        total_affected = len(affected) + len(orphaned)
        
        if total_affected == 0:
            severity = 'low'
        elif 1 <= total_affected <= 3:
            severity = 'medium'
        elif 4 <= total_affected <= 10:
            severity = 'high'
        else:
            severity = 'critical'
            
        return ImpactReport(
            removed_package=package_name,
            affected_packages=affected,
            orphaned_packages=orphaned,
            total_affected=total_affected,
            severity=severity
        )

    def get_removal_subgraph(self, package_name: str) -> set[str]:
        if package_name not in self.graph:
            return set()
        report = self.analyze_removal(package_name)
        return {package_name} | set(report.affected_packages) | set(report.orphaned_packages)

    def analyze_version_change(
        self, package_name: str, new_version: str, resolver: PyPIResolver
    ) -> VersionChangeReport:
        """Analyze impact and potential dependency conflicts of changing a package version."""
        norm_target = self._normalize_name(package_name)
        
        # Find exact node name in graph
        actual_node_name = package_name
        old_version = None
        for node, attr in self.graph.nodes(data=True):
            if self._normalize_name(node) == norm_target:
                actual_node_name = node
                old_version = attr.get('version')
                break

        conflicts: list[VersionConflict] = []
        new_dependencies: list[str] = []
        removed_dependencies: list[str] = []

        # 1. Check parent dependencies (packages depending on this package)
        if actual_node_name in self.graph:
            for parent, _, edge_data in self.graph.in_edges(actual_node_name, data=True):
                spec_str = edge_data.get('version_specifier', '')
                if spec_str:
                    try:
                        spec = SpecifierSet(spec_str)
                        ver = Version(new_version)
                        if ver not in spec:
                            conflicts.append(VersionConflict(
                                conflict_type='parent_constraint_violated',
                                source_package=parent,
                                target_package=actual_node_name,
                                specifier=spec_str,
                                actual_version=new_version,
                                description=f"Package '{parent}' requires '{actual_node_name}{spec_str}', but proposed version is '{new_version}'."
                            ))
                    except (InvalidSpecifier, InvalidVersion):
                        pass

        # 2. Resolve requirements of package at new_version
        try:
            _, new_deps = resolver.resolve_package(actual_node_name, new_version)
        except Exception:
            new_deps = []

        new_dep_names = set()
        for dep in new_deps:
            child_name = dep.child_name
            new_dep_names.add(self._normalize_name(child_name))
            
            # Check if child package is in current graph
            matching_node = None
            installed_ver = None
            for node, attr in self.graph.nodes(data=True):
                if self._normalize_name(node) == self._normalize_name(child_name):
                    matching_node = node
                    installed_ver = attr.get('version')
                    break

            if matching_node:
                if dep.version_specifier and installed_ver:
                    try:
                        spec = SpecifierSet(dep.version_specifier)
                        inst_v = Version(installed_ver)
                        if inst_v not in spec:
                            conflicts.append(VersionConflict(
                                conflict_type='requirement_unmet',
                                source_package=actual_node_name,
                                target_package=matching_node,
                                specifier=dep.version_specifier,
                                actual_version=installed_ver,
                                description=f"Version '{new_version}' of '{actual_node_name}' requires '{child_name}{dep.version_specifier}', but version '{installed_ver}' is currently installed."
                            ))
                    except (InvalidSpecifier, InvalidVersion):
                        pass
            else:
                new_dependencies.append(child_name)

        # 3. Check for removed/orphaned dependencies
        if actual_node_name in self.graph:
            old_children = set(self.graph.successors(actual_node_name))
            for old_child in old_children:
                if self._normalize_name(old_child) not in new_dep_names:
                    # Check if any other node in graph relies on old_child
                    other_parents = set(self.graph.predecessors(old_child)) - {actual_node_name}
                    if not other_parents:
                        removed_dependencies.append(old_child)

        is_compatible = (len(conflicts) == 0)

        return VersionChangeReport(
            package_name=actual_node_name,
            old_version=old_version,
            new_version=new_version,
            is_compatible=is_compatible,
            conflicts=conflicts,
            new_dependencies=new_dependencies,
            removed_dependencies=removed_dependencies
        )
