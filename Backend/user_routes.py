from fastapi import APIRouter
from pydantic import BaseModel
import bcrypt
import pymysql
from database import obtener_conexion

router = APIRouter(prefix="/api/usuarios", tags=["Usuarios y Seguridad"])

# --- MODELO DE DATOS ACTUALIZADO ---
class UsuarioRegistro(BaseModel):
    nombre: str
    correo: str
    password: str
    rol: str
    # Opcional: Podrías recibirlo del front o dejarlo por defecto
    estado: str = "Activo" 

@router.post("/registro")
def registrar_usuario(usuario: UsuarioRegistro):
    # Validaciones de seguridad
    roles_permitidos = ["Agente", "Supervisor", "Administrador"]
    estados_permitidos = ["Activo", "Inactivo"]
    
    if usuario.rol not in roles_permitidos:
        return {"status": "error", "mensaje": "Rol no válido."}
    
    if usuario.estado not in estados_permitidos:
        return {"status": "error", "mensaje": "Estado no válido."}

    # Cifrado
    salt = bcrypt.gensalt()
    hashed_password = bcrypt.hashpw(usuario.password.encode('utf-8'), salt)

    conexion = obtener_conexion()
    if not conexion:
        return {"status": "error", "mensaje": "Fallo la conexión a la BD."}

    try:
        with conexion.cursor() as cursor:
            # Actualizamos la consulta para incluir 'estado'
            sql = """
                INSERT INTO usuarios (nombre, correo, password_hash, rol, estado) 
                VALUES (%s, %s, %s, %s, %s)
            """
            cursor.execute(sql, (
                usuario.nombre, 
                usuario.correo, 
                hashed_password.decode('utf-8'), 
                usuario.rol,
                usuario.estado
            ))
        conexion.commit()
        return {"status": "success", "mensaje": f"Usuario {usuario.nombre} registrado como {usuario.estado}."}
        
    except pymysql.err.IntegrityError as e:
        if e.args[0] == 1062:
            return {"status": "error", "mensaje": "Ese correo ya está registrado."}
        return {"status": "error", "mensaje": "Error de integridad."}
    except Exception as e:
        return {"status": "error", "mensaje": f"Ocurrió un error: {e}"}
    finally:
        conexion.close()
# Aquí mismo más adelante agregaremos:
# @router.post("/login")
# @router.get("/perfil")
# @router.put("/actualizar")