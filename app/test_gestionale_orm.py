from sqlalchemy.orm import Session
from sqlalchemy import create_engine, event, select
import os
from app.database import ArticoloORM, MovimentoORM, UtenteORM, SessioneORM, Base, apri_db
from app.gestionale import app
from app.security import password_hash, controllo_presenza_password, calcolo_hash_token
from app.pulizia_sessioni import pulisci_sessioni
import pytest
from fastapi.testclient import TestClient
from datetime import datetime
from sqlalchemy.exc import IntegrityError

client = TestClient(app)

CARTELLA = os.path.dirname(os.path.abspath(__file__))
PERCORSO_DB = os.path.join(CARTELLA, "test_orm.db")
password_responsabile = controllo_presenza_password()
HASH_PASSWORD_RESPONSABILE = password_hash.hash(password_responsabile)

engine_test = create_engine(f"sqlite+pysqlite:///{PERCORSO_DB}")
data_test = str(datetime.now().replace(microsecond=0))
password_addetto_1 = password_hash.hash("cane12345")
password_addetto_2 = password_hash.hash("banana12345")

@event.listens_for(engine_test, "connect")
def attiva_pragma(connessione_dbapi, record_connessione):
    cursore = connessione_dbapi.cursor()
    cursore.execute("PRAGMA foreign_keys = ON")
    cursore.close()

Base.metadata.create_all(engine_test)

def apri_db_prova():
    with Session(engine_test) as session:
        yield session

app.dependency_overrides[apri_db] = apri_db_prova

def inserisci_dati_prova():
    with Session(engine_test) as session:
        nuovo_articolo_uno = ArticoloORM(nome = "Mouse da gaming", prezzo = 25, categoria = "mouse", quantita = 15, data_inserimento = data_test, data_ultimo_movimento = data_test)
        nuovo_articolo_due = ArticoloORM(nome = "Monitor LG 2k", prezzo = 250, categoria = "monitor", quantita = 24, data_inserimento = data_test, data_ultimo_movimento = data_test)
        nuovo_articolo_tre = ArticoloORM(nome = "Tastiera meccanica", prezzo = 25, categoria = "tastiera", quantita = 15, data_inserimento = data_test, data_ultimo_movimento = data_test)
        nuovo_utente_uno = UtenteORM(nome = "Leon", username = "leon.l", ruolo = "responsabile", hash_utente = HASH_PASSWORD_RESPONSABILE)
        nuovo_utente_due = UtenteORM(nome = "Mario", username = "mario.m", ruolo = "addetto", hash_utente = password_addetto_1)
        nuovo_utente_tre = UtenteORM(nome = "Franco", username = "franco.f", ruolo = "addetto", hash_utente = password_addetto_2)
        nuovo_movimento_uno = MovimentoORM(id_utente = 1, id_articolo = 1, quantita = 10, tipo = "carico", data = data_test, giacenza_dopo_movimento = 15)
        nuovo_movimento_due = MovimentoORM(id_utente = 1, id_articolo = 2, quantita = 10, tipo = "prelievo", data = data_test, giacenza_dopo_movimento = 24)
        nuovo_movimento_tre = MovimentoORM(id_utente = 2, id_articolo = 1, quantita = 10, tipo = "carico", data = data_test, giacenza_dopo_movimento = 24)
        nuova_sessione_uno = SessioneORM(id_utente = 1, token = calcolo_hash_token("token_autorizzato"), scadenza = "2030-10-10 00:00:00")
        nuova_sessione_due = SessioneORM(id_utente = 2, token = calcolo_hash_token("token_scaduto"), scadenza = "2000-10-10 00:00:00")
        nuova_sessione_tre = SessioneORM(id_utente = 3, token = calcolo_hash_token("token_non_autorizzato"), scadenza = "2030-10-10 00:00:00")
        session.add_all([nuovo_articolo_uno, nuovo_articolo_due, nuovo_articolo_tre, nuovo_utente_uno, nuovo_utente_due, nuovo_utente_tre, nuovo_movimento_uno, nuovo_movimento_due, nuovo_movimento_tre, nuova_sessione_uno, nuova_sessione_due, nuova_sessione_tre])
        session.commit()

PRODOTTO_VALIDO = {"nome": "Tappetino mouse", "prezzo": 15, "categoria": "mouse", "quantita": 25}
UTENTE_VALIDO = {"nome": "Luigi", "username": "luigi.l", "ruolo": "addetto", "password": "password_inventata"}

@pytest.fixture(autouse=True)
def pulisci_db():
    Base.metadata.drop_all(engine_test)
    Base.metadata.create_all(engine_test)
    inserisci_dati_prova()
    yield
    Base.metadata.drop_all(engine_test)

# I PRIMI 2 TEST SONO PER VERIFICARE IL CORRETTO FUNZIONAMENTO DI FIXTURE

def test_prova_funzione_fixture_aggiungi_prodotto():
    risposta = client.post("/catalogo", json=PRODOTTO_VALIDO, headers={"Authorization": "Bearer token_autorizzato"})    
    assert risposta.status_code == 201
    id_nuovo_prodotto = risposta.json()["articolo"]["id"]
    assert risposta.json()["articolo"]["nome"] == PRODOTTO_VALIDO["nome"]
    richiesta_nuovo = client.get(f"/catalogo/{id_nuovo_prodotto}", headers={"Authorization": "Bearer token_autorizzato"})
    assert richiesta_nuovo.status_code == 200
    assert richiesta_nuovo.json()["id"] == id_nuovo_prodotto

def test_get_prodotto_cancellato_funzione_fixture():
    risposta = client.get("/catalogo/4", headers={"Authorization": "Bearer token_autorizzato"})
    assert risposta.status_code == 404
    assert risposta.json()["detail"] == "Articolo non trovato"

def test_foreign_key_nuovo_movimento_articolo_inesistente():
    with Session(engine_test) as session:
        nuovo_movimento = MovimentoORM(id_utente = 1, id_articolo = 9999, quantita = 10, tipo = "carico", data = data_test, giacenza_dopo_movimento = 15)
        session.add(nuovo_movimento)
        with pytest.raises(IntegrityError):
            session.commit()

def test_delete_nuovo_articolo_senza_movimenti_movimento_nuovo_articolo():
    nuovo = client.post("/catalogo", json=PRODOTTO_VALIDO, headers={"Authorization": "Bearer token_autorizzato"})
    assert nuovo.status_code == 201
    id_nuovo = nuovo.json()["articolo"]["id"]
    rimozione = client.delete(f"/catalogo/{id_nuovo}", headers={"Authorization": "Bearer token_autorizzato"})
    assert rimozione.status_code == 200
    assert rimozione.json()["id"] == id_nuovo

def test_delete_nuovo_articolo_e_movimenti_carico():
    nuovo = client.post("/catalogo", json=PRODOTTO_VALIDO, headers={"Authorization": "Bearer token_autorizzato"})
    assert nuovo.status_code == 201
    id_nuovo = nuovo.json()["articolo"]["id"]
    aggiunta = client.post(f"/catalogo/{id_nuovo}/carico", json={"quantita": 1}, headers={"Authorization": "Bearer token_autorizzato"})
    assert aggiunta.status_code == 201
    rimozione = client.delete(f"/catalogo/{id_nuovo}", headers={"Authorization": "Bearer token_autorizzato"})
    assert rimozione.status_code == 409
    assert rimozione.json()["detail"] == "L'articolo presenta movimenti"

def test_post_articolo_movimento_nuovo_articolo():
    risposta = client.post("/catalogo", json=PRODOTTO_VALIDO, headers={"Authorization": "Bearer token_autorizzato"})
    assert risposta.status_code == 201
    assert risposta.json()["movimento"]["tipo"] == "nuovo articolo"

def test_movimenti_per_prodotto():
    risposta = client.get("/catalogo/1/movimenti", headers={"Authorization": "Bearer token_autorizzato"})
    assert risposta.status_code == 200
    assert risposta.json() != []
    for movimento in risposta.json():
        assert movimento["id_articolo"] == 1

def test_movimenti_articolo_inesistente():
    risposta = client.get("/catalogo/9999/movimenti", headers={"Authorization": "Bearer token_autorizzato"})
    assert risposta.status_code == 404
    assert risposta.json()["detail"] == "Articolo non trovato"
        
def test_ruolo_sbagliato():
    dati = UTENTE_VALIDO.copy()
    dati["ruolo"] = "magazziniere"
    risposta = client.post("/utenti", json=dati, headers={"Authorization": "Bearer token_autorizzato"})
    assert risposta.status_code == 422
    assert risposta.json()["detail"][0]["type"] == "literal_error"
    assert risposta.json()["detail"][0]["loc"] == ["body","ruolo"]

def test_username_gia_preso():
    dati = UTENTE_VALIDO.copy()
    dati["username"] = "mario.m"
    risposta = client.post("/utenti", json=dati, headers={"Authorization": "Bearer token_autorizzato"})
    assert risposta.status_code == 409
    assert risposta.json()["detail"] == "Username gia presente"

def test_rimuovi_utente_senza_autorizzazione():
    login = client.post("/login", json={"username": "franco.f", "password": "banana12345"})
    token = login.json()["token"]
    risposta = client.delete("/utenti/3", headers={"Authorization": f"Bearer {token}"})
    assert risposta.status_code == 403
    assert risposta.json()["detail"] == "Non autorizzato"

def test_registra_e_cancella_utente_e_aggiunta_prodotto_utente_cancellato():
    registrazione = client.post("/utenti", json=UTENTE_VALIDO, headers={"Authorization": "Bearer token_autorizzato"})
    assert registrazione.status_code == 201
    id_utente = registrazione.json()["id"]
    login = client.post("/login", json={"username": UTENTE_VALIDO["username"], "password": UTENTE_VALIDO["password"]})
    assert login.status_code == 200
    token = login.json()["token"]
    cancellazione = client.delete(f"/utenti/{id_utente}", headers={"Authorization": "Bearer token_autorizzato"})
    assert cancellazione.status_code == 200
    assert cancellazione.json()["id"] == id_utente
    prova = client.post("/catalogo", json=PRODOTTO_VALIDO, headers={"Authorization": f"Bearer {token}"})
    assert prova.status_code == 401
    assert prova.json()["detail"] == "Token non valido"

def test_token_mancante_rotta_aggiungi_articolo():
    dati = PRODOTTO_VALIDO.copy()
    risposta = client.post("/catalogo", json=dati)
    assert risposta.status_code == 401
    assert risposta.json()["detail"] == "Not authenticated"

def test_bearer_diverso_rotta_aggiungi_articolo():
    risposta = client.post("/catalogo", json=PRODOTTO_VALIDO, headers={"Authorization": "Ciao token_autorizzato"})
    assert risposta.status_code == 401
    assert risposta.json()["detail"] == "Not authenticated"

def test_token_non_valido_rotta_aggiungi_articolo():
    dati = PRODOTTO_VALIDO.copy()
    risposta = client.post("/catalogo", json=dati, headers={"Authorization": "Bearer token non valido"})
    assert risposta.status_code == 401
    assert risposta.json()["detail"] == "Token non valido"

def test_token_scaduto_rotta_aggiungi_articolo():
    dati = PRODOTTO_VALIDO.copy()
    risposta = client.post("/catalogo", json=dati, headers={"Authorization": "Bearer token_scaduto"})
    assert risposta.status_code == 401
    assert risposta.json()["detail"] == "Token scaduto"

def test_nuovo_utente_password_corta():
    dati = UTENTE_VALIDO.copy()
    dati["password"] = "a" 
    risposta = client.post("/utenti", json=dati, headers={"Authorization": "Bearer token_autorizzato"})
    assert risposta.status_code == 422
    assert risposta.json()["detail"][0]["loc"] == ["body", "password"]
    assert risposta.json()["detail"][0]["type"] == "string_too_short"

def test_hash_utente():
    risposta = client.post("/utenti", json=UTENTE_VALIDO, headers={"Authorization": "Bearer token_autorizzato"})
    assert risposta.status_code == 201
    id_utente = risposta.json()["id"]
    with Session(engine_test) as session:
        utente = session.get(UtenteORM, id_utente)
    verifica = password_hash.verify(UTENTE_VALIDO["password"], utente.hash_utente)
    assert verifica

def test_login_password_sbagliata():
    risposta = client.post("/utenti", json=UTENTE_VALIDO, headers={"Authorization": "Bearer token_autorizzato"})
    assert risposta.status_code == 201
    username = risposta.json()["username"]
    controllo = client.post("/login", json={"username": username, "password": "123456789"})
    assert controllo.status_code == 401
    assert controllo.json()["detail"] == "Credenziali non valide"

def test_aggiungi_utente_e_login_corretti():
    risposta = client.post("/utenti", json=UTENTE_VALIDO, headers={"Authorization": "Bearer token_autorizzato"})
    assert risposta.status_code == 201
    username = risposta.json()["username"]
    password = UTENTE_VALIDO["password"]
    controllo = client.post("/login", json={"username": username, "password": password})
    assert controllo.status_code == 200

def test_login_username_inesistente():
    risposta = client.post("/login", json={"username": "inesistente", "password": "cane12345"})
    assert risposta.status_code == 401
    assert risposta.json()["detail"] == "Credenziali non valide"

def test_login_senza_hash(): # -> L'utente valido non è registrato a sistem quindi non ha le credenziali x login
    risposta = client.post("/login", json={"username": UTENTE_VALIDO["username"], "password": "cane1234"})
    assert risposta.status_code == 401
    assert risposta.json()["detail"] == "Credenziali non valide"

def test_utente_corto():
    risposta = client.post("/utenti", json = {"nome": "a", "password": "cane12345"}, headers={"Authorization": "Bearer token_autorizzato"})
    assert risposta.status_code == 422
    assert risposta.json()["detail"][0]["loc"] == ["body", "nome"]
    assert risposta.json()["detail"][0]["type"] == "string_too_short"

def test_aggiungi_articolo_nome_corto():
    dati = PRODOTTO_VALIDO.copy()
    dati["nome"] = "a"
    risposta = client.post("/catalogo", json=dati, headers={"Authorization": "Bearer token_autorizzato"})
    assert risposta.status_code == 422
    assert risposta.json()["detail"][0]["loc"] == ["body", "nome"]
    assert risposta.json()["detail"][0]["type"] == "string_too_short"

def test_aggiungi_articolo_prezzo_zero():
    dati = PRODOTTO_VALIDO.copy()
    dati["prezzo"] = 0
    risposta = client.post("/catalogo", json=dati, headers={"Authorization": "Bearer token_autorizzato"})
    assert risposta.status_code == 422
    assert risposta.json()["detail"][0]["loc"] == ["body", "prezzo"]
    assert risposta.json()["detail"][0]["type"] == "greater_than"

def test_aggiungi_articolo_categoria_corta():
    dati = PRODOTTO_VALIDO.copy()
    dati["categoria"] = "a"
    risposta = client.post("/catalogo", json=dati, headers={"Authorization": "Bearer token_autorizzato"})
    assert risposta.status_code == 422
    assert risposta.json()["detail"][0]["loc"] == ["body", "categoria"]
    assert risposta.json()["detail"][0]["type"] == "string_too_short"

def test_aggiungi_articolo_quantita_zero():
    dati = PRODOTTO_VALIDO.copy()
    dati["quantita"] = 0
    risposta = client.post("/catalogo", json=dati, headers={"Authorization": "Bearer token_autorizzato"})
    assert risposta.status_code == 422
    assert risposta.json()["detail"][0]["loc"] == ["body", "quantita"]
    assert risposta.json()["detail"][0]["type"] == "greater_than"

def test_trova_prodotto_id_inesistente():
    risposta = client.get("/catalogo/9999", headers={"Authorization": "Bearer token_autorizzato"})
    assert risposta.status_code == 404
    assert risposta.json()["detail"] == "Articolo non trovato"

def test_rimuovi_prodotto_id_inesistente():
    risposta = client.delete("/catalogo/99999", headers={"Authorization": "Bearer token_autorizzato"})
    assert risposta.status_code == 404
    assert risposta.json()["detail"] == "Articolo non trovato"

def test_rimuovi_prodotto_senza_autorizzazione():
    login = client.post("login", json={"username": "mario.m", "password": "cane12345"})
    token = login.json()["token"]
    risposta = client.delete("/catalogo/3", headers={"Authorization": f"Bearer {token}"})
    assert risposta.status_code == 403
    assert risposta.json()["detail"] == "Non autorizzato"

def test_modifica_articolo_id_inesistente():
    risposta = client.patch("/catalogo/99999", json={}, headers={"Authorization": "Bearer token_autorizzato"})
    assert risposta.status_code == 404
    assert risposta.json()["detail"] == "Articolo non trovato"

def test_modifica_articolo_non_autorizzato():
    login = client.post("login", json={"username": "mario.m", "password": "cane12345"})
    token = login.json()["token"]
    risposta = client.patch("/catalogo/1", json={"quantita": 5}, headers={"Authorization": f"Bearer {token}"})
    assert risposta.status_code == 403
    assert risposta.json()["detail"] == "Non autorizzato"

def test_modifica_articolo_nome_corto():
    risposta = client.patch("/catalogo/1", json={"nome" : "a"}, headers={"Authorization": "Bearer token_autorizzato"})
    assert risposta.status_code == 422
    assert risposta.json()["detail"][0]["loc"] == ["body", "nome"]
    assert risposta.json()["detail"][0]["type"] == "string_too_short"

def test_modifica_articolo_prezzo_zero():
    risposta = client.patch("/catalogo/1", json={"prezzo" : 0}, headers={"Authorization": "Bearer token_autorizzato"})
    assert risposta.status_code == 422
    assert risposta.json()["detail"][0]["loc"] == ["body", "prezzo"]
    assert risposta.json()["detail"][0]["type"] == "greater_than"

def test_modifica_articolo_categoria_corto():
    risposta = client.patch("/catalogo/1", json={"categoria" : "a"}, headers={"Authorization": "Bearer token_autorizzato"})
    assert risposta.status_code == 422
    assert risposta.json()["detail"][0]["loc"] == ["body", "categoria"]
    assert risposta.json()["detail"][0]["type"] == "string_too_short"

def test_trova_prodotti_categoria():
    risposta = client.get("/catalogo?categoria=mouse", headers={"Authorization": "Bearer token_autorizzato"})
    dati = risposta.json()
    assert risposta.status_code == 200
    assert dati != []
    for riga in dati["articoli"]:
        assert riga["categoria"] == "mouse"

def test_trova_prodotti_filtro_prezzo():
    risposta = client.get("/catalogo?prezzo_massimo=50", headers={"Authorization": "Bearer token_autorizzato"})
    dati = risposta.json()
    assert risposta.status_code == 200
    assert dati != []
    for riga in dati["articoli"]:
        assert riga["prezzo"]<=50

def test_carico_quantita_valida():
    risposta = client.post("/catalogo/1/carico", json={"quantita": 5}, headers={"Authorization": "Bearer token_autorizzato"})
    assert risposta.status_code == 201
    assert risposta.json()["movimento"]["quantita"] == 5

def test_carica_quantita_id_inesistente():
    risposta = client.post("/catalogo/9999/carico" , json={"quantita": 5}, headers={"Authorization": "Bearer token_autorizzato"})
    assert risposta.status_code == 404
    assert risposta.json()["detail"] == "Articolo non trovato"

def test_carica_quantita_zero():
    risposta = client.post("/catalogo/1/carico" , json={"quantita": 0}, headers={"Authorization": "Bearer token_autorizzato"})
    assert risposta.status_code == 422
    assert risposta.json()["detail"][0]["loc"] == ["body", "quantita"]
    assert risposta.json()["detail"][0]["type"] == "greater_than"

def test_preleva_quantita_id_inesistente():
    risposta = client.post("/catalogo/9999/prelievo" , json={"quantita": 5}, headers={"Authorization": "Bearer token_autorizzato"})
    assert risposta.status_code == 404
    assert risposta.json()["detail"] == "Articolo non trovato"

def test_preleva_quantita_zero():
    risposta = client.post("/catalogo/1/prelievo" , json={"quantita": 0}, headers={"Authorization": "Bearer token_autorizzato"})
    assert risposta.status_code == 422
    assert risposta.json()["detail"][0]["loc"] == ["body", "quantita"]
    assert risposta.json()["detail"][0]["type"] == "greater_than"

def test_preleva_quantita_maggiore_di_stock():
    richiesta_giacenza = client.get("/catalogo/2", headers={"Authorization": "Bearer token_autorizzato"})
    assert richiesta_giacenza.status_code == 200
    giacenza = richiesta_giacenza.json()["quantita"]
    risposta = client.post("/catalogo/2/prelievo" , json={"quantita": 9999}, headers={"Authorization": "Bearer token_autorizzato"})
    assert risposta.status_code == 201
    body = risposta.json()
    rimanenza = 9999 - giacenza
    assert body["articolo"]["quantita"] == 0
    assert body["da_prelevare"] == rimanenza
    assert body["movimento"]["quantita"] == giacenza

def test_movimenti_completo_filtro_data():
    solo_data = data_test.split()[0]
    risposta = client.get(f"/movimenti?data={solo_data}", headers={"Authorization": "Bearer token_autorizzato"})
    dati = risposta.json()
    assert risposta.status_code == 200
    assert dati != []
    for riga in dati["movimenti"]:
        assert riga["data"].split()[0] == solo_data

def test_data_inesistente():
    risposta = client.get("/movimenti?data=2030-10-10", headers={"Authorization": "Bearer token_autorizzato"})
    assert risposta.status_code == 200
    assert risposta.json()["movimenti"] == []
    assert risposta.json()["totale"] == 0

def test_movimenti_utente_inesistente():
    risposta = client.get("/movimenti/9999", headers={"Authorization": "Bearer token_autorizzato"})
    assert risposta.status_code == 404
    assert risposta.json()["detail"] == "Utente non trovato"

def test_movimenti_filtro_carico():
    risposta = client.get("/movimenti/1?tipo_movimento=carico", headers={"Authorization": "Bearer token_autorizzato"})
    assert risposta.status_code == 200
    dati = risposta.json()
    assert dati!= []
    for riga in dati["movimenti"]:
        assert riga["tipo"] == "carico"

def test_mostra_utenti():
    risposta = client.get("/utenti", headers={"Authorization": "Bearer token_autorizzato"})
    assert risposta.status_code == 200
    assert risposta.json() != []
    assert risposta.json()["utenti"][0]["nome"] =="Leon"

def test_mostra_utenti_non_autorizzato():
    login = client.post("/login", json={"username": "mario.m", "password": "cane12345"})
    token = login.json()["token"]
    risposta = client.get("/utenti", headers={"Authorization": f"Bearer {token}"})
    assert risposta.status_code == 403
    assert risposta.json()["detail"] == "Non autorizzato"

def test_inserimenti_prodotto_valido():
    dati = PRODOTTO_VALIDO.copy()
    risposta = client.post("/catalogo", json=dati, headers={"Authorization": "Bearer token_autorizzato"})
    assert risposta.status_code == 201
    id_nuovo_prodotto = risposta.json()["articolo"]["id"]
    rilettura = client.get(f"/catalogo/{id_nuovo_prodotto}", headers={"Authorization": "Bearer token_autorizzato"})
    assert rilettura.status_code == 200
    assert rilettura.json()["id"] == id_nuovo_prodotto
    assert rilettura.json()["nome"] == PRODOTTO_VALIDO["nome"]

def test_rimuovi_utente_inesistente():
    risposta = client.delete("/utenti/9999", headers={"Authorization": "Bearer token_autorizzato"})
    assert risposta.status_code == 404
    assert risposta.json()["detail"] == "Utente non trovato"

def test_trova_utente_id_inesistente():
    risposta = client.get("/utenti/9999", headers={"Authorization": "Bearer token_autorizzato"})
    assert risposta.status_code == 404
    assert risposta.json()["detail"] == "Utente non trovato"

def test_rimuovi_utente_con_movimenti():
    risposta = client.delete("/utenti/2", headers={"Authorization": "Bearer token_autorizzato"})
    assert risposta.status_code == 409
    assert risposta.json()["detail"] == "L'utente presenta movimenti"
    controllo = client.get("/utenti/2", headers={"Authorization": "Bearer token_autorizzato"})
    assert controllo.status_code == 200
    assert controllo.json()["id"] == 2

def test_rimuovi_utente_senza_movimenti():
    risposta = client.delete("/utenti/3", headers={"Authorization": "Bearer token_autorizzato"})
    assert risposta.status_code == 200
    assert risposta.json()["id"] == 3
    controllo = client.get("/utenti/3", headers={"Authorization": "Bearer token_autorizzato"})
    assert controllo.status_code == 404
    assert controllo.json()["detail"] == "Utente non trovato"

def test_rimuovi_articolo_con_movimenti():
    risposta = client.delete("/catalogo/1", headers={"Authorization": "Bearer token_autorizzato"})
    assert risposta.status_code == 409
    assert risposta.json()["detail"] == "L'articolo presenta movimenti"
    controllo = client.get("/catalogo/1", headers={"Authorization": "Bearer token_autorizzato"})
    assert controllo.status_code == 200
    assert controllo.json()["id"] == 1

def test_rimuovi_articolo_senza_movimenti():
    risposta = client.delete("/catalogo/3", headers={"Authorization": "Bearer token_autorizzato"})
    assert risposta.status_code == 200
    assert risposta.json()["id"] == 3
    controllo = client.get("/catalogo/3", headers={"Authorization": "Bearer token_autorizzato"})
    assert controllo.status_code == 404
    assert controllo.json()["detail"] == "Articolo non trovato"

def test_filtro_nome_get_catalogo():
    risposta = client.get("/catalogo", params={"nome": "mouse"}, headers={"Authorization": "Bearer token_autorizzato"})
    assert risposta.status_code == 200
    body = risposta.json()
    assert len(body["articoli"]) == 1
    assert body["articoli"][0]["nome"] == "Mouse da gaming"

def test_filtro_nome_inesistente_get_catalogo():
    risposta = client.get("/catalogo", params={"nome": "scheda video"}, headers={"Authorization": "Bearer token_autorizzato"})
    assert risposta.status_code == 200
    assert not len(risposta.json()["articoli"]) 

def test_filtro_data_get_catalogo():
    with Session(engine_test) as session:
        nuovo_articolo = ArticoloORM(nome = "Scheda video", prezzo = 500, categoria = "scheda video", quantita = 15, data_inserimento = "2020-10-10", data_ultimo_movimento = "2020-10-10")
        session.add(nuovo_articolo)
        session.commit()
    risposta = client.get("/catalogo", params={"data_inserimento": data_test}, headers={"Authorization": "Bearer token_autorizzato"})
    assert risposta.status_code == 200
    dati = risposta.json()
    assert len(dati["articoli"]) == 3
    for articolo in dati["articoli"]:
        assert articolo["data_inserimento"] == data_test

def test_movimenti_completo_annidati():
    risposta = client.get("/movimenti", headers={"Authorization": "Bearer token_autorizzato"})
    assert risposta.status_code == 200
    body = risposta.json()
    assert len(body["movimenti"]) == 3
    assert body["movimenti"][-1]["utente"]["id"] == len(body)
    assert body["movimenti"][-1]["utente"]["nome"] == "Mario"
    assert body["movimenti"][-1]["articolo"]["nome"] == "Mouse da gaming"
    for dati in body["movimenti"]:
        assert "hash_utente" not in dati["utente"]

def test_patch_articolo_categoria_lower():
    risposta = client.patch("/catalogo/1", json={"categoria": "MOUSE da gaming"}, headers={"Authorization": "Bearer token_autorizzato"})
    assert risposta.status_code == 200
    assert risposta.json()["categoria"] == "mouse da gaming"

def test_patch_articolo_nome_null():
    risposta = client.patch("/catalogo/1", json={"nome": None}, headers={"Authorization": "Bearer token_autorizzato"})
    assert risposta.status_code == 200
    assert risposta.json()["nome"] == "Mouse da gaming"

def test_patch_utente_ruolo_sbagliato():
    risposta = client.patch("/utenti/1", json={"ruolo": "impiegato"}, headers={"Authorization": "Bearer token_autorizzato"})
    assert risposta.status_code == 422
    assert risposta.json()["detail"][0]["type"] == "literal_error"
    assert risposta.json()["detail"][0]["loc"] == ["body","ruolo"]


def test_patch_utente_username_gia_presente():
    risposta = client.patch("/utenti/1", json={"username": "mario.m"}, headers={"Authorization": "Bearer token_autorizzato"})
    assert risposta.status_code == 409
    assert risposta.json()["detail"] == "Username gia in uso"

def test_patch_utente_username_su_se_stesso():
    risposta = client.patch("/utenti/1", json={"username": "leon.l"}, headers={"Authorization": "Bearer token_autorizzato"})
    assert risposta.status_code == 200
    verifica = client.get("/utenti/1", headers={"Authorization": "Bearer token_autorizzato"})
    assert verifica.status_code == 200
    assert verifica.json()["username"] == "leon.l"

def test_patch_utente_campo_mancante():
    risposta = client.patch("/utenti/1", json={"nome": None, "username": "leone.l"}, headers={"Authorization": "Bearer token_autorizzato"})
    assert risposta.status_code == 200
    verifica = client.get("/utenti/1", headers={"Authorization": "Bearer token_autorizzato"})
    assert verifica.status_code == 200
    assert verifica.json()["username"] == "leone.l"
    assert verifica.json()["nome"] == "Leon"

def test_patch_utente_username_ok():
    risposta = client.patch("/utenti/1", json={"username": "leone.l"}, headers={"Authorization": "Bearer token_autorizzato"})
    assert risposta.status_code == 200
    verifica = client.get("/utenti/1", headers={"Authorization": "Bearer token_autorizzato"})
    assert verifica.status_code == 200
    assert verifica.json()["username"] == "leone.l"

def test_patch_utente_capitalize_nome():
    risposta = client.patch("/utenti/1", json={"nome": "LEONE"}, headers={"Authorization": "Bearer token_autorizzato"})
    assert risposta.status_code == 200
    verifica = client.get("/utenti/1", headers={"Authorization": "Bearer token_autorizzato"})
    assert verifica.status_code == 200
    assert verifica.json()["nome"] == "Leone"

def test_patch_utente_non_autorizzato():
    risposta = client.patch("/utenti/1", json={"nome": "leon"}, headers={"Authorization": "Bearer token_non_autorizzato"})
    assert risposta.status_code == 403
    assert risposta.json()["detail"] == "Non autorizzato"

def test_patch_utente_inesistente():
    risposta = client.patch("/utenti/4", json={"nome": "Marco"}, headers={"Authorization": "Bearer token_autorizzato"})
    assert risposta.status_code == 404
    assert risposta.json()["detail"] == "Utente non trovato"

def test_patch_utente_username_lower():
    risposta = client.patch("/utenti/1", json={"username": "LEONE.L"}, headers={"Authorization": "Bearer token_autorizzato"})
    assert risposta.status_code == 200
    verifica = client.get("/utenti/1", headers={"Authorization": "Bearer token_autorizzato"})
    assert verifica.status_code == 200
    assert verifica.json()["username"] == "leone.l"

def test_patch_utente_ruolo_maiuscole_rifiutate():
    risposta = client.patch("/utenti/2", json={"ruolo": "RESPONSABILE"}, headers={"Authorization": "Bearer token_autorizzato"})
    assert risposta.status_code == 422
    verifica = client.get("/utenti/2", headers={"Authorization": "Bearer token_autorizzato"})
    assert verifica.status_code == 200
    assert verifica.json()["ruolo"] == "addetto"

def test_patch_utente_username_gia_presente_lower():
    risposta = client.patch("/utenti/1", json={"username": "MARIO.M"}, headers={"Authorization": "Bearer token_autorizzato"})
    assert risposta.status_code == 409
    assert risposta.json()["detail"] == "Username gia in uso"

def test_filtro_catalogo_quantita():
    risposta = client.get("/catalogo", params={"quantita_massima": 15}, headers={"Authorization": "Bearer token_autorizzato"})
    assert risposta.status_code == 200
    body = risposta.json()
    assert len(body["articoli"]) == 2
    for articolo in body["articoli"]:
        assert articolo["quantita"] <= 15

def test_filtro_catalogo_quantita_negativa():
    risposta = client.get("/catalogo", params={"quantita_massima": -5}, headers={"Authorization": "Bearer token_autorizzato"})
    assert risposta.status_code == 422
    assert risposta.json()["detail"][0]["loc"] == ["query", "quantita_massima"]

def test_filtro_catalogo_quantita_prezzo():
    risposta = client.get("/catalogo", params={"quantita_massima": 50, "prezzo_massimo": 25}, headers={"Authorization": "Bearer token_autorizzato"})    
    assert risposta.status_code == 200
    body = risposta.json()
    assert len(body["articoli"]) == 2
    for articolo in body["articoli"]:
        assert articolo["quantita"] <= 50
        assert articolo["prezzo"] <= 25

def test_get_catalogo_nessun_filtro():
    risposta = client.get("/catalogo", headers={"Authorization": "Bearer token_autorizzato"})
    assert risposta.status_code == 200
    assert len(risposta.json()["articoli"]) == 3

def test_filtri_catalogo_quantita_zero():
    risposta = client.get("/catalogo", params={"quantita_massima": 0}, headers={"Authorization": "Bearer token_autorizzato"})
    assert risposta.status_code == 200
    assert len(risposta.json()["articoli"]) == 0

def test_rettifica_in_positivo():
    risposta = client.patch("/catalogo/1/rettifica_quantita", json={"quantita": 20}, headers={"Authorization": "Bearer token_autorizzato"})
    assert risposta.status_code == 200
    body = risposta.json()
    assert body["articolo"]["quantita"] == 20
    assert body["movimento"]["quantita"] == 5
    assert body["movimento"]["tipo"] == "rettifica"
    verifica = client.get("/catalogo/1", headers={"Authorization": "Bearer token_autorizzato"})
    assert verifica.status_code == 200
    assert verifica.json()["quantita"] == 20

def test_rettifica_in_negativo():
    risposta = client.patch("/catalogo/1/rettifica_quantita", json={"quantita": 10}, headers={"Authorization": "Bearer token_autorizzato"})
    assert risposta.status_code == 200
    body = risposta.json()
    assert body["articolo"]["quantita"] == 10
    assert body["movimento"]["quantita"] == -5
    assert body["movimento"]["tipo"] == "rettifica"
    verifica = client.get("/catalogo/1", headers={"Authorization": "Bearer token_autorizzato"})
    assert verifica.status_code == 200
    assert verifica.json()["quantita"] == 10

def test_rettifica_quantita_negativa():
    risposta = client.patch("/catalogo/1/rettifica_quantita", json={"quantita": -5}, headers={"Authorization": "Bearer token_autorizzato"})
    assert risposta.status_code == 422
    assert risposta.json()["detail"][0]["loc"] == ["body", "quantita"]
    assert risposta.json()["detail"][0]["type"] == "greater_than_equal"

def test_rettifica_articolo_inesistente():
    risposta = client.patch("/catalogo/9999/rettifica_quantita", json={"quantita": 5}, headers={"Authorization": "Bearer token_autorizzato"})
    assert risposta.status_code == 404
    assert risposta.json()["detail"] == "Articolo non trovato"

def test_rettifica_utente_non_autorizzato():
    risposta = client.patch("/catalogo/9999/rettifica_quantita", json={"quantita": 5}, headers={"Authorization": "Bearer token_non_autorizzato"})
    assert risposta.status_code == 403
    assert risposta.json()["detail"] == "Non autorizzato"

def test_rettifica_a_zero():
    risposta = client.patch("/catalogo/1/rettifica_quantita", json={"quantita": 0}, headers={"Authorization": "Bearer token_autorizzato"})
    assert risposta.status_code == 200
    body = risposta.json()
    assert body["articolo"]["quantita"] == 0
    assert body["movimento"]["quantita"] == -15
    assert body["movimento"]["tipo"] == "rettifica"
    verifica = client.get("/catalogo/1", headers={"Authorization": "Bearer token_autorizzato"})
    assert verifica.status_code == 200
    assert verifica.json()["quantita"] == 0

def test_rettifica_quantita_uguale():
    risposta_movimenti = client.get("/movimenti", headers={"Authorization": "Bearer token_autorizzato"})
    movimenti_prima = len(risposta_movimenti.json())
    risposta = client.patch("/catalogo/1/rettifica_quantita", json={"quantita": 15}, headers={"Authorization": "Bearer token_autorizzato"})
    assert risposta.status_code == 200
    body = risposta.json()
    assert body["articolo"]["quantita"] == 15
    assert body["movimento"] is None
    risposta_movimenti_dopo = client.get("/movimenti", headers={"Authorization": "Bearer token_autorizzato"})
    assert risposta_movimenti_dopo.status_code == 200
    assert movimenti_prima == len(risposta_movimenti_dopo.json())

def test_filtro_tipo_movimenti():
    risposta = client.get("/movimenti", params={"tipo_movimento": "carico"}, headers={"Authorization": "Bearer token_autorizzato"})
    assert risposta.status_code == 200
    body = risposta.json()
    for movimento in body["movimenti"]:
        assert movimento["tipo"] == "carico"
    assert len(body["movimenti"]) == 2

def test_filtro_tipo_movimenti_inesistente():
    risposta = client.get("/movimenti", params={"tipo_movimento": "inesistente"}, headers={"Authorization": "Bearer token_autorizzato"})
    assert risposta.status_code == 422
    assert risposta.json()["detail"][0]["type"] == "literal_error"
    assert risposta.json()["detail"][0]["loc"] == ["query","tipo_movimento"]

def test_query_totale_catalogo_limit_1():
    risposta = client.get("/catalogo?skip=0&limit=1&prezzo_massimo=50", headers={"Authorization": "Bearer token_autorizzato"})
    assert risposta.status_code == 200
    body = risposta.json()
    assert len(body["articoli"]) == 1
    assert body["totale"] == 2

def test_query_totale_catalogo_skip_1():
    risposta = client.get("/catalogo?skip=1&prezzo_massimo=50", headers={"Authorization": "Bearer token_autorizzato"})
    assert risposta.status_code == 200
    body = risposta.json()
    assert len(body["articoli"]) == 1
    assert body["totale"] == 2

def test_logout_ok():
    risposta = client.delete("/logout", headers={"Authorization": "Bearer token_autorizzato"})
    assert risposta.status_code == 200
    assert risposta.json()["messaggio"] == "Leon ha eseguito il logout"

def test_doppio_logout():
    risposta = client.delete("/logout", headers={"Authorization": "Bearer token_autorizzato"})
    assert risposta.status_code == 200
    assert risposta.json()["messaggio"] == "Leon ha eseguito il logout"
    verifica = client.delete("/logout", headers={"Authorization": "Bearer token_autorizzato"})
    assert verifica.status_code == 401
    assert verifica.json()["detail"] == "Utente non loggato"

def test_logout_token_scaduto():
    risposta = client.delete("/logout", headers={"Authorization": "Bearer token_scaduto"})
    assert risposta.status_code == 401
    assert risposta.json()["detail"] == "Token scaduto"

def test_doppio_logout_token_scaduto():
    risposta = client.delete("/logout", headers={"Authorization": "Bearer token_scaduto"})
    assert risposta.status_code == 401
    assert risposta.json()["detail"] == "Token scaduto"
    risposta = client.delete("/logout", headers={"Authorization": "Bearer token_scaduto"})
    assert risposta.status_code == 401
    assert risposta.json()["detail"] == "Utente non loggato"

def test_logout_utente_non_loggato():
    risposta = client.delete("/logout", headers={"Authorization": "Bearer token_inventato"})
    assert risposta.status_code == 401
    assert risposta.json()["detail"] == "Utente non loggato"

def test_logout_token_non_funzionante():
    risposta = client.delete("/logout", headers={"Authorization": "Bearer token_autorizzato"})
    assert risposta.status_code == 200
    assert risposta.json()["messaggio"] == "Leon ha eseguito il logout"
    verifica = client.get("/catalogo", headers={"Authorization": "Bearer token_autorizzato"})
    assert verifica.status_code == 401
    assert verifica.json()["detail"] == "Token non valido"

def test_logout_senza_token():
    risposta = client.delete("/logout")
    assert risposta.status_code == 401
    assert risposta.json()["detail"] == "Not authenticated"

def test_pulizia_sessioni_scadute():
    with Session(engine_test) as session:
        pulisci_sessioni(session)
        query_sessioni = select(SessioneORM)
        sessioni_trovate = session.scalars(query_sessioni).all()
        assert len(sessioni_trovate) == 2
        lista_token = []
        for sessione in sessioni_trovate:
            lista_token.append(sessione.token)
        assert calcolo_hash_token("token_autorizzato") in lista_token
        assert calcolo_hash_token("token_scaduto") not in lista_token

def test_login_token_calcolato_in_hash():
    login = client.post("/login", json={"username": "leon.l", "password": password_responsabile})
    assert login.status_code == 200
    token = login.json()["token"]
    token_hash = calcolo_hash_token(token)
    with Session(engine_test) as session:
        query_sessione_token = select(SessioneORM).where(SessioneORM.token == token)
        sessione_non_trovata = session.scalars(query_sessione_token).one_or_none()
        assert sessione_non_trovata is None
        query_sessione_token_hash = select(SessioneORM).where(SessioneORM.token == token_hash)
        sessione_trovata = session.scalars(query_sessione_token_hash).one_or_none()
        assert sessione_trovata is not None

