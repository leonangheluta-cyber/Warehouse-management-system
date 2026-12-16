from sqlalchemy import delete
from sqlalchemy.orm import Session
from app.database import SessioneORM
from datetime import datetime


def pulisci_sessioni(session: Session):
    data = str(datetime.now().replace(microsecond=0))
    query_sessioni = delete(SessioneORM).where(SessioneORM.scadenza < data)
    session.execute(query_sessioni)
    session.commit()