import speech_recognition as sr
import queue
import threading

# Esta es nuestra "bandeja de entrada" donde las orejas dejarán los audios
cola_audios = queue.Queue()
memoria_global = None

def procesar_audios():
    r = sr.Recognizer()
    while True:
        # El hilo se queda esperando pacientemente aquí hasta que llegue un audio
        emisor, audio = cola_audios.get()
        
        try:
            print(f"[Cerebro] Traduciendo audio de {emisor}...")
            # Aquí es donde se toma su tiempo con Google
            texto = r.recognize_google(audio, language="es-ES")
            print(f"-> {emisor}: {texto}")
            
            # Guardamos en la memoria principal
            if memoria_global:
                memoria_global.agregar(emisor, texto)
                
        except sr.UnknownValueError:
            pass # Ruido de fondo que no se entendió
        except sr.RequestError as e:
            print(f"[Cerebro] Error de conexión con Google: {e}")
        except Exception as e:
            print(f"[Cerebro] Error inesperado: {e}")
        finally:
            # Le avisamos a la cola que terminamos con este paquete
            cola_audios.task_done() 

def iniciar_transcriptor(memoria):
    global memoria_global
    memoria_global = memoria
    
    # Lanzamos el cerebro en un hilo separado
    hilo = threading.Thread(target=procesar_audios, daemon=True)
    hilo.start()
    print("Cerebro (Transcriptor) iniciado y esperando audios...")