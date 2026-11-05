from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from app.core.config import get_settings

settings = get_settings()
engine = create_engine(settings.database_url, pool_pre_ping=True,
                       connect_args={'options': f'-c statement_timeout={settings.statement_timeout_ms}',
                                     'connect_timeout': 5})


def get_session():
    with Session(engine) as session:
        with session.begin():
            yield session
