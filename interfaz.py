
import os
import tkinter as tk
import ctypes
from tkinter import filedialog, messagebox
from PIL import Image, ImageTk
from simulador import Simulador
from configuracion import Elemento, tamano_minimo, tamano_maximo

#Para acceder a la musica
RUTA_BASE = os.path.dirname(os.path.abspath(__file__))
RUTA_RECURSOS = os.path.join(RUTA_BASE, 'recursos')
RUTA_MUSICA = os.path.join(RUTA_RECURSOS, 'audio', 'audio-juego.mp3')

simulador = Simulador()
TAMANO_LIENZO_MINIMO = 300
TAMANO_LIENZO_MAXIMO = 600

#mantiene fijo el tamaño del mundo
def calcular_tamano_lienzo(tamano_matriz):
    return 400


ANCHO_MUNDO = calcular_tamano_lienzo(simulador.tamano)
ALTO_MUNDO = ANCHO_MUNDO
#Variables globales para el estado de la interfaz
elemento_seleccionado = Elemento.arena
simulacion_pausada = False
modo_rectangulo = False
primera_esquina = None
musica_activa = False
tamano_celda = ANCHO_MUNDO / simulador.tamano
imagenes_originales = {} #Almacenamiento de imagenes y casillas del mundo
imagenes_tk = {}
imagenes_escaladas = {}
casillas = []
valores_visibles = []

# Diccionario que asocia cada elemento con su carpeta y nombre de archivo correspondiente

archivos = { 
    Elemento.arena: ('texturas', 'arena.png'),
    Elemento.agua: ('texturas', 'agua.png'),
    Elemento.piedra: ('texturas', 'piedra.png'),
    Elemento.tierra: ('texturas', 'tierra.png'),
    Elemento.fuego: ('efectos', 'fuego.png'),
    Elemento.semilla: ('plantas', 'semilla.png'),
    Elemento.pasto: ('texturas', 'pasto.png'),
    Elemento.planta_1: ('plantas', 'planta_1.png'),
    Elemento.planta_2: ('plantas', 'planta_2.png'),
    Elemento.planta_3: ('plantas', 'planta_3.png'),
    Elemento.animal: ('animales', 'conejo.png')
}

ELEMENTOS_ESCALABLES = {Elemento.animal, Elemento.semilla, Elemento.planta_1, Elemento.planta_2, Elemento.planta_3}
objetos_grandes = []  # Cada item: {'fila': int, 'col': int, 'span': int, 'elemento': Elemento}

# Funciones de la interfaz gráfica
def cargar_png(carpeta, nombre):#Carga una imagen PNG desde la carpeta de recursos y la convierte a RGBA
    ruta = os.path.join(RUTA_RECURSOS, carpeta, nombre)
    return Image.open(ruta).convert('RGBA')


def preparar_imagenes():# prepara las imágenes del mundo para el tamaño actual de la matriz. dejamos espacio para distinguir entre casillas
    imagenes_escaladas.clear()
    imagenes_tk.clear()
    lado = max(1, int(tamano_celda) - 1)
    # Carga las imágenes originales si no se han cargado previamente
    for elemento, (carpeta, nombre) in archivos.items():
        if elemento not in imagenes_originales:
            imagenes_originales[elemento] = cargar_png(carpeta, nombre)
        imagen = imagenes_originales[elemento].resize((lado, lado), Image.Resampling.NEAREST)
        imagenes_tk[elemento] = ImageTk.PhotoImage(imagen)

    cielo = cargar_png('fondos', 'cielo.png').resize((ANCHO_MUNDO, ALTO_MUNDO), Image.Resampling.NEAREST)
    imagenes_tk['cielo'] = ImageTk.PhotoImage(cielo)

    montanas = cargar_png('fondos', 'montanas_1.png')
    montanas.thumbnail((ANCHO_MUNDO, 290), Image.Resampling.NEAREST)
    imagenes_tk['montanas'] = ImageTk.PhotoImage(montanas)


def reconstruir_lienzo():#crea el fondo y las casillas que se actualizarán durante la simulación
    global casillas, valores_visibles
    lienzo.delete('all') #Elimina el contenido anterior y coloca el fondo del mundo
    lienzo.create_image(0, 0, image=imagenes_tk['cielo'], anchor='nw')
    lienzo.create_image(ANCHO_MUNDO // 2, ALTO_MUNDO, image=imagenes_tk['montanas'], anchor='s')
    casillas = []
    valores_visibles = []
    for fila in range(simulador.tamano): #Para recorrer las filas y columnas y crear las casillas del lienzo
        fila_casillas = []
        fila_valores = []
        for columna in range(simulador.tamano):
            # Calcula la posición del centro de la celda y crea una imagen oculta en esa posición
            x = (columna + 0.5) * tamano_celda
            y = (fila + 0.5) * tamano_celda
            identificador = lienzo.create_image(x, y, state='hidden')
            fila_casillas.append(identificador)
            fila_valores.append(None)
        casillas.append(fila_casillas)
        valores_visibles.append(fila_valores)
    dibujar_mundo()



def obtener_imagen_escalada(elemento, span):#devuelve la imagen escalada a span x span celdas.
    if span == 1:
        return imagenes_tk[elemento]
    clave = (elemento, span)
    if clave not in imagenes_escaladas:#Si no existe la imagen escalada, se crea y se almacena en el diccionario
        lado = max(1, int(tamano_celda * span) - 1)
        imagen = imagenes_originales[elemento].resize((lado, lado), Image.Resampling.NEAREST)
        imagenes_escaladas[clave] = ImageTk.PhotoImage(imagen)
    return imagenes_escaladas[clave]


ETAPAS_PLANTA = {Elemento.planta_1, Elemento.planta_2, Elemento.planta_3}#Conjunto de elementos que representan etapas de crecimiento de las plantas


def sincronizar_objetos_grandes():#Sincroniza cada entidad grande usando una única celda real en la matriz.
    matriz = simulador._matriz
    n = simulador.tamano
    activos = []

    for obj in objetos_grandes:#Recorre cada objeto grande y busca su celda real en la matriz, actualizando su posición y estado según las reglas de germinación y desplazamiento.
        f, c, s, elem = obj['fila'], obj['col'], obj['span'], obj['elemento']

        encontrado = None #localiza la celda real en la matriz que corresponde al objeto grande, buscando en un área de 3x3 alrededor de la posición actual
        for df in (-1, 0, 1):
            for dc in (-1, 0, 1):
                nf, nc = f + df, c + dc
                if 0 <= nf < n and 0 <= nc < n:
                    val = Elemento(matriz[nf][nc])
                    es_mismo = (val == elem)
                    es_germinacion = (elem == Elemento.semilla and val in ETAPAS_PLANTA)
                    es_crecimiento = (elem in ETAPAS_PLANTA and val in ETAPAS_PLANTA)
                    if es_mismo or es_germinacion or es_crecimiento:
                        encontrado = (nf, nc, val)
                        break
            if encontrado:
                break

        if not encontrado:
            continue

        nf, nc, nuevo_elem = encontrado
        # Extraer el id de la planta antes de limpiar temporalmente la celda
        id_planta = simulador._planta_en.pop((nf, nc), None)
        matriz[nf][nc] = Elemento.aire.value

        # Germinar si la semilla grande tocó pasto en cualquiera de las s columnas de su base
        if nuevo_elem == Elemento.semilla and f + s < n:
            if any(matriz[f + s][c + dc] == Elemento.pasto for dc in range(s)):
                simulador._plantar((f, c), 1)
                id_planta = simulador._planta_en.pop((f, c), None)
                matriz[f][c] = Elemento.aire.value
                nuevo_elem = Elemento.planta_1

        # Calcular desplazamiento respetando el bloque completo s x s
        dest_f, dest_c = f, c
        if nuevo_elem in (Elemento.semilla, Elemento.animal):
            if f + s < n and all(matriz[f + s][c + dc] == Elemento.aire for dc in range(s)):#Si hay aire debajo, se desplaza hacia abajo
                dest_f = f + 1
            elif nuevo_elem == Elemento.animal and c + s < n:#Si hay aire a la derecha, se desplaza hacia la derecha
                apoyado = (f + s == n) or any(
                    matriz[f + s][c + dc] not in (Elemento.aire, Elemento.agua, Elemento.fuego)
                    for dc in range(s)
                )
                libre_der = all(
                    matriz[f + df][c + s] in (
                        Elemento.aire, Elemento.pasto,
                        Elemento.planta_1, Elemento.planta_2, Elemento.planta_3
                    )
                    for df in range(s)
                )
                apoyado_der = (f + s == n) or any(
                    matriz[f + s][c + 1 + dc] not in (Elemento.aire, Elemento.agua, Elemento.fuego)
                    for dc in range(s)
                )
                if apoyado and libre_der and apoyado_der:#Si el animal está apoyado y hay espacio libre a la derecha, se desplaza hacia la derecha y elimina cualquier planta o pasto que esté en su camino.
                    for df in range(s):
                        celda_der = Elemento(matriz[f + df][c + s])
                        if celda_der in ETAPAS_PLANTA:#Si hay una planta en el camino, se elimina de la simulación
                            id_p = simulador._planta_en.get((f + df, c + s))
                            if id_p is not None:#Si se encuentra un id de planta, se llama al método _quitar_planta para eliminarla de la simulación
                                simulador._quitar_planta(id_p)
                        elif celda_der == Elemento.pasto:#Si hay pasto en el camino, se reemplaza por aire
                            matriz[f + df][c + s] = Elemento.aire.value
                    dest_c = c + 1

        # Escribir la celda única y mantener su registro activo en _plantas
        if nuevo_elem in ETAPAS_PLANTA and id_planta is not None:#Si el elemento es una planta y tiene un id de planta válido, se actualiza la posición de la planta en el diccionario _plantas y se registra la nueva posición en _planta_en.
            simulador._plantas[id_planta].celdas = [(dest_f, dest_c)]
            simulador._planta_en[(dest_f, dest_c)] = id_planta
        matriz[dest_f][dest_c] = int(nuevo_elem)

        obj['fila'], obj['col'], obj['elemento'] = dest_f, dest_c, nuevo_elem
        activos.append(obj)

    objetos_grandes[:] = activos

    # Actualizar la matriz para reflejar los objetos grandes en sus posiciones finales
def dibujar_mundo():#dibuja los elementos visibles en el lienzo, ocultando las celdas que forman parte de objetos grandes y mostrando la imagen escalada de los objetos grandes en su posición correspondiente.
    matriz = simulador.matriz
    n = simulador.tamano
    ocultas = set()

    for obj in objetos_grandes:#Recorre cada objeto grande y marca las celdas que forman parte de él como ocultas, para que no se dibujen individualmente en el lienzo.
        f, c, s = obj['fila'], obj['col'], obj['span']
        for df in range(s):
            for dc in range(s):
                if (df, dc) != (0, 0):
                    ocultas.add((f + df, c + dc))

    mapa_principales = {(obj['fila'], obj['col']): obj for obj in objetos_grandes}

    for fila in range(n):#Recorre cada fila y columna de la matriz, actualizando las casillas visibles en el lienzo según el estado de la matriz y los objetos grandes.
        for columna in range(n):
            identificador = casillas[fila][columna]
            if (fila, columna) in ocultas:#Si la celda está marcada como oculta, se oculta la casilla correspondiente en el lienzo y se continúa con la siguiente celda.
                lienzo.itemconfigure(identificador, state='hidden')
                continue

            if (fila, columna) in mapa_principales:#Si la celda es la celda principal de un objeto grande, se obtiene el objeto correspondiente y se calcula la posición del centro de la imagen escalada del objeto en el lienzo. Luego, se actualiza la casilla correspondiente en el lienzo con la imagen escalada del objeto y se muestra.
                obj = mapa_principales[(fila, columna)]
                s = obj['span']
                elem = obj['elemento']
                centro_x = (columna + s / 2.0) * tamano_celda
                centro_y = (fila + s / 2.0) * tamano_celda
                lienzo.coords(identificador, centro_x, centro_y)
                lienzo.itemconfigure(
                    identificador,
                    image=obtener_imagen_escalada(elem, s),
                    state='normal'
                )
                continue

            elemento = matriz[fila][columna]
            if elemento == Elemento.aire:#Si la celda contiene aire, se oculta la casilla correspondiente en el lienzo.
                lienzo.itemconfigure(identificador, state='hidden')
            else:#Si la celda contiene un elemento visible, se calcula la posición del centro de la celda en el lienzo y se actualiza la casilla correspondiente con la imagen del elemento, mostrando la casilla en el lienzo.
                centro_x = (columna + 0.5) * tamano_celda
                centro_y = (fila + 0.5) * tamano_celda
                lienzo.coords(identificador, centro_x, centro_y)
                lienzo.itemconfigure(identificador, image=imagenes_tk[elemento], state='normal')
            valores_visibles[fila][columna] = elemento


def seleccionar_elemento(elemento):#selecciona la herramienta y resalta su icono en la interfaz, actualizando la variable global elemento_seleccionado y el texto de la etiqueta correspondiente.
    global elemento_seleccionado
    elemento_seleccionado = elemento
    for tipo, etiqueta in botones_elementos.items():
        etiqueta.configure(bg='#ffe09b' if tipo == elemento else '#e8dfce')
    etiqueta_seleccion.configure(text='Herramienta: ' + nombres[elemento])


def coordenadas_validas(evento):#convierte la posición del mouse a fila y columna de la matriz, verificando que estén dentro de los límites del mundo. Devuelve una tupla (fila, columna) si son válidas, o None si están fuera de los límites.
    fila = int(evento.y * simulador.tamano // ALTO_MUNDO)
    columna = int(evento.x * simulador.tamano // ANCHO_MUNDO)
    if 0 <= fila < simulador.tamano and 0 <= columna < simulador.tamano:
        return fila, columna
    return None

#pintar dibuja con el pincel o marca las esquinas de un rectángulo, dependiendo del modo activo. Si está en modo rectángulo, guarda la primera esquina y espera la segunda para rellenar el área seleccionada. Si está en modo pincel, dibuja el elemento seleccionado en la posición del mouse, considerando el tamaño del pincel y evitando solapamientos con objetos grandes.
def pintar(evento):
    global primera_esquina
    posicion = coordenadas_validas(evento)
    if posicion is None:
        return
    fila, columna = posicion
    if modo_rectangulo:
        if primera_esquina is None:
            primera_esquina = (fila, columna)
            etiqueta_estado.configure(text='Elegí la segunda esquina')
        else:
            fila_inicial, columna_inicial = primera_esquina
            simulador.rellenar(fila_inicial, columna_inicial, fila, columna, elemento_seleccionado)
            primera_esquina = None
            etiqueta_estado.configure(text='Rectángulo aplicado')
    else:
        span = simulador.tamano_pincel
        if elemento_seleccionado in ELEMENTOS_ESCALABLES and span > 1:
            desplazamiento = (span - 1) // 2
            f0 = max(0, min(simulador.tamano - span, fila - desplazamiento))
            c0 = max(0, min(simulador.tamano - span, columna - desplazamiento))
            solapado = any(
                not (f0 + span <= o['fila'] or o['fila'] + o['span'] <= f0 or
                     c0 + span <= o['col'] or o['col'] + o['span'] <= c0)
                for o in objetos_grandes
            )
            zona_libre = all(
                simulador._matriz[f0 + df][c0 + dc] == Elemento.aire
                for df in range(span) for dc in range(span)
            )
            if not solapado and zona_libre:
                # Solo una celda real en la matriz; el tamaño visual es s x s
                simulador._matriz[f0][c0] = int(elemento_seleccionado)
                objetos_grandes.append({
                    'fila': f0, 'col': c0, 'span': span, 'elemento': elemento_seleccionado
                })
        else:
            simulador.dibujar(fila, columna, elemento_seleccionado)
            if elemento_seleccionado == Elemento.aire:
                # Si se borra cualquier parte del área visual s x s, eliminar el objeto completo
                restantes = []
                for o in objetos_grandes:
                    if (o['fila'] <= fila < o['fila'] + o['span'] and
                            o['col'] <= columna < o['col'] + o['span']):
                        simulador._quitar_estado((o['fila'], o['col']))
                        simulador._matriz[o['fila']][o['col']] = Elemento.aire.value
                    else:
                        restantes.append(o)
                objetos_grandes[:] = restantes
    dibujar_mundo()

def pintar_arrastrando(evento):#para que el usuario pueda dibujar mientras mantiene presionado el mouse, llamando a la función pintar con la posición actual del mouse.
    if not modo_rectangulo:
        if elemento_seleccionado in ELEMENTOS_ESCALABLES and simulador.tamano_pincel > 1:
            return
        pintar(evento)


def actualizar_mundo():#avanza la simulación y actualiza los elementos visibles en el lienzo, llamando a la función sincronizar_objetos_grandes y dibujar_mundo. Se ejecuta cada 100 ms mediante el método after de la ventana principal.
    if not simulacion_pausada:
        simulador.avanzar()
        sincronizar_objetos_grandes()
        dibujar_mundo()
    ventana.after(100, actualizar_mundo)


def cambiar_tamano_pincel(valor):#cambia el tamaño del pincel del simulador según el valor recibido del control deslizante, convirtiéndolo a entero y llamando al método cambiar_pincel del simulador.
    simulador.cambiar_pincel(int(float(valor)))

#Ajustes de música y simulación
def pausar_continuar():#pausa o reanuda la simulación, alternando el valor de la variable global simulacion_pausada y actualizando el texto del botón correspondiente.
    global simulacion_pausada
    simulacion_pausada = not simulacion_pausada
    boton_pausa.configure(text='▶ Continuar' if simulacion_pausada else '⏸ Pausar')


def reproducir_musica():#enciende o apaga la música de fondo mediante el reproductor de Windows, verificando si el archivo de audio existe y mostrando mensajes de error si ocurre algún problema al abrir, reproducir o detener el audio.
    global musica_activa

    if not os.path.isfile(RUTA_MUSICA):
        messagebox.showerror('Error de música', 'No se encontró el archivo de audio.')
        return

    if musica_activa:#Si la música ya está activa, se detiene y se actualiza el estado del botón.
        resultado = ctypes.windll.winmm.mciSendStringW(
            'stop sandbox_musica', None, 0, None
        )
        musica_activa = False
        boton_musica.configure(text='♫ Activar música')
        if resultado != 0:
            messagebox.showerror('Error de música', 'No se pudo detener el audio.')
        return

    ctypes.windll.winmm.mciSendStringW(
        'close sandbox_musica', None, 0, None
    )
    resultado = ctypes.windll.winmm.mciSendStringW(
        f'open "{RUTA_MUSICA}" alias sandbox_musica', None, 0, None
    )
    if resultado != 0:
        messagebox.showerror('Error de música', 'No se pudo abrir el archivo de audio.')
        return

    resultado = ctypes.windll.winmm.mciSendStringW(
        'play sandbox_musica repeat', None, 0, None
    )
    if resultado != 0:
        ctypes.windll.winmm.mciSendStringW(
            'close sandbox_musica', None, 0, None
        )
        messagebox.showerror('Error de música', 'No se pudo reproducir el audio.')
        return

    musica_activa = True
    boton_musica.configure(text='♫ Quitar música')


def cerrar_ventana():#Para la música antes de cerrar la aplicación, verificando si la música está activa y deteniéndola mediante el reproductor de Windows. Luego, destruye la ventana principal para finalizar la aplicación.
    """Detiene la música antes de cerrar la aplicación."""
    if musica_activa:
        ctypes.windll.winmm.mciSendStringW(
            'stop sandbox_musica', None, 0, None
        )
        ctypes.windll.winmm.mciSendStringW(
            'close sandbox_musica', None, 0, None
        )
    ventana.destroy()


def activar_rectangulo():#Activa o desactiva el modo de relleno rectangular.
    global modo_rectangulo, primera_esquina
    modo_rectangulo = not modo_rectangulo
    primera_esquina = None
    boton_rectangulo.configure(text='▣ Rectángulo: ON' if modo_rectangulo else '▣ Rectángulo: OFF')
    etiqueta_estado.configure(text='Seleccioná dos esquinas' if modo_rectangulo else 'Pincel libre')

#Ajustes de mundo y archivos
def limpiar_mundo():#limpia la matriz y actualiza el mundo, eliminando todos los elementos y objetos grandes, y restableciendo la variable primera_esquina a None. Luego, llama a la función dibujar_mundo para reflejar los cambios en el lienzo.
    global primera_esquina
    simulador.limpiar()
    primera_esquina = None
    objetos_grandes.clear()
    dibujar_mundo()


def cambiar_tamano_matriz():#Redimensiona la matriz y reconstruye las casillas gráficas.
    global tamano_celda, primera_esquina, ANCHO_MUNDO, ALTO_MUNDO
    try:
        simulador.redimensionar(int(escala_matriz.get()))
        ANCHO_MUNDO = calcular_tamano_lienzo(simulador.tamano)
        ALTO_MUNDO = ANCHO_MUNDO
        tamano_celda = ANCHO_MUNDO / simulador.tamano
        primera_esquina = None
        lienzo.configure(width=ANCHO_MUNDO, height=ALTO_MUNDO)
        escala_pincel.configure(from_=1, to=simulador.tamano)
        escala_pincel.set(simulador.tamano_pincel)
        preparar_imagenes()
        objetos_grandes.clear()
        reconstruir_lienzo()
    except Exception as error:
        messagebox.showerror('Error al cambiar tamaño', str(error))


def guardar_mundo():#Guarda la simulación en un archivo JSON.
    ruta = filedialog.asksaveasfilename(defaultextension='.json', filetypes=[('Archivos JSON', '*.json')])
    if ruta:
        try:
            simulador.guardar(ruta)
        except Exception as error:
            messagebox.showerror('Error al guardar', str(error))


def cargar_mundo():#Carga un mundo desde un archivo JSON.
    global tamano_celda, primera_esquina, ANCHO_MUNDO, ALTO_MUNDO
    ruta = filedialog.askopenfilename(filetypes=[('Archivos JSON', '*.json')])
    if ruta:#Si se selecciona un archivo, intenta cargarlo y actualizar la interfaz con el nuevo tamaño de mundo y las imágenes correspondientes. Si ocurre un error durante la carga, muestra un mensaje de error.
        try:
            simulador.cargar(ruta)
            ANCHO_MUNDO = calcular_tamano_lienzo(simulador.tamano)
            ALTO_MUNDO = ANCHO_MUNDO
            tamano_celda = ANCHO_MUNDO / simulador.tamano
            primera_esquina = None
            escala_matriz.set(simulador.tamano)
            lienzo.configure(width=ANCHO_MUNDO, height=ALTO_MUNDO)
            escala_pincel.configure(from_=1, to=simulador.tamano)
            escala_pincel.set(simulador.tamano_pincel)
            preparar_imagenes()
            objetos_grandes.clear()
            reconstruir_lienzo()
        except Exception as error:#Si ocurre un error durante la carga, muestra un mensaje de error.
            messagebox.showerror('No se pudo cargar el mundo', str(error))

# Diccionario que asocia cada elemento con su nombre para mostrar en la interfaz
nombres = {
    Elemento.arena: 'Arena', Elemento.agua: 'Agua', Elemento.piedra: 'Piedra',
    Elemento.tierra: 'Tierra', Elemento.fuego: 'Fuego', Elemento.semilla: 'Semilla',
    Elemento.animal: 'Animal', Elemento.aire: 'Borrador'
}

ventana = tk.Tk()
ventana.title('Sandbox de Elementos - Pixel Art')
ventana.geometry('1050x760')
ventana.configure(bg='#d6e9d1')

try:#Intenta preparar las imágenes para la interfaz.
    preparar_imagenes()
except (OSError, FileNotFoundError) as error:
    messagebox.showerror('Faltan recursos gráficos', 'Revisá la carpeta recursos.\n\n' + str(error))
    ventana.destroy()
    raise SystemExit

marco_principal = tk.Frame(ventana, bg='#d6e9d1')
marco_principal.pack(padx=12, pady=12, fill='both', expand=True)

lienzo = tk.Canvas(marco_principal, width=ANCHO_MUNDO, height=ALTO_MUNDO, bg='#8fd4ed', highlightthickness=4, highlightbackground='#5c8062')
lienzo.pack(side='left', padx=(0, 16), anchor='n')

panel = tk.Frame(marco_principal, bg='#f8f0dd', padx=14, pady=10, relief='ridge', bd=3)
panel.pack(side='left', anchor='n', fill='y')

tk.Label(panel, text='SANDBOX ', font=('Courier', 17, 'bold'), bg='#f8f0dd', fg='#41664d').pack(pady=(0, 8))
tk.Label(panel, text='ELEMENTOS', font=('Courier', 12, 'bold'), bg='#f8f0dd').pack()

marco_iconos = tk.Frame(panel, bg='#f8f0dd')
marco_iconos.pack(pady=8)
botones_elementos = {}
imagenes_iconos = {}

for indice, (elemento, nombre) in enumerate(nombres.items()):#Crea los iconos de los elementos en la interfaz, cargando las imágenes correspondientes y asociándolas a botones que permiten seleccionar el elemento para dibujar en el lienzo. Cada icono se coloca en un marco con un borde y un fondo, y se vincula a la función seleccionar_elemento para actualizar la herramienta activa.
    archivo = 'borrador.png' if elemento == Elemento.aire else nombre.lower() + '.png'
    imagen = cargar_png('iconos', archivo).resize((34, 34), Image.Resampling.NEAREST)
    imagenes_iconos[elemento] = ImageTk.PhotoImage(imagen)
    cuadro = tk.Frame(marco_iconos, bg='#e8dfce', padx=5, pady=4, relief='ridge', bd=2)
    cuadro.grid(row=indice // 4, column=indice % 4, padx=3, pady=3)
    icono = tk.Label(cuadro, image=imagenes_iconos[elemento], bg='#e8dfce', cursor='hand2')
    icono.pack()
    texto = tk.Label(cuadro, text=nombre, font=('Courier', 8), bg='#e8dfce', cursor='hand2')
    texto.pack()
    for widget in (cuadro, icono, texto):
        widget.bind('<Button-1>', lambda evento, elegido=elemento: seleccionar_elemento(elegido))
    botones_elementos[elemento] = cuadro

etiqueta_seleccion = tk.Label(panel, text='', font=('Courier', 10, 'bold'), bg='#f8f0dd', fg='#41664d')
etiqueta_seleccion.pack(pady=4)

tk.Label(panel, text='TAMAÑO DEL PINCEL', font=('Courier', 10, 'bold'), bg='#f8f0dd').pack(pady=(8, 0))
escala_pincel = tk.Scale(panel, from_=1, to=5, orient='horizontal', bg='#f8f0dd', highlightthickness=0, command=cambiar_tamano_pincel)
escala_pincel.pack()
escala_pincel.configure(to=simulador.tamano)
escala_pincel.set(simulador.tamano_pincel)

tk.Label(panel, text='SIMULACIÓN', font=('Courier', 12, 'bold'), bg='#f8f0dd').pack(pady=(8, 4))
boton_pausa = tk.Button(panel, text='⏸ Pausar', width=22, command=pausar_continuar)
boton_pausa.pack(pady=2)
boton_musica = tk.Button(panel, text='♫ Activar música', width=22, command=reproducir_musica)
boton_musica.pack(pady=2)
boton_rectangulo = tk.Button(panel, text='▣ Rectángulo: OFF', width=22, command=activar_rectangulo)
boton_rectangulo.pack(pady=2)
tk.Button(panel, text='Limpiar mundo', width=22, command=limpiar_mundo).pack(pady=2)

tk.Label(panel, text='TAMAÑO DE MATRIZ', font=('Courier', 10, 'bold'), bg='#f8f0dd').pack(pady=(8, 0))
escala_matriz = tk.Scale(panel, from_=20, to=100, orient='horizontal', bg='#f8f0dd', highlightthickness=0)
escala_matriz.pack()
escala_matriz.set(simulador.tamano)
tk.Button(panel, text='Aplicar tamaño', width=22, command=cambiar_tamano_matriz).pack(pady=2)

tk.Label(panel, text='ARCHIVOS', font=('Courier', 12, 'bold'), bg='#f8f0dd').pack(pady=(8, 4))
tk.Button(panel, text='Guardar mundo', width=22, command=guardar_mundo).pack(pady=2)
tk.Button(panel, text='Cargar mundo', width=22, command=cargar_mundo).pack(pady=2)

etiqueta_estado = tk.Label(panel, text='Pincel libre', font=('Courier', 9), bg='#f8f0dd', fg='#41664d')
etiqueta_estado.pack(pady=8)

lienzo.bind('<Button-1>', pintar)
lienzo.bind('<B1-Motion>', pintar_arrastrando)
ventana.protocol('WM_DELETE_WINDOW', cerrar_ventana)
seleccionar_elemento(Elemento.arena)
reconstruir_lienzo()
actualizar_mundo()
ventana.mainloop()
