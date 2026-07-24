from __future__ import annotations
from dataclasses import dataclass, field
import networkx as nx

@dataclass
class Package:
    name: str
    version: str | None = None
    is_direct: bool = True
    summary: str = ''
    latest_version: str | None = None
    is_outdated: bool = False

@dataclass
class Dependency:
    parent_name: str
    parent_version: str | None
    child_name: str
    version_specifier: str = ''
    is_optional: bool = False

@dataclass
class ImpactReport:
    removed_package: str
    affected_packages: list[str]
    orphaned_packages: list[str]
    total_affected: int
    severity: str

@dataclass
class VersionConflict:
    conflict_type: str  # 'parent_constraint_violated', 'requirement_unmet', 'policy_violation'
    source_package: str
    target_package: str
    specifier: str
    actual_version: str
    description: str

@dataclass
class VersionChangeReport:
    package_name: str
    old_version: str | None
    new_version: str
    is_compatible: bool
    conflicts: list[VersionConflict] = field(default_factory=list)
    new_dependencies: list[str] = field(default_factory=list)
    removed_dependencies: list[str] = field(default_factory=list)

@dataclass
class AllowableConstraint:
    package_name: str
    specifier: str  # e.g. ">=3.0.0,<3.2.0"
    notes: str = ""

@dataclass
class SolutionMatrixItem:
    package_name: str
    current_version: str | None
    resolved_version: str | None
    status: str  # 'unchanged', 'upgraded', 'downgraded', 'new', 'unresolved'
    notes: str = ""

@dataclass
class SolverResult:
    is_solvable: bool
    solution_matrix: list[SolutionMatrixItem] = field(default_factory=list)
    conflicts: list[VersionConflict] = field(default_factory=list)
    total_combinations_evaluated: int = 0
    resolved_packages: list[Package] = field(default_factory=list)
    resolved_dependencies: list[Dependency] = field(default_factory=list)
