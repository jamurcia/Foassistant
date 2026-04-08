from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
import bcrypt
import pymysql
from database import obtener_conexion
import jwt # <-- NUEVO: Para crear el carnet virtual
from datetime import datetime, timedelta # <-- NUEVO: Para la fecha de expiración
from security import verificar_token, SECRET_KEY, ALGORITHM
import os
from dotenv import load_dotenv
from typing import Optional # <-- NUEVO: Para campos no obligatorios

load_dotenv()

router = APIRouter(prefix="/api/usuarios", tags=["Usuarios y Seguridad"])
ACCESS_TOKEN_EXPIRE_MINUTES = 120

# --- MODELO DE DATOS ACTUALIZADO ---
class UsuarioRegistro(BaseModel):
    nombre: str
    correo: str
    password: str
    rol: str
    estado: str = "Activo" 

class UsuarioActualizar(BaseModel):
    nombre: str
    correo: str
    password: Optional[str] = None # <-- Si no envían clave, no la cambiamos
    rol: str
    estado: str

class UsuarioLogin(BaseModel): # <-- NUEVO: Solo pedimos correo y clave
    correo: str
    password: str

@router.post("/registro")
# ¡NUEVO!: Añadimos el candado (Depends(verificar_token))
def registrar_usuario(usuario: UsuarioRegistro, usuario_actual: dict = Depends(verificar_token)):
    
    # ¡DOBLE CANDADO! Solo un Administrador logueado puede crear a otros
    if usuario_actual['rol'] != 'Administrador':
        raise HTTPException(status_code=403, detail="Solo los Administradores pueden crear usuarios.")

    roles_permitidos = ["Agente", "Supervisor", "Administrador"]
    estados_permitidos = ["Activo", "Inactivo"]
    
    if usuario.rol not in roles_permitidos:
        return {"status": "error", "mensaje": "Rol no válido."}
    
    if usuario.estado not in estados_permitidos:
        return {"status": "error", "mensaje": "Estado no válido."}

    salt = bcrypt.gensalt()
    hashed_password = bcrypt.hashpw(usuario.password.encode('utf-8'), salt)

    conexion = obtener_conexion()
    if not conexion:
        return {"status": "error", "mensaje": "Fallo la conexión a la BD."}

    try:
        with conexion.cursor() as cursor:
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
        return {"status": "success", "mensaje": f"Usuario {usuario.nombre} registrado correctamente."}
        
    except pymysql.err.IntegrityError as e:
        if e.args[0] == 1062:
            return {"status": "error", "mensaje": "Ese correo ya está registrado en el sistema."}
        return {"status": "error", "mensaje": "Error de integridad en la BD."}
    except Exception as e:
        return {"status": "error", "mensaje": f"Ocurrió un error: {e}"}
    finally:
        conexion.close()

# --- CONFIGURACIÓN DE SEGURIDAD JWT ---
# En un entorno real, esto va en un archivo .env para que nadie lo vea
# SECRET_KEY = os.getenv("SECRET_KEY", "llave_por_defecto_insegura") 
# ALGORITHM = "HS256"
# ACCESS_TOKEN_EXPIRE_MINUTES = 120



@router.post("/login")
def login_usuario(credenciales: UsuarioLogin):
    conexion = obtener_conexion()
    if not conexion:
        return {"status": "error", "mensaje": "Fallo la conexión a la BD."}

    try:
        with conexion.cursor() as cursor:
            # 1. Buscamos al usuario por su correo
            sql = "SELECT id, nombre, correo, password_hash, rol, estado FROM usuarios WHERE correo = %s"
            cursor.execute(sql, (credenciales.correo,))
            usuario_db = cursor.fetchone()

            # 2. Verificamos si existe en la base de datos
            if not usuario_db:
                # Por seguridad, no decimos "El correo no existe", solo damos un error genérico
                return {"status": "error", "mensaje": "Correo o contraseña incorrectos."}

            # 3. ¡NUESTRA REGLA DE NEGOCIO! Verificamos si está activo
            if usuario_db['estado'] != 'Activo':
                return {"status": "error", "mensaje": "Esta cuenta está inactiva. Contacta al administrador."}

            # 4. Comparamos la contraseña de texto con el Hash de la base de datos
            password_valida = bcrypt.checkpw(
                credenciales.password.encode('utf-8'),
                usuario_db['password_hash'].encode('utf-8')
            )

            if not password_valida:
                return {"status": "error", "mensaje": "Correo o contraseña incorrectos."}

            # 5. ¡Todo correcto! Generamos el Token JWT
            expiracion = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
            
            # Estos son los datos públicos que irán dentro del carnet
            datos_token = {
                "sub": str(usuario_db['id']), # Subject (quién es)
                "nombre": usuario_db['nombre'],
                "rol": usuario_db['rol'],
                "exp": expiracion # Cuándo caduca
            }
            
            # Firmamos el carnet con nuestra llave maestra
            token = jwt.encode(datos_token, SECRET_KEY, algorithm=ALGORITHM)

            # Enviamos el token y los datos básicos al frontend
            return {
                "status": "success", 
                "mensaje": f"¡Bienvenido {usuario_db['nombre']}!",
                "token": token,
                "usuario": {
                    "nombre": usuario_db['nombre'],
                    "rol": usuario_db['rol']
                }
            }
            
    except Exception as e:
        return {"status": "error", "mensaje": f"Ocurrió un error en el servidor: {e}"}
    finally:
        conexion.close()

@router.get("/perfil")
def obtener_perfil(usuario_actual: dict = Depends(verificar_token)):
    """
    Ruta para validar en tiempo real el estado del usuario al recargar el frontend.
    """
    conexion = obtener_conexion()
    if not conexion:
        raise HTTPException(status_code=500, detail="Fallo la conexión a la BD.")

    try:
        with conexion.cursor() as cursor:
            # El ID del usuario viaja seguro dentro del token bajo la clave 'sub'
            sql = "SELECT id, nombre, correo, rol, estado FROM usuarios WHERE id = %s"
            cursor.execute(sql, (usuario_actual['sub'],))
            usuario_db = cursor.fetchone()

            # Si el usuario fue borrado o marcado como Inactivo mientras estaba logueado
            if not usuario_db or usuario_db['estado'] != 'Activo':
                raise HTTPException(
                    status_code=401, 
                    detail="Tu cuenta ha sido desactivada o eliminada."
                )

            # Si todo está bien, le devolvemos la información fresca al frontend
            return {
                "status": "success", 
                "usuario": usuario_db
            }
            
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error del servidor: {e}")
    finally:
        conexion.close()


@router.get("/lista")
def obtener_todos_los_usuarios(usuario_actual: dict = Depends(verificar_token)):
    # ¡DOBLE CANDADO DE SEGURIDAD! (RBAC)
    if usuario_actual['rol'] != 'Administrador':
        raise HTTPException(status_code=403, detail="Acceso denegado. Se requiere nivel de Administrador.")

    conexion = obtener_conexion()
    if not conexion:
        raise HTTPException(status_code=500, detail="Fallo la conexión a la BD.")

    try:
        with conexion.cursor() as cursor:
            # No enviamos los password_hashes al frontend por seguridad
            sql = "SELECT id, nombre, correo, rol, estado FROM usuarios"
            cursor.execute(sql)
            usuarios_db = cursor.fetchall()
            
            return {"status": "success", "usuarios": usuarios_db}
            
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error del servidor: {e}")
    finally:
        conexion.close()

@router.put("/actualizar/{user_id}")
def actualizar_usuario(user_id: int, usuario: UsuarioActualizar, usuario_actual: dict = Depends(verificar_token)):
    
    if usuario_actual['rol'] != 'Administrador':
        raise HTTPException(status_code=403, detail="Acceso denegado.")

    conexion = obtener_conexion()
    if not conexion:
        raise HTTPException(status_code=500, detail="Error de BD.")

    try:
        with conexion.cursor() as cursor:
            # 1. ¿Viene con contraseña nueva o solo actualizamos textos?
            if usuario.password and usuario.password.strip() != "":
                # Hasheamos la nueva clave
                salt = bcrypt.gensalt()
                hashed_password = bcrypt.hashpw(usuario.password.encode('utf-8'), salt).decode('utf-8')
                
                sql = """UPDATE usuarios 
                         SET nombre=%s, correo=%s, rol=%s, estado=%s, password_hash=%s 
                         WHERE id=%s"""
                cursor.execute(sql, (usuario.nombre, usuario.correo, usuario.rol, usuario.estado, hashed_password, user_id))
            else:
                # No enviaron clave, actualizamos el resto manteniendo su contraseña intacta
                sql = """UPDATE usuarios 
                         SET nombre=%s, correo=%s, rol=%s, estado=%s 
                         WHERE id=%s"""
                cursor.execute(sql, (usuario.nombre, usuario.correo, usuario.rol, usuario.estado, user_id))
        
        conexion.commit()
        return {"status": "success", "mensaje": "Usuario actualizado correctamente."}
        
    except pymysql.err.IntegrityError as e:
        if e.args[0] == 1062:
            raise HTTPException(status_code=400, detail="Ese correo ya está en uso por otro usuario.")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        conexion.close()
# @router.get("/perfil")
# @router.put("/actualizar")