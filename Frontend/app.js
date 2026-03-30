// Constantes y elementos del DOM
const API_URL = 'http://127.0.0.1:8000/api';
const btnIniciar = document.getElementById('btn-iniciar');
const btnDetener = document.getElementById('btn-detener');
const chatContenedor = document.getElementById('chat-contenedor');
const estadoIndicador = document.getElementById('estado-indicador');

let intervaloHistorial = null;

// Función para iniciar el asistente
btnIniciar.addEventListener('click', async () => {
    try {
        const respuesta = await fetch(`${API_URL}/iniciar`, { method: 'POST' });
        if (respuesta.ok) {
            // Actualizar Interfaz
            btnIniciar.disabled = true;
            btnDetener.disabled = false;
            estadoIndicador.textContent = 'Escuchando...';
            estadoIndicador.className = 'estado escuchando';
            
            // Limpiar chat anterior
            chatContenedor.innerHTML = '<div class="mensaje-sistema">Nueva sesión iniciada. Escuchando...</div>';

            // Iniciar ciclo de consulta de historial (cada 2.5 segundos)
            intervaloHistorial = setInterval(obtenerHistorial, 2500);
        }
    } catch (error) {
        console.error("Error al iniciar:", error);
        alert("No se pudo conectar con el servidor Backend. ¿Está encendido?");
    }
});

// Función para detener el asistente
btnDetener.addEventListener('click', async () => {
    try {
        const respuesta = await fetch(`${API_URL}/detener`, { method: 'POST' });
        if (respuesta.ok) {
            // Actualizar Interfaz
            btnIniciar.disabled = false;
            btnDetener.disabled = true;
            estadoIndicador.textContent = 'Apagado';
            estadoIndicador.className = 'estado apagado';
            
            // Detener el ciclo de consultas
            clearInterval(intervaloHistorial);
            
            // Hacemos una última consulta para asegurar que no se quedó nada por fuera
            obtenerHistorial();
        }
    } catch (error) {
        console.error("Error al detener:", error);
    }
});

// Función para pedirle la lista encadenada al Backend
async function obtenerHistorial() {
    try {
        const respuesta = await fetch(`${API_URL}/historial`);
        const resultado = await respuesta.json();
        
        if (resultado.status === 'success') {
            renderizarChat(resultado.data);
        }
    } catch (error) {
        console.error("Error al obtener historial:", error);
    }
}

// Función para dibujar los mensajes en pantalla
function renderizarChat(historial) {
    if (historial.length === 0) return;

    chatContenedor.innerHTML = ''; 

    historial.forEach(nodo => {
        const divBurbuja = document.createElement('div');
        
        // CAMBIO AQUÍ: Ahora comparamos con 'asesor'
        const claseEmisor = nodo.emisor.toLowerCase() === 'asesor' ? 'asesor' : 'cliente';
        
        divBurbuja.className = `burbuja ${claseEmisor}`;
        divBurbuja.innerHTML = `
            <span class="emisor">${nodo.emisor}</span>
            <p>${nodo.texto}</p>
        `;
        
        chatContenedor.appendChild(divBurbuja);
    });

    chatContenedor.scrollTop = chatContenedor.scrollHeight;
}