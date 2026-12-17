from fastapi import APIRouter, status, Depends
from fastapi.security import HTTPAuthorizationCredentials
from fastapi.exceptions import HTTPException
from app.database import SessioneORM, SessionDep
from app.security import schema_bearer, calcolo_hash_token
from sqlalchemy import select
from datetime import datetime


router = APIRouter(prefix="/logout", tags=["LOGOUT"])


@router.delete("", status_code=status.HTTP_200_OK)
def logout(session: SessionDep, credenziali: HTTPAuthorizationCredentials = Depends(schema_bearer)):
    data = str(datetime.now().replace(microsecond=0))
    token = credenziali.credentials
    token_hash = calcolo_hash_token(token)
    query_sessione = select(SessioneORM).where(SessioneORM.token == token_hash)
    sessione_utente = session.scalars(query_sessione).one_or_none()
    if not sessione_utente:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Utente non loggato")
    if sessione_utente.scadenza < data:
        session.delete(sessione_utente)
        session.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token scaduto")
    nome = sessione_utente.utente.nome
    session.delete(sessione_utente)
    session.commit()
    return {"messaggio": f"{nome} ha eseguito il logout"}
