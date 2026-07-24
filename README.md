# 🔍 Dependency Tracker (DepTracker)

A web-based tool for tracking, visualizing, and analyzing Python package dependency trees, version migration impacts, and policy constraints in development environments.

Built with **Python 3.13**, **UV**, **Flask**, **NetworkX**, and **Pyvis**.

---

## 🌟 Key Features

1. **CSV Dependency Tree Resolution**: Upload a CSV of package dependencies (`package_name,version`) and resolve full transitive dependency trees directly from PyPI.
2. **Interactive Graph Visualization**: Explore dependency trees with interactive physics, color-coded node types (direct vs. transitive), and per-package subgraphs.
3. **Package Removal Impact Analysis**: Simulate removing any package to identify affected direct dependents, orphaned sub-dependencies, and blast-radius severity.
4. **Version Migration Conflict Analysis**: Test upgrading or changing a package version to instantly detect inter-package specifier violations and problematic dependencies.
5. **Allowable Versions & Iterative Constraint Solver**: Upload or configure allowable version bounds (`flask>=3.0.0,<3.2.0`, `numpy<2.0.0`). The engine uses backtracking search to find a conflict-free package version matrix across interconnected packages.
6. **CSV Templates**: Instant downloads for sample Dependency CSV and Allowable Version Policy CSV files.

---

## 🚀 Quick Start

### 1. Prerequisites
- [UV](https://github.com/astral-sh/uv) package manager installed

### 2. Install Dependencies
```bash
uv sync
```

### 3. Run Application
```bash
uv run python -m dependency_tracker
```
Open **http://127.0.0.1:5000** in your browser.

---

## 🧪 Interconnected Package Matrix Test Scenario (Numpy Example)

To test how DepTracker handles a highly interconnected package matrix when a core package is restricted:

1. Upload `data/numpy_interconnected_matrix.csv` on the **Dashboard**.
2. Go to **Allowable Versions** and upload `data/numpy_restriction_policy.csv` (restricting `numpy<2.0.0`).
3. Click **⚡ Run Iterative Constraint Solver**.
4. The solver backtracks through candidate versions for `pandas`, `scipy`, `matplotlib`, `scikit-learn`, and `numpy` to generate a conflict-free resolution matrix.

---

## 🛠️ Running Tests

```bash
uv run pytest tests/ -v
```

---

## 📁 Project Structure

```
dependency_tracker/
├── pyproject.toml
├── README.md
├── data/
│   ├── example.csv
│   ├── numpy_interconnected_matrix.csv
│   └── numpy_restriction_policy.csv
├── src/
│   └── dependency_tracker/
│       ├── core/
│       │   ├── models.py
│       │   ├── csv_parser.py
│       │   ├── policy_parser.py
│       │   ├── pypi_resolver.py
│       │   ├── graph_builder.py
│       │   ├── impact_analyzer.py
│       │   ├── constraint_solver.py
│       │   └── version_tracker.py
│       ├── db/
│       │   └── database.py
│       └── web/
│           ├── app.py
│           ├── routes.py
│           ├── visualizer.py
│           ├── templates/
│           └── static/
└── tests/
```
