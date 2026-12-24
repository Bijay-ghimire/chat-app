from fastapi import FastAPI,WebSocket,WebSocketDisconnect

app = FastAPI()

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

        

@app.get("/health")
def health_check():
    return {"status": "healthy"}