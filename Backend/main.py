from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
import asyncio

# Importamos las funciones y la memoria
from audio_manager import iniciar_asistente, detener_asistente, memoria_conversacion

app = FastAPI(title="API del Asistente BPO")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- RUTAS DE CONTROL (Botones) ---

@app.post("/api/iniciar")
def iniciar():
    iniciar_asistente()
    return {"status": "success", "mensaje": "El asistente ha comenzado a escuchar."}

@app.post("/api/detener")
def detener():
    detener_asistente()
    return {"status": "success", "mensaje": "El asistente se ha detenido."}

# --- NUEVA RUTA EN TIEMPO REAL (WebSocket) ---

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    ultimo_nodo_enviado = None
    
    try:
        while True:
            # Si se vació la memoria (al darle a Iniciar), reseteamos el seguimiento
            if memoria_conversacion.cabeza is None:
                ultimo_nodo_enviado = None
            
            nodo_actual = memoria_conversacion.cabeza
            
            # Avanzamos rápido en la lista hasta llegar al último mensaje que enviamos
            if ultimo_nodo_enviado is not None:
                nodo_actual = ultimo_nodo_enviado.siguiente
            
            # Si hay mensajes nuevos, los "empujamos" al navegador inmediatamente
            while nodo_actual is not None:
                await websocket.send_json({
                    "emisor": nodo_actual.emisor,
                    "texto": nodo_actual.texto
                })
                ultimo_nodo_enviado = nodo_actual  # Marcamos como enviado
                nodo_actual = nodo_actual.siguiente
            
            # Descansamos 0.1 segundos (100 milisegundos) para no saturar la computadora
            await asyncio.sleep(0.1)
            
    except WebSocketDisconnect:
        print("El navegador se ha desconectado del WebSocket.")