#!/usr/bin/env python3
"""tomar_version.py — que tu ESPACIO PRIVADO tome la versión nueva de la plantilla de Mis proyectos (ARMO-434).

    python herramientas/tomar_version.py --mirar     # ¿hay versión nueva? Una línea, como mucho una vez por semana
    python herramientas/tomar_version.py             # qué trae y qué cambiaría, sin tocar nada
    python herramientas/tomar_version.py --aplicar   # lo hace y deja un commit (sin subirlo)
        [--conservar RUTA ...]                       # un archivo que cambiaste tú y quieres dejar como está

Por qué hace falta: en tu espacio privado, `origin` es TU repo, así que «Actualizar mis proyectos» no trae la plantilla;
y la plantilla no se puede juntar con `git pull`, porque tu espacio tiene la capa privada encima y eso choca.

Lo que hace, archivo por archivo, solo con lo que es DE LA PLANTILLA (lo que está en su repo):
- toma la versión nueva de lo que tú no cambiaste desde la versión que tenías;
- si un archivo lo cambiaste tú y la plantilla también, PARA SIN ESCRIBIR NADA y lo dice: lo miras con tu agente y, si
  quieres dejar el tuyo, vuelves con `--conservar RUTA`;
- la capa privada: lo de `variante-privada/` de la plantilla va a la raíz, en lugar de la versión pública de esos archivos;
- nunca toca lo tuyo: `mis-proyectos/`, `solo-en-mi-computador/`, `decisiones/`, tus mensajes, `objetivos.md`…;
- solo trae de la plantilla de ArmonIA, por su dirección exacta: si el remoto `plantilla` apunta a otro sitio, no sigue.

Recuerda la versión que tomó en `.armonia/plantilla`. No sube nada: el `git push` lo hace tu agente, como siempre. El commit
lleva solo esos archivos y no corre ningún gancho de git tuyo (tampoco un pre-commit): ahí solo entra lo de la plantilla.
"""
from __future__ import annotations

import argparse
import datetime as dt
import os
import re
import subprocess
import sys
import tempfile
import unicodedata
from pathlib import Path, PurePosixPath

PLANTILLA = "https://github.com/armoniahub/armonia-mis-proyectos.git"
FUENTES = {"github.com/armoniahub/armonia-mis-proyectos"}   # H1: solo la dirección exacta
RAMA = "main"
CAPA = "variante-privada/"
# 🔴 lo suyo: nunca se escribe ahí, venga lo que venga de la plantilla (se compara sin mayúsculas)
NUNCA_CARPETAS = ("mis-proyectos", "solo-en-mi-computador", "decisiones", "mensajes", "fuentes", ".git", ".armonia")
NUNCA_ARCHIVOS = ("objetivos.md", "acordado.md", "portafolio.md", "perfil.md", "para-david.md", "mapa.md", "siguiente.md")
SI_MENSAJES = ("mensajes/readme.md",)   # de mensajes/, solo su README, que es de la capa privada
REGISTRO = Path(".armonia") / "plantilla"
MIRADO = "armonia-mirado"   # dentro de .git/: la fecha de la última mirada, fuera del repo
AJUSTES = ".claude/settings.json"
PROTOCOLO = "https"
# Un nombre de la plantilla, tramo a tramo: solo lo que se escribe igual en cualquier disco. Lo demás, no se toma.
TRAMO = re.compile(r"[A-Za-z0-9._-]+")
RESERVADOS = re.compile(r"(con|prn|aux|nul|com[0-9]|lpt[0-9])(\..*)?", re.I)
QUE_HACER = ("No escribo nada. Tu agente te lo enseña: si ahí hay un enlace o un nombre que pusiste tú, lo quitas o lo cambias tú; "
             "si no sabes de dónde sale, escríbele a David.")
_OBJETOS: list[str] = []   # los objetos de la plantilla traída, en un temporal: git los lee, y la carpeta no se toca


class Para(Exception):
    def __init__(self, codigo: int, texto: str):
        super().__init__(texto)
        self.codigo, self.texto = codigo, texto


def entorno(**mas: str) -> dict:
    """El entorno de git, sin ninguna variable GIT_* de fuera (GIT_DIR la llevaría a otro repo)."""
    e = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
    e["GIT_TERMINAL_PROMPT"] = "0"
    if _OBJETOS:
        e["GIT_ALTERNATE_OBJECT_DIRECTORIES"] = _OBJETOS[0]
    return {**e, **mas}


def _git(args, raiz: Path, entrada: bytes | None = None, **mas: str) -> subprocess.CompletedProcess:
    """git en esta carpeta, sin sus ganchos (uno podría subir) ni un vigilante de archivos."""
    return subprocess.run(["git", "-c", "core.hooksPath=/dev/null", "-c", "core.fsmonitor=false", *args], cwd=raiz,
                          capture_output=True, input=entrada, env=entorno(**mas))


def git(*args: str, raiz: Path, ok=(0,), entrada: bytes | None = None, **mas: str) -> str:
    r = _git(args, raiz, entrada, **mas)
    if r.returncode not in ok:
        raise RuntimeError(f"git {' '.join(args)}: {r.stderr.decode('utf-8', 'replace').strip()}")
    return r.stdout.decode("utf-8", "replace")


def contenido(raiz: Path, commit: str, ruta: str) -> bytes | None:
    r = _git(["cat-file", "blob", f"{commit}:{ruta}"], raiz)
    return r.stdout if r.returncode == 0 else None


def hash_blob(raiz: Path, commit: str, ruta: str) -> str | None:
    r = _git(["rev-parse", "-q", "--verify", f"{commit}:{ruta}"], raiz)
    return r.stdout.decode().strip() if r.returncode == 0 else None


def hash_local(raiz: Path, destino: str) -> str | None:
    """El hash que tendría el archivo del disco en git, con sus mismos filtros (finales de línea)."""
    f = raiz / destino
    if es_enlace(f):
        return "enlace"   # un enlace nunca se toma por «sin cambios»: se trata como suyo
    if not f.is_file():
        return None
    return git("hash-object", f"--path={destino}", str(f), raiz=raiz).strip()


def modos(raiz: Path, commit: str) -> dict[str, str]:
    """Ruta → modo, del commit entero. Con -z: un nombre raro llega como es, y no entre comillas."""
    salida = {}
    for x in git("ls-tree", "-r", "-z", commit, raiz=raiz).split("\0"):
        if x:
            datos, ruta = x.split("\t", 1)
            salida[ruta] = datos.split(" ")[0]
    return salida


def arbol(raiz: Path, commit: str) -> list[str]:
    return list(modos(raiz, commit))


def es_enlace(f: Path) -> bool:
    """¿Es un enlace, una junction u otro punto de análisis? Si no se puede saber, sí."""
    try:
        s = os.lstat(f)
    except (FileNotFoundError, NotADirectoryError):
        return False
    except OSError:
        return True
    return f.is_symlink() or bool(getattr(s, "st_file_attributes", 0) & 0x400)


def norma(x: str) -> str:
    """Como lo leería el disco menos exigente: sin acentos compuestos, mayúsculas, flujos (::) ni punto o espacio final."""
    return unicodedata.normalize("NFKC", x).casefold().replace("\\", "/").split(":")[0].rstrip(". ")


def nombre_raro(ruta: str) -> bool:
    """¿Algún tramo se puede escribir de otra forma en algún disco? Entonces no se toma nada de esa versión."""
    partes = ruta.split("/")
    return not all(TRAMO.fullmatch(p) and not p.endswith(".") and not RESERVADOS.fullmatch(p) for p in partes)


def es_suya(destino: str) -> bool:
    """🔴 ¿Es una ruta de la persona (o insegura)? Sin mayúsculas, sin «..», sin rutas absolutas."""
    p = PurePosixPath(destino)
    if p.is_absolute() or ".." in p.parts or not p.parts or destino != p.as_posix():
        return True
    partes = [norma(x) for x in destino.replace("\\", "/").split("/")]
    d = "/".join(partes)
    if d in SI_MENSAJES and destino.casefold() in SI_MENSAJES:
        return False
    return partes[0] in NUNCA_CARPETAS or d in NUNCA_ARCHIVOS


def identidad(s: os.stat_result):
    return (s.st_dev, s.st_ino) if s.st_ino else None


def lo_suyo(raiz: Path) -> set:
    """La identidad en el disco de todo lo suyo (y de .git): ninguna ruta de la plantilla puede acabar ahí."""
    ids = set()
    for e in os.scandir(raiz):
        n = norma(e.name)
        if n not in NUNCA_CARPETAS and n not in NUNCA_ARCHIVOS:
            continue
        pendientes = [Path(e.path)]
        while pendientes:
            f = pendientes.pop()
            s = os.lstat(f)
            rel = f.relative_to(raiz).as_posix().casefold()
            if rel not in ("mensajes", *SI_MENSAJES, REGISTRO.parent.as_posix(), REGISTRO.as_posix()):
                ids.add(identidad(s))
            if f.is_dir() and not es_enlace(f):
                pendientes += [Path(x.path) for x in os.scandir(f)]
    return ids - {None}


def por_que_no(raiz: Path, destino: str, suyo: set) -> str | None:
    """Por qué no se escribe en esa ruta, o None. Lo decide el disco, no el nombre: cada tramo que existe se llama
    exactamente así, no es un enlace ni un punto de análisis, y no es nada de lo suyo."""
    if nombre_raro(destino):
        return "tiene un nombre que no en todos los discos es el mismo"
    if destino != REGISTRO.as_posix() and es_suya(destino):
        return "es de las tuyas"
    actual = raiz
    for parte in destino.split("/"):
        try:
            nombres = [e.name for e in os.scandir(actual)]
        except (FileNotFoundError, NotADirectoryError):
            break   # su carpeta aún no existe: se crea
        otros = [n for n in nombres if n != parte and norma(n) == norma(parte)]
        actual = actual / parte
        if otros:
            return f"choca en el disco con «{otros[0]}», que se escribe distinto"
        if parte not in nombres:
            if os.path.lexists(actual):
                return "en el disco es otra cosa, con otro nombre"
            break
        if es_enlace(actual):
            return "pasa por un enlace"
        s = os.lstat(actual)
        if identidad(s) in suyo:
            return "en el disco es algo tuyo"
        if actual.is_file() and s.st_nlink > 1:
            return "es un archivo enlazado en otro sitio"
        es_el_ultimo = actual == raiz / destino
        if es_el_ultimo and not actual.is_file():
            return "ahí hay una carpeta"
        if not es_el_ultimo and not actual.is_dir():
            return "una carpeta de su ruta es un archivo"
    return None


def ruta_segura(raiz: Path, destino: str) -> bool:
    return destino != REGISTRO.as_posix() and por_que_no(raiz, destino, lo_suyo(raiz)) is None


def ruta_dentro(raiz: Path, destino: str) -> bool:
    """El registro, .armonia/plantilla: por la misma comprobación, y ninguna otra ruta de .armonia/."""
    return destino == REGISTRO.as_posix() and por_que_no(raiz, destino, lo_suyo(raiz)) is None


def destinos(rutas: list[str]) -> dict[str, str]:
    """Ruta en tu espacio → ruta en la plantilla. La capa privada manda sobre la versión pública del mismo archivo."""
    capa = {r[len(CAPA):]: r for r in rutas if r.startswith(CAPA) and r[len(CAPA):] and r[len(CAPA):].casefold() != "leeme.md"}
    fuera = {r: r for r in rutas if not r.startswith(CAPA) and r not in capa}
    fuera.update(capa)
    return {d: o for d, o in fuera.items() if not es_suya(d)}


def planear(raiz: Path, base: str, nueva: str) -> list[tuple[str, str]]:
    """[(accion, ruta)]: tomar | crear | borrar | igual | choca (la cambiaste tú y la plantilla también)."""
    antes, despues = destinos(arbol(raiz, base)), destinos(arbol(raiz, nueva))
    plan = []
    for destino in sorted(set(antes) | set(despues)):
        b = hash_blob(raiz, base, antes[destino]) if destino in antes else None
        n = hash_blob(raiz, nueva, despues[destino]) if destino in despues else None
        local = hash_local(raiz, destino)
        if n == b or local == n:
            plan.append(("igual", destino))
        elif local == b:
            plan.append(("borrar" if n is None else "crear" if b is None else "tomar", destino))
        else:
            plan.append(("choca", destino))
    return plan


def version(texto: bytes | str | None) -> str:
    t = texto.decode("utf-8", "replace") if isinstance(texto, bytes) else (texto or "")
    m = re.search(r"(?m)^version:\s*([0-9][0-9.]*)\s*$", t)
    return m.group(1) if m else "?"


def lo_que_trae(texto: bytes | None) -> str:
    """C2 y D1: lo que trae la versión, en una frase PARA ELLA: el campo `novedades:` de la guía nueva. Sin él, el primer
    tramo de `cambio:` (escrito para el agente), y el agente lo dice con sus palabras."""
    t = (texto or b"").decode("utf-8", "replace")
    nov = re.search(r'(?m)^novedades:\s*"?(.+?)"?\s*$', t)
    if nov:
        return nov.group(1).strip()[:400]
    m = re.search(r"(?m)^cambio:\s*(.+)$", t)
    if not m:
        return "mejoras de la guía de tu agente"
    frase = re.split(r"\s+\d+\.\d+(?:\.\d+)?\s+—\s+", m.group(1))[0]
    return re.sub(r"^\d+\.\d+(?:\.\d+)?\s*(\([^)]*\))?\s*—\s*", "", frase).strip()[:400]


def _fuente_ok(url: str) -> bool:
    u = re.sub(r"^(https://|git@)", "", url.strip()).replace("github.com:", "github.com/")
    return re.sub(r"(\.git)?/?$", "", u).lower() in FUENTES


def preparar(raiz: Path) -> tuple[str, str]:
    """(base, nueva) o Para. H1 y H3: trae SIEMPRE de la dirección exacta de la plantilla, solo su rama main, a
    FETCH_HEAD, sin añadir ni cambiar remotos (no toca .git/config). Si el espacio tiene un remoto «plantilla» que apunta a
    otro sitio, para: alguien lo cambió y hay que mirarlo."""
    if os.path.lexists(raiz / "variante-privada"):
        raise Para(2, "Esto es la copia de prueba, no tu espacio privado: aquí la plantilla llega con «Actualizar mis proyectos».")
    # la dirección tal como está escrita (get-url aplicaría un insteadOf y la escondería)
    escrita = _git(["config", "--get-all", "remote.plantilla.url"], raiz)
    if escrita.returncode == 0 and not all(map(_fuente_ok, escrita.stdout.decode("utf-8", "replace").split("\n")[:-1])):
        raise Para(5, "El remoto «plantilla» de tu espacio no apunta a la plantilla de ArmonIA "
                      f"({PLANTILLA}). No traigo nada: tu agente lo mira contigo y, si es de antes, lo pone en esa dirección.")
    desvios = _git(["config", "--get-regexp", r"^url\..*\.insteadof$"], raiz).stdout.decode("utf-8", "replace").splitlines()
    if any(PLANTILLA.startswith(linea.split(" ", 1)[1].strip()) for linea in desvios if " " in linea):
        raise Para(5, "Tu git tiene una regla (url.…insteadOf) que desviaría la dirección de la plantilla a otro sitio. "
                      "No traigo nada: tu agente lo mira contigo.")
    nueva = traer(raiz)
    reg = raiz / REGISTRO
    base = reg.read_text(encoding="utf-8").strip() if reg.is_file() and not es_enlace(reg) and not es_enlace(reg.parent) else ""
    if not re.fullmatch(r"[0-9a-f]{40}", base) or _git(["merge-base", "--is-ancestor", base, nueva], raiz).returncode != 0:
        base = git("merge-base", "HEAD", nueva, raiz=raiz).strip()
    return base, nueva


def comprobar_repo(raiz: Path) -> str:
    """La rama, o Para: esta carpeta es la raíz de su repo, con su .git propio, en una rama y sin nada a medias."""
    g = raiz / ".git"
    if es_enlace(g) or not g.is_dir():
        raise Para(9, "El .git de esta carpeta no es una carpeta propia (es otra copia de trabajo, o un enlace). No sigo: "
                      "corre esto en la carpeta principal de tu espacio.")
    arriba = _git(["rev-parse", "--show-toplevel"], raiz)
    if arriba.returncode != 0 or not os.path.samefile(arriba.stdout.decode("utf-8", "replace").strip() or raiz.anchor, raiz):
        raise Para(9, "Esta carpeta no es la raíz de su repo. No sigo: corre esto en la carpeta principal de tu espacio.")
    if any((g / x).exists() for x in ("MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD", "rebase-merge", "rebase-apply")):
        raise Para(9, "Hay algo de git a medias en tu espacio. Que tu agente lo termine contigo y vuelve.")
    rama = _git(["symbolic-ref", "-q", "HEAD"], raiz).stdout.decode("utf-8", "replace").strip()
    if not rama.startswith("refs/heads/"):
        raise Para(9, "Tu espacio no está en ninguna rama. Que tu agente lo mire contigo y vuelve.")
    return rama


def traer(raiz: Path) -> str:
    """Trae la rama main de la dirección escrita a un repo temporal, sin la configuración de esta carpeta, la global ni la del
    sistema, y sin seguir redirecciones. De ahí solo se leen sus objetos. Devuelve su commit."""
    v = re.search(r"(\d+)\.(\d+)", _git(["--version"], raiz).stdout.decode("utf-8", "replace"))
    if not v or (int(v.group(1)), int(v.group(2))) < (2, 32):
        raise Para(9, "Tu Git es anterior al 2.32 y no puedo traer la plantilla con seguridad. Actualízalo (git-scm.com) y vuelve.")
    _OBJETOS.clear()
    tmp = Path(_TEMPORAL.name)
    d = Path(tempfile.mkdtemp(dir=tmp))
    (d / "vacio").write_text("", encoding="utf-8")
    ajustes = [("http.followRedirects", "false"), ("credential.helper", "")]
    for k in ("http.sslBackend", "http.sslCAInfo", "http.proxy"):   # su red; no decide de dónde se trae
        for donde in ("--system", "--global"):
            x = _git(["config", donde, "--get", k], raiz).stdout.decode("utf-8", "replace").strip()
            if x:
                ajustes.append((k, x))
    e = entorno(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=str(d / "vacio"), GIT_ALLOW_PROTOCOL=PROTOCOLO,
                GIT_CONFIG_COUNT=str(len(ajustes)))
    for i, (k, x) in enumerate(ajustes):
        e[f"GIT_CONFIG_KEY_{i}"], e[f"GIT_CONFIG_VALUE_{i}"] = k, x
    g = d / "p.git"
    for args in (["init", "-q", "--bare", "--template=", str(g)], ["--git-dir", str(g), "fetch", "-q", "--no-tags", PLANTILLA, RAMA]):
        if subprocess.run(["git", *args], cwd=d, capture_output=True, env=e).returncode != 0:
            raise Para(4, "No llego a la plantilla (¿sin conexión?). No he tocado nada: vuelve a probar cuando tengas red.")
    r = subprocess.run(["git", "--git-dir", str(g), "rev-parse", "FETCH_HEAD"], cwd=d, capture_output=True, env=e)
    nueva = r.stdout.decode().strip()
    if r.returncode != 0 or not re.fullmatch(r"[0-9a-f]{40}", nueva):
        raise Para(4, "No entiendo lo que ha llegado de la plantilla. No he tocado nada.")
    _OBJETOS.append(str(g / "objects"))
    return nueva


_UMASK = os.umask(0)
os.umask(_UMASK)
_TEMPORAL = tempfile.TemporaryDirectory(prefix="armonia-plantilla-", ignore_cleanup_errors=True)   # solo lo público


def mirar(raiz: Path, hoy: dt.date) -> int:
    """C1: en la apertura, como mucho una vez por semana: una línea si hay versión nueva; nada si no."""
    marca = raiz / ".git" / MIRADO
    try:
        comprobar_repo(raiz)
    except Para as p:
        print(p.texto)
        return p.codigo
    try:
        if (hoy - dt.date.fromisoformat(marca.read_text(encoding="utf-8").strip())).days < 7:
            return 0
    except (OSError, ValueError):
        pass
    try:
        base, nueva = preparar(raiz)
    except Para as p:
        if p.codigo == 4:   # sin red, en silencio: se mira otro día
            return 0
        print(p.texto)
        return p.codigo
    if not es_enlace(marca):
        marca.write_text(hoy.isoformat() + "\n", encoding="utf-8")
    if base != nueva:
        guia = contenido(raiz, nueva, "LLM.md")
        mia = (raiz / "LLM.md").read_bytes() if (raiz / "LLM.md").is_file() else None
        print(f"Hay una versión nueva de tu guía: la {version(guia)} (tienes la {version(mia)}). Trae: {lo_que_trae(guia)}")
    return 0


def main(argv=None) -> int:
    try:
        return _main(argv)
    except (RuntimeError, OSError, ValueError) as e:   # antes de escribir nada: lo de después ya vuelve atrás solo
        print(f"No he podido mirar tu espacio ({e}). No he escrito nada.")
        return 8


def _main(argv=None) -> int:
    for flujo in (sys.stdout, sys.stderr):
        try:
            flujo.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--aplicar", action="store_true")
    ap.add_argument("--mirar", action="store_true")
    ap.add_argument("--conservar", action="append", default=[], help="un archivo que choca: se queda el suyo")
    ap.add_argument("--tomar", action="append", default=[], help="un archivo que choca: toma el de la plantilla")
    ap.add_argument("--raiz", type=Path, default=Path("."))
    a = ap.parse_args(argv)
    raiz = a.raiz.resolve()
    if a.mirar:
        return mirar(raiz, dt.date.today())
    try:
        rama = comprobar_repo(raiz)
    except Para as p:
        print(p.texto)
        return p.codigo
    sucios = [x[3:] for x in git("status", "--porcelain", "--untracked-files=no", raiz=raiz).splitlines() if x]
    if sucios:
        print("Hay cambios sin guardar en archivos que ya estaban en tu espacio: " + ", ".join(sucios[:5]) +
              ("…" if len(sucios) > 5 else "") + ". Que tu agente los guarde contigo (o los deje como estaban) y vuelve.")
        return 3
    try:
        base, nueva = preparar(raiz)
    except Para as p:
        print(p.texto)
        return p.codigo
    if base == nueva:
        print("Ya tienes la versión de la plantilla de hoy. No hay nada que tomar.")
        return 0
    for r, m in modos(raiz, nueva).items():   # un nombre raro o un enlace en la plantilla: nada de esa versión
        if nombre_raro(r) or m not in ("100644", "100755"):
            print(f"Esta versión trae una ruta que no tomo: {r!r}. No escribo nada: escríbele a David.")
            return 7
    plan = planear(raiz, base, nueva)
    modo = modos(raiz, nueva)
    despues = destinos(list(modo))
    conservar = {c.replace("\\", "/") for c in a.conservar}
    tomar = {c.replace("\\", "/") for c in a.tomar} - conservar
    chocan = {r for x, r in plan if x == "choca"}
    # H2 (decisión de arquitecto-armonia): con un choque no se escribe nada; ella decide archivo por archivo y se vuelve
    # a correr entero. Lo que decide tomar de la plantilla entra en el plan; lo que conserva, no.
    cambia = [(x, r) for x, r in plan if x in ("tomar", "crear", "borrar")] + \
             [("borrar" if r not in despues else "tomar", r) for r in sorted(chocan & tomar)]
    choques = sorted(chocan - conservar - tomar)
    guia = contenido(raiz, nueva, "LLM.md")
    print(f"La versión {version(guia)} de tu guía trae: {lo_que_trae(guia)}")
    if any(r == AJUSTES for _, r in cambia):
        print("OJO, aparte: cambia lo que puede hacer tu agente (.claude/settings.json). Tu agente te lo enseña antes de tu sí.")
    print(f"Cambian {len(cambia)} archivos de la plantilla; lo tuyo no se toca.")
    for r in sorted(conservar & chocan):
        print(f"  se queda el tuyo: {r}")
    for r in sorted(tomar & chocan):
        print(f"  tomas el de la plantilla: {r}")
    if choques:
        for r in choques:
            ver = f"`git show {nueva[:12]}:{despues[r]}`" if r in despues else "(la plantilla lo retiró)"
            print(f"  CHOCA {r}: lo cambiaste tú y la plantilla también; la versión nueva, con {ver}")
        print("No he escrito nada. Tu agente te pregunta por cada uno, en una frase, si te quedas con lo tuyo "
              "(--conservar RUTA) o tomas lo de la plantilla (--tomar RUTA), y vuelve a correrlo entero.")
        return 6
    if not a.aplicar:
        print("(en seco: con tu sí, --aplicar)")
        return 0
    rutas = [r for _, r in cambia] + [REGISTRO.as_posix()]
    suyo = lo_suyo(raiz)
    for r in rutas:   # H4: antes de tocar nada, cada ruta, por lo que es en el disco
        porque = por_que_no(raiz, r, suyo)
        if porque:
            print(f"No puedo escribir en «{r}»: {porque}. {QUE_HACER}")
            return 7
    try:   # el commit se hace entero antes de escribir nada: si algo falla aquí, no se ha tocado ningún archivo
        nuevos = {r: None if x == "borrar" else contenido(raiz, nueva, despues[r]) for x, r in cambia}
        if any(b is None for (x, r), b in zip(cambia, nuevos.values()) if x != "borrar"):
            raise RuntimeError("no puedo leer un archivo de la versión nueva")
        nuevos[REGISTRO.as_posix()] = (nueva + "\n").encode()
        cabeza = git("rev-parse", "--verify", "HEAD^{commit}", raiz=raiz).strip()
        commit, entradas = preparar_commit(raiz, cabeza, nuevos, {r: modo.get(despues.get(r, ""), "100644") for r in rutas},
                                           f"Tomo la versión {version(guia)} de la plantilla de Mis proyectos ({nueva[:12]})")
    except Exception as e:   # noqa: BLE001
        print(f"No he podido preparar el cambio ({e}). No he escrito nada.")
        return 8
    antes = {r: ((raiz / r).read_bytes() if (raiz / r).is_file() else None) for r in rutas}
    creadas: list[Path] = []
    escritas: list[str] = []
    movida = False
    try:   # H2: todo o nada: si algo falla a mitad, cada archivo vuelve a como estaba y no queda nada en el índice
        for r in rutas:
            porque = por_que_no(raiz, r, suyo)   # otra vez, justo antes: pudo cambiar
            if porque:
                raise RuntimeError(f"«{r}» {porque}")
            if antes[r] != ((raiz / r).read_bytes() if (raiz / r).is_file() else None):
                raise RuntimeError(f"«{r}» cambió mientras tanto")
            poner(raiz, r, nuevos[r], creadas)
            escritas.append(r)
        git("update-ref", "-m", "tomar_version", rama, commit, cabeza, raiz=raiz)   # solo si nadie la movió
        movida = True
        git("update-index", "-z", "--index-info", raiz=raiz, entrada=entradas)
        if git("rev-parse", "HEAD", raiz=raiz).strip() != commit:
            raise RuntimeError("la rama no quedó donde debía")
    except Exception as e:   # noqa: BLE001
        mal = []
        if movida:
            try:
                git("update-ref", rama, cabeza, commit, raiz=raiz)
                git("update-index", "-z", "--index-info", raiz=raiz, entrada=del_indice(raiz, cabeza, rutas))
            except RuntimeError:
                mal.append("el commit")
        for r in escritas:   # solo lo que escribí yo, y solo si sigue como lo dejé: lo que cambió ella no se pisa
            try:
                ahora = None if es_enlace(raiz / r) or not (raiz / r).is_file() else (raiz / r).read_bytes()
                if es_enlace(raiz / r) or ahora != nuevos[r]:
                    mal.append(r)
                    continue
                poner(raiz, r, antes[r], creadas)
                if ((raiz / r).read_bytes() if (raiz / r).is_file() else None) != antes[r]:
                    mal.append(r)
            except OSError:
                mal.append(r)
        for c in reversed(creadas):
            try:
                c.rmdir()   # solo las que creé yo, y solo si quedaron vacías
            except OSError:
                pass
        if mal:
            print(f"Algo falló a mitad ({e}) y NO he podido dejar como estaba: {', '.join(mal)}. Que tu agente lo mire contigo.")
        else:
            print(f"Algo falló a mitad ({e}). He dejado todo como estaba; no hay commit.")
        return 8
    print(f"Hecho: {len(cambia)} cambios en un commit, sin subir.")
    return 0


def poner(raiz: Path, r: str, datos: bytes | None, creadas: list[Path]) -> None:
    """Escribe (o borra, con None) un archivo de una vez: en otro al lado, y lo cambia por él. Así no queda a medias, y un
    enlace puesto en el último momento se sustituye, no se atraviesa."""
    f = raiz / r
    if datos is None:
        f.unlink(missing_ok=True)
        return
    faltan = []
    d = f.parent
    while not d.exists():
        faltan.append(d)
        d = d.parent
    for d in reversed(faltan):
        d.mkdir()
        creadas.append(d)
    permisos = os.stat(f).st_mode & 0o777 if f.is_file() and not es_enlace(f) else 0o666 & ~_UMASK
    fd, tmp = tempfile.mkstemp(prefix=".armonia-", suffix=".tmp", dir=f.parent)
    try:
        with os.fdopen(fd, "wb") as h:
            h.write(datos)
        os.chmod(tmp, permisos)
        os.replace(tmp, f)
    except BaseException:
        os.unlink(tmp)
        raise


def linea_indice(modo: str, sha: str, ruta: str) -> bytes:
    return f"{modo} {sha}\t{ruta}\0".encode()


def del_indice(raiz: Path, commit: str, rutas: list[str]) -> bytes:
    """Las líneas para que el índice quede, en esas rutas, como en ese commit."""
    sale = b""
    for r in rutas:
        x = git("ls-tree", "-z", commit, "--", r, raiz=raiz).rstrip("\0")
        sale += linea_indice(*(x.split("\t")[0].split(" ")[0], x.split("\t")[0].split(" ")[2], r)) if x else linea_indice("0", "0" * 40, r)
    return sale


def preparar_commit(raiz: Path, cabeza: str, nuevos: dict, modo: dict, mensaje: str) -> tuple[str, bytes]:
    """(commit, líneas del índice). Con un índice temporal: el árbol de HEAD y SOLO esas rutas. Comprueba que el árbol nuevo no
    difiere en ninguna otra. No usa el índice de la persona, ni `git add`, ni `git commit`: sin ganchos y sin nada más dentro."""
    entradas = b""
    for r, b in nuevos.items():
        sha = git("hash-object", "-w", "--no-filters", "--stdin", raiz=raiz, entrada=b).strip() if b is not None else "0" * 40
        entradas += linea_indice(modo[r] if b is not None else "0", sha, r)
    with tempfile.TemporaryDirectory(dir=_TEMPORAL.name) as d:
        indice = {"GIT_INDEX_FILE": str(Path(d) / "indice")}
        git("read-tree", cabeza, raiz=raiz, **indice)
        git("update-index", "-z", "--index-info", raiz=raiz, entrada=entradas, **indice)
        arbol_nuevo = git("write-tree", raiz=raiz, **indice).strip()
    difieren = set(git("diff-tree", "-r", "-z", "--no-renames", "--name-only", cabeza, arbol_nuevo, raiz=raiz).split("\0")) - {""}
    if not difieren or not difieren <= set(nuevos):
        raise RuntimeError("el commit llevaría otra cosa")
    return git("commit-tree", arbol_nuevo, "-p", cabeza, "-m", mensaje, raiz=raiz).strip(), entradas


if __name__ == "__main__":
    sys.exit(main())
