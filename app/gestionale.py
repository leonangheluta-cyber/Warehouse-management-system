from fastapi import FastAPI
from app.routers import catalogo, utenti, movimenti, login, logout
from app.seed import inserisci_seed
from app.pulizia_sessioni import pulisci_sessioni
from contextlib import asynccontextmanager
from sqlalchemy.orm import Session
from app.database import engine


@asynccontextmanager
async def lifespan(app: FastAPI):
    inserisci_seed()
    with Session(engine) as session:
        pulisci_sessioni(session)
    yield


app = FastAPI(lifespan=lifespan)

app.include_router(utenti.router)
app.include_router(catalogo.router)
app.include_router(movimenti.router)
app.include_router(login.router)
app.include_router(logout.router)