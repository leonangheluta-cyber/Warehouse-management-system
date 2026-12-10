from pydantic import BaseModel, Field
from typing import Literal

#------- Pydantic class -------

class Articolo(BaseModel):
    nome: str = Field(min_length = 2)
    prezzo: float = Field(gt = 0)
    categoria: str = Field(min_length = 2)
    quantita: int = Field(gt = 0)

class ModificaArticolo(BaseModel):
    nome: str | None = Field(default = None, min_length = 2)
    prezzo: float | None = Field(default = None, gt = 0)
    categoria: str | None = Field(default = None, min_length = 2)

class CaricoPrelievo(BaseModel):
    quantita: int = Field(gt = 0)

class RettificaQuantita(BaseModel):
    quantita: int = Field(ge=0)

class Utente(BaseModel):
    nome: str = Field(min_length = 2)
    username: str = Field(min_length=3, max_length=15)
    ruolo: Literal["addetto", "responsabile"]
    password: str = Field(min_length = 8)

class LoginUtente(BaseModel):
    username: str 
    password: str 

class ModificaUtente(BaseModel):
    nome: str | None = Field(default=None, min_length=2)
    username: str | None =  Field(default = None, min_length=3, max_length=15)
    ruolo: Literal["addetto", "responsabile"] | None = None


#------- response_model UTENTI ----------


class UtenteOut(BaseModel):
    id: int
    nome: str
    username: str
    ruolo: str

class TotaleUtenti(BaseModel):
    utenti: list[UtenteOut]
    totale: int

class UtenteMovimento(BaseModel):
    id: int
    nome: str


#------- response_model ARTICOLI ----------


class ArticoloOut(BaseModel):
    id: int
    nome: str
    categoria: str
    prezzo: float
    quantita: int
    data_inserimento: str
    data_ultimo_movimento: str

class ArticoloConMovimento(BaseModel):
    articolo: ArticoloOut
    movimento: MovimentoOut | None = None

class ArticoloPrelevatoOut(BaseModel):
    articolo: ArticoloOut
    movimento: MovimentoOut
    da_prelevare: int

class ArticoloMovimento(BaseModel):
    nome: str

class CatalogoOut(BaseModel):
    articoli: list[ArticoloOut]
    totale: int
    
#------- response_model MOVIMENTI ----------


class MovimentoOut(BaseModel):
    id: int
    id_utente: int
    id_articolo: int
    quantita: int
    tipo: str
    data: str
    giacenza_dopo_movimento: int

class TotaleMovimento(BaseModel):
    movimenti: list[MovimentoOut]
    totale: int

class MovimentoCompletoOut(BaseModel):
    id: int
    quantita: int
    tipo: str
    giacenza_dopo_movimento: int
    data: str
    utente: UtenteMovimento
    articolo: ArticoloMovimento

class TotaleMovimentoCompleto(BaseModel):
    movimenti: list[MovimentoCompletoOut]
    totale: int


# --------- paginazione ----------


class Paginazione(BaseModel):
    skip: int = Field(default=0, ge=0)
    limit: int = Field(default=20, ge=1, le=100)

class FiltriCatalogo(Paginazione):
    categoria: str | None = None 
    prezzo_massimo: float | None = None
    data_inserimento: str | None = None
    nome: str | None = None
    quantita_massima: int | None = Field(default=None, ge=0)

class PaginazioneConData(Paginazione):
    data: str | None = None

class PaginazioneDataEMovimento(PaginazioneConData):
    tipo_movimento: Literal["carico", "prelievo", "nuovo articolo", "rettifica"] | None = None