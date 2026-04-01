import pymysql

# Configuración de tu servidor local XAMPP
DB_HOST = "localhost"
DB_USER = "root"      # Por defecto en XAMPP el usuario es root
DB_PASSWORD = ""      # Por defecto en XAMPP la contraseña está vacía
DB_NAME = "foassistant_db"

def obtener_conexion():
    """Crea y retorna una conexión a la base de datos MySQL."""
    try:
        conexion = pymysql.connect(
            host=DB_HOST,
            user=DB_USER,
            password=DB_PASSWORD,
            database=DB_NAME,
            cursorclass=pymysql.cursors.DictCursor # Para que los resultados lleguen como diccionarios, fáciles de leer
        )
        return conexion
    except pymysql.MySQLError as e:
        print(f"❌ Error conectando a la base de datos: {e}")
        return None

# Pequeña prueba para ver si conecta al ejecutar este archivo directamente
if __name__ == "__main__":
    conn = obtener_conexion()
    if conn:
        print("✅ ¡Conexión exitosa a la base de datos de XAMPP!")
        conn.close()