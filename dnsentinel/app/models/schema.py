"""
Additive schema upgrades, since the project has no migration tool.

create_all() only creates missing tables; upgrade_schema() also adds the
columns models gained after their table was created, and widens VARCHAR
columns that became TEXT. It never drops, renames or narrows anything, so
it is safe to run on every deploy (app/scripts/init_db.py does).

It also encrypts the secrets stored in plaintext before their column became
an EncryptedText (the Cloudflare API tokens), and makes the first account
the admin in databases from before accounts had roles.
"""
from sqlalchemy import inspect, select, text, type_coerce, update, Text, String
from sqlalchemy.schema import CreateColumn
from sqlalchemy.types import TypeDecorator

from app.config.config import is_encrypted_secret
from app.models.models import EncryptedText, User


def upgrade_schema(db):
    """Bring the database up to the models. Returns a list of the changes made."""
    db.create_all()

    engine = db.engine
    inspector = inspect(engine)
    quote = engine.dialect.identifier_preparer.quote
    changes = []

    with engine.begin() as conn:
        for table in db.metadata.sorted_tables:
            existing = {col['name']: col for col in inspector.get_columns(table.name)}
            for column in table.columns:
                current = existing.get(column.name)
                if current is None:
                    ddl = CreateColumn(column).compile(dialect=engine.dialect)
                    conn.execute(text(f'ALTER TABLE {quote(table.name)} ADD COLUMN {ddl}'))
                    changes.append(f'added {table.name}.{column.name}')
                elif _needs_widening(current['type'], column.type) and engine.dialect.name == 'mysql':
                    # SQLite doesn't enforce VARCHAR lengths, so only MySQL needs this.
                    ddl = CreateColumn(column).compile(dialect=engine.dialect)
                    conn.execute(text(f'ALTER TABLE {quote(table.name)} MODIFY COLUMN {ddl}'))
                    changes.append(f'widened {table.name}.{column.name} to TEXT')

    changes += _encrypt_plaintext_secrets(db)
    changes += _ensure_admin(db)
    return changes


def _ensure_admin(db):
    if db.session.query(User.id).filter(User.is_admin.is_(True)).first():
        return []
    first = db.session.query(User).order_by(User.id).first()
    if first is None:  # a fresh install: the installer makes the admin
        return []
    first.is_admin = True
    db.session.commit()
    return [f'made {first.email} the admin']


def _needs_widening(db_type, model_type):
    if isinstance(model_type, TypeDecorator):
        model_type = model_type.impl_instance
    return isinstance(model_type, Text) and isinstance(db_type, String) and not isinstance(db_type, Text)


def _encrypt_plaintext_secrets(db):
    changes = []
    with db.engine.begin() as conn:
        for table in db.metadata.sorted_tables:
            for column in table.columns:
                if not isinstance(column.type, EncryptedText):
                    continue
                (key,) = table.primary_key.columns
                # Read the raw values: the column's own type would decrypt them.
                rows = conn.execute(
                    select(key, type_coerce(column, column.type.impl_instance)).where(column.is_not(None))
                ).all()
                plain = [(row_id, value) for row_id, value in rows if not is_encrypted_secret(value)]
                for row_id, value in plain:
                    # Written through the column's type, which encrypts it.
                    conn.execute(update(table).where(key == row_id).values({column.name: value}))
                if plain:
                    changes.append(f'encrypted {len(plain)} {table.name}.{column.name}')
    return changes
