from fastapi import APIRouter, Query
from sqlalchemy import select, func
from app.security import ResponsabileDep
from app.database import MovimentoORM, SessionDep
from app.dependencies import  UtenteDep
from app.schemas import MovimentoOut, TotaleMovimentoCompleto, PaginazioneDataEMovimento, TotaleMovimento
from typing import Annotated

router = APIRouter(prefix="/movimenti", tags=["MOVIMENTI"])


@router.get("", response_model=TotaleMovimentoCompleto)
def movimenti_completo(paginazione: Annotated[PaginazioneDataEMovimento, Query()], id_responsabile: ResponsabileDep, session: SessionDep):
    query_movimenti = select(MovimentoORM).order_by(MovimentoORM.id).offset(paginazione.skip).limit(paginazione.limit)
    query_totale = select(func.count(MovimentoORM.id))
    if paginazione.data is not None:
        query_movimenti = query_movimenti.where(MovimentoORM.data.startswith(paginazione.data))
        query_totale = query_totale.where(MovimentoORM.data.startswith(paginazione.data))
    if paginazione.tipo_movimento is not None:
        query_movimenti = query_movimenti.where(MovimentoORM.tipo == paginazione.tipo_movimento)
        query_totale = query_totale.where(MovimentoORM.tipo == paginazione.tipo_movimento)
    movimenti = session.scalars(query_movimenti).all()
    totale = session.scalar(query_totale)
    return {"movimenti": movimenti, "totale": totale}


@router.get("/{id_utente}", response_model=TotaleMovimento)
def movimenti_utente(paginazione: Annotated[PaginazioneDataEMovimento, Query()], id_responsabile: ResponsabileDep, utente: UtenteDep, session: SessionDep):
    query_movimenti = select(MovimentoORM).where(MovimentoORM.id_utente == utente.id).order_by(MovimentoORM.id).offset(paginazione.skip).limit(paginazione.limit)
    query_totale = select(func.count(MovimentoORM.id)).where(MovimentoORM.id_utente == utente.id)
    if paginazione.tipo_movimento is not None:
        query_movimenti = query_movimenti.where(MovimentoORM.tipo == paginazione.tipo_movimento)
        query_totale = query_totale.where(MovimentoORM.tipo == paginazione.tipo_movimento)
    if paginazione.data is not None:
        query_movimenti = query_movimenti.where(MovimentoORM.data.startswith(paginazione.data))
        query_totale = query_totale.where(MovimentoORM.data.startswith(paginazione.data))
    movimenti = session.scalars(query_movimenti).all()
    totale = session.scalar(query_totale)
    return {"movimenti": movimenti, "totale": totale}
