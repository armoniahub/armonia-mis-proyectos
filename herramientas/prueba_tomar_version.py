#!/usr/bin/env python3
"""prueba_tomar_version.py — tomar_version.py con repos de juguete en un temporal (ARMO-434). Sale 1 si algo falla.

    python herramientas/prueba_tomar_version.py
"""
import importlib.util
import pathlib
import subprocess
import sys
import tempfile

AQUI = pathlib.Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("tomar_version", AQUI / "tomar_version.py")
tv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tv)
FALLOS = []


def check(c, m):
    print(("  ok    " if c else "  FALLA ") + m)
    c or FALLOS.append(m)


def g(raiz, *a):
    subprocess.run(["git", "-c", "user.name=prueba", "-c", "user.email=prueba@example.test", *a], cwd=raiz, check=True,
                   capture_output=True)


def escribir(raiz, ruta, texto):
    f = raiz / ruta
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(texto, encoding="utf-8")


with tempfile.TemporaryDirectory() as d:
    d = pathlib.Path(d)
    pl = d / "plantilla"
    pl.mkdir()
    g(pl, "init", "-q", "-b", "main")
    for ruta, texto in {"LLM.md": "guía v1\n", "README.md": "readme público v1\n", ".gitignore": "mis-proyectos/\n",
                        "plantillas/objetivos.md": "obj v1\n", "viejo.md": "se va\n",
                        "variante-privada/README.md": "readme privado v1\n", "variante-privada/.gitignore": "solo-en-mi-computador/\n",
                        "variante-privada/LEEME.md": "no es para ti\n", "variante-privada/mensajes/README.md": "canal v1\n"}.items():
        escribir(pl, ruta, texto)
    g(pl, "add", "-A"); g(pl, "commit", "-q", "-m", "v1")

    # su espacio privado: la plantilla clonada y la capa encima (como hace la extensión)
    esp = d / "espacio"
    g(d, "clone", "-q", str(pl), str(esp))
    g(esp, "remote", "rename", "origin", "plantilla")
    for r in ("README.md", ".gitignore", "mensajes/README.md"):
        escribir(esp, r, (esp / "variante-privada" / r).read_text(encoding="utf-8"))
    g(esp, "rm", "-q", "-r", "variante-privada")
    g(esp, "add", "-A"); g(esp, "commit", "-q", "-m", "capa privada")
    # lo de ella: sus mensajes, su objetivos.md, su carpeta y un cambio suyo en la guía de objetivos
    escribir(esp, "mensajes/2026-11-29-de-ana-hola.md", "mío\n")
    escribir(esp, "objetivos.md", "mis objetivos\n")
    escribir(esp, "plantillas/objetivos.md", "obj cambiado por ella\n")
    g(esp, "add", "-A"); g(esp, "commit", "-q", "-m", "lo de ella")
    escribir(esp, "mis-proyectos/mapa.md", "mi mapa, sin subir\n")
    escribir(esp, "solo-en-mi-computador/metas.md", "secreto\n")

    # la plantilla v2
    for ruta, texto in {"LLM.md": "guía v2\n", "README.md": "readme público v2\n", "plantillas/objetivos.md": "obj v2\n",
                        "plantillas/metas.md": "metas nuevo\n", "variante-privada/README.md": "readme privado v2\n",
                        "variante-privada/mensajes/README.md": "canal v2\n", "mis-proyectos/trampa.md": "no\n"}.items():
        escribir(pl, ruta, texto)
    (pl / "viejo.md").unlink()
    g(pl, "add", "-A"); g(pl, "commit", "-q", "-m", "v2")

    print("en seco")
    check(tv.main(["--raiz", str(esp)]) == 0 and (esp / "LLM.md").read_text(encoding="utf-8") == "guía v1\n",
          "en seco no toca nada")
    print("aplicando")
    check(tv.main(["--raiz", str(esp), "--aplicar"]) == 0, "aplica")
    leer = lambda r: (esp / r).read_text(encoding="utf-8") if (esp / r).exists() else None
    check(leer("LLM.md") == "guía v2\n", "la guía nueva")
    check(leer("README.md") == "readme privado v2\n", "README: el de la capa privada, nunca el público")
    check(leer(".gitignore") == "solo-en-mi-computador/\n", ".gitignore: el de la capa privada (la pública no se cuela)")
    check(leer("mensajes/README.md") == "canal v2\n", "mensajes/README.md, de la capa, al día")
    check(leer("plantillas/metas.md") == "metas nuevo\n" and leer("viejo.md") is None, "lo nuevo llega y lo retirado se va")
    check(leer("plantillas/objetivos.md") == "obj cambiado por ella\n", "🔴 lo que cambió ella no se toca")
    check(leer("mensajes/2026-11-29-de-ana-hola.md") == "mío\n" and leer("objetivos.md") == "mis objetivos\n",
          "🔴 sus mensajes y su objetivos.md, intactos")
    check(leer("mis-proyectos/mapa.md") == "mi mapa, sin subir\n" and leer("mis-proyectos/trampa.md") is None,
          "🔴 mis-proyectos/ nunca: ni se toca lo suyo ni entra nada de la plantilla")
    check(leer("solo-en-mi-computador/metas.md") == "secreto\n", "🔴 solo-en-mi-computador/, intacto")
    check(not (esp / "variante-privada").exists() and leer("LEEME.md") is None, "la capa no vuelve como carpeta ni su LEEME")
    est = subprocess.run(["git", "status", "--porcelain"], cwd=esp, capture_output=True, text=True).stdout
    check("LLM.md" not in est and "mis-proyectos/" in est, "un commit con lo de la plantilla; lo suyo sin subir sigue sin subir")
    check(leer(".armonia/plantilla").strip() == subprocess.run(["git", "rev-parse", "main"], cwd=pl, capture_output=True,
          text=True).stdout.strip(), "recuerda la versión que tomó")
    print("otra vez")
    check(tv.main(["--raiz", str(esp)]) == 0, "la segunda vez no hay nada que tomar")
    print("en la copia de prueba")
    check(tv.main(["--raiz", str(pl)]) == 2, "en la copia de prueba (con variante-privada/) no hace nada")

if FALLOS:
    print(f"FALLA prueba_tomar_version: {len(FALLOS)}")
    sys.exit(1)
print("todo bien")
