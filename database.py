"""
database.py
Connects the Python application to the PostgreSQL database (exam_results_db).

Every screen of the PyQt6 application uses this one class to talk to the database.
- Connection details are read from db_config.ini (this file is NOT uploaded to GitHub).
- All queries use %s placeholders (parameterised queries) to prevent SQL injection.
- Changes are committed only when they succeed; otherwise they are rolled back.
"""

import configparser
import os
from contextlib import contextmanager

import psycopg2
import psycopg2.extras

CONFIG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "db_config.ini")


class Database:
    """Handles the connection to PostgreSQL and runs SQL for the rest of the app."""

    def __init__(self, config_file=CONFIG_FILE):
        self.__settings = self.__load_settings(config_file)   # private: hides the password
        self.__connection = None

    # ------------------------------------------------------------------ setup
    @staticmethod
    def __load_settings(config_file):
        if not os.path.exists(config_file):
            raise FileNotFoundError(
                f"{config_file} not found. Copy db_config.example.ini to db_config.ini "
                "and type your PostgreSQL password in it."
            )
        parser = configparser.ConfigParser()
        parser.read(config_file)
        section = parser["postgresql"]
        return {
            "host": section.get("host", "localhost"),
            "port": section.getint("port", 5432),
            "dbname": section.get("dbname", "exam_results_db"),
            "user": section.get("user", "postgres"),
            "password": section.get("password", ""),
        }

    def connect(self):
        """Open the connection (only once)."""
        if self.__connection is None or self.__connection.closed:
            self.__connection = psycopg2.connect(**self.__settings)
        return self.__connection

    def close(self):
        if self.__connection is not None and not self.__connection.closed:
            self.__connection.close()

    @property
    def is_connected(self):
        return self.__connection is not None and not self.__connection.closed

    # ---------------------------------------------------------- read queries
    def fetch_all(self, sql, params=None):
        """Run a SELECT and return all rows as a list of dictionaries."""
        conn = self.connect()
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(sql, params)
            rows = cur.fetchall()
        conn.commit()              # end the read-only transaction
        return [dict(r) for r in rows]

    def fetch_one(self, sql, params=None):
        """Run a SELECT and return the first row as a dictionary (or None)."""
        rows = self.fetch_all(sql, params)
        return rows[0] if rows else None

    # --------------------------------------------------------- write queries
    def execute(self, sql, params=None):
        """
        Run INSERT / UPDATE / DELETE.
        Returns the RETURNING row (as a dict) if the SQL has one, otherwise the row count.
        Commits on success, rolls back on error.
        """
        conn = self.connect()
        try:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                cur.execute(sql, params)
                result = dict(cur.fetchone()) if cur.description else cur.rowcount
            conn.commit()
            return result
        except Exception:
            conn.rollback()
            raise

    def call_procedure(self, name, params=()):
        """Run a stored procedure, e.g. call_procedure('sp_publish_results', (12,))."""
        placeholders = ", ".join(["%s"] * len(params))
        conn = self.connect()
        try:
            with conn.cursor() as cur:
                cur.execute(f"CALL {name}({placeholders})", params)
            conn.commit()
            return conn.notices[-1].strip() if conn.notices else "Done"
        except Exception:
            conn.rollback()
            raise

    @contextmanager
    def transaction(self):
        """
        Group several statements into ONE transaction:
            with db.transaction() as cur:
                cur.execute(...)
                cur.execute(...)
        Everything is committed together, or everything is rolled back.
        """
        conn = self.connect()
        cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        try:
            yield cur
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            cur.close()

    @staticmethod
    def error_message(error):
        """Turn a PostgreSQL error into a short message for the user."""
        text = getattr(error, "pgerror", None) or str(error)
        return text.split("\n")[0].replace("ERROR:", "").strip()
