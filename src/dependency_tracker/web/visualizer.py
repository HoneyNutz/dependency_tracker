import networkx as nx
from pyvis.network import Network


def _create_base_network() -> Network:
    """Create a configured base Network for pyvis."""
    net = Network(height='700px', width='100%', directed=True, bgcolor='#0f172a', font_color='white')
    net.barnes_hut(gravity=-3000, central_gravity=0.3, spring_length=150)
    return net


def _clean_html(html: str) -> str:
    """Sanitize pyvis HTML output to maintain consistent dark theme styling."""
    html = html.replace('class="card"', 'class="pyvis-graph-card"')
    html = html.replace('class="card-body"', 'class="pyvis-graph-body"')
    html = html.replace('background-color: white;', 'background-color: #0f172a;')
    html = html.replace('body {', 'body { background-color: #0f172a !important; color: white;')
    return html


def generate_full_graph(graph: nx.DiGraph) -> str:
    """Generate interactive HTML string for the full dependency graph."""
    net = _create_base_network()
    
    # Calculate degrees for node sizes
    degrees = dict(graph.in_degree())
    
    for node, data in graph.nodes(data=True):
        is_direct = data.get('is_direct', False)
        color = '#6366f1' if is_direct else '#22d3ee'
        
        # Node size proportional to number of dependents (min 15, max 50)
        degree = degrees.get(node, 0)
        size = min(max(15, 15 + degree * 2), 50)
        
        version = data.get('version', 'unknown')
        title = f"{node} ({version})\nDependents: {degree}"
        
        net.add_node(node, label=node, title=title, color=color, size=size)
        
    for source, target in graph.edges():
        net.add_edge(source, target, color='#475569')
        
    return _clean_html(net.generate_html())


def generate_impact_graph(graph: nx.DiGraph, affected_nodes: set[str], removed_package: str) -> str:
    """Generate interactive HTML string for impact analysis graph."""
    net = _create_base_network()
    
    degrees = dict(graph.in_degree())
    
    for node, data in graph.nodes(data=True):
        degree = degrees.get(node, 0)
        size = min(max(15, 15 + degree * 2), 50)
        
        if node == removed_package:
            color = '#f87171'  # bright red
            size += 10
        elif node in affected_nodes:
            color = '#ef4444'  # red
        else:
            color = '#334155'  # dimmed
            
        version = data.get('version', 'unknown')
        title = f"{node} ({version})\nDependents: {degree}"
        
        net.add_node(node, label=node, title=title, color=color, size=size)
        
    for source, target in graph.edges():
        color = '#ef4444' if source in affected_nodes or source == removed_package else '#475569'
        net.add_edge(source, target, color=color)
        
    return _clean_html(net.generate_html())


def generate_package_graph(graph: nx.DiGraph, package_name: str) -> str:
    """Show subgraph of a specific package and its dependencies/dependents."""
    net = _create_base_network()
    
    if package_name not in graph:
        return _clean_html(net.generate_html())
        
    # 1 level up (dependents)
    predecessors = set(graph.predecessors(package_name))
    # all levels down (dependencies)
    descendants = set(nx.descendants(graph, package_name))
    
    subgraph_nodes = {package_name} | predecessors | descendants
    subgraph = graph.subgraph(subgraph_nodes)
    
    degrees = dict(subgraph.in_degree())
    
    for node, data in subgraph.nodes(data=True):
        degree = degrees.get(node, 0)
        size = min(max(15, 15 + degree * 2), 50)
        
        if node == package_name:
            color = '#f87171'
            size += 10
        elif node in predecessors:
            color = '#f59e0b'  # warning/orange for dependents
        else:
            color = '#22d3ee'
            
        version = data.get('version', 'unknown')
        title = f"{node} ({version})\nDependents: {degree}"
        
        net.add_node(node, label=node, title=title, color=color, size=size)
        
    for source, target in subgraph.edges():
        net.add_edge(source, target, color='#475569')
        
    return _clean_html(net.generate_html())


def generate_version_change_graph(
    graph: nx.DiGraph, changed_package: str, conflicting_packages: set[str], new_version: str
) -> str:
    """Generate interactive HTML graph for version simulation, highlighting conflicts."""
    net = _create_base_network()

    degrees = dict(graph.in_degree())

    for node, data in graph.nodes(data=True):
        degree = degrees.get(node, 0)
        size = min(max(15, 15 + degree * 2), 50)

        if node == changed_package:
            color = '#f59e0b'  # Amber for package being changed
            size += 10
            version = f"Target: {new_version} (was {data.get('version', 'unknown')})"
        elif node in conflicting_packages:
            color = '#ef4444'  # Red for problematic/conflicting packages
            size += 6
            version = data.get('version', 'unknown') + " (CONFLICT)"
        else:
            color = '#334155'  # Dimmed for unaffected
            version = data.get('version', 'unknown')

        title = f"{node} ({version})\nDependents: {degree}"
        net.add_node(node, label=node, title=title, color=color, size=size)

    for source, target in graph.edges():
        if source in conflicting_packages or target in conflicting_packages:
            color = '#ef4444'
        elif source == changed_package or target == changed_package:
            color = '#f59e0b'
        else:
            color = '#475569'
        net.add_edge(source, target, color=color)

    return _clean_html(net.generate_html())
