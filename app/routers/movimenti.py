from fastapi import APIRouter, status, Query
from fastapi.exceptions import HTTPException
from sqlalchemy import select
from app.security import ResponsabileDep
from app.database import MovimentoORM, SessionDep
from app.dependencies import  UtenteDep
from app.schemas import MovimentoOut, MovimentoCompletoOut, PaginazioneDataEMovimento
from typing import Annotated

router = APIRouter(prefix="/movimenti", tags=["MOVIMENTI"])

TIPI_MOVIMENTO = ["carico", "prelievo", "nuovo articolo", "rettifica"]


@router.get("", response_model=list[MovimentoCompletoOut])
def movimenti_completo(paginazione: Annotated[PaginazioneDataEMovimento, Query()], id_responsabile: ResponsabileDep, session: SessionDep):
    query_movimenti = select(MovimentoORM).order_by(MovimentoORM.id).offset(paginazione.skip).limit(paginazione.limit)
    if paginazione.data is not None:
        query_movimenti = query_movimenti.where(MovimentoORM.data.startswith(paginazione.data))
    if paginazione.tipo_movimento is not None:
        if paginazione.tipo_movimento not in TIPI_MOVIMENTO:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Tipo movimento non valido")
        query_movimenti = query_movimenti.where(MovimentoORM.tipo == paginazione.tipo_movimento)
    movimenti = session.scalars(query_movimenti).all()
    return movimenti

@router.get("/{id_utente}", response_model=list[MovimentoOut])
def movimenti_utente(paginazione: Annotated[PaginazioneDataEMovimento, Query()], id_responsabile: ResponsabileDep, utente: UtenteDep, session: SessionDep):
    query_movimenti = select(MovimentoORM).where(MovimentoORM.id_utente == utente.id).order_by(MovimentoORM.id).offset(paginazione.skip).limit(paginazione.limit)
    if paginazione.tipo_movimento is not None:
        if paginazione.tipo_movimento not in TIPI_MOVIMENTO:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Tipo movimento non valido")
        query_movimenti = query_movimenti.where(MovimentoORM.tipo == paginazione.tipo_movimento)
    if paginazione.data is not None:
        query_movimenti = query_movimenti.where(MovimentoORM.data.startswith(paginazione.data))
    movimenti = session.scalars(query_movimenti).all()
    return movimenti
