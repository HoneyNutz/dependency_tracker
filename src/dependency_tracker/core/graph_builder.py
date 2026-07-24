from __future__ import annotations
import networkx as nx

from dependency_tracker.core.models import Package, Dependency

class DependencyGraphBuilder:
    def __init__(self):
        self.graph = nx.DiGraph()

    def build_graph(self, packages: list[Package], dependencies: list[Dependency]) -> nx.DiGraph:
        self.graph.clear()
        
        for pkg in packages:
            self.graph.add_node(
                pkg.name,
                version=pkg.version,
                is_direct=pkg.is_direct,
                summary=pkg.summary
            )
            
        for dep in dependencies:
            if dep.parent_name not in self.graph:
                self.graph.add_node(dep.parent_name)
            if dep.child_name not in self.graph:
                self.graph.add_node(dep.child_name)
                
            self.graph.add_edge(
                dep.parent_name,
                dep.child_name,
                version_specifier=dep.version_specifier,
                is_optional=dep.is_optional
            )
            
        return self.graph

    def get_dependency_tree(self, package_name: str) -> set[str]:
        if package_name not in self.graph:
            return set()
        return nx.descendants(self.graph, package_name)

    def get_reverse_dependencies(self, package_name: str) -> set[str]:
        if package_name not in self.graph:
            return set()
        return nx.ancestors(self.graph, package_name)

    def get_shared_dependencies(self) -> dict[str, list[str]]:
        shared = {}
        direct_pkgs = self.get_direct_packages()
        
        for node in self.graph.nodes:
            if not self.graph.nodes[node].get('is_direct', False):
                dependent_directs = [dp for dp in direct_pkgs if node in self.get_dependency_tree(dp)]
                if len(dependent_directs) > 1:
                    shared[node] = dependent_directs
        return shared

    def get_direct_packages(self) -> list[str]:
        return [n for n, attr in self.graph.nodes(data=True) if attr.get('is_direct', False)]

    def get_all_packages(self) -> list[dict]:
        return [{'name': n, **attr} for n, attr in self.graph.nodes(data=True)]

    def get_graph(self) -> nx.DiGraph:
        return self.graph

    def find_cycles(self) -> list[list[str]]:
        return list(nx.simple_cycles(self.graph))

    def get_graph_stats(self) -> dict:
        total = self.graph.number_of_nodes()
        direct = len(self.get_direct_packages())
        cycles = self.find_cycles()
        
        return {
            'total_packages': total,
            'direct_packages': direct,
            'transitive_packages': total - direct,
            'total_edges': self.graph.number_of_edges(),
            'has_cycles': len(cycles) > 0
        }
