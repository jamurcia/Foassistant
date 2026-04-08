// frontend/api_usuarios.js

const ServicioUsuarios = {
    
    obtenerToken: () => localStorage.getItem("bpo_token"),

    // Método para traer la lista de la base de datos
    obtenerLista: async () => {
        try {
            const respuesta = await fetch(`${API_URL}/usuarios/lista`, {
                method: 'GET',
                headers: { 'Authorization': `Bearer ${ServicioUsuarios.obtenerToken()}` }
            });
            const data = await respuesta.json();
            if (respuesta.ok) return data.usuarios;
            
            console.error("Error API:", data.detail);
            return [];
        } catch (error) {
            console.error("Error de red al obtener usuarios:", error);
            return [];
        }
    },

    crearUsuario: async (datosUsuario) => {
        try {
            const respuesta = await fetch(`${API_URL}/usuarios/registro`, {
                method: 'POST',
                headers: { 
                    'Content-Type': 'application/json',
                    'Authorization': `Bearer ${ServicioUsuarios.obtenerToken()}` 
                },
                body: JSON.stringify(datosUsuario) // Convertimos el objeto a texto para enviarlo
            });
            const data = await respuesta.json();
            
            // Retornamos tanto el estado HTTP como los datos del backend
            return { ok: respuesta.ok, data }; 
        } catch (error) {
            console.error("Error de red al crear usuario:", error);
            return { ok: false, data: { mensaje: "Error de conexión con el servidor." } };
        }
    },

    actualizarUsuario: async (id, datosUsuario) => {
        try {
            const respuesta = await fetch(`${API_URL}/usuarios/actualizar/${id}`, {
                method: 'PUT',
                headers: { 
                    'Content-Type': 'application/json',
                    'Authorization': `Bearer ${ServicioUsuarios.obtenerToken()}` 
                },
                body: JSON.stringify(datosUsuario) 
            });
            const data = await respuesta.json();
            
            return { ok: respuesta.ok, data }; 
        } catch (error) {
            console.error("Error al actualizar usuario:", error);
            return { ok: false, data: { detail: "Error de conexión con el servidor." } };
        }
    }

};
