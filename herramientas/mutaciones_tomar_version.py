#!/usr/bin/env python3
"""mutaciones_tomar_version.py — ARMO-434: las mutaciones de tomar_version.py, para quien verifica (ARQV-833: quien
construye no corre su verificación). Cada mutación cambia UNA cosa en una copia temporal (esta carpeta no se toca) y
corre prueba_tomar_version.py; cazada es que la prueba falle. Antes corre la prueba sin mutar: si no pasa, no muta.

    python herramientas/mutaciones_tomar_version.py [--hilos N] [--salida RUTA] [nombre de mutación ...]

LARGO: la prueba sin mutar tarda más de 2 minutos en Windows, así que el guion entero lleva horas. Por defecto, de una
en una (--hilos 1). SIN DOCKER (el 30-nov, diez a la vez en un contenedor saturaron el Docker de David) y SIN RED: casa,
credenciales y proxy aparte. Cada resultado se añade a --salida al terminar, y una segunda corrida se salta lo ya
cazado, así que se puede cortar y seguir. Sale 0 solo si todas quedan cazadas.
"""
import argparse
import atexit
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

ap = argparse.ArgumentParser()
ap.add_argument("--hilos", type=int, default=1)
ap.add_argument("--salida", default=str(pathlib.Path(tempfile.gettempdir()) / "mutaciones_tomar_version.txt"))
ap.add_argument("--por-mutacion", type=int, default=2400, help="segundos como mucho por mutación")
ap.add_argument("solo", nargs="*")
args = ap.parse_args()
for _f in (sys.stdout, sys.stderr):
    try:
        _f.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass
P = pathlib.Path(__file__).resolve().parent.parent
SALIDA = pathlib.Path(args.salida)
CASA = pathlib.Path(tempfile.mkdtemp(prefix="mtv-casa-"))
atexit.register(shutil.rmtree, CASA, True)
(CASA / ".gitconfig").write_text("[user]\n\tname = p\n\temail = p@example.test\n[credential]\n\thelper =\n"
                                 "[protocol \"https\"]\n\tallow = never\n[protocol \"ssh\"]\n\tallow = never\n"
                                 "[protocol \"http\"]\n\tallow = never\n", encoding="utf-8")
MUERTO = "http://127.0.0.1:9"
SIN_RED = {"HOME": str(CASA), "USERPROFILE": str(CASA), "HTTPS_PROXY": MUERTO, "https_proxy": MUERTO, "HTTP_PROXY": MUERTO,
           "http_proxy": MUERTO, "ALL_PROXY": MUERTO, "GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never",
           "GIT_ASKPASS": "false", "PYTHONUTF8": "1"}
BASE = {k: v for k, v in os.environ.items()
        if k not in ("NO_PROXY", "no_proxy", "GH_TOKEN", "GITHUB_TOKEN", "SSH_AUTH_SOCK") and not k.upper().startswith("GIT_")}
T = (P / "herramientas/tomar_version.py").read_text(encoding="utf-8")
# la prueba para en el primer fallo: basta uno para cazar, y así cada mutación tarda menos
Q = (P / "herramientas/prueba_tomar_version.py").read_text(encoding="utf-8").replace(
    "        FALLOS.append(m)\n", "        FALLOS.append(m)\n        sys.exit(1)\n", 1)
C = ["mis-proyectos", "solo-en-mi-computador", "decisiones", "mensajes", "fuentes", ".git", ".armonia"]
A = ["objetivos.md", "acordado.md", "portafolio.md", "perfil.md", "para-david.md", "mapa.md", "siguiente.md"]
CL = next(l for l in T.split("\n") if l.startswith("NUNCA_CARPETAS"))
AL = next(l for l in T.split("\n") if l.startswith("NUNCA_ARCHIVOS"))
M = [("sin " + x, CL, CL.replace(f'"{x}"', '"zz"')) for x in C] + [("sin " + x, AL, AL.replace(f'"{x}"', '"zz"')) for x in A]
M += [
 ("GIT_ de fuera", "if not k.upper().startswith(\"GIT_\")}", "}"),
 ("con ganchos", '"-c", "core.hooksPath=/dev/null", ', ""), ("con fsmonitor", '"-c", "core.fsmonitor=false", ', ""),
 ("es_enlace nunca", '    return f.is_symlink() or bool(getattr(s, "st_file_attributes", 0) & 0x400)\n', "    return False\n"),
 ("norma sin NFKC", 'unicodedata.normalize("NFKC", x).casefold()', "x.casefold()"), ("norma sin casefold", '("NFKC", x).casefold()', '("NFKC", x)'),
 ("norma sin barra", '.replace("\\\\", "/").split(":")', '.split(":")'), ("norma sin flujo", '.split(":")[0]', ""), ("norma sin punto final", '.rstrip(". ")\n', "\n"),
 ("tramo cualquiera", "TRAMO.fullmatch(p) and ", ""), ("punto final", 'not p.endswith(".") and ', ""), ("reservados", " and not RESERVADOS.fullmatch(p)", ""),
 ("sin absoluta ni ..", '    if p.is_absolute() or ".." in p.parts or not p.parts or destino != p.as_posix():\n        return True\n', ""),
 ("README de mensajes escrito de otra forma", "if d in SI_MENSAJES and destino.casefold() in SI_MENSAJES:", "if d in SI_MENSAJES:"),
 ("primer tramo no", "return partes[0] in NUNCA_CARPETAS or d in NUNCA_ARCHIVOS", "return d in NUNCA_ARCHIVOS"), ("archivos no", "return partes[0] in NUNCA_CARPETAS or d in NUNCA_ARCHIVOS", "return partes[0] in NUNCA_CARPETAS"),
 ("lo suyo solo arriba", "                pendientes += [Path(x.path) for x in os.scandir(f)]\n", "                pass\n"), ("lo suyo vacío", "    return ids - {None}", "    return set()"),
 ("lo suyo con mensajes", 'if rel not in ("mensajes", *SI_MENSAJES,', 'if rel not in (*SI_MENSAJES,'), ("lo suyo con su README", '("mensajes", *SI_MENSAJES,', '("mensajes",'),
 ("no: nombre", "    if nombre_raro(destino):\n        return", "    if False:\n        return"), ("no: es suya", "if destino != REGISTRO.as_posix() and es_suya(destino):", "if False:"),
 ("no: vecino", "        if otros:\n", "        if False:\n"), ("no: otro nombre", "            if os.path.lexists(actual):\n", "            if False:\n"),
 ("no: enlace", "        if es_enlace(actual):\n            return", "        if False:\n            return"), ("no: identidad", "        if identidad(s) in suyo:\n", "        if False:\n"),
 ("no: enlace duro", "if actual.is_file() and s.st_nlink > 1:", "if False:"), ("no: carpeta", "if es_el_ultimo and not actual.is_file():", "if False:"), ("no: archivo en medio", "if not es_el_ultimo and not actual.is_dir():", "if False:"),
 ("registro, cualquiera", "return destino == REGISTRO.as_posix() and por_que_no", "return por_que_no"), ("segura con el registro", "return destino != REGISTRO.as_posix() and por_que_no", "return por_que_no"),
 ("repo: .git enlace o archivo", "    if es_enlace(g) or not g.is_dir():\n", "    if False:\n"), ("repo: raíz", "if arriba.returncode != 0 or not os.path.samefile(", "if False and not os.path.samefile("),
 ("repo: a medias", "    if any((g / x).exists() for x in", "    if False and any((g / x).exists() for x in"), ("repo: sin rama", '    if not rama.startswith("refs/heads/"):\n', "    if False:\n"),
 ("git viejo", "if not v or (int(v.group(1)), int(v.group(2))) < (2, 32):", "if not v:"), ("git raro", "if not v or (int", "if v and (int"),
 ("redirecciones", '("http.followRedirects", "false"), ', ""), ("ayudante", ', ("credential.helper", "")]', "]"), ("del sistema", 'GIT_CONFIG_NOSYSTEM="1", ', ""), ("global", 'GIT_CONFIG_GLOBAL=str(d / "vacio"), ', ""),
 ("protocolo", "GIT_ALLOW_PROTOCOL=PROTOCOLO,", ""), ("trae del remoto", '"--no-tags", PLANTILLA, RAMA]', '"--no-tags", str(raiz), "HEAD"]'), ("trae en la carpeta", '["--git-dir", str(g), "fetch"', '["--git-dir", str(raiz / ".git"), "fetch"'),
 ("trae otra rama", "PLANTILLA, RAMA])", 'PLANTILLA, "HEAD"])'), ("no mira la traída", "capture_output=True, env=e).returncode != 0:\n            raise Para(4", "capture_output=True, env=e).returncode == 99:\n            raise Para(4"),
 ("cree el registro", 'or _git(["merge-base", "--is-ancestor", base, nueva], raiz).returncode != 0:', "or False:"), ("una de las direcciones basta", "not all(map(_fuente_ok,", "not any(map(_fuente_ok,"),
 ("no mira el remoto", "    if escrita.returncode == 0 and not all", "    if False and not all"), ("no mira insteadOf", "    if any(PLANTILLA.startswith(", "    if False and any(PLANTILLA.startswith("),
 ("copia de prueba", '    if os.path.lexists(raiz / "variante-privada"):\n', "    if False:\n"), ("marca por enlace", "    if not es_enlace(marca):\n", "    if True:\n"),
 ("mirar sin comprobar", "        comprobar_repo(raiz)\n    except Para as p:\n        print(p.texto)\n        return p.codigo\n    try:\n        if", "        pass\n    except Para as p:\n        print(p.texto)\n        return p.codigo\n    try:\n        if"),
 ("no mira lo preparado", "    if sucios:\n", "    if False:\n"), ("nombres de la plantilla", 'if nombre_raro(r) or m not in ("100644", "100755"):', 'if m not in ("100644", "100755"):'), ("modos de la plantilla", 'if nombre_raro(r) or m not in ("100644", "100755"):', "if nombre_raro(r):"),
 ("en seco aplica", "    if not a.aplicar:\n", "    if False:\n"), ("no comprueba antes", "        porque = por_que_no(raiz, r, suyo)\n        if porque:\n            print", "        porque = None\n        if porque:\n            print"),
 ("no comprueba otra vez", "            porque = por_que_no(raiz, r, suyo)   # otra vez", "            porque = None   # otra vez"), ("no mira si cambió", "            if antes[r] != ((raiz / r).read_bytes()", "            if False and antes[r] != ((raiz / r).read_bytes()"),
 ("sin el registro", 'rutas = [r for _, r in cambia] + [REGISTRO.as_posix()]', "rutas = [r for _, r in cambia]"), ("mueve sin mirar", 'rama, commit, cabeza, raiz=raiz)   # solo', 'rama, commit, raiz=raiz)   # solo'),
 ("no pone el índice", '        git("update-index", "-z", "--index-info", raiz=raiz, entrada=entradas)\n', ""), ("no mira la rama al final", '        if git("rev-parse", "HEAD", raiz=raiz).strip() != commit:\n', "        if False:\n"),
 ("no deshace la rama", "                git(\"update-ref\", rama, cabeza, commit, raiz=raiz)\n", "                pass\n"), ("no deshace el índice", 'entrada=del_indice(raiz, cabeza, rutas))', 'entrada=b"")'),
 ("no deshace archivos", "        for r in escritas:   #", "        for r in []:   #"), ("deshace lo de ella", "if es_enlace(raiz / r) or ahora != nuevos[r]:", "if False:"), ("deshace lo no escrito", "        for r in escritas:   #", "        for r in rutas:   #"),
 ("no dice lo que no pudo", "        if mal:\n", "        if False:\n"), ("carpetas creadas se quedan", "                c.rmdir()   #", "                pass   #"),
 ("commit de más", "    if not difieren or not difieren <= set(nuevos):\n", "    if False:\n"), ("índice de la persona", "        git(\"read-tree\", cabeza, raiz=raiz, **indice)\n        git(\"update-index\", \"-z\", \"--index-info\", raiz=raiz, entrada=entradas, **indice)\n        arbol_nuevo = git(\"write-tree\", raiz=raiz, **indice).strip()", "        git(\"update-index\", \"-z\", \"--index-info\", raiz=raiz, entrada=entradas)\n        arbol_nuevo = git(\"write-tree\", raiz=raiz).strip()"),
 ("con filtros", '"-w", "--no-filters", ', '"-w", '), ("commit y push", '    print(f"Hecho:', '    subprocess.run(["git", "push", "-q", "origin", "HEAD"], cwd=raiz, capture_output=True)\n    print(f"Hecho:'),
 ("commit de todo", '    print(f"Hecho:', '    git("add", "-A", raiz=raiz); git("commit", "-q", "-m", "x", raiz=raiz)\n    print(f"Hecho:'), ("a medias", "            os.unlink(tmp)\n".replace("            ", "        "), "        pass\n"), ("escribe directo", "        os.replace(tmp, f)\n", "        os.unlink(tmp)\n        f.write_bytes(datos)\n"),
 ("sin permisos", "        os.chmod(tmp, permisos)\n", ""), ("error en crudo", "    except (RuntimeError, OSError, ValueError) as e:   # antes", "    except ZeroDivisionError as e:   # antes"), ("sin choques", "    if choques:\n", "    if False:\n"),
 ("sin ajustes", "    if any(r == AJUSTES for _, r in cambia):\n", "    if False:\n"), ("la capa no", "    fuera.update(capa)\n", ""), ("lo suyo en destinos", "if not es_suya(d)}", "if True}"), ("enlace sin cambios", "    if es_enlace(f):\n        return \"enlace\"", "    if False:\n        return \"enlace\""),
 ("preparar falla y sigue", '        print(f"No he podido preparar el cambio ({e}). No he escrito nada.")\n        return 8\n', '        print("x")\n'),
]


def uno(x):
    n, a, b = x
    if a and T.count(a) != 1:
        return n, f"NO APLICA {T.count(a)}"
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        d = pathlib.Path(d)
        for y in (".claude", "variante-privada", ".gitignore"):
            if (P / y).exists():
                (shutil.copytree if (P / y).is_dir() else shutil.copy)(P / y, d / y)
        (d / "herramientas").mkdir()
        (d / "herramientas/tomar_version.py").write_text(T.replace(a, b) if a else T, encoding="utf-8")
        (d / "herramientas/prueba_tomar_version.py").write_text(Q, encoding="utf-8")
        (d / "tmp").mkdir()
        e = {**BASE, **SIN_RED, "TMP": str(d / "tmp"), "TEMP": str(d / "tmp"), "TMPDIR": str(d / "tmp")}
        try:
            r = subprocess.run([sys.executable, str(d / "herramientas/prueba_tomar_version.py")], capture_output=True,
                               timeout=args.por_mutacion, env=e)
            sale = r.stdout.decode("utf-8", "replace")
            res = ("VIVE" if r.returncode == 0 else "cazada" if "  FALLA " in sale else
                   "cazada por caída: " + (r.stderr.decode("utf-8", "replace").strip().split("\n") or [""])[-1][:90])
        except subprocess.TimeoutExpired:
            res = "NO ACABA"
    if a:
        with open(SALIDA, "a", encoding="utf-8") as f:
            f.write(f"{res} · {n}\n")
    print(f"{res} · {n}", flush=True)
    return n, res


nombres = [n for n, _, _ in M]
assert len(nombres) == len(set(nombres)), "dos mutaciones con el mismo nombre"
ya = set()
if SALIDA.exists():
    ya = {l.split(" · ", 1)[1].strip() for l in SALIDA.read_text(encoding="utf-8").splitlines() if l.startswith("cazada")}
L = [x for x in M if x[0] in args.solo] if args.solo else [x for x in M if x[0] not in ya]
if args.solo and len(L) != len(set(args.solo)):
    print("no existe:", sorted(set(args.solo) - {x[0] for x in L}))
    sys.exit(1)
print(len(M), "mutaciones;", len(M) - len(L), "ya cazadas en", SALIDA, "·", len(L), "por correr", flush=True)
_, r0 = uno(("sin mutar", "", ""))
if r0 != "VIVE":
    print("sin mutar, prueba_tomar_version.py NO pasa (" + r0 + "): no se muta")
    sys.exit(1)
with ThreadPoolExecutor(args.hilos) as ex:
    R = list(ex.map(uno, L))
malas = [n for n, r in R if not r.startswith("cazada")]
print(len(L), "corridas;", len(L) - len(malas), "cazadas; vivas, sin aplicar o sin acabar:", malas)
sys.exit(1 if malas else 0)
