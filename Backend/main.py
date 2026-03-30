from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

# Importamos las funciones y la memoria que ya creamos en audio_manager
from audio_manager import iniciar_asistente, detener_asistente, memoria_conversacion

app = FastAPI(title="API del Asistente de Voz")

# --- CONFIGURACIÓN DE CORS ---
# Esto es vital. Permite que tu frontend (HTML/JS) que estará en otra "dirección"
# pueda hacerle peticiones a este backend sin que el navegador bloquee la conexión por seguridad.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # En producción se pone el dominio real, aquí permitimos todos
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- RUTAS (ENDPOINTS) ---

@app.post("/api/iniciar")
def iniciar():
    iniciar_asistente()
    return {"status": "success", "mensaje": "El asistente ha comenzado a escuchar."}

@app.post("/api/detener")
def detener():
    detener_asistente()
    return {"status": "success", "mensaje": "El asistente se ha detenido."}

@app.get("/api/historial")
def obtener_historial():
    # Obtenemos la lista directamente de la memoria (Lista Encadenada)
    datos = memoria_conversacion.obtener_historial()
    return {"status": "success", "data": datos}