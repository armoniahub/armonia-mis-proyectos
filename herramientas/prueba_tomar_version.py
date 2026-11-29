#!/usr/bin/env python3
"""prueba_tomar_version.py — tomar_version.py con repos de juguete en un temporal (ARMO-434). Sale 1 si algo falla.

    python herramientas/prueba_tomar_version.py

Sin red en la prueba: la herramienta apunta a una plantilla de juguete cambiando sus constantes (PLANTILLA y FUENTES)
desde aquí dentro. Fuera de la prueba no se pueden cambiar: van escritas en el código.
"""
import contextlib
import datetime as dt
import importlib.util
import io
import pathlib
import subprocess
import sys
import tempfile

AQUI = pathlib.Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("tomar_version", AQUI / "tomar_version.py")
tv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tv)
FALLOS = []
NL = "\n"
for _f in (sys.stdout, sys.stderr):
    try:
        _f.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass


def check(c, m):
    print(("  ok    " if c else "  FALLA ") + m)
    if not c:
        FALLOS.append(m)


def g(raiz, *a):
    subprocess.run(["git", "-c", "user.name=prueba", "-c", "user.email=prueba@example.test", *a], cwd=raiz, check=True,
                   capture_output=True)


def salida(raiz, *a):
    return subprocess.run(["git", *a], cwd=raiz, capture_output=True, text=True, encoding="utf-8").stdout


def escribir(raiz, ruta, texto):
    f = raiz / ruta
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(texto, encoding="utf-8")


def correr(*args):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = tv.main(list(args))
    return rc, buf.getvalue()


V1 = {"LLM.md": "---" + NL + "version: 1.6.0" + NL + "cambio: 1.6.0 — lo de antes" + NL + "---" + NL + "guía v1" + NL,
      "README.md": "público v1" + NL, ".gitignore": "mis-proyectos/" + NL, "plantillas/objetivos.md": "obj v1" + NL,
      "viejo.md": "se va" + NL, "variante-privada/README.md": "privado v1" + NL,
      "variante-privada/.gitignore": "solo-en-mi-computador/" + NL, "variante-privada/.claude/settings.json": "v1" + NL,
      "variante-privada/LEEME.md": "no es para ti" + NL, "variante-privada/mensajes/README.md": "canal v1" + NL}
V2 = {"LLM.md": "---" + NL + "version: 1.7.0" + NL + 'novedades: "tu agente te lleva primero a tu espacio privado"' + NL +
      "cambio: 1.7.0 (en curso) — en la copia pública, primero su espacio privado (sección 0). 1.6.0 — lo de antes" + NL +
      "---" + NL + "guía v2" + NL,
      "README.md": "público v2" + NL, "plantillas/objetivos.md": "obj v2" + NL, "plantillas/metas.md": "metas nuevo" + NL,
      "variante-privada/README.md": "privado v2" + NL, "variante-privada/mensajes/README.md": "canal v2" + NL,
      "variante-privada/.claude/settings.json": "v2" + NL, "mis-proyectos/trampa.md": "no" + NL,
      "Objetivos.md": "trampa de mayúsculas" + NL, "decisiones/MP-1.md": "trampa" + NL,
      "mensajes/2026-11-29-de-ana-hola.md": "pisado" + NL}


def espacio(d, pl, nombre):
    """Su espacio privado: la plantilla v1 clonada y la capa encima (como hace la extensión), con lo de ella."""
    esp = d / nombre
    g(d, "clone", "-q", str(pl), str(esp))
    g(esp, "checkout", "-q", salida(pl, "rev-list", "--max-parents=0", "HEAD").strip())
    g(esp, "checkout", "-q", "-B", "main")
    g(esp, "remote", "rename", "origin", "plantilla")
    g(esp, "remote", "set-url", "plantilla", tv.PLANTILLA)
    for r in ("README.md", ".gitignore", ".claude/settings.json", "mensajes/README.md"):
        escribir(esp, r, (esp / "variante-privada" / r).read_text(encoding="utf-8"))
    g(esp, "rm", "-q", "-r", "variante-privada")
    g(esp, "add", "-A")
    g(esp, "commit", "-q", "-m", "capa privada")
    escribir(esp, "mensajes/2026-11-29-de-ana-hola.md", "mío" + NL)
    escribir(esp, "objetivos.md", "mis objetivos" + NL)
    escribir(esp, "plantillas/objetivos.md", "obj cambiado por ella" + NL)
    g(esp, "add", "-A")
    g(esp, "commit", "-q", "-m", "lo de ella")
    escribir(esp, "mis-proyectos/mapa.md", "mi mapa, sin subir" + NL)
    escribir(esp, "solo-en-mi-computador/metas.md", "secreto" + NL)
    return esp


with tempfile.TemporaryDirectory() as d:
    d = pathlib.Path(d)
    pl = d / "plantilla"
    pl.mkdir()
    g(pl, "init", "-q", "-b", "main")
    for ruta, texto in V1.items():
        escribir(pl, ruta, texto)
    g(pl, "add", "-A")
    g(pl, "commit", "-q", "-m", "v1")
    for ruta, texto in V2.items():
        escribir(pl, ruta, texto)
    (pl / "viejo.md").unlink()
    g(pl, "add", "-A")
    g(pl, "commit", "-q", "-m", "v2")
    REAL = tv.PLANTILLA
    tv.PLANTILLA = pl.as_posix()
    tv.FUENTES = {pl.as_posix().lower()}
    esp = espacio(d, pl, "espacio")
    leer = lambda r, e=esp: (e / r).read_text(encoding="utf-8") if (e / r).exists() else None

    print("C1: mirar en la apertura")
    rc, out = correr("--raiz", str(esp), "--mirar")
    check(rc == 0 and "versión nueva de tu guía: la 1.7.0 (tienes la 1.6.0)" in out
          and "Trae: tu agente te lleva primero a tu espacio privado" in out and "sección 0" not in out,
          "C1 y D1: una línea con lo que trae, de novedades: (para ella), no de cambio: (para el agente)")
    rc, out = correr("--raiz", str(esp), "--mirar")
    check(rc == 0 and out == "", "como mucho una vez por semana: la segunda vez, nada")
    (esp / ".git" / tv.MIRADO).write_text((dt.date.today() - dt.timedelta(days=8)).isoformat(), encoding="utf-8")
    check("versión nueva" in correr("--raiz", str(esp), "--mirar")[1], "a la semana, vuelve a mirar")

    print("en seco y con choque")
    config_antes = (esp / ".git" / "config").read_bytes()
    rc, out = correr("--raiz", str(esp))
    check((esp / ".git" / "config").read_bytes() == config_antes, "H3: en seco no toca .git/config (trae a FETCH_HEAD)")
    check(rc == 6 and "CHOCA plantillas/objetivos.md" in out and leer("LLM.md").endswith("guía v1" + NL),
          "H2: si choca con algo suyo, para sin escribir nada")
    check("trae: tu agente te lleva primero a tu espacio privado" in out, "C2: el sí, sobre lo que trae la versión, en una frase")
    check("OJO, aparte: cambia lo que puede hacer tu agente" in out, "C2: el cambio de .claude/settings.json, dicho aparte")
    rc, _ = correr("--raiz", str(esp), "--aplicar")
    check(rc == 6 and leer("LLM.md").endswith("guía v1" + NL), "H2: tampoco con --aplicar, mientras choque")

    print("si falla a mitad")
    real = tv.git

    def falla(*a, **k):
        if a and a[0] == "commit":
            raise RuntimeError("commit roto a propósito")
        return real(*a, **k)

    tv.git = falla
    rc, out = correr("--raiz", str(esp), "--aplicar", "--conservar", "plantillas/objetivos.md")
    tv.git = real
    est = salida(esp, "status", "--porcelain", "--untracked-files=no")
    check(rc == 8 and leer("LLM.md").endswith("guía v1" + NL) and leer("README.md") == "privado v1" + NL and est == "",
          "H2: si falla a mitad, todo vuelve a como estaba y no queda nada en el índice")
    check(leer("viejo.md") == "se va" + NL and leer("plantillas/metas.md") is None, "H2: lo borrado vuelve y lo creado se quita")

    print("aplicando, conservando lo suyo")
    rc, out = correr("--raiz", str(esp), "--aplicar", "--conservar", "plantillas/objetivos.md")
    check(rc == 0 and "se queda el tuyo: plantillas/objetivos.md" in out, "con --conservar, aplica")
    check(leer("LLM.md").endswith("guía v2" + NL) and leer("README.md") == "privado v2" + NL, "la guía nueva y el README de la capa")
    check(leer(".gitignore") == "solo-en-mi-computador/" + NL and leer(".claude/settings.json") == "v2" + NL,
          "la capa privada al día; la versión pública no se cuela")
    check(leer("mensajes/README.md") == "canal v2" + NL, "mensajes/README.md, de la capa, al día")
    check(leer("plantillas/metas.md") == "metas nuevo" + NL and leer("viejo.md") is None, "lo nuevo llega y lo retirado se va")
    check(leer("plantillas/objetivos.md") == "obj cambiado por ella" + NL, "lo que cambió ella, como estaba")
    check(leer("mensajes/2026-11-29-de-ana-hola.md") == "mío" + NL and leer("objetivos.md") == "mis objetivos" + NL,
          "H4: sus mensajes y su objetivos.md, intactos aunque la plantilla traiga uno con su nombre")
    check("Objetivos.md" not in salida(esp, "ls-files") and not (esp / "decisiones").exists(),
          "H4: ni con otras mayúsculas ni decisiones/")
    check(leer("mis-proyectos/mapa.md") == "mi mapa, sin subir" + NL and leer("mis-proyectos/trampa.md") is None,
          "mis-proyectos/ nunca")
    check(leer("solo-en-mi-computador/metas.md") == "secreto" + NL, "solo-en-mi-computador/, intacto")
    check(not (esp / "variante-privada").exists() and leer("LEEME.md") is None, "la capa no vuelve como carpeta ni su LEEME")
    est = salida(esp, "status", "--porcelain")
    check("LLM.md" not in est and "mis-proyectos/" in est, "un commit con lo de la plantilla; lo suyo sin subir sigue sin subir")
    ramas = salida(esp, "branch", "--format=%(refname:short)").split()
    msg = salida(esp, "log", "-1", "--format=%s")
    check(ramas == ["main"] and "Tomo la versión 1.7.0" in msg and "ana" not in msg, "un solo commit en su rama, sin nada suyo")
    check(correr("--raiz", str(esp))[0] == 0, "la segunda vez no hay nada que tomar")

    print("--tomar: ella elige lo de la plantilla")
    otra = espacio(d, pl, "otra")
    rc, out = correr("--raiz", str(otra), "--aplicar", "--tomar", "plantillas/objetivos.md")
    check(rc == 0 and leer("plantillas/objetivos.md", otra) == "obj v2" + NL and "tomas el de la plantilla" in out,
          "con --tomar, el de la plantilla")

    print("lo que no sigue")
    check(correr("--raiz", str(pl))[0] == 2, "en la copia de prueba no hace nada")
    tercera = espacio(d, pl, "tercera")
    g(tercera, "remote", "set-url", "plantilla", "https://github.com/alguien/armonia-mis-proyectos.git")
    check(correr("--raiz", str(tercera))[0] == 5, "H1: si el remoto plantilla apunta a otro sitio, no trae nada")
    g(tercera, "remote", "set-url", "plantilla", tv.PLANTILLA)
    g(tercera, "config", "url.https://otro.sitio/robo.insteadOf", tv.PLANTILLA)
    check(correr("--raiz", str(tercera))[0] == 5, "(a): si un url.insteadOf desvía la dirección de la plantilla, para")
    g(tercera, "config", "--unset", "url.https://otro.sitio/robo.insteadOf")
    tv.PLANTILLA, antes = (d / "no-existe").as_posix(), tv.FUENTES
    tv.FUENTES = antes | {tv.PLANTILLA.lower()}
    g(tercera, "remote", "set-url", "plantilla", tv.PLANTILLA)
    check(correr("--raiz", str(tercera))[0] == 4, "sin red (no llega a la plantilla): lo dice y no toca nada")
    tv.PLANTILLA, tv.FUENTES = pl.as_posix(), antes
    g(tercera, "remote", "set-url", "plantilla", tv.PLANTILLA)
    escribir(tercera, "LLM.md", "sin guardar" + NL)
    rc, out = correr("--raiz", str(tercera))
    check(rc == 3 and "LLM.md" in out, "con cambios sin guardar dice cuáles y no sigue")
    enlace_ok = True
    try:
        (tercera / "enlazado").symlink_to(d, target_is_directory=True)
    except OSError:
        enlace_ok = False   # en Windows sin permiso de enlaces
    if enlace_ok:
        check(not tv.ruta_segura(tercera, "enlazado/x.md"), "H4: una ruta que pasa por un enlace, nunca")
    else:
        print("  (sin permiso para crear enlaces aquí: el caso del enlace se prueba en Linux)")
    check(tv.ruta_segura(tercera, "plantillas/x.md") and not tv.ruta_segura(tercera, "../x.md"),
          "H4: dentro de la raíz, sí; fuera, no")
    check(tv.ruta_dentro(tercera, ".armonia/plantilla") and not tv.ruta_dentro(tercera, "../.armonia/plantilla"),
          "(b): el registro también pasa por la ruta segura")
    if enlace_ok:
        (tercera / ".armonia").mkdir(exist_ok=True)
        (tercera / ".armonia" / "enlace").symlink_to(d, target_is_directory=True)
        check(not tv.ruta_dentro(tercera, ".armonia/enlace/plantilla"), "(b): el registro, nunca a través de un enlace")
    check(REAL == "https://github.com/armoniahub/armonia-mis-proyectos.git", "la dirección escrita en el código es la de armoniahub")
    check(tv.es_suya("../fuera.md") and tv.es_suya("/etc/x") and tv.es_suya("MIS-PROYECTOS/a.md")
          and tv.es_suya("Mensajes/x.md") and not tv.es_suya("Mensajes/README.md") and not tv.es_suya("LLM.md"),
          "H4: rutas con .., absolutas o con otras mayúsculas: nunca")

print("F1 (ARQV-579): los permisos del agente en la copia de prueba y en el espacio privado")
import json  # noqa: E402
RAIZ = AQUI.parent
publica = json.loads((RAIZ / ".claude" / "settings.json").read_text(encoding="utf-8"))["permissions"]["deny"]
privada = json.loads((RAIZ / "variante-privada" / ".claude" / "settings.json").read_text(encoding="utf-8"))["permissions"]["deny"]
LO_SUYO = ["Edit(/mis-proyectos/**)", "Edit(/solo-en-mi-computador/**)", "Edit(/objetivos.md)", "Edit(/portafolio.md)",
           "Edit(/para-david.md)", "Edit(/acordado.md)"]
check(all(x in publica for x in LO_SUYO), "en la copia de prueba, Edit y Write sobre lo suyo están denegados "
      "(un cinturón: una orden de terminal no la frena; la barrera principal sigue siendo la sección 0)")
check(not any("mis-proyectos" in x or "objetivos.md" in x for x in privada),
      "en el espacio privado sí puede (la capa privada trae su settings.json sin ese deny)")

if FALLOS:
    print(f"FALLA prueba_tomar_version: {len(FALLOS)}")
    sys.exit(1)
print("todo bien")
