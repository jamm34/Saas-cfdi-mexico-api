import os

from dotenv import load_dotenv
from sqlalchemy import create_engine, text

from sqlalchemy.orm import sessionmaker


load_dotenv()
DATABASE_URL = os.environ["DATABASE_URL"]


engine = create_engine(
    DATABASE_URL, 
    pool_pre_ping=True
)

SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    expire_on_commit=False
)

def get_db():
    with SessionLocal() as db:
        yield db #yield permite gestionar el ciclo de vida de la sesión y cerrarla al finalizar su utilización.

def test_connection():
    with engine.connect() as connection:
        result = connection.execute(
            text("SELECT current_database()"))
        return result.scalar()



