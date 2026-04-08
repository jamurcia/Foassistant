from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Depends
from fastapi.middleware.cors import CORSMiddleware
import asyncio
import jwt # <-- NUEVO: Para decifrar el token aquí adentro
# 1. Importamos la lógica del asistente de voz
from audio_manager import iniciar_asistente, detener_asistente, memoria_conversacion

# 2. Importamos nuestra nueva "mini-aplicación" de usuarios
from user_routes import router as rutas_usuarios

from security import verificar_token, ALGORITHM, SECRET_KEY# <-- NUEVO: Traemos las llaves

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
def iniciar(usuario_actual: dict = Depends(verificar_token)):
    
    iniciar_asistente()
    
    # Como bonus, ahora sabemos exactamente QUIÉN inició el motor
    print(f"🔒 Auditoría: El motor de audio fue iniciado por {usuario_actual['nombre']} ({usuario_actual['rol']})")
    
    return {"status": "success", "mensaje": "El asistente ha comenzado a escuchar."}

# Haz lo mismo con la ruta de detener
@app.post("/api/detener", tags=["Asistente"])
def detener(usuario_actual: dict = Depends(verificar_token)):
    detener_asistente()
    return {"status": "success", "mensaje": "El asistente se ha detenido."}

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    
    # --- 1. EL HANDSHAKE DE SEGURIDAD ---
    try:
        # Le damos al frontend 3 segundos de gracia para presentar su carnet
        mensaje_auth = await asyncio.wait_for(websocket.receive_json(), timeout=3.0)
        token_recibido = mensaje_auth.get("token")
        
        if not token_recibido:
            raise ValueError("No se envió ningún token")

        # Intentamos abrir el candado
        usuario = jwt.decode(token_recibido, SECRET_KEY, algorithms=[ALGORITHM])
        print(f"🔒 WebSocket asegurado para el agente: {usuario['nombre']}")
        
    except (asyncio.TimeoutError, jwt.InvalidTokenError, ValueError) as e:
        print("❌ Intento de conexión no autorizada al WebSocket. Cerrando tubería.")
        # Código 1008 = Policy Violation (Violación de política de seguridad)
        # ¡Ahora sabremos EXACTAMENTE por qué falló!
        print(f"❌ WebSocket rechazado. Motivo: {type(e).__name__} - {e}")
        await websocket.close(code=1008)
        return # Matamos la función aquí mismo
    
    # --- 2. LA TUBERÍA SEGURA ---
    # Si llegó hasta aquí, es porque el token es válido. Arrancamos el bucle normal.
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
        print(f"El agente {usuario['nombre']} se ha desconectado del WebSocket.")