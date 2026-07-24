import pytest
from dependency_tracker.core.models import Package, Dependency, AllowableConstraint
from dependency_tracker.core.policy_parser import parse_policy_csv
from dependency_tracker.core.constraint_solver import IterativeConstraintSolver
from dependency_tracker.web.app import create_app


def test_parse_policy_csv():
    csv_content = "package_name,allowable_specifier,notes\nflask,>=3.0.0,<3.2.0,Prod range\nclick,>=8.0.0,v8 only\n"
    constraints = parse_policy_csv(csv_content)
    assert len(constraints) == 2
    assert constraints[0].package_name == "flask"
    assert constraints[0].specifier == ">=3.0.0,<3.2.0"
    assert constraints[0].notes == "Prod range"
    assert constraints[1].package_name == "click"
    assert constraints[1].specifier == ">=8.0.0"


def test_constraint_solver_solvable():
    class MockResolver:
        def get_available_versions(self, name):
            if name == "flask":
                return ["3.1.0", "3.0.0", "2.0.0"]
            if name == "werkzeug":
                return ["3.1.0", "3.0.0", "2.0.0"]
            return ["1.0.0"]

        def resolve_full_tree(self, packages):
            # Simulated tree resolution
            deps = []
            for p in packages:
                if p.name == "flask":
                    deps.append(Dependency(parent_name="flask", parent_version=p.version, child_name="werkzeug", version_specifier=">=3.0.0"))
            pkgs = packages + [Package(name="werkzeug", version="3.1.0", is_direct=False)]
            return pkgs, deps

    solver = IterativeConstraintSolver(MockResolver())
    current_packages = [Package(name="flask", version="2.0.0", is_direct=True)]
    policies = [AllowableConstraint(package_name="flask", specifier=">=3.0.0,<3.2.0")]

    result = solver.solve(current_packages, policies)
    assert result.is_solvable is True
    assert len(result.solution_matrix) >= 1
    flask_item = next(i for i in result.solution_matrix if i.package_name == "flask")
    assert flask_item.resolved_version == "3.1.0"
    assert flask_item.status == "upgraded"


def test_constraint_solver_unsolvable():
    class MockResolver:
        def get_available_versions(self, name):
            return ["1.0.0"]

        def resolve_full_tree(self, packages):
            return packages, []

    solver = IterativeConstraintSolver(MockResolver())
    current_packages = [Package(name="flask", version="1.0.0", is_direct=True)]
    # Policy impossible to satisfy (requires >=3.0.0 but PyPI only has 1.0.0)
    policies = [AllowableConstraint(package_name="flask", specifier=">=3.0.0")]

    result = solver.solve(current_packages, policies)
    assert result.is_solvable is False
    assert len(result.conflicts) >= 1


def test_policy_routes():
    app = create_app()
    client = app.test_client()

    # GET /policy
    res = client.get('/policy')
    assert res.status_code == 200
    assert b"Allowable Versions Policy" in res.data

    # GET /policy/template
    res_tpl = client.get('/policy/template')
    assert res_tpl.status_code == 200
    assert b"package_name,allowable_specifier,notes" in res_tpl.data
