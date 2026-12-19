from fastapi import APIRouter, status, Query
from fastapi.exceptions import HTTPException
from app.database import UtenteORM, SessionDep
from app.schemas import Utente, UtenteOut, ModificaUtente, Paginazione, TotaleUtenti
from app.security import password_hash, ResponsabileDep, AddettoDep
from app.dependencies import UtenteDep
from sqlalchemy import select, func
from typing import Annotated

router = APIRouter(prefix="/utenti", tags=["UTENTI"])

@router.post("", response_model=UtenteOut, status_code=status.HTTP_201_CREATED)
def nuovo_utente(id_responsabile: ResponsabileDep, session: SessionDep, nuovo: Utente):
    username = nuovo.username.lower()
    query_utente = select(UtenteORM).where(UtenteORM.username == username)
    utente_trovato = session.scalars(query_utente).one_or_none()
    if utente_trovato is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Username gia presente")
    hash_utente = password_hash.hash(nuovo.password)
    nuovo_utente = UtenteORM(nome = nuovo.nome.capitalize(), hash_utente = hash_utente, username = username, ruolo = nuovo.ruolo)
    session.add(nuovo_utente)
    session.commit()
    return nuovo_utente


@router.get("", response_model=TotaleUtenti)
def mostra_utenti(id_responsabile: ResponsabileDep, paginazione: Annotated[Paginazione, Query()], session: SessionDep):
    query = select(UtenteORM).order_by(UtenteORM.id).offset(paginazione.skip).limit(paginazione.limit)
    utenti_trovati = session.scalars(query).all()
    query_totale = select(func.count(UtenteORM.id))
    totale = session.scalar(query_totale)
    return {"utenti": utenti_trovati, "totale": totale}


@router.get("/{id_utente}", response_model=UtenteOut)
def cerca_utente(id_responsabile: ResponsabileDep, utente: UtenteDep):
    return utente


@router.delete("/{id_utente}", response_model=UtenteOut)
def rimuovi_utente(id_responsabile: ResponsabileDep, utente: UtenteDep, session: SessionDep):
    if utente.movimenti:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="L'utente presenta movimenti")
    session.delete(utente)
    session.commit()
    return utente


@router.patch("/{id_utente}", response_model=UtenteOut)
def modifica_utente(id_responsabile: ResponsabileDep, utente: UtenteDep, session: SessionDep, nuovo: ModificaUtente):
    for field, value in nuovo.model_dump(exclude_unset=True).items():
        if not value:
            continue
        if field == "nome":
            value = value.capitalize()
        if field == "username":
            value = value.lower()
            query = select(UtenteORM).where(UtenteORM.username == value)
            utente_trovato = session.scalars(query).one_or_none()
            if utente_trovato is not None:
                    if utente_trovato.id != utente.id:
                        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Username gia in uso")
        setattr(utente, field, value)
    session.commit()
    return utente