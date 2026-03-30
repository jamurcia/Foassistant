# --- TRUCO DE COMPATIBILIDAD ---
import pyaudiowpatch as pyaudio
import sys
sys.modules['pyaudio'] = pyaudio

# --- LIBRERÍAS ---
import speech_recognition as sr
from conversation import ListaEncadenada
import threading
import audioop
import time

memoria_conversacion = ListaEncadenada()
escuchando = False  

def obtener_dispositivo_loopback():
    """Busca el canal de los altavoces, frecuencia y número de canales exactos"""
    p = pyaudio.PyAudio()
    try:
        wasapi_info = p.get_host_api_info_by_type(pyaudio.paWASAPI)
        default_speakers = p.get_device_info_by_index(wasapi_info["defaultOutputDevice"])
        
        for loopback in p.get_loopback_device_info_generator():
            if default_speakers["name"] in loopback["name"]:
                return loopback["index"], int(loopback["defaultSampleRate"]), loopback["maxInputChannels"]
        
        for loopback in p.get_loopback_device_info_generator():
            return loopback["index"], int(loopback["defaultSampleRate"]), loopback["maxInputChannels"]
            
    except Exception as e:
        print(f"Error interno buscando altavoces: {e}")
    finally:
        p.terminate()
    return None, None, None

class MicrofonoSeguro(sr.Microphone):
    """Clase blindada para manejar micrófonos y audio de Windows (WASAPI) sin crasheos."""
    def __init__(self, device_index=None, sample_rate=None, channels=1):
        super().__init__(device_index=device_index, sample_rate=sample_rate)
        self.channels = channels
        self.stream_pyaudio = None

    def __enter__(self):
        assert self.stream is None, "El audio ya está abierto"
        self.audio = pyaudio.PyAudio()
        try:
            # Abrimos el canal cumpliendo los caprichos de Windows (Canales exactos)
            self.stream_pyaudio = self.audio.open(
                input_device_index=self.device_index,
                channels=self.channels,
                format=self.format,
                rate=self.SAMPLE_RATE,
                frames_per_buffer=self.CHUNK,
                input=True
            )
            
            # Creamos un "puente" para leer el audio y adaptarlo a la Inteligencia Artificial
            class DummyStream:
                def __init__(self, raw_stream, channels):
                    self.raw_stream = raw_stream
                    self.channels = channels

                def read(self, size):
                    # exception_on_overflow=False evita que el micrófono explote si hablas muy fuerte
                    data = self.raw_stream.read(size, exception_on_overflow=False)
                    if self.channels > 1:
                        # Convertimos estéreo a mono al vuelo (0.5 y 0.5 mezcla ambos auriculares)
                        data = audioop.tomono(data, 2, 0.5, 0.5)
                    return data
            
            self.stream = DummyStream(self.stream_pyaudio, self.channels)
        except Exception as e:
            self.audio.terminate()
            self.stream = None
            self.stream_pyaudio = None
            raise RuntimeError(f"Fallo nativo de PyAudio al abrir canal: {e}")
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        # Apagado seguro sin error de 'NoneType'
        try:
            if self.stream_pyaudio is not None:
                self.stream_pyaudio.stop_stream()
                self.stream_pyaudio.close()
        finally:
            self.stream = None
            self.stream_pyaudio = None
            if self.audio is not None:
                self.audio.terminate()
            self.audio = None

def bucle_escucha(nombre_emisor, device_index=None, sample_rate=None, channels=1):
    global escuchando
    try:
        r = sr.Recognizer()
        r.pause_threshold = 1.5 
        
        # Usamos nuestra nueva clase blindada
        mic = MicrofonoSeguro(device_index=device_index, sample_rate=sample_rate, channels=channels)

        with mic as source:
            print(f"[{nombre_emisor}] Ajustando ruido de fondo...")
            r.adjust_for_ambient_noise(source)
            print(f"[{nombre_emisor}] ¡Canal abierto y escuchando!")

            while escuchando:
                try:
                    audio = r.listen(source, timeout=2)
                    print(f"[{nombre_emisor}] Silencio detectado. Procesando audio...")
                    
                    texto = r.recognize_google(audio, language="es-ES")
                    print(f"-> {nombre_emisor}: {texto}")
                    
                    memoria_conversacion.agregar(nombre_emisor, texto)
                    
                except sr.WaitTimeoutError:
                    pass
                except sr.UnknownValueError:
                    pass
                except sr.RequestError as e:
                    print(f"[{nombre_emisor}] Error de conexión con Google: {e}")
        
        print(f"[{nombre_emisor}] Canal cerrado.")
        
    except Exception as e:
        print(f"\n❌ [{nombre_emisor}] ERROR FATAL AL INICIAR: {e}\n")

def iniciar_asistente():
    global escuchando
    if not escuchando:
        memoria_conversacion.vaciar() 
        escuchando = True
        
        print("Iniciando motores de audio...")

        # 1. Hilo del USUARIO (Por defecto 1 canal mono)
        hilo_usuario = threading.Thread(target=bucle_escucha, args=("Asesor", None, None, 1), daemon=True)
        hilo_usuario.start()

        # Pequeña pausa de 1 segundo para evitar que los canales choquen al encender
        time.sleep(1)

        # 2. Hilo del INTERLOCUTOR (Pide los canales que exija el hardware)
        idx_altavoces, tasa_muestreo, canales = obtener_dispositivo_loopback()
        if idx_altavoces is not None:
            print(f"Loopback encontrado: ID {idx_altavoces} a {tasa_muestreo}Hz con {canales} canales")
            hilo_interlocutor = threading.Thread(target=bucle_escucha, args=("Cliente", idx_altavoces, tasa_muestreo, canales), daemon=True)
            hilo_interlocutor.start()
        else:
            print("ADVERTENCIA: No se encontró el canal del Interlocutor.")

def detener_asistente():
    global escuchando
    escuchando = False
    print("Orden de DETENCIÓN recibida. Apagando canales...")