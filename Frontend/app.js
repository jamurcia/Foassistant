const API_URL = 'http://127.0.0.1:8000/api';
const WS_URL = 'ws://127.0.0.1:8000/ws';

const btnIniciar = document.getElementById('btn-iniciar');
const btnDetener = document.getElementById('btn-detener');
const chatContenedor = document.getElementById('chat-contenedor');
const estadoIndicador = document.getElementById('estado-indicador');

let socket = null;

// 1. ABRIMOS LA TUBERÍA APENAS CARGA LA PÁGINA
console.log("Intentando conectar al WebSocket...");
conectarWebSocket();

function conectarWebSocket() {
    socket = new WebSocket(WS_URL);
    
    socket.onopen = () => {
        console.log("✅ ¡Conexión en tiempo real establecida con éxito!");
    };

    socket.onmessage = (evento) => {
        console.log("📩 ¡Llegó un mensaje del Python! ->", evento.data);
        const nodo = JSON.parse(evento.data);
        renderizarMensajeUnico(nodo);
    };

    socket.onerror = (error) => {
        console.error("❌ Error en el WebSocket:", error);
    };

    socket.onclose = () => {
        console.log("⚠️ Conexión en tiempo real cerrada.");
    };
}

// 2. LÓGICA DE LOS BOTONES
btnIniciar.addEventListener('click', async () => {
    console.log("Botón INICIAR presionado");
    try {
        const respuesta = await fetch(`${API_URL}/iniciar`, { method: 'POST' });
        if (respuesta.ok) {
            btnIniciar.disabled = true;
            btnDetener.disabled = false;
            estadoIndicador.textContent = 'Escuchando...';
            estadoIndicador.className = 'estado escuchando';
            chatContenedor.innerHTML = '<div class="mensaje-sistema">Nueva sesión iniciada. Escuchando...</div>';
        }
    } catch (error) {
        console.error("Error al iniciar el asistente:", error);
    }
});

btnDetener.addEventListener('click', async () => {
    try {
        const respuesta = await fetch(`${API_URL}/detener`, { method: 'POST' });
        if (respuesta.ok) {
            btnIniciar.disabled = false;
            btnDetener.disabled = true;
            estadoIndicador.textContent = 'Apagado';
            estadoIndicador.className = 'estado apagado';
        }
    } catch (error) {
        console.error("Error al detener:", error);
    }
});

// 3. FUNCIÓN DE DIBUJO
function renderizarMensajeUnico(nodo) {
    const divBurbuja = document.createElement('div');
    const claseEmisor = nodo.emisor.toLowerCase() === 'asesor' ? 'asesor' : 'cliente';
    
    divBurbuja.className = `burbuja ${claseEmisor}`;
    divBurbuja.innerHTML = `
        <span class="emisor">${nodo.emisor}</span>
        <p>${nodo.texto}</p>
    `;
    
    chatContenedor.appendChild(divBurbuja);
    chatContenedor.scrollTop = chatContenedor.scrollHeight;
}