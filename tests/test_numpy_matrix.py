from dependency_tracker.core.models import Package, AllowableConstraint
from dependency_tracker.core.csv_parser import parse_csv
from dependency_tracker.core.policy_parser import parse_policy_csv
from dependency_tracker.core.constraint_solver import IterativeConstraintSolver
from dependency_tracker.web.app import create_app

def test_numpy_interconnected_matrix_simulation():
    # 1. Parse interconnected numpy matrix
    packages = parse_csv("data/numpy_interconnected_matrix.csv")
    assert len(packages) == 5

    # 2. Parse restriction policy (<2.0.0)
    policies = parse_policy_csv("data/numpy_restriction_policy.csv")
    assert len(policies) == 1
    assert policies[0].package_name == "numpy"
    assert policies[0].specifier == "<2.0.0"

    # 3. Solve inter-package constraints
    app = create_app()
    solver = IterativeConstraintSolver(app.resolver)
    result = solver.solve(packages, policies)

    # 4. Verify solver finds a conflict-free working matrix with numpy < 2.0.0
    assert result.is_solvable is True
    numpy_item = next(i for i in result.solution_matrix if i.package_name.lower() == "numpy")
    assert numpy_item.resolved_version.startswith("1.")
