from app.security import password_hash, controllo_presenza_password
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.database import UtenteORM, engine


def inserisci_seed():
    password_gestionale = controllo_presenza_password()
    with Session(engine) as session:
        query_responsabile = select(UtenteORM).where(UtenteORM.username == "leon.l")
        responsabile_trovato = session.scalars(query_responsabile).one_or_none()
        if responsabile_trovato is None:
            hash_password_gestionale = password_hash.hash(password_gestionale)
            utente_responsabile = UtenteORM(nome = "Leon", hash_utente = hash_password_gestionale, username = "leon.l", ruolo = "responsabile")
            session.add(utente_responsabile)
            session.commit()