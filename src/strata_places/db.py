"""Where the records are. `STRATA_DB_URL` or `PLACES_DATABASE_URL` names a database (the shared Postgres, which holds
schema `location` too); with neither, a SQLite file in the app's home, which has no history until one is put there."""

from sqlalchemy.orm import Session
from strata_python.db import Project, local_url

from strata_places import settings
from strata_places.models import SOURCE_SCHEMA, source

PROJECT = Project.load(__file__)


def default_url() -> str:
    return local_url(settings.SETTINGS)


def reading(s: Session) -> Session:
    """Point the session at the history: SQLite has no schemas, so there its tables sit beside the app's own."""
    if s.get_bind().dialect.name == "sqlite":
        # on the session, not one connection: a commit ends the connection and the next one must translate too
        s.bind = s.get_bind().execution_options(schema_translate_map={SOURCE_SCHEMA: None})
        source.create_all(s.connection())  # empty tables, so a new install shows "no history" rather than an error
        s.commit()
    return s
