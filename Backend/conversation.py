class Nodo:
    def __init__(self, emisor, texto):
        self.emisor = emisor  # Puede ser "Usuario" o "Interlocutor"
        self.texto = texto
        self.siguiente = None

class ListaEncadenada:
    def __init__(self):
        self.cabeza = None
        self.cola = None

    def agregar(self, emisor, texto):
        nuevo_nodo = Nodo(emisor, texto)
        if not self.cabeza:
            self.cabeza = nuevo_nodo
            self.cola = nuevo_nodo
        else:
            self.cola.siguiente = nuevo_nodo
            self.cola = nuevo_nodo

    def vaciar(self):
        self.cabeza = None
        self.cola = None
        print("Memoria de la lista encadenada vaciada.")
    
    def obtener_historial(self):
        # Esta función nos servirá luego para enviar los datos al Frontend (Web)
        actual = self.cabeza
        historial = []
        while actual:
            historial.append({"emisor": actual.emisor, "texto": actual.texto})
            actual = actual.siguiente
        return historial