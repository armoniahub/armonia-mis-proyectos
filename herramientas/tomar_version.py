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

Recuerda la versión que tomó en `.armonia/plantilla`. No sube nada: el `git push` lo hace tu agente, como siempre.
"""
from __future__ import annotations

import argparse
import datetime as dt
import re
import subprocess
import sys
from pathlib import Path, PurePosixPath

PLANTILLA = "https://github.com/armoniahub/armonia-mis-proyectos.git"
FUENTES = {"github.com/armoniahub/armonia-mis-proyectos"}   # H1: solo la dirección exacta
RAMA = "main"
CAPA = "variante-privada/"
# 🔴 lo suyo: nunca se escribe ahí, venga lo que venga de la plantilla (se compara sin mayúsculas)
NUNCA_CARPETAS = ("mis-proyectos/", "solo-en-mi-computador/", "decisiones/", "mensajes/", ".git/", ".armonia/")
NUNCA_ARCHIVOS = ("objetivos.md", "acordado.md", "portafolio.md", "perfil.md", "para-david.md")
SI_MENSAJES = ("mensajes/readme.md",)   # de mensajes/, solo su README, que es de la capa privada
REGISTRO = Path(".armonia") / "plantilla"
MIRADO = "armonia-mirado"   # dentro de .git/: la fecha de la última mirada, fuera del repo
AJUSTES = ".claude/settings.json"


class Para(Exception):
    def __init__(self, codigo: int, texto: str):
        super().__init__(texto)
        self.codigo, self.texto = codigo, texto


def git(*args: str, raiz: Path, ok=(0,)) -> str:
    r = subprocess.run(["git", *args], cwd=raiz, capture_output=True)
    if r.returncode not in ok:
        raise RuntimeError(f"git {' '.join(args)}: {r.stderr.decode('utf-8', 'replace').strip()}")
    return r.stdout.decode("utf-8", "replace")


def contenido(raiz: Path, commit: str, ruta: str) -> bytes | None:
    r = subprocess.run(["git", "show", f"{commit}:{ruta}"], cwd=raiz, capture_output=True)
    return r.stdout if r.returncode == 0 else None


def hash_blob(raiz: Path, commit: str, ruta: str) -> str | None:
    r = subprocess.run(["git", "rev-parse", "-q", "--verify", f"{commit}:{ruta}"], cwd=raiz, capture_output=True)
    return r.stdout.decode().strip() if r.returncode == 0 else None


def hash_local(raiz: Path, destino: str) -> str | None:
    """El hash que tendría el archivo del disco en git, con sus mismos filtros (finales de línea)."""
    f = raiz / destino
    if f.is_symlink():
        return "enlace"   # un enlace nunca se toma por «sin cambios»: se trata como suyo
    if not f.is_file():
        return None
    return git("hash-object", f"--path={destino}", str(f), raiz=raiz).strip()


def arbol(raiz: Path, commit: str) -> list[str]:
    return [x for x in git("ls-tree", "-r", "--name-only", commit, raiz=raiz).splitlines() if x]


def es_suya(destino: str) -> bool:
    """🔴 ¿Es una ruta de la persona (o insegura)? Sin mayúsculas, sin «..», sin rutas absolutas."""
    p = PurePosixPath(destino)
    if p.is_absolute() or ".." in p.parts or not p.parts or destino != p.as_posix():
        return True
    d = destino.casefold()
    if d in SI_MENSAJES:
        return False
    return d.startswith(NUNCA_CARPETAS) or d in NUNCA_ARCHIVOS


def ruta_segura(raiz: Path, destino: str) -> bool:
    """H4: la ruta no es suya, queda dentro de la raíz y ningún tramo del camino (ni el archivo) es un enlace."""
    return not es_suya(destino) and ruta_dentro(raiz, destino)


def ruta_dentro(raiz: Path, destino: str) -> bool:
    """Dentro de la raíz y sin ningún enlace en el camino (también para .armonia/plantilla, el registro)."""
    p = PurePosixPath(destino)
    if p.is_absolute() or ".." in p.parts or not p.parts:
        return False
    actual = raiz
    for parte in PurePosixPath(destino).parts:
        actual = actual / parte
        if actual.is_symlink():
            return False
    try:
        (raiz / destino).resolve().relative_to(raiz)
    except ValueError:
        return False
    return True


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
    if (raiz / "variante-privada").exists():
        raise Para(2, "Esto es la copia de prueba, no tu espacio privado: aquí la plantilla llega con «Actualizar mis proyectos».")
    # la dirección tal como está escrita (get-url aplicaría un insteadOf y la escondería)
    escrita = subprocess.run(["git", "config", "--get", "remote.plantilla.url"], cwd=raiz, capture_output=True, text=True)
    if escrita.returncode == 0 and not _fuente_ok(escrita.stdout):
        raise Para(5, "El remoto «plantilla» de tu espacio no apunta a la plantilla de ArmonIA "
                      f"({PLANTILLA}). No traigo nada: tu agente lo mira contigo y, si es de antes, lo pone en esa dirección.")
    desvios = subprocess.run(["git", "config", "--get-regexp", r"^url\..*\.insteadof$"], cwd=raiz, capture_output=True,
                             text=True, encoding="utf-8").stdout.splitlines()
    if any(PLANTILLA.startswith(linea.split(" ", 1)[1].strip()) for linea in desvios if " " in linea):
        raise Para(5, "Tu git tiene una regla (url.…insteadOf) que desviaría la dirección de la plantilla a otro sitio. "
                      "No traigo nada: tu agente lo mira contigo.")
    r = subprocess.run(["git", "fetch", "-q", "--no-tags", PLANTILLA, RAMA], cwd=raiz, capture_output=True)
    if r.returncode != 0:
        raise Para(4, "No llego a la plantilla (¿sin conexión?). No he tocado nada: vuelve a probar cuando tengas red.")
    nueva = git("rev-parse", "FETCH_HEAD", raiz=raiz).strip()
    reg = raiz / REGISTRO
    base = reg.read_text(encoding="utf-8").strip() if reg.is_file() else ""
    if not base or subprocess.run(["git", "cat-file", "-e", base + "^{commit}"], cwd=raiz).returncode != 0:
        base = git("merge-base", "HEAD", nueva, raiz=raiz).strip()
    return base, nueva


def mirar(raiz: Path, hoy: dt.date) -> int:
    """C1: en la apertura, como mucho una vez por semana: una línea si hay versión nueva; nada si no."""
    marca = raiz / ".git" / MIRADO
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
    marca.write_text(hoy.isoformat() + "\n", encoding="utf-8")
    if base != nueva:
        guia = contenido(raiz, nueva, "LLM.md")
        mia = (raiz / "LLM.md").read_bytes() if (raiz / "LLM.md").is_file() else None
        print(f"Hay una versión nueva de tu guía: la {version(guia)} (tienes la {version(mia)}). Trae: {lo_que_trae(guia)}")
    return 0


def main(argv=None) -> int:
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
    plan = planear(raiz, base, nueva)
    despues = destinos(arbol(raiz, nueva))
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
    for _, r in cambia:   # H4: antes de tocar nada, cada ruta dentro de la raíz y sin ningún enlace en el camino
        if not ruta_segura(raiz, r):
            print(f"Ruta insegura, no escribo nada: {r}")
            return 7
    if not ruta_dentro(raiz, REGISTRO.as_posix()):   # (b) de arquitecto-nucleo
        print(f"Ruta insegura, no escribo nada: {REGISTRO.as_posix()}")
        return 7
    rutas = [r for _, r in cambia] + [REGISTRO.as_posix()]
    antes = {r: ((raiz / r).read_bytes() if (raiz / r).is_file() else None) for r in rutas}
    try:   # H2: todo o nada: si algo falla a mitad, cada archivo vuelve a como estaba y no queda nada en el índice
        for x, r in cambia:
            f = raiz / r
            if x == "borrar":
                f.unlink()
            else:
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_bytes(contenido(raiz, nueva, despues[r]) or b"")
        reg = raiz / REGISTRO
        reg.parent.mkdir(parents=True, exist_ok=True)
        reg.write_text(nueva + "\n", encoding="utf-8")
        git("add", "--all", "--", *rutas, raiz=raiz)
        git("commit", "-q", "-m", f"Tomo la versión {version(guia)} de la plantilla de Mis proyectos ({nueva[:12]})", "--",
            *rutas, raiz=raiz)
    except Exception as e:   # noqa: BLE001
        subprocess.run(["git", "reset", "-q", "--", *rutas], cwd=raiz, capture_output=True)
        for r, b in antes.items():
            f = raiz / r
            if b is None:
                f.unlink(missing_ok=True)
            else:
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_bytes(b)
        print(f"Algo falló a mitad ({e}). He dejado todo como estaba; no hay commit.")
        return 8
    print(f"Hecho: {len(cambia)} cambios en un commit, sin subir.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
