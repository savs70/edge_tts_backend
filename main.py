import sqlite3
from datetime import date, datetime
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

DB_PATH = Path(__file__).parent / "portfolio.db"

app = FastAPI(title="Portfolio Tracker", docs_url="/docs", openapi_url="/openapi.json")


def db_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = db_conn()
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS assets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            symbol TEXT NOT NULL,
            asset_type TEXT NOT NULL,
            quantity REAL NOT NULL,
            entry_price REAL NOT NULL,
            current_price REAL NOT NULL,
            opened_on TEXT NOT NULL,
            option_side TEXT,
            strike REAL,
            expiry_date TEXT,
            premium REAL
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS notes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            asset_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            body TEXT NOT NULL,
            sentiment TEXT NOT NULL,
            tag TEXT NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY(asset_id) REFERENCES assets(id)
        )
        """
    )
    conn.commit()
    conn.close()


init_db()


class AssetCreate(BaseModel):
    symbol: str = Field(min_length=1, max_length=15)
    asset_type: Literal["stock", "option"]
    quantity: float
    entry_price: float
    current_price: float
    opened_on: date
    option_side: Literal["call", "put"] | None = None
    strike: float | None = None
    expiry_date: date | None = None
    premium: float | None = None


class NoteCreate(BaseModel):
    asset_id: int
    title: str
    body: str
    sentiment: Literal["bullish", "neutral", "bearish"] = "neutral"
    tag: str = "general"


@app.get("/", response_class=HTMLResponse)
def dashboard():
    return """
<!doctype html>
<html lang='es'>
<head><meta charset='utf-8'/><meta name='viewport' content='width=device-width, initial-scale=1'/><title>Portfolio Tracker</title>
<style>
body{font-family:Arial;margin:0;background:#f6f8fb;color:#111827}.wrap{max-width:1000px;margin:auto;padding:1rem}.card{background:#fff;border-radius:10px;padding:1rem;margin:.75rem 0;box-shadow:0 2px 8px rgba(0,0,0,.08)}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:1rem}.ok{color:#166534}.bad{color:#b91c1c}table{width:100%;border-collapse:collapse}th,td{padding:.5rem;border-bottom:1px solid #e5e7eb}
input,select,textarea,button{padding:.5rem;margin:.25rem 0;width:100%}
</style></head>
<body><main class='wrap'>
<h1>Portfolio Tracker (Acciones/Opciones + Notas)</h1>
<div class='card'><h3>Totales</h3><p id='totals'>Cargando...</p></div>
<div class='grid'>
<div class='card'><h3>Nuevo activo</h3>
<form id='assetForm'>
<input name='symbol' placeholder='AAPL' required/>
<select name='asset_type'><option value='stock'>Acción</option><option value='option'>Opción</option></select>
<input name='quantity' type='number' step='0.01' placeholder='Cantidad' required/>
<input name='entry_price' type='number' step='0.01' placeholder='Precio entrada' required/>
<input name='current_price' type='number' step='0.01' placeholder='Precio actual' required/>
<input name='opened_on' type='date' required/>
<input name='option_side' placeholder='call/put (opcional)'/>
<input name='strike' type='number' step='0.01' placeholder='Strike'/>
<input name='expiry_date' type='date'/>
<input name='premium' type='number' step='0.01' placeholder='Prima'/>
<button>Guardar activo</button></form></div>
<div class='card'><h3>Nueva nota</h3>
<form id='noteForm'>
<input name='asset_id' type='number' placeholder='ID del activo' required/>
<input name='title' placeholder='Título' required/>
<textarea name='body' placeholder='Análisis personal' required></textarea>
<select name='sentiment'><option value='bullish'>Alcista</option><option value='neutral' selected>Neutral</option><option value='bearish'>Bajista</option></select>
<input name='tag' placeholder='Etiqueta'/>
<button>Guardar nota</button></form></div></div>
<div class='card'><h3>Posiciones</h3><table><thead><tr><th>ID</th><th>Tipo</th><th>Símbolo</th><th>P/L</th></tr></thead><tbody id='rows'></tbody></table></div>
<div class='card'><h3>Notas recientes</h3><ul id='notes'></ul></div>
</main>
<script>
const parseForm=(f)=>Object.fromEntries(new FormData(f).entries());
const n=(v)=> v===''?null:Number(v);
async function refresh(){
 const assets=await (await fetch('/api/assets')).json();
 const notes=await (await fetch('/api/notes')).json();
 let cost=0,val=0; const tbody=document.getElementById('rows'); tbody.innerHTML='';
 assets.forEach(a=>{cost+=a.quantity*a.entry_price; val+=a.quantity*a.current_price; const pl=(a.current_price-a.entry_price)*a.quantity;
  tbody.innerHTML += `<tr><td>${a.id}</td><td>${a.asset_type}</td><td>${a.symbol}</td><td class='${pl>=0?'ok':'bad'}'>$${pl.toFixed(2)}</td></tr>`;
 });
 document.getElementById('totals').innerHTML=`Costo: $${cost.toFixed(2)} | Valor: $${val.toFixed(2)} | P/L: <span class='${val-cost>=0?'ok':'bad'}'>$${(val-cost).toFixed(2)}</span>`;
 document.getElementById('notes').innerHTML = notes.map(n=>`<li><b>${n.title}</b> (${n.sentiment}) - ${n.body}</li>`).join('') || '<li>Sin notas</li>';
}
assetForm.onsubmit=async(e)=>{e.preventDefault();const d=parseForm(assetForm); d.quantity=n(d.quantity); d.entry_price=n(d.entry_price); d.current_price=n(d.current_price);
 d.strike=n(d.strike); d.premium=n(d.premium); if(!d.option_side) d.option_side=null; if(!d.expiry_date) d.expiry_date=null;
 await fetch('/api/assets',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify(d)}); assetForm.reset(); refresh();}
noteForm.onsubmit=async(e)=>{e.preventDefault(); const d=parseForm(noteForm); d.asset_id=n(d.asset_id);
 await fetch('/api/notes',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify(d)}); noteForm.reset(); refresh();}
refresh();
</script></body></html>
"""


@app.get("/api/assets")
def list_assets():
    conn = db_conn()
    rows = [dict(r) for r in conn.execute("SELECT * FROM assets ORDER BY opened_on DESC, id DESC").fetchall()]
    conn.close()
    return rows


@app.post("/api/assets")
def create_asset(payload: AssetCreate):
    conn = db_conn()
    cur = conn.execute(
        """
        INSERT INTO assets(symbol, asset_type, quantity, entry_price, current_price, opened_on, option_side, strike, expiry_date, premium)
        VALUES(?,?,?,?,?,?,?,?,?,?)
        """,
        (
            payload.symbol.upper(),
            payload.asset_type,
            payload.quantity,
            payload.entry_price,
            payload.current_price,
            payload.opened_on.isoformat(),
            payload.option_side,
            payload.strike,
            payload.expiry_date.isoformat() if payload.expiry_date else None,
            payload.premium,
        ),
    )
    conn.commit()
    asset_id = cur.lastrowid
    conn.close()
    return {"id": asset_id, "message": "Activo guardado"}


@app.get("/api/notes")
def list_notes():
    conn = db_conn()
    rows = [dict(r) for r in conn.execute("SELECT * FROM notes ORDER BY created_at DESC LIMIT 10").fetchall()]
    conn.close()
    return rows


@app.post("/api/notes")
def create_note(payload: NoteCreate):
    conn = db_conn()
    exists = conn.execute("SELECT id FROM assets WHERE id=?", (payload.asset_id,)).fetchone()
    if not exists:
        conn.close()
        raise HTTPException(status_code=404, detail="El activo no existe")

    cur = conn.execute(
        """
        INSERT INTO notes(asset_id, title, body, sentiment, tag, created_at)
        VALUES(?,?,?,?,?,?)
        """,
        (
            payload.asset_id,
            payload.title,
            payload.body,
            payload.sentiment,
            payload.tag,
            datetime.utcnow().isoformat(),
        ),
    )
    conn.commit()
    note_id = cur.lastrowid
    conn.close()
    return {"id": note_id, "message": "Nota guardada"}
