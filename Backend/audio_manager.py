# --- TRUCO DE COMPATIBILIDAD ---
import pyaudiowpatch as pyaudio
import sys
sys.modules['pyaudio'] = pyaudio

# --- LIBRERÍAS ---
import speech_recognition as sr
from conversation import ListaEncadenada

# ¡NUEVO! Importamos el cerebro y su bandeja de entrada
from transcriber import cola_audios, iniciar_transcriptor 

import threading
import audioop
import time

memoria_conversacion = ListaEncadenada()
escuchando = False  
transcriptor_iniciado = False # Control para encender el cerebro una sola vez

def obtener_dispositivo_loopback():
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
    """Clase blindada para manejar micrófonos y audio de Windows (WASAPI)."""
    def __init__(self, device_index=None, sample_rate=None, channels=1):
        super().__init__(device_index=device_index, sample_rate=sample_rate)
        self.channels = channels
        self.stream_pyaudio = None

    def __enter__(self):
        assert self.stream is None, "El audio ya está abierto"
        self.audio = pyaudio.PyAudio()
        try:
            self.stream_pyaudio = self.audio.open(
                input_device_index=self.device_index,
                channels=self.channels,
                format=self.format,
                rate=self.SAMPLE_RATE,
                frames_per_buffer=self.CHUNK,
                input=True
            )
            
            class DummyStream:
                def __init__(self, raw_stream, channels):
                    self.raw_stream = raw_stream
                    self.channels = channels

                def read(self, size):
                    data = self.raw_stream.read(size, exception_on_overflow=False)
                    if self.channels > 1:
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
        r.pause_threshold = 0.8 
        
        # --- AJUSTE FINO PARA EL CORTE DE PALABRAS ---
        # Obliga a retener 0.8 segundos extra de audio al final de la frase (por defecto es 0.5)
        r.non_speaking_duration = 0.8  
        
        mic = MicrofonoSeguro(device_index=device_index, sample_rate=sample_rate, channels=channels)

        with mic as source:
            print(f"[{nombre_emisor}] Ajustando umbrales de audio...")
            
            # Tratamiento separado: Físico vs Digital
            if nombre_emisor == "Asesor":
                # Al micrófono físico sí le ajustamos el ruido del ambiente
                r.adjust_for_ambient_noise(source)
            else:
                # Al audio digital (Cliente) le damos un umbral fijo y bajo
                # para que no confunda el "silencio digital" con ruido de fondo.
                r.dynamic_energy_threshold = False
                r.energy_threshold = 300  

            print(f"[{nombre_emisor}] ¡Canal abierto y escuchando!")

            while escuchando:
                try:
                    audio = r.listen(source, timeout=2)
                    print(f"[{nombre_emisor}] Audio capturado. Enviando a la bandeja del Cerebro...")
                    
                    cola_audios.put((nombre_emisor, audio))
                    
                except sr.WaitTimeoutError:
                    pass
                except Exception as e:
                    print(f"[{nombre_emisor}] Error al capturar: {e}")
        
        print(f"[{nombre_emisor}] Canal cerrado.")
        
    except Exception as e:
        print(f"\n❌ [{nombre_emisor}] ERROR FATAL AL INICIAR: {e}\n")

def iniciar_asistente():
    global escuchando, transcriptor_iniciado
    if not escuchando:
        memoria_conversacion.vaciar() 
        escuchando = True
        
        # Iniciamos el cerebro en segundo plano una sola vez
        if not transcriptor_iniciado:
            iniciar_transcriptor(memoria_conversacion)
            transcriptor_iniciado = True
        
        print("Iniciando motores de audio (Orejas)...")

        hilo_asesor = threading.Thread(target=bucle_escucha, args=("Asesor", None, None, 1), daemon=True)
        hilo_asesor.start()

        time.sleep(1)

        idx_altavoces, tasa_muestreo, canales = obtener_dispositivo_loopback()
        if idx_altavoces is not None:
            hilo_cliente = threading.Thread(target=bucle_escucha, args=("Cliente", idx_altavoces, tasa_muestreo, canales), daemon=True)
            hilo_cliente.start()
        else:
            print("ADVERTENCIA: No se encontró el canal del Cliente.")

def detener_asistente():
    global escuchando
    escuchando = False
    print("Orden de DETENCIÓN recibida. Apagando canales...")