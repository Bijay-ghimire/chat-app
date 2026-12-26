import os
import jwt
from fastapi import FastAPI,WebSocket,WebSocketDisconnect,HTTPException
from pathlib import Path
from fastapi.responses import FileResponse
from pydantic import BaseModel,Field
from pwdlib import PasswordHash
from datetime import datetime, timedelta, timezone

app = FastAPI()

SECRET_KEY = os.environ["SECRET_KEY"]
password_hash = PasswordHash.recommended()
users = {}  # username -> hashed password

class User(BaseModel):
    username:str=Field(min_length=3,max_length=20)
    password:str=Field(min_length=6,max_length=100)

@app.post("/register", status_code=201)
def register(user: User):
    if user.username in users:
        raise HTTPException(409, "Username already taken")
    users[user.username] = password_hash.hash(user.password)
    return {"message": "registered"}

@app.post("/login")
def login(user: User):
    hashed = users.get(user.username)
    if not hashed or not password_hash.verify(user.password, hashed):
        raise HTTPException(401, "Wrong username or password")
    expires = datetime.now(timezone.utc) + timedelta(hours=1)
    token = jwt.encode({"sub": user.username, "exp": expires}, SECRET_KEY, algorithm="HS256")
    return {"access_token": token}    

connections=[]

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    connections.append(websocket)
    try:
        while True:
            message= await websocket.receive_text()
            for connection in list(connections):
                try:
                 await connection.send_text(message)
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