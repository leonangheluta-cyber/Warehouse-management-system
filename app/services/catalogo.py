from datetime import datetime
from app.database import MovimentoORM, ArticoloORM
from sqlalchemy.orm import Session


def preleva_quantita(session: Session, quantita_richiesta: int, articolo: ArticoloORM, id_utente: int):
    data_movimento = str(datetime.now().replace(microsecond=0))
    if quantita_richiesta >= articolo.quantita:
        rimanenza = quantita_richiesta - articolo.quantita
        quantita_movimento = articolo.quantita
        articolo.quantita = 0
    else:
        articolo.quantita -= quantita_richiesta
        quantita_movimento = quantita_richiesta
        rimanenza = 0
    articolo.data_ultimo_movimento = data_movimento
    nuovo_movimento = crea_movimento(id_utente, articolo.id, quantita_movimento, "prelievo", data_movimento, articolo.quantita)
    session.add(nuovo_movimento)
    session.commit()
    return rimanenza, nuovo_movimento


def carica_quantita(session: Session, quantita_richiesta: int, articolo: ArticoloORM, id_utente: int):
    data_movimento = str(datetime.now().replace(microsecond=0))
    articolo.quantita += quantita_richiesta
    articolo.data_ultimo_movimento = data_movimento
    nuovo_movimento = crea_movimento(id_utente, articolo.id, quantita_richiesta, "carico", data_movimento, articolo.quantita)
    session.add(nuovo_movimento)
    session.commit()
    return nuovo_movimento


def rettifica_quantita(session: Session, quantita: int, articolo: ArticoloORM, id_responsabile: int):
    data_movimento = str(datetime.now().replace(microsecond=0))
    if quantita == articolo.quantita:
        return None
    differenza_quantita = quantita - articolo.quantita
    articolo.quantita = quantita
    articolo.data_ultimo_movimento = data_movimento
    nuovo_movimento = crea_movimento(id_responsabile, articolo.id, differenza_quantita, "rettifica", data_movimento, articolo.quantita)
    session.add(nuovo_movimento)
    session.commit()
    return nuovo_movimento


def aggiungi_nuovo_articolo(session: Session, dati_articolo, id_utente: int):
    data_movimento = str(datetime.now().replace(microsecond=0))
    dati_articolo["categoria"] = dati_articolo["categoria"].lower()
    nuovo_articolo = ArticoloORM(**dati_articolo, data_inserimento = data_movimento, data_ultimo_movimento = data_movimento)
    nuovo_movimento = MovimentoORM(id_utente = id_utente, articolo = nuovo_articolo, quantita = nuovo_articolo.quantita, tipo = "nuovo articolo", data = data_movimento, giacenza_dopo_movimento = nuovo_articolo.quantita)
    session.add_all([nuovo_articolo, nuovo_movimento])
    session.commit()
    return nuovo_articolo, nuovo_movimento


def crea_movimento(id_utente_movimento, id_articolo_movimento, quantita_movimento, tipo_movimento, data_movimento, giacenza_post):
    nuovo_movimento = MovimentoORM(id_utente = id_utente_movimento, id_articolo = id_articolo_movimento, quantita = quantita_movimento, tipo = tipo_movimento, data = data_movimento, giacenza_dopo_movimento = giacenza_post)
    return nuovo_movimento