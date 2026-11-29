#!/usr/bin/env python3
"""tomar_version.py — que tu ESPACIO PRIVADO tome la versión nueva de la plantilla de Mis proyectos (ARMO-434).

    python herramientas/tomar_version.py            # dice lo que haría, sin tocar nada
    python herramientas/tomar_version.py --aplicar  # lo hace y deja un commit (sin subirlo)

Por qué hace falta: en tu espacio privado, `origin` es TU repo, así que «Actualizar mis proyectos» no trae la plantilla;
y la plantilla no se puede juntar con `git pull`, porque tu espacio tiene la capa privada encima (otro `.gitignore`, otro
`.claude/settings.json`, otro `README.md`) y eso choca.

Lo que hace, archivo por archivo, solo con lo que es DE LA PLANTILLA (lo que está en su repo):
- toma la versión nueva si tú no lo cambiaste desde la versión que tenías;
- si lo cambiaste, NO lo toca: lo dice, y tu agente lo mira contigo;
- la capa privada: lo de `variante-privada/` de la plantilla va a la raíz, en lugar de la versión pública de esos archivos;
- nunca toca lo tuyo: `mis-proyectos/`, `solo-en-mi-computador/`, tus mensajes, `objetivos.md`… (no son de la plantilla).

Recuerda la versión que tomó en `.armonia/plantilla`, para la próxima vez. Sin ese archivo, parte de lo último que tu
espacio tiene en común con la plantilla (`git merge-base`). No sube nada: el `git push` lo hace tu agente, como siempre.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

PLANTILLA = "https://github.com/armoniahub/armonia-mis-proyectos.git"
CAPA = "variante-privada/"
NUNCA = ("mis-proyectos/", "solo-en-mi-computador/", ".git/", ".armonia/")
REGISTRO = Path(".armonia") / "plantilla"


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
    """El hash que tendría el archivo del disco en git, con sus mismos filtros (finales de línea): así un CRLF de Windows
    no se confunde con un cambio suyo."""
    f = raiz / destino
    if not f.is_file():
        return None
    return git("hash-object", f"--path={destino}", str(f), raiz=raiz).strip()


def arbol(raiz: Path, commit: str) -> list[str]:
    return [x for x in git("ls-tree", "-r", "--name-only", commit, raiz=raiz).splitlines() if x]


def destinos(rutas: list[str]) -> dict[str, str]:
    """Ruta en tu espacio → ruta en la plantilla. La capa privada manda sobre la versión pública del mismo archivo."""
    capa = {r[len(CAPA):]: r for r in rutas if r.startswith(CAPA) and r[len(CAPA):] and r[len(CAPA):].lower() != "leeme.md"}
    fuera = {r: r for r in rutas if not r.startswith(CAPA) and r not in capa}
    fuera.update(capa)
    return {d: o for d, o in fuera.items() if not d.startswith(NUNCA)}


def planear(raiz: Path, base: str, nueva: str) -> list[tuple[str, str]]:
    """[(accion, ruta)]: accion = tomar | crear | borrar | igual | suyo (lo cambiaste: no se toca)."""
    antes, despues = destinos(arbol(raiz, base)), destinos(arbol(raiz, nueva))
    plan = []
    for destino in sorted(set(antes) | set(despues)):
        b = hash_blob(raiz, base, antes[destino]) if destino in antes else None
        n = hash_blob(raiz, nueva, despues[destino]) if destino in despues else None
        local = hash_local(raiz, destino)
        if n == b or local == n:
            plan.append(("igual", destino))
        elif local == b:
            plan.append(("borrar" if n is None else "crear" if b is None and local is None else "tomar", destino))
        else:
            plan.append(("suyo", destino))
    return plan


def main(argv=None) -> int:
    for flujo in (sys.stdout, sys.stderr):
        try:
            flujo.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--aplicar", action="store_true")
    ap.add_argument("--raiz", type=Path, default=Path("."))
    ap.add_argument("--rama", default="main")
    a = ap.parse_args(argv)
    raiz = a.raiz.resolve()
    if (raiz / "variante-privada").exists():
        print("Esto es la copia de prueba, no tu espacio privado: aquí la plantilla llega con «Actualizar mis proyectos».")
        return 2
    if git("status", "--porcelain", "--untracked-files=no", raiz=raiz).strip():
        print("Hay cambios tuyos sin guardar en archivos de la plantilla. Guárdalos (commit) o déjalos como estaban y vuelve.")
        return 3
    remotos = git("remote", raiz=raiz).split()
    if "plantilla" not in remotos:
        git("remote", "add", "plantilla", PLANTILLA, raiz=raiz)
    git("fetch", "-q", "plantilla", a.rama, raiz=raiz)
    nueva = git("rev-parse", f"plantilla/{a.rama}", raiz=raiz).strip()
    reg = raiz / REGISTRO
    base = reg.read_text(encoding="utf-8").strip() if reg.is_file() else ""
    if not base or subprocess.run(["git", "cat-file", "-e", base + "^{commit}"], cwd=raiz).returncode != 0:
        base = git("merge-base", "HEAD", nueva, raiz=raiz).strip()
    if base == nueva:
        print("Ya tienes la versión de la plantilla de hoy. No hay nada que tomar.")
        return 0
    plan = planear(raiz, base, nueva)
    despues = destinos(arbol(raiz, nueva))
    cambia = [(x, r) for x, r in plan if x in ("tomar", "crear", "borrar")]
    suyos = [r for x, r in plan if x == "suyo"]
    for x, r in cambia:
        print(f"  {x:6} {r}")
    for r in suyos:
        ver = f"`git show {nueva[:12]}:{despues[r]}`" if r in despues else "(la plantilla lo retiró)"
        print(f"  NO TOCO {r}: lo cambiaste tú; la versión nueva, con {ver}")
    if not a.aplicar:
        print(f"(en seco: {len(cambia)} cambios, {len(suyos)} que no toco; --aplicar para hacerlo)")
        return 0
    for x, r in cambia:
        f = raiz / r
        if x == "borrar":
            f.unlink()
        else:
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(contenido(raiz, nueva, despues[r]) or b"")
    reg.parent.mkdir(parents=True, exist_ok=True)
    reg.write_text(nueva + "\n", encoding="utf-8")
    rutas = [r for _, r in cambia] + [str(REGISTRO).replace("\\", "/")]
    git("add", "--all", "--", *rutas, raiz=raiz)
    git("commit", "-q", "-m", f"Tomo la versión {nueva[:12]} de la plantilla de Mis proyectos", "--", *rutas, raiz=raiz)
    print(f"Hecho: {len(cambia)} cambios en un commit, sin subir. {len(suyos)} archivos tuyos sin tocar.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
