const API_URL = 'http://127.0.0.1:8000/api';
const WS_URL = 'ws://127.0.0.1:8000/ws';

// Elementos del DOM
const vistaLogin = document.getElementById('vista-login');
const vistaPanel = document.getElementById('vista-panel');
const formLogin = document.getElementById('form-login');
const infoUsuario = document.getElementById('info-usuario');
const loginError = document.getElementById('login-error');
const btnCerrarSesion = document.getElementById('btn-cerrar-sesion');

const btnIniciar = document.getElementById('btn-iniciar');
const btnDetener = document.getElementById('btn-detener');
const chatContenedor = document.getElementById('chat-contenedor');
const estadoIndicador = document.getElementById('estado-indicador');
const navBtns = document.querySelectorAll('.nav-btn');
const modulos = document.querySelectorAll('.modulo');
const navDashboard = document.getElementById('nav-dashboard');
const navAdmin = document.getElementById('nav-admin');

let socket = null;

// --- 1. ARRANQUE DEL SISTEMA ---
// Al cargar, verificamos si ya hay un token válido
document.addEventListener("DOMContentLoaded", async () => {
    const token = localStorage.getItem("bpo_token");
    if (token) {
        await validarSesion(token);
    }
});

// --- 2. LÓGICA DE AUTENTICACIÓN ---
formLogin.addEventListener('submit', async (e) => {
    e.preventDefault();
    const correo = document.getElementById('login-correo').value;
    const password = document.getElementById('login-password').value;

    try {
        const respuesta = await fetch(`${API_URL}/usuarios/login`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ correo, password })
        });

        const data = await respuesta.json();

        if (respuesta.ok && data.status === "success") {
            // ¡Guardamos el carnet en la memoria del navegador!
            localStorage.setItem("bpo_token", data.token);
            mostrarPanelWork(data.usuario);
        } else {
            loginError.textContent = data.mensaje;
            loginError.style.display = "block";
        }
    } catch (error) {
        console.error("Error de red en login", error);
    }
});

btnCerrarSesion.addEventListener('click', () => {
    localStorage.removeItem("bpo_token");
    window.location.reload(); // Recargamos para limpiar toda la memoria
});

async function validarSesion(token) {
    try {
        // Usamos la ruta GET que creamos para ver si el usuario sigue Activo
        const respuesta = await fetch(`${API_URL}/usuarios/perfil`, {
            headers: { 'Authorization': `Bearer ${token}` }
        });

        const data = await respuesta.json();

        if (respuesta.ok && data.status === "success") {
            mostrarPanelWork(data.usuario);
        } else {
            // El token expiró o lo desactivaron
            localStorage.removeItem("bpo_token");
        }
    } catch (error) {
        console.error("Error validando sesión", error);
    }
}

function mostrarPanelWork(usuario) {
    vistaLogin.style.display = "none";
    vistaPanel.style.display = "flex"; // Ahora es flex por nuestro layout
    
    // Formato de nombre: "Juan Pérez (Agente)"
    infoUsuario.textContent = `${usuario.nombre} (${usuario.rol})`;

    // LÓGICA DE PERMISOS (RBAC)
    if (usuario.rol === "Administrador") {
        navDashboard.style.display = "block";
        navAdmin.style.display = "block";
    } else if (usuario.rol === "Supervisor") {
        navDashboard.style.display = "block";
        navAdmin.style.display = "none";
    } else {
        // Agente: Solo ve el Asistente
        navDashboard.style.display = "none";
        navAdmin.style.display = "none";
    }
}

navBtns.forEach(btn => {
    btn.addEventListener('click', (e) => {
        // 1. Quitar la clase 'activo' a todos los botones
        navBtns.forEach(b => b.classList.remove('activo'));
        // 2. Ponerle 'activo' al botón clickeado
        e.target.classList.add('activo');
        
        // 3. Ocultar todas las secciones (módulos)
        modulos.forEach(mod => mod.style.display = "none");
        
        // 4. Mostrar solo el módulo que corresponde
        const targetId = e.target.getAttribute('data-target');
        document.getElementById(targetId).style.display = "flex";
    });
});
// --- 3. LÓGICA DEL ASISTENTE (Asegurada) ---

btnIniciar.addEventListener('click', async () => {
    const token = localStorage.getItem("bpo_token");
    try {
        // ¡AGREGAMOS EL CANDADO AQUÍ!
        const respuesta = await fetch(`${API_URL}/iniciar`, { 
            method: 'POST',
            headers: { 'Authorization': `Bearer ${token}` } 
        });
        
        if (respuesta.ok) {
            btnIniciar.disabled = true;
            btnDetener.disabled = false;
            estadoIndicador.textContent = 'Escuchando...';
            estadoIndicador.className = 'estado escuchando';
            chatContenedor.innerHTML = '<div class="mensaje-sistema">Escuchando canales...</div>';
            
            if (!socket || socket.readyState !== WebSocket.OPEN) {
                conectarWebSocket();
            }
        } else if (respuesta.status === 401) {
            alert("Tu sesión ha expirado.");
            btnCerrarSesion.click();
        }
    } catch (error) {
        console.error("Error:", error);
    }
});

btnDetener.addEventListener('click', async () => {
    const token = localStorage.getItem("bpo_token");
    try {
        const respuesta = await fetch(`${API_URL}/detener`, { 
            method: 'POST',
            headers: { 'Authorization': `Bearer ${token}` } 
        });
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

// La función conectarWebSocket() y renderizarMensajeUnico() quedan exactamente igual...

function conectarWebSocket() {
    socket = new WebSocket(WS_URL);
    
    socket.onopen = () => {
        console.log("Tubería abierta. Enviando credenciales de seguridad...");
        
        // ¡EL HANDSHAKE! Apenas nos abren la puerta, lanzamos el token
        const token = localStorage.getItem("bpo_token");
        socket.send(JSON.stringify({ token: token }));
    };

    socket.onmessage = (evento) => {
        const nodo = JSON.parse(evento.data);
        renderizarMensajeUnico(nodo);
    };

    socket.onclose = (evento) => {
        // Si el backend nos echó por el código 1008 (Violación de política)
        if (evento.code === 1008) {
            console.error("⚠️ Conexión rechazada: Credenciales inválidas o expiradas.");
            alert("Tu sesión en tiempo real ha sido rechazada por seguridad.");
        } else {
            console.log("Conexión en tiempo real cerrada.");
        }
    };
}

function renderizarMensajeUnico(nodo) {
    const divBurbuja = document.createElement('div');
    const claseEmisor = nodo.emisor.toLowerCase() === 'asesor' ? 'asesor' : 'cliente';
    divBurbuja.className = `burbuja ${claseEmisor}`;
    divBurbuja.innerHTML = `<span class="emisor">${nodo.emisor}</span><p>${nodo.texto}</p>`;
    chatContenedor.appendChild(divBurbuja);
    chatContenedor.scrollTop = chatContenedor.scrollHeight;
}