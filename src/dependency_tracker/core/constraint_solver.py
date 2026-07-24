from __future__ import annotations
import itertools
import re
from typing import TYPE_CHECKING
from packaging.specifiers import SpecifierSet, InvalidSpecifier
from packaging.version import parse as parse_version, InvalidVersion

from dependency_tracker.core.models import (
    Package, Dependency, AllowableConstraint, SolutionMatrixItem, SolverResult, VersionConflict
)
from dependency_tracker.core.graph_builder import DependencyGraphBuilder

if TYPE_CHECKING:
    from dependency_tracker.core.pypi_resolver import PyPIResolver


class IterativeConstraintSolver:
    def __init__(self, resolver: PyPIResolver):
        self.resolver = resolver

    def _normalize_name(self, name: str) -> str:
        return re.sub(r'[-_.]+', '-', name).lower()

    def solve(
        self, current_packages: list[Package], policies: list[AllowableConstraint]
    ) -> SolverResult:
        """Iteratively evaluate candidate PyPI versions satisfying allowable specifiers to find a conflict-free matrix."""
        # Index policies by normalized package name
        policy_map: dict[str, AllowableConstraint] = {
            self._normalize_name(p.package_name): p for p in policies
        }

        direct_packages = [p for p in current_packages if p.is_direct]
        if not direct_packages:
            direct_packages = current_packages

        candidate_versions_per_pkg: dict[str, list[str]] = {}
        conflicts: list[VersionConflict] = []

        # 1. Fetch & filter candidate versions for each direct package
        for pkg in direct_packages:
            norm_name = self._normalize_name(pkg.name)
            policy = policy_map.get(norm_name)
            spec_str = policy.specifier if policy else ""

            try:
                available = self.resolver.get_available_versions(pkg.name)
            except Exception:
                available = [pkg.version] if pkg.version else []

            valid_candidates = []
            if spec_str:
                try:
                    spec = SpecifierSet(spec_str)
                    for v in available:
                        try:
                            ver_obj = parse_version(v)
                            if not ver_obj.is_prerelease and ver_obj in spec:
                                valid_candidates.append(v)
                        except InvalidVersion:
                            pass
                except InvalidSpecifier:
                    valid_candidates = available
            else:
                # If no policy specifier, prefer installed version first, then top 3 PyPI versions
                for v in available:
                    try:
                        ver_obj = parse_version(v)
                        if not ver_obj.is_prerelease:
                            valid_candidates.append(v)
                    except InvalidVersion:
                        pass

            # Sort descending by semver
            valid_candidates = sorted(valid_candidates, key=parse_version, reverse=True)

            if pkg.version and pkg.version in valid_candidates:
                # Put current version near top of candidates for stability
                valid_candidates.remove(pkg.version)
                valid_candidates.insert(0, pkg.version)

            if not valid_candidates:
                if pkg.version:
                    valid_candidates = [pkg.version]
                else:
                    conflicts.append(VersionConflict(
                        conflict_type='policy_violation',
                        source_package='policy',
                        target_package=pkg.name,
                        specifier=spec_str,
                        actual_version='none',
                        description=f"No PyPI versions satisfy allowable specifier '{spec_str}' for package '{pkg.name}'."
                    ))

            # Limit search depth to top 5 candidates per package to ensure fast response times
            candidate_versions_per_pkg[pkg.name] = valid_candidates[:5] if valid_candidates else []

        if conflicts:
            # Immediate policy unsolvability
            matrix = [
                SolutionMatrixItem(
                    package_name=p.name,
                    current_version=p.version,
                    resolved_version=None,
                    status='unresolved',
                    notes=f"No versions found matching policy '{policy_map.get(self._normalize_name(p.name)).specifier}'" if self._normalize_name(p.name) in policy_map else "No candidate versions"
                )
                for p in current_packages
            ]
            return SolverResult(
                is_solvable=False,
                solution_matrix=matrix,
                conflicts=conflicts,
                total_combinations_evaluated=0
            )

        # 2. Iterative Combinatorial Backtrack Search
        pkg_names = list(candidate_versions_per_pkg.keys())
        version_lists = [candidate_versions_per_pkg[name] for name in pkg_names]

        combinations = list(itertools.product(*version_lists))
        eval_count = 0
        last_conflicts: list[VersionConflict] = []

        for combo in combinations:
            eval_count += 1
            test_packages = [
                Package(name=pkg_names[i], version=combo[i], is_direct=True)
                for i in range(len(pkg_names))
            ]

            try:
                resolved_packages, resolved_deps = self.resolver.resolve_full_tree(test_packages)
            except Exception:
                continue

            gb = DependencyGraphBuilder()
            graph = gb.build_graph(resolved_packages, resolved_deps)

            combo_conflicts: list[VersionConflict] = []

            # Check inter-package dependency constraints in graph
            for parent, child, edge_data in graph.edges(data=True):
                spec_str = edge_data.get('version_specifier', '')
                child_ver = graph.nodes[child].get('version')
                if spec_str and child_ver:
                    try:
                        spec = SpecifierSet(spec_str)
                        c_ver_obj = parse_version(child_ver)
                        if c_ver_obj not in spec:
                            combo_conflicts.append(VersionConflict(
                                conflict_type='requirement_unmet',
                                source_package=parent,
                                target_package=child,
                                specifier=spec_str,
                                actual_version=child_ver,
                                description=f"Package '{parent}' requires '{child}{spec_str}', but resolved version is '{child_ver}'."
                            ))
                    except (InvalidSpecifier, InvalidVersion):
                        pass

            # Check if resolved transitive packages satisfy policy rules
            for node, attr in graph.nodes(data=True):
                norm_n = self._normalize_name(node)
                if norm_n in policy_map:
                    pol_spec = policy_map[norm_n].specifier
                    node_ver = attr.get('version')
                    if pol_spec and node_ver:
                        try:
                            spec = SpecifierSet(pol_spec)
                            n_ver_obj = parse_version(node_ver)
                            if n_ver_obj not in spec:
                                combo_conflicts.append(VersionConflict(
                                    conflict_type='policy_violation',
                                    source_package='policy',
                                    target_package=node,
                                    specifier=pol_spec,
                                    actual_version=node_ver,
                                    description=f"Resolved version '{node_ver}' of '{node}' violates allowable policy '{pol_spec}'."
                                ))
                        except (InvalidSpecifier, InvalidVersion):
                            pass

            if not combo_conflicts:
                # FOUND CONFLICT-FREE RESOLUTION MATRIX!
                current_ver_map = {self._normalize_name(p.name): p.version for p in current_packages}
                solution_matrix: list[SolutionMatrixItem] = []

                for rp in resolved_packages:
                    norm_r = self._normalize_name(rp.name)
                    old_v = current_ver_map.get(norm_r)
                    new_v = rp.version

                    if old_v is None:
                        status = 'new'
                    elif old_v == new_v:
                        status = 'unchanged'
                    else:
                        try:
                            status = 'upgraded' if parse_version(new_v) > parse_version(old_v) else 'downgraded'
                        except Exception:
                            status = 'upgraded'

                    pol_info = policy_map.get(norm_r)
                    notes = f"Allowed by policy '{pol_info.specifier}'" if pol_info and pol_info.specifier else ("Direct package" if rp.is_direct else "Transitive dependency")

                    solution_matrix.append(SolutionMatrixItem(
                        package_name=rp.name,
                        current_version=old_v,
                        resolved_version=new_v,
                        status=status,
                        notes=notes
                    ))

                return SolverResult(
                    is_solvable=True,
                    solution_matrix=solution_matrix,
                    conflicts=[],
                    total_combinations_evaluated=eval_count,
                    resolved_packages=resolved_packages,
                    resolved_dependencies=resolved_deps
                )

            last_conflicts = combo_conflicts

        # Unsolvable after checking all combinations
        current_ver_map = {self._normalize_name(p.name): p.version for p in current_packages}
        matrix = [
            SolutionMatrixItem(
                package_name=p.name,
                current_version=p.version,
                resolved_version=None,
                status='unresolved',
                notes='No compatible allowable version matrix found'
            )
            for p in current_packages
        ]

        return SolverResult(
            is_solvable=False,
            solution_matrix=matrix,
            conflicts=last_conflicts,
            total_combinations_evaluated=eval_count
        )
