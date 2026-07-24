import networkx as nx
from dependency_tracker.core.models import Package, Dependency
from dependency_tracker.core.graph_builder import DependencyGraphBuilder
from dependency_tracker.core.impact_analyzer import ImpactAnalyzer
from dependency_tracker.web.app import create_app

def test_version_change_parent_conflict():
    gb = DependencyGraphBuilder()
    packages = [
        Package(name="flask", version="3.1.0", is_direct=True),
        Package(name="werkzeug", version="3.1.0", is_direct=False),
    ]
    deps = [
        Dependency(parent_name="flask", parent_version="3.1.0", child_name="werkzeug", version_specifier=">=3.0.0")
    ]
    graph = gb.build_graph(packages, deps)
    analyzer = ImpactAnalyzer(graph)

    # Class mock for resolver
    class MockResolver:
        def resolve_package(self, name, version):
            return Package(name=name, version=version), []

    # Simulate changing werkzeug to version 2.0.0 (which violates flask's >=3.0.0 requirement)
    report = analyzer.analyze_version_change("werkzeug", "2.0.0", MockResolver())

    assert report.is_compatible is False
    assert len(report.conflicts) == 1
    conflict = report.conflicts[0]
    assert conflict.conflict_type == "parent_constraint_violated"
    assert conflict.source_package == "flask"
    assert conflict.target_package == "werkzeug"
    assert conflict.specifier == ">=3.0.0"


def test_version_change_requirement_conflict():
    gb = DependencyGraphBuilder()
    packages = [
        Package(name="flask", version="2.0.0", is_direct=True),
        Package(name="werkzeug", version="2.0.0", is_direct=False),
    ]
    deps = [
        Dependency(parent_name="flask", parent_version="2.0.0", child_name="werkzeug", version_specifier=">=2.0.0")
    ]
    graph = gb.build_graph(packages, deps)
    analyzer = ImpactAnalyzer(graph)

    class MockResolver:
        def resolve_package(self, name, version):
            if name == "flask" and version == "3.1.0":
                return Package(name="flask", version="3.1.0"), [
                    Dependency(parent_name="flask", parent_version="3.1.0", child_name="werkzeug", version_specifier=">=3.0.0")
                ]
            return Package(name=name, version=version), []

    # Simulate upgrading flask to 3.1.0, which requires werkzeug>=3.0.0, but environment has werkzeug 2.0.0
    report = analyzer.analyze_version_change("flask", "3.1.0", MockResolver())

    assert report.is_compatible is False
    assert len(report.conflicts) == 1
    conflict = report.conflicts[0]
    assert conflict.conflict_type == "requirement_unmet"
    assert conflict.source_package == "flask"
    assert conflict.target_package == "werkzeug"
    assert conflict.specifier == ">=3.0.0"
    assert conflict.actual_version == "2.0.0"


def test_version_analysis_route():
    app = create_app()
    client = app.test_client()

    response = client.get('/version-analysis')
    assert response.status_code == 200
    assert b"Version Conflict Analysis" in response.data
