from alembic import context

from app.core.config import Settings
from app.db.engine import connect
from app.db.models import Base

engine = connect(context.config.attributes.get("settings") or Settings())
try:
    with engine.begin() as connection:
        context.configure(
            connection=connection, target_metadata=Base.metadata, render_as_batch=True
        )
        context.run_migrations()
finally:
    engine.dispose()
