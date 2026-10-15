"""Regression tests for non-destructive SQLite upgrades in the isolated test database."""

import sqlite3

import pytest

from sqlalchemy import Text

import employee_dialogue as app_module

from employee_dialogue import COMMENT_MAX_LENGTH
from employee_dialogue import Entry
from employee_dialogue import _initialize_database
from employee_dialogue import app
from employee_dialogue import database


def test_current_database_preserves_all_rows_and_table(client):
    with app.app_context():
        entry = Entry(
            name="Existing employee",
            email="existing@example.com",
            message="Legacy submission must survive",
            objective_rating="Achieved objective",
            objective_comment="x" * COMMENT_MAX_LENGTH,
            technical_rating="Meets expectations",
            project_rating="Meets expectations",
            methodology_rating="Meets expectations",
        )
        for column in Entry.__table__.columns:
            if isinstance(column.type, Text) and column.name != "objective_comment":
                setattr(entry, column.name, f"Preserve {column.name}")
        database.session.add(entry)
        database.session.commit()
        with database.engine.connect() as conn:
            before = conn.exec_driver_sql("SELECT * FROM entry").fetchall()
            table_before = conn.exec_driver_sql(
                "SELECT rootpage, sql FROM sqlite_master WHERE name = 'entry'"
            ).fetchone()

        _initialize_database()
        _initialize_database()

        with database.engine.connect() as conn:
            assert conn.exec_driver_sql("SELECT * FROM entry").fetchall() == before
            assert conn.exec_driver_sql(
                "SELECT rootpage, sql FROM sqlite_master WHERE name = 'entry'"
            ).fetchone() == table_before


def test_legacy_database_upgrades_in_place_before_request(client, monkeypatch):
    with app.app_context():
        database.session.remove()
        database.drop_all()
        with database.engine.begin() as conn:
            conn.exec_driver_sql(
                """
                CREATE TABLE entry (
                    id INTEGER PRIMARY KEY,
                    name VARCHAR(120) NOT NULL,
                    email VARCHAR(120) NOT NULL,
                    message TEXT NOT NULL,
                    goals_2026 TEXT NOT NULL,
                    manager_general_comments TEXT NOT NULL,
                    created_at DATETIME,
                    updated_at DATETIME
                )
                """
            )
            conn.exec_driver_sql(
                """
                INSERT INTO entry VALUES (
                    42, 'Existing employee', 'existing@example.com',
                    'Original legacy message', 'Original goals', 'Original manager comments',
                    '2026-01-02 03:04:05', '2026-02-03 04:05:06'
                )
                """
            )
            conn.exec_driver_sql("CREATE INDEX legacy_email_index ON entry (email)")
            before = conn.exec_driver_sql("SELECT * FROM entry").mappings().one()
            rootpage = conn.exec_driver_sql(
                "SELECT rootpage FROM sqlite_master WHERE name = 'entry'"
            ).scalar_one()

    monkeypatch.setattr(app_module, "_SCHEMA_READY_CHECKED", False)
    assert client.get("/").status_code == 302

    with app.app_context():
        _initialize_database()
        with database.engine.connect() as conn:
            after = conn.exec_driver_sql("SELECT * FROM entry").mappings().one()
            assert all(after[key] == value for key, value in before.items())
            assert conn.exec_driver_sql(
                "SELECT rootpage FROM sqlite_master WHERE name = 'entry'"
            ).scalar_one() == rootpage
            assert conn.exec_driver_sql(
                "SELECT name FROM sqlite_master WHERE name = 'legacy_email_index'"
            ).scalar_one() == "legacy_email_index"
            assert conn.exec_driver_sql(
                "SELECT COUNT(*) FROM sqlite_master WHERE name = 'entry_old'"
            ).scalar_one() == 0

        entry = database.session.get(Entry, 42)
        assert entry is not None
        entry.objective_comment = "x" * COMMENT_MAX_LENGTH
        entry.goals_2026 = "g" * COMMENT_MAX_LENGTH
        database.session.add(
            Entry(
                name="New employee",
                email="new@example.com",
                objective_rating="Achieved objective",
                objective_comment="New assessment",
                technical_rating="Meets expectations",
                project_rating="Meets expectations",
                methodology_rating="Meets expectations",
            )
        )
        database.session.commit()
        database.session.expire_all()
        assert entry.objective_comment == "x" * COMMENT_MAX_LENGTH
        assert entry.goals_2026 == "g" * COMMENT_MAX_LENGTH
        assert entry.message == "Original legacy message"
        assert Entry.query.count() == 2


def test_failed_upgrade_rolls_back_column_additions(client, caplog):
    with app.app_context():
        database.session.remove()
        database.drop_all()
        with database.engine.begin() as conn:
            conn.exec_driver_sql(
                """
                CREATE TABLE entry (
                    id INTEGER PRIMARY KEY,
                    name TEXT NOT NULL,
                    email TEXT NOT NULL,
                    message TEXT NOT NULL,
                    workflow_status TEXT NOT NULL
                )
                """
            )
            conn.exec_driver_sql(
                "INSERT INTO entry VALUES (42, 'Employee', 'employee@example.com', 'Keep me', '')"
            )
            conn.exec_driver_sql(
                """
                CREATE TRIGGER prevent_status_update BEFORE UPDATE ON entry
                BEGIN
                    SELECT RAISE(ABORT, 'Simulated migration failure');
                END
                """
            )
            before = conn.exec_driver_sql("SELECT * FROM entry").fetchall()
            schema_before = conn.exec_driver_sql("PRAGMA table_info(entry)").fetchall()

        with pytest.raises(sqlite3.IntegrityError, match="Simulated migration failure"):
            _initialize_database()

        with database.engine.connect() as conn:
            assert conn.exec_driver_sql("SELECT * FROM entry").fetchall() == before
            assert conn.exec_driver_sql("PRAGMA table_info(entry)").fetchall() == schema_before
        assert "Database schema upgrade failed; changes rolled back." in caplog.text
