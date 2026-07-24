from __future__ import annotations
import sqlite3
import json
from datetime import datetime, timedelta
from dependency_tracker.core.models import Package, Dependency, AllowableConstraint

class Database:
    def __init__(self, db_path: str = 'dependency_tracker.db'):
        self.db_path = db_path
        self.conn = sqlite3.connect(db_path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self._create_tables()

    def _create_tables(self):
        cursor = self.conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS packages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                version TEXT,
                is_direct BOOLEAN,
                summary TEXT,
                latest_version TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(name, version)
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS dependencies (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                parent_name TEXT,
                parent_version TEXT,
                child_name TEXT,
                version_specifier TEXT,
                is_optional BOOLEAN,
                UNIQUE(parent_name, parent_version, child_name)
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS pypi_cache (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                package_name TEXT,
                version TEXT,
                response_json TEXT,
                fetched_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(package_name, version)
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS upload_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                filename TEXT,
                package_count INTEGER,
                uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS allowable_constraints (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                package_name TEXT NOT NULL UNIQUE,
                specifier TEXT,
                notes TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        self.conn.commit()

    def save_packages(self, packages: list[Package]):
        cursor = self.conn.cursor()
        for p in packages:
            cursor.execute('''
                INSERT INTO packages (name, version, is_direct, summary, latest_version)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(name, version) DO UPDATE SET
                    is_direct=excluded.is_direct,
                    summary=excluded.summary,
                    latest_version=excluded.latest_version
            ''', (p.name, p.version, p.is_direct, p.summary, p.latest_version))
        self.conn.commit()

    def save_dependencies(self, dependencies: list[Dependency]):
        cursor = self.conn.cursor()
        for d in dependencies:
            cursor.execute('''
                INSERT OR REPLACE INTO dependencies 
                (parent_name, parent_version, child_name, version_specifier, is_optional)
                VALUES (?, ?, ?, ?, ?)
            ''', (d.parent_name, d.parent_version, d.child_name, d.version_specifier, d.is_optional))
        self.conn.commit()

    def get_cached_response(self, name: str, version: str | None) -> dict | None:
        cursor = self.conn.cursor()
        v = version if version else ''
        cursor.execute('''
            SELECT response_json, fetched_at FROM pypi_cache 
            WHERE package_name = ? AND version = ?
        ''', (name, v))
        row = cursor.fetchone()
        
        if row:
            fetched_at = datetime.fromisoformat(row['fetched_at'])
            if datetime.now() - fetched_at < timedelta(hours=24):
                return json.loads(row['response_json'])
        return None

    def cache_response(self, name: str, version: str | None, response: dict):
        cursor = self.conn.cursor()
        v = version if version else ''
        cursor.execute('''
            INSERT INTO pypi_cache (package_name, version, response_json, fetched_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(package_name, version) DO UPDATE SET
                response_json=excluded.response_json,
                fetched_at=excluded.fetched_at
        ''', (name, v, json.dumps(response), datetime.now().isoformat()))
        self.conn.commit()

    def record_upload(self, filename: str, package_count: int):
        cursor = self.conn.cursor()
        cursor.execute('''
            INSERT INTO upload_history (filename, package_count)
            VALUES (?, ?)
        ''', (filename, package_count))
        self.conn.commit()

    def get_upload_history(self) -> list[dict]:
        cursor = self.conn.cursor()
        cursor.execute('SELECT * FROM upload_history ORDER BY uploaded_at DESC')
        return [dict(row) for row in cursor.fetchall()]

    def save_allowable_constraints(self, constraints: list[AllowableConstraint]):
        cursor = self.conn.cursor()
        for c in constraints:
            cursor.execute('''
                INSERT INTO allowable_constraints (package_name, specifier, notes)
                VALUES (?, ?, ?)
                ON CONFLICT(package_name) DO UPDATE SET
                    specifier=excluded.specifier,
                    notes=excluded.notes
            ''', (c.package_name, c.specifier, c.notes))
        self.conn.commit()

    def get_allowable_constraints(self) -> list[AllowableConstraint]:
        cursor = self.conn.cursor()
        cursor.execute('SELECT package_name, specifier, notes FROM allowable_constraints ORDER BY package_name ASC')
        return [
            AllowableConstraint(package_name=row['package_name'], specifier=row['specifier'], notes=row['notes'])
            for row in cursor.fetchall()
        ]

    def clear_allowable_constraints(self):
        cursor = self.conn.cursor()
        cursor.execute('DELETE FROM allowable_constraints')
        self.conn.commit()

    def clear_data(self):
        cursor = self.conn.cursor()
        cursor.execute('DELETE FROM packages')
        cursor.execute('DELETE FROM dependencies')
        self.conn.commit()

    def close(self):
        self.conn.close()
