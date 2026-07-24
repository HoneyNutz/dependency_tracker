import os
from flask import Blueprint, render_template, request, current_app, flash, redirect, url_for, jsonify, Response
from werkzeug.utils import secure_filename

from dependency_tracker.core.csv_parser import parse_csv
from dependency_tracker.core.policy_parser import parse_policy_csv
from dependency_tracker.core.constraint_solver import IterativeConstraintSolver
from dependency_tracker.core.graph_builder import DependencyGraphBuilder
from dependency_tracker.core.impact_analyzer import ImpactAnalyzer
from dependency_tracker.core.version_tracker import VersionTracker
from dependency_tracker.core.models import AllowableConstraint
from dependency_tracker.web.visualizer import generate_full_graph, generate_impact_graph, generate_package_graph, generate_version_change_graph

web_bp = Blueprint('web', __name__)

@web_bp.route('/')
def dashboard():
    history = current_app.db.get_upload_history()
    stats = None
    if current_app.graph_builder:
        stats = current_app.graph_builder.get_graph_stats()
        
    return render_template('dashboard.html', history=history, stats=stats, packages=current_app.packages)

@web_bp.route('/upload', methods=['POST'])
def upload():
    if 'file' not in request.files:
        flash('No file part', 'error')
        return redirect(url_for('web.dashboard'))
        
    file = request.files['file']
    if file.filename == '':
        flash('No selected file', 'error')
        return redirect(url_for('web.dashboard'))
        
    if file and file.filename.endswith('.csv'):
        # Parse CSV
        packages = parse_csv(file)
        
        # Save record
        current_app.db.record_upload(file.filename, len(packages))
        
        # Resolve full tree
        full_packages, full_deps = current_app.resolver.resolve_full_tree(packages)
        
        # Build graph
        gb = DependencyGraphBuilder()
        graph = gb.build_graph(full_packages, full_deps)
        
        # Save state
        current_app.graph_builder = gb
        current_app.packages = full_packages
        current_app.all_dependencies = full_deps
        
        current_app.db.save_packages(full_packages)
        current_app.db.save_dependencies(full_deps)
        
        flash('File successfully uploaded and processed', 'success')
        return redirect(url_for('web.dashboard'))
        
    flash('Invalid file type. Please upload a CSV.', 'error')
    return redirect(url_for('web.dashboard'))

@web_bp.route('/template')
def download_template():
    csv_data = "package_name,version\nflask,3.1.1\nrequests,2.32.3\npandas,2.2.3\nnumpy,\nclick,8.1.8\n"
    return Response(
        csv_data,
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=package_dependencies_template.csv"}
    )

@web_bp.route('/graph')
def graph():
    if not current_app.graph_builder:
        return render_template('graph.html', graph_html=None)
        
    graph_html = generate_full_graph(current_app.graph_builder.graph)
    packages = current_app.graph_builder.get_all_packages()
    return render_template('graph.html', graph_html=graph_html, packages=packages)

@web_bp.route('/graph/<package_name>')
def package_graph(package_name):
    if not current_app.graph_builder:
        return redirect(url_for('web.graph'))
        
    graph_html = generate_package_graph(current_app.graph_builder.graph, package_name)
    packages = current_app.graph_builder.get_all_packages()
    return render_template('graph.html', graph_html=graph_html, packages=packages, selected_package=package_name)

@web_bp.route('/impact')
def impact():
    if not current_app.graph_builder:
        return render_template('impact.html', results=None, packages=[])
        
    packages = current_app.graph_builder.get_all_packages()
    package_name = request.args.get('package')
    
    results = None
    graph_html = None
    
    if package_name and package_name in current_app.graph_builder.graph:
        analyzer = ImpactAnalyzer(current_app.graph_builder.graph)
        report = analyzer.analyze_removal(package_name)
        affected_nodes = analyzer.get_removal_subgraph(package_name)
        
        graph_html = generate_impact_graph(current_app.graph_builder.graph, affected_nodes, package_name)
        
        results = {
            'report': report,
            'graph_html': graph_html,
            'package_name': package_name
        }
        
    return render_template('impact.html', results=results, packages=packages)

@web_bp.route('/versions')
def versions():
    if not current_app.packages:
        return render_template('versions.html', summary=None, packages=[])
        
    tracker = VersionTracker(current_app.resolver)
    checked_packages = tracker.check_versions(current_app.packages)
    summary = tracker.get_version_summary(checked_packages)
    
    return render_template('versions.html', summary=summary, packages=checked_packages)

@web_bp.route('/api/packages')
def api_packages():
    if not current_app.graph_builder:
        return jsonify([])
    return jsonify(current_app.graph_builder.get_all_packages())

@web_bp.route('/api/impact/<package_name>')
def api_impact(package_name):
    if not current_app.graph_builder or package_name not in current_app.graph_builder.graph:
        return jsonify({'error': 'Package not found'}), 404
        
    analyzer = ImpactAnalyzer(current_app.graph_builder.graph)
    report = analyzer.analyze_removal(package_name)
    
    return jsonify({
        'package': report.removed_package,
        'severity': report.severity,
        'affected_count': report.total_affected,
        'orphaned_count': len(report.orphaned_packages)
    })

@web_bp.route('/version-analysis')
def version_analysis():
    if not current_app.graph_builder:
        return render_template('version_analysis.html', results=None, packages=[], available_versions=[])

    packages = current_app.graph_builder.get_all_packages()
    package_name = request.args.get('package')
    new_version = request.args.get('new_version')

    available_versions = []
    if package_name:
        try:
            available_versions = current_app.resolver.get_available_versions(package_name)
            # Sort newest first
            from packaging.version import parse as parse_ver
            available_versions = sorted(available_versions, key=lambda v: parse_ver(v), reverse=True)[:30]
        except Exception:
            available_versions = []

    results = None
    if package_name and new_version and package_name in current_app.graph_builder.graph:
        analyzer = ImpactAnalyzer(current_app.graph_builder.graph)
        report = analyzer.analyze_version_change(package_name, new_version, current_app.resolver)
        
        conflicting_pkgs = {c.source_package for c in report.conflicts} | {c.target_package for c in report.conflicts} - {package_name}
        graph_html = generate_version_change_graph(
            current_app.graph_builder.graph, package_name, conflicting_pkgs, new_version
        )
        
        results = {
            'report': report,
            'graph_html': graph_html,
            'package_name': package_name,
            'new_version': new_version
        }

    return render_template(
        'version_analysis.html',
        results=results,
        packages=packages,
        package_name=package_name,
        new_version=new_version,
        available_versions=available_versions
    )

@web_bp.route('/api/available-versions/<package_name>')
def api_available_versions(package_name):
    try:
        versions = current_app.resolver.get_available_versions(package_name)
        from packaging.version import parse as parse_ver
        sorted_versions = sorted(versions, key=lambda v: parse_ver(v), reverse=True)[:50]
        return jsonify(sorted_versions)
    except Exception:
        return jsonify([])

@web_bp.route('/policy', methods=['GET', 'POST'])
def policy():
    if request.method == 'POST':
        if 'file' in request.files and request.files['file'].filename:
            file = request.files['file']
            if file.filename.endswith('.csv'):
                try:
                    constraints = parse_policy_csv(file)
                    current_app.db.save_allowable_constraints(constraints)
                    flash(f'Successfully imported {len(constraints)} allowable version policy rules.', 'success')
                except Exception as e:
                    flash(f'Error parsing policy CSV: {str(e)}', 'error')
            else:
                flash('Please upload a valid CSV file.', 'error')
            return redirect(url_for('web.policy'))

        # Handle inline add policy
        pkg_name = request.form.get('package_name', '').strip()
        specifier = request.form.get('specifier', '').strip()
        notes = request.form.get('notes', '').strip()

        if pkg_name:
            try:
                current_app.db.save_allowable_constraints([
                    AllowableConstraint(package_name=pkg_name, specifier=specifier, notes=notes)
                ])
                flash(f'Saved allowable version rule for {pkg_name}.', 'success')
            except Exception as e:
                flash(f'Error saving policy rule: {str(e)}', 'error')
            return redirect(url_for('web.policy'))

    policies = current_app.db.get_allowable_constraints()
    packages = current_app.packages
    return render_template('policy.html', policies=policies, packages=packages, solver_result=None)

@web_bp.route('/policy/delete/<package_name>', methods=['POST'])
def delete_policy(package_name):
    cursor = current_app.db.conn.cursor()
    cursor.execute('DELETE FROM allowable_constraints WHERE package_name = ?', (package_name,))
    current_app.db.conn.commit()
    flash(f'Removed policy rule for {package_name}.', 'success')
    return redirect(url_for('web.policy'))

@web_bp.route('/policy/clear', methods=['POST'])
def clear_policies():
    current_app.db.clear_allowable_constraints()
    flash('Cleared all allowable version policy rules.', 'success')
    return redirect(url_for('web.policy'))

@web_bp.route('/policy/template')
def download_policy_template():
    csv_data = "package_name,allowable_specifier,notes\nflask,>=3.0.0,<3.2.0,Approved production range\nwerkzeug,>=3.0.0,Must be v3+\nclick,>=8.0.0,<9.0.0,Approved range\n"
    return Response(
        csv_data,
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=allowable_versions_template.csv"}
    )

@web_bp.route('/solve', methods=['POST'])
def solve_constraints():
    if not current_app.packages:
        flash('Please upload a current package list on the Dashboard first.', 'error')
        return redirect(url_for('web.policy'))

    policies = current_app.db.get_allowable_constraints()
    solver = IterativeConstraintSolver(current_app.resolver)
    solver_result = solver.solve(current_app.packages, policies)

    graph_html = None
    if solver_result.is_solvable and solver_result.resolved_packages:
        gb = DependencyGraphBuilder()
        graph = gb.build_graph(solver_result.resolved_packages, solver_result.resolved_dependencies)
        graph_html = generate_full_graph(graph)

    return render_template('policy.html', policies=policies, packages=current_app.packages, solver_result=solver_result, graph_html=graph_html)


