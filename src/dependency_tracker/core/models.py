from __future__ import annotations
from dataclasses import dataclass, field

@dataclass
class Package:
    """Represents a Python package entity with version and metadata."""
    name: str
    version: str | None = None
    is_direct: bool = True
    summary: str = ''
    latest_version: str | None = None
    is_outdated: bool = False

@dataclass
class Dependency:
    """Represents a directed dependency edge between a parent and child package."""
    parent_name: str
    parent_version: str | None
    child_name: str
    version_specifier: str = ''
    is_optional: bool = False

@dataclass
class ImpactReport:
    """Summary report detailing the impact of removing a package."""
    removed_package: str
    affected_packages: list[str]
    orphaned_packages: list[str]
    total_affected: int
    severity: str

@dataclass
class VersionConflict:
    """Details a specific dependency or version constraint violation."""
    conflict_type: str  # 'parent_constraint_violated', 'requirement_unmet', 'policy_violation'
    source_package: str
    target_package: str
    specifier: str
    actual_version: str
    description: str

@dataclass
class VersionChangeReport:
    """Report simulating the impact and compatibility of changing a package's version."""
    package_name: str
    old_version: str | None
    new_version: str
    is_compatible: bool
    conflicts: list[VersionConflict] = field(default_factory=list)
    new_dependencies: list[str] = field(default_factory=list)
    removed_dependencies: list[str] = field(default_factory=list)

@dataclass
class AllowableConstraint:
    """Policy constraint defining allowable version bounds for a package."""
    package_name: str
    specifier: str  # e.g. ">=3.0.0,<3.2.0"
    notes: str = ""

@dataclass
class SolutionMatrixItem:
    """Single item in the resolved allowable package version matrix."""
    package_name: str
    current_version: str | None
    resolved_version: str | None
    status: str  # 'unchanged', 'upgraded', 'downgraded', 'new', 'unresolved'
    notes: str = ""

@dataclass
class SolverResult:
    """Complete result of the iterative backtrack constraint solver."""
    is_solvable: bool
    solution_matrix: list[SolutionMatrixItem] = field(default_factory=list)
    conflicts: list[VersionConflict] = field(default_factory=list)
    total_combinations_evaluated: int = 0
    resolved_packages: list[Package] = field(default_factory=list)
    resolved_dependencies: list[Dependency] = field(default_factory=list)
