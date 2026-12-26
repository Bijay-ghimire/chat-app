import psycopg
import os
import jwt
from fastapi.concurrency import run_in_threadpool
from fastapi import FastAPI,WebSocket,WebSocketDisconnect,HTTPException
from pathlib import Path
from fastapi.responses import FileResponse
from pydantic import BaseModel,Field
from pwdlib import PasswordHash
from datetime import datetime, timedelta, timezone

app = FastAPI()

SECRET_KEY = os.environ["SECRET_KEY"]
password_hash = PasswordHash.recommended()

DATABASE_URL = os.environ["DATABASE_URL"]

def query(sql, params=()):
    with psycopg.connect(DATABASE_URL) as db:  # saves, then closes
        cursor = db.execute(sql, params)
        return cursor.fetchall() if cursor.description else []

query("CREATE TABLE IF NOT EXISTS users (username TEXT PRIMARY KEY, password TEXT NOT NULL)")
query("CREATE TABLE IF NOT EXISTS messages (id SERIAL PRIMARY KEY, username TEXT, text TEXT)")
class User(BaseModel):
    username:str=Field(min_length=3,max_length=20)
    password:str=Field(min_length=6,max_length=100)

@app.post("/register", status_code=201)
def register(user: User):
    try:
        query("INSERT INTO users VALUES (%s, %s)", (user.username, password_hash.hash(user.password)))
    except psycopg.errors.UniqueViolation:
        raise HTTPException(409, "Username already taken")
@app.post("/login")
def login(user: User):
    rows = query("SELECT password FROM users WHERE username = %s", (user.username,))
    hashed = rows[0][0] if rows else None
    if not hashed or not password_hash.verify(user.password, hashed):
        raise HTTPException(401, "Wrong username or password")
    expires = datetime.now(timezone.utc) + timedelta(hours=1)
    token = jwt.encode({"sub": user.username, "exp": expires}, SECRET_KEY, algorithm="HS256")
    return {"access_token": token}    

connections=[]

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    try:
        token = await websocket.receive_text()
        username = jwt.decode(token, SECRET_KEY, algorithms=["HS256"])["sub"]
    except jwt.InvalidTokenError:
        await websocket.close(code=1008)
        return
    except WebSocketDisconnect:
        return

    connections.append(websocket)
    try:
        rows = await run_in_threadpool(query, "SELECT username, text FROM messages ORDER BY id DESC LIMIT 50")
        for name, text in reversed(rows):
            await websocket.send_text(f"{name}: {text}")
        while True:
            message = await websocket.receive_text()
            await run_in_threadpool(query, "INSERT INTO messages (username, text) VALUES (%s, %s)", (username, message))
            for connection in list(connections):
                try:
                    await connection.send_text(f"{username}: {message}")
                except Exception:
                    pass
    except WebSocketDisconnect:
        pass
    finally:
        connections.remove(websocket)
        
@app.get("/")
def home():
    return FileResponse(Path(__file__).parent / "static" / "index.html")

@app.get("/health")
def health_check():
    return {"status": "healthy"}