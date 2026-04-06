from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import jwt
import os
from dotenv import load_dotenv

load_dotenv()

SECRET_KEY = os.getenv("SECRET_KEY", "mi_llave_de_respaldo_super_larga_y_segura_123")
ALGORITHM = "HS256"

# Esta clase de FastAPI automáticamente busca la cabecera "Authorization: Bearer <token>"
seguridad_token = HTTPBearer()

def verificar_token(credenciales: HTTPAuthorizationCredentials = Depends(seguridad_token)):
    """
    Función 'Candado': Se asegura de que quien hace la petición tenga un token válido.
    Si todo está bien, devuelve los datos del usuario. Si no, bloquea la petición.
    """
    token = credenciales.credentials
    try:
        # Intentamos abrir el candado con nuestra llave maestra
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload # Retorna { "sub": id, "nombre": "Juan", "rol": "Agente", ... }
        
    except jwt.ExpiredSignatureError:
        # El token es real, pero ya pasaron las 2 horas
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, 
            detail="El token ha expirado. Por favor, inicia sesión de nuevo."
        )
    except jwt.InvalidTokenError:
        # El token fue modificado maliciosamente o está corrupto
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, 
            detail="Token inválido o corrupto."
        )