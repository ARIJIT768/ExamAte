import json

from django.db import models
from pgvector.django import VectorField


class CompatibleVectorField(VectorField):
    """
    Uses pgvector `vector` on PostgreSQL and falls back to JSON-encoded TEXT on SQLite
    so local dev & pytest can run migrations cleanly without requiring Postgres.
    """

    def db_type(self, connection):
        if connection.vendor == "postgresql":
            return super().db_type(connection)
        return "TEXT"

    def get_prep_value(self, value):
        if value is None:
            return None
        from django.db import connection

        if connection.vendor == "postgresql":
            return super().get_prep_value(value)
        if isinstance(value, str):
            return value
        return json.dumps([float(x) for x in value])

    def from_db_value(self, value, expression, connection):
        if value is None:
            return None
        if connection.vendor == "postgresql":
            return super().from_db_value(value, expression, connection)
        if isinstance(value, list):
            return value
        try:
            return json.loads(value)
        except Exception:
            return []


class CompatibleSearchVectorField(models.TextField):
    """Uses PostgreSQL `tsvector` in production and TEXT on SQLite."""

    def db_type(self, connection):
        if connection.vendor == "postgresql":
            return "tsvector"
        return "TEXT"
