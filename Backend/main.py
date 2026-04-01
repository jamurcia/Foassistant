from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
import asyncio

# 1. Importamos la lógica del asistente de voz
from audio_manager import iniciar_asistente, detener_asistente, memoria_conversacion

# 2. Importamos nuestra nueva "mini-aplicación" de usuarios
from user_routes import router as rutas_usuarios

app = FastAPI(title="API del Asistente BPO")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 3. ENCHUFAMOS LAS RUTAS DE USUARIOS AL MAIN
app.include_router(rutas_usuarios)

# --- RUTAS DEL ASISTENTE DE VOZ ---

@app.post("/api/iniciar", tags=["Asistente"])
def iniciar():
    iniciar_asistente()
    return {"status": "success", "mensaje": "El asistente ha comenzado a escuchar."}

@app.post("/api/detener", tags=["Asistente"])
def detener():
    detener_asistente()
    return {"status": "success", "mensaje": "El asistente se ha detenido."}

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    ultimo_nodo_enviado = None
    
    try:
        while True:
            if memoria_conversacion.cabeza is None:
                ultimo_nodo_enviado = None
            
            nodo_actual = memoria_conversacion.cabeza
            
            if ultimo_nodo_enviado is not None:
                nodo_actual = ultimo_nodo_enviado.siguiente
            
            while nodo_actual is not None:
                await websocket.send_json({
                    "emisor": nodo_actual.emisor,
                    "texto": nodo_actual.texto
                })
                ultimo_nodo_enviado = nodo_actual
                nodo_actual = nodo_actual.siguiente
            
            await asyncio.sleep(0.1)
            
    except WebSocketDisconnect:
        print("El navegador se ha desconectado del WebSocket.")