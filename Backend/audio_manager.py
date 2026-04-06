import pyaudiowpatch as pyaudio
import sys
sys.modules['pyaudio'] = pyaudio

import speech_recognition as sr
from conversation import ListaEncadenada
from transcriber import cola_audios, iniciar_transcriptor 
import threading
import audioop
import time

memoria_conversacion = ListaEncadenada()
escuchando = False  
transcriptor_iniciado = False

def obtener_dispositivo_loopback():
    try:
        p = pyaudio.PyAudio()
        wasapi_info = p.get_host_api_info_by_type(pyaudio.paWASAPI)
        default_speakers = p.get_device_info_by_index(wasapi_info["defaultOutputDevice"])
        
        for loopback in p.get_loopback_device_info_generator():
            if default_speakers["name"] in loopback["name"]:
                return loopback["index"], int(loopback["defaultSampleRate"]), loopback["maxInputChannels"]
                
        for loopback in p.get_loopback_device_info_generator():
            return loopback["index"], int(loopback["defaultSampleRate"]), loopback["maxInputChannels"]
            
    except Exception as e:
        print(f"⚠️ Aviso del Sistema: No se detectó canal de loopback. ({e})")
    finally:
        if 'p' in locals():
            p.terminate()
    return None, None, None

class MicrofonoSeguro(sr.Microphone):
    """Clase blindada contra fallos de hardware y drivers de Windows."""
    def __init__(self, device_index=None, sample_rate=None, channels=1):
        super().__init__(device_index=device_index, sample_rate=sample_rate)
        self.channels = channels
        self.stream_pyaudio = None
        self.audio = None

    def __enter__(self):
        assert self.stream is None, "El audio ya está abierto"
        
        # 1. Intentamos iniciar el motor de Windows
        try:
            self.audio = pyaudio.PyAudio()
        except Exception as e:
            raise RuntimeError(f"Fallo nativo al conectar con los drivers de audio de Windows: {e}")

        # 2. Intentamos abrir el canal físico
        try:
            self.stream_pyaudio = self.audio.open(
                input_device_index=self.device_index,
                channels=self.channels,
                format=self.format,
                rate=self.SAMPLE_RATE,
                frames_per_buffer=self.CHUNK,
                input=True
            )
        except Exception as e_original:
            print(f"⚠️ [Hardware] Negociando canales de audio con Windows...")
            try:
                self.stream_pyaudio = self.audio.open(
                    input_device_index=self.device_index, channels=2, format=self.format,
                    rate=self.SAMPLE_RATE, frames_per_buffer=self.CHUNK, input=True
                )
                self.channels = 2
            except Exception:
                try:
                    self.stream_pyaudio = self.audio.open(
                        input_device_index=self.device_index, channels=1, format=self.format,
                        rate=self.SAMPLE_RATE, frames_per_buffer=self.CHUNK, input=True
                    )
                    self.channels = 1
                except Exception as e_fatal:
                    # Si falla todo, cerramos los procesos en C de forma segura
                    if self.audio:
                        self.audio.terminate()
                    raise RuntimeError(f"Hardware inaccesible. Verifica que tu micrófono no esté en uso por otra app: {e_fatal}")

        # 3. Creamos el puente de datos seguro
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
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        try:
            if self.stream_pyaudio is not None:
                self.stream_pyaudio.stop_stream()
                self.stream_pyaudio.close()
        finally:
            self.stream = None
            self.stream_pyaudio = None
            if hasattr(self, 'audio') and self.audio is not None:
                self.audio.terminate()
                self.audio = None

def bucle_escucha(nombre_emisor, device_index=None, sample_rate=None, channels=1):
    global escuchando
    try:
        r = sr.Recognizer()
        r.pause_threshold = 1.0 
        r.non_speaking_duration = 0.8  
        
        mic = MicrofonoSeguro(device_index=device_index, sample_rate=sample_rate, channels=channels)

        with mic as source:
            print(f"[{nombre_emisor}] Ajustando acústica del entorno...")
            
            if nombre_emisor == "Asesor":
                r.adjust_for_ambient_noise(source)
            else:
                r.dynamic_energy_threshold = False
                r.energy_threshold = 300  

            print(f"[{nombre_emisor}] ✅ Canal en línea y capturando.")

            while escuchando:
                try:
                    audio = r.listen(source, timeout=2)
                    cola_audios.put((nombre_emisor, audio))
                except sr.WaitTimeoutError:
                    pass
                except Exception as e:
                    print(f"[{nombre_emisor}] Error en transmisión: {e}")
        
        print(f"[{nombre_emisor}] Canal cerrado correctamente.")
        
    except Exception as e:
        # Aquí capturamos el RuntimeError de MicrofonoSeguro antes de que explote la app
        print(f"\n❌ [{nombre_emisor}] ERROR CRÍTICO DE HARDWARE: {e}\n")

def iniciar_asistente():
    global escuchando, transcriptor_iniciado
    if not escuchando:
        memoria_conversacion.vaciar() 
        escuchando = True
        
        if not transcriptor_iniciado:
            iniciar_transcriptor(memoria_conversacion)
            transcriptor_iniciado = True
        
        print("Activando módulos de captura de audio...")

        hilo_asesor = threading.Thread(target=bucle_escucha, args=("Asesor", None, None, 1), daemon=True)
        hilo_asesor.start()

        time.sleep(1)

        idx_altavoces, tasa_muestreo, canales = obtener_dispositivo_loopback()
        if idx_altavoces is not None:
            hilo_cliente = threading.Thread(target=bucle_escucha, args=("Cliente", idx_altavoces, tasa_muestreo, canales), daemon=True)
            hilo_cliente.start()
        else:
            print("⚠️ ADVERTENCIA: Se omitió la captura del Cliente por falta de hardware compatible.")

def detener_asistente():
    global escuchando
    escuchando = False
    print("Orden recibida. Cerrando puertos de audio...")