---
# Los objetivos de tu persona y, cuando lo firme, su rumbo de la temporada (la guía del agente, sección 7).
# El mismo formato que en un proyecto de ArmonIA.
# Tú copias este archivo: en su espacio privado, a la raíz del repo (objetivos.md); en una copia pública, a mis-proyectos/.
# Copia tal cual los caracteres «·» y «—».
#
# Su norte y sus motivos (sección 7, paso 1): se escriben con ella, en sus palabras, y nunca salen de su espacio.
# norte: "su norte en una frase"
# motivos:                 # de 3 a 9, seguidos desde M1
#   M1: "un motivo suyo, en una frase"
#   M2: "otro"
#   M3: "otro"
#
# El bloque rumbo: se escribe solo cuando ella lo firmó (sección 7, pasos 3 y 4). Hasta entonces queda en comentario:
# rumbo:
#   temporada: portafolio-AAAA-Tn
#   hasta: AAAA-MM-DD
#   firmado: "AAAA-MM-DD · MP-N"
#   acompana: ninguno
#
# Cada objetivo, con estos campos (los del rumbo llevan además motivo y tope):
#   - id: OBJ-NN                       # NN: 01, 02… sin reutilizar
#     titulo: "en sus palabras, sin nombres de otras personas ni cifras"
#     temporada: portafolio-AAAA-Tn      # null si no es del rumbo
#     motivo: "M2 — por qué, en una frase"   # una Mn de sus motivos
#     hecho-cuando: "un resultado que se ve"
#     tope: AAAA-MM-DD
#     estado: abierto                    # abierto | logrado | pausado
#     sitio: CLAVE                       # el proyecto donde se trabaja: su clave, nunca la carpeta; una lista
#                                        # ([CLAVE-1, CLAVE-2]) si son varios; vacío si es de lo personal; si la
#                                        # clave nombra a un cliente o a una persona, un nombre corto que elige ella
#     metas:                             # de 1 a 3 (la guía del agente, sección 9): cómo se ve que va bien
#       - id: MT-1
#         nombre: "en sus palabras, sin nombres de otras personas ni importes"
#         meta: "12"                     # un número; con % si es un por ciento; con ≤ si menos es mejor
#         mide: ella                     # quién mira el número
#         fuente: "de dónde sale, por su tipo (su agenda, su portafolio…), sin nombres"
#         clase: abierta                 # abierta | privada (de dinero, de su familia o de un cliente)
#       - id: MT-2                       # una privada: aquí solo su por ciento; su cifra, en solo-en-mi-computador/metas.md
#         clase: privada
#         avance: "40%"
orquestar: auto   # auto | encendido | apagado: varios sitios a la vez (la guía del agente, sección 8)
coach: auto       # auto | encendido | apagado: tu coach de entrada (la guía del agente, sección 9)
# tablero-web: AAAA-MM-DD   # solo con su sí: su tablero también en la web, cifrado a su llave (sección 9, «Su tablero»);
#                           # sin esta línea no se sube nada; para quitarlo, bórrala
objetivos: []
---

# Mis objetivos

Lo que tu persona quiere lograr, cada objetivo con su «hecho cuando». Los de su rumbo de esta temporada llevan además su
motivo y su tope. Lo escribe su agente con ella; nada se cierra sin su sí.
