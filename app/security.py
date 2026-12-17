from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi import Depends, status
from fastapi.exceptions import HTTPException
from app.database import SessioneORM, UtenteORM, SessionDep
from sqlalchemy import select
from datetime import datetime
from pwdlib import PasswordHash
from typing import Annotated
from pathlib import Path
from dotenv import load_dotenv
import os
import hashlib


password_hash = PasswordHash.recommended()

schema_bearer = HTTPBearer()


def calcolo_hash_token(token):
    sha256 = hashlib.sha256()
    token_bytes = bytes(token, "utf-8")
    sha256.update(token_bytes)
    token_hash = sha256.hexdigest()
    return token_hash


def controlla_token(session: SessionDep, credenziali: HTTPAuthorizationCredentials = Depends(schema_bearer)):
    token = credenziali.credentials
    token_hash = calcolo_hash_token(token)
    query_sessione = select(SessioneORM).where(SessioneORM.token == token_hash)
    sessione_trovata = session.scalars(query_sessione).one_or_none()
    if sessione_trovata is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token non valido")
    scadenza = datetime.fromisoformat(sessione_trovata.scadenza)
    if scadenza > datetime.now().replace(microsecond=0):
        return sessione_trovata.id_utente
    else:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token scaduto")


def controlla_ruolo_addetto_responsabile(session: SessionDep, id_utente: int = Depends(controlla_token)):
    query_utente = select(UtenteORM).where(UtenteORM.id == id_utente)
    utente_trovato = session.scalars(query_utente).one_or_none()
    if utente_trovato is not None:
        if utente_trovato.ruolo not in ["addetto", "responsabile"]:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Azione negata")
        else:
            return id_utente
    else:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Utente non trovato")


def controlla_ruolo_responsabile(session: SessionDep, id_utente: int = Depends(controlla_token)):
    query_responsabile = select(UtenteORM).where(UtenteORM.id == id_utente)
    responsabile_trovato = session.scalars(query_responsabile).one_or_none()
    if responsabile_trovato is not None:
        if responsabile_trovato.ruolo != "responsabile":
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Azione negata")
        else:
            return id_utente
    else:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Utente non trovato")


def controllo_presenza_password():
    path_env = Path.home()/"Secret"/".env"
    load_dotenv(dotenv_path=path_env)
    password = os.environ.get("PASSWORD_RESPONSABILE")
    if not password:
        raise RuntimeError("Manca password responsabile nel .env")
    return password


ResponsabileDep = Annotated[int, Depends(controlla_ruolo_responsabile)]
AddettoDep = Annotated[int, Depends(controlla_ruolo_addetto_responsabile)]