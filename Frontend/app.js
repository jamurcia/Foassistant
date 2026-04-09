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


// --- 4. LÓGICA DEL MÓDULO DE ADMINISTRACIÓN ---

// --- 4. LÓGICA DEL MÓDULO DE ADMINISTRACIÓN ---

const tablaUsuariosBody = document.getElementById('tabla-usuarios-body');
const modalUsuario = document.getElementById('modal-usuario');
const btnNuevoUsuario = document.getElementById('btn-nuevo-usuario');
const btnCancelarModal = document.getElementById('btn-cancelar-modal');
const formUsuario = document.getElementById('form-usuario');
const inputPassword = document.getElementById('form-user-password');

// ¡NUEVO!: Variables globales para manejar el estado de la tabla en memoria
let usuariosLocales = []; 
let ordenColumna = 'id';
let ordenAscendente = true;
const inputBuscarUsuario = document.getElementById('input-buscar-usuario');
const headersSortable = document.querySelectorAll('th.sortable');

// 1. DESCARGA INICIAL (Solo va al servidor una vez)
async function cargarTablaUsuarios() {
    tablaUsuariosBody.innerHTML = '<tr><td colspan="6" style="text-align:center;">Cargando usuarios...</td></tr>';
    
    // Guardamos los datos en la "memoria" del navegador
    usuariosLocales = await ServicioUsuarios.obtenerLista();
    
    // Ordenar por defecto por ID ascendente antes de pintar
    ordenarDatos('id', true); 
}

// 2. FUNCIÓN DE PINTADO (Dibuja lo que le pasen)
function renderizarTabla(datos) {
    tablaUsuariosBody.innerHTML = ''; 
    
    if (datos.length === 0) {
        tablaUsuariosBody.innerHTML = '<tr><td colspan="6" style="text-align:center;">No se encontraron usuarios.</td></tr>';
        return;
    }

    datos.forEach(user => {
        const tr = document.createElement('tr');
        tr.innerHTML = `
            <td>${user.id}</td>
            <td>${user.nombre}</td>
            <td>${user.correo}</td>
            <td><span class="estado ${user.rol === 'Administrador' ? 'escuchando' : ''}">${user.rol}</span></td>
            <td><span class="estado ${user.estado === 'Activo' ? 'escuchando' : 'apagado'}">${user.estado}</span></td>
            <td>
                <button class="btn-accion btn-editar" data-id="${user.id}" title="Editar Usuario">
                    <svg viewBox="0 0 24 24" width="18" height="18" stroke="currentColor" stroke-width="2" fill="none">
                        <path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"></path>
                        <path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z"></path>
                    </svg>
                </button>
            </td>
        `;
        tablaUsuariosBody.appendChild(tr);
    });
}

// 3. LÓGICA DEL BUSCADOR (Filtro en tiempo real)
inputBuscarUsuario.addEventListener('input', (e) => {
    const termino = e.target.value.toLowerCase();
    
    // Filtramos la memoria buscando coincidencias en cualquier campo
    const usuariosFiltrados = usuariosLocales.filter(user => 
        user.nombre.toLowerCase().includes(termino) ||
        user.correo.toLowerCase().includes(termino) ||
        user.rol.toLowerCase().includes(termino) ||
        user.estado.toLowerCase().includes(termino) ||
        user.id.toString().includes(termino)
    );
    
    renderizarTabla(usuariosFiltrados);
});

// 4. LÓGICA DE ORDENAMIENTO (Clic en los encabezados)
function ordenarDatos(columna, ascendente) {
    usuariosLocales.sort((a, b) => {
        let valorA = a[columna];
        let valorB = b[columna];

        // Normalizamos si son textos para que mayúsculas no afecten el orden
        if (typeof valorA === 'string') valorA = valorA.toLowerCase();
        if (typeof valorB === 'string') valorB = valorB.toLowerCase();

        if (valorA < valorB) return ascendente ? -1 : 1;
        if (valorA > valorB) return ascendente ? 1 : -1;
        return 0;
    });

    // Disparamos artificialmente el buscador para que pinte la tabla respetando si hay un filtro activo
    inputBuscarUsuario.dispatchEvent(new Event('input'));
}

headersSortable.forEach(header => {
    header.addEventListener('click', () => {
        const columna = header.getAttribute('data-column');
        
        // Si clicamos la misma, invertimos el orden. Si es nueva, ascendente por defecto.
        if (ordenColumna === columna) {
            ordenAscendente = !ordenAscendente;
        } else {
            ordenColumna = columna;
            ordenAscendente = true;
        }

        // Cambiamos visualmente las flechitas
        headersSortable.forEach(th => th.querySelector('span').textContent = '↕️');
        header.querySelector('span').textContent = ordenAscendente ? '⬆️' : '⬇️';

        // Ejecutamos el ordenamiento
        ordenarDatos(ordenColumna, ordenAscendente);
    });
});

// Escuchar los clics del menú lateral (Inyección de la tabla)
// (Este bloque ya lo tenías, asegúrate de mantenerlo)
navBtns.forEach(btn => {
    btn.addEventListener('click', (e) => {
        if (e.target.getAttribute('data-target') === 'modulo-admin') {
            cargarTablaUsuarios();
        }
    });
});


// Escuchar los clics del menú lateral (Inyección de la tabla)
navBtns.forEach(btn => {
    btn.addEventListener('click', (e) => {
        if (e.target.getAttribute('data-target') === 'modulo-admin') {
            cargarTablaUsuarios();
        }
    });
});

// --- CONTROLES DEL MODAL Y FORMULARIO ---

// 1. Abrir Modal para CREAR
btnNuevoUsuario.addEventListener('click', () => {
    document.getElementById('modal-titulo').textContent = 'Crear Nuevo Usuario';
    formUsuario.reset();
    document.getElementById('form-user-id').value = '';
    
    // Al crear, la contraseña es obligatoria
    inputPassword.required = true;
    inputPassword.placeholder = "Contraseña (Mínimo 6 chars)";
    
    modalUsuario.style.display = 'flex';
});

// 2. Abrir Modal para EDITAR (Usando Delegación de Eventos en la tabla)
tablaUsuariosBody.addEventListener('click', (e) => {
    const btnEditar = e.target.closest('.btn-editar');
    
    if (btnEditar) {
        const id = btnEditar.getAttribute('data-id');
        const fila = btnEditar.closest('tr');
        
        // Extraemos los datos de las columnas
        const nombre = fila.children[1].textContent;
        const correo = fila.children[2].textContent;
        const rol = fila.children[3].textContent;
        const estado = fila.children[4].textContent;

        // Llenamos el formulario
        document.getElementById('form-user-id').value = id;
        document.getElementById('form-user-nombre').value = nombre;
        document.getElementById('form-user-correo').value = correo;
        document.getElementById('form-user-rol').value = rol;
        document.getElementById('form-user-estado').value = estado;

        // Al editar, la contraseña NO es obligatoria
        inputPassword.value = '';
        inputPassword.required = false; 
        inputPassword.placeholder = "Dejar en blanco para no cambiarla";

        document.getElementById('modal-titulo').textContent = 'Editar Usuario';
        modalUsuario.style.display = 'flex';
    }
});

// 3. Procesar el Formulario (Guardar Cambios)
formUsuario.addEventListener('submit', async (e) => {
    e.preventDefault(); 

    const idUsuario = document.getElementById('form-user-id').value;
    const datosFormulario = {
        nombre: document.getElementById('form-user-nombre').value,
        correo: document.getElementById('form-user-correo').value,
        password: inputPassword.value, // Puede venir vacío en edición
        rol: document.getElementById('form-user-rol').value,
        estado: document.getElementById('form-user-estado').value
    };

    if (idUsuario === "") {
        // --- MODO CREACIÓN ---
        if (datosFormulario.password.length < 6) {
            alert("La contraseña debe tener al menos 6 caracteres."); 
            return;
        }
        
        const resultado = await ServicioUsuarios.crearUsuario(datosFormulario);
        if (resultado.ok) {
            modalUsuario.style.display = 'none';
            cargarTablaUsuarios(); 
            alert(resultado.data.mensaje); 
        } else {
            alert(resultado.data.mensaje || "Error al crear.");
        }
    } else {
        // --- MODO EDICIÓN ---
        // Validamos la clave SOLO si el admin decidió escribir una nueva
        if (datosFormulario.password !== "" && datosFormulario.password.length < 6) {
            alert("La nueva contraseña debe tener al menos 6 caracteres."); 
            return;
        }

        const resultado = await ServicioUsuarios.actualizarUsuario(idUsuario, datosFormulario);
        if (resultado.ok) {
            modalUsuario.style.display = 'none';
            cargarTablaUsuarios(); 
            alert("Usuario actualizado correctamente."); 
        } else {
            alert(resultado.data.detail || resultado.data.mensaje || "Error al actualizar.");
        }
    }
});

// 4. Cerrar Modal
btnCancelarModal.addEventListener('click', () => {
    modalUsuario.style.display = 'none';
});