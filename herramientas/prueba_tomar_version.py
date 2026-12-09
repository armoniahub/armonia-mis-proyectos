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
import os
import pathlib
import shutil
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
    print(("  ok    " if c else "  FALLA ") + m, flush=True)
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
    REAL, REAL_PROTOCOLO = tv.PLANTILLA, tv.PROTOCOLO
    tv.PLANTILLA, tv.PROTOCOLO = pl.as_posix(), "file"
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
    real, roto = tv.git, []

    def falla(*a, **k):
        if a and a[0] == "update-ref" and not roto:
            roto.append(1)
            raise RuntimeError("roto a propósito")
        return real(*a, **k)

    tv.git = falla
    rc, out = correr("--raiz", str(esp), "--aplicar", "--conservar", "plantillas/objetivos.md")
    tv.git = real
    est = salida(esp, "status", "--porcelain", "--untracked-files=no")
    check(rc == 8 and leer("LLM.md").endswith("guía v1" + NL) and leer("README.md") == "privado v1" + NL and est == "",
          "H2: si falla a mitad, todo vuelve a como estaba y no queda nada en el índice")
    check(leer("viejo.md") == "se va" + NL and leer("plantillas/metas.md") is None, "H2: lo borrado vuelve y lo creado se quita")

    print("si no puede preparar el commit")
    real_pc = tv.preparar_commit

    def no_prepara(*a, **k):
        raise RuntimeError("no se prepara, a propósito")

    tv.preparar_commit = no_prepara
    cabeza_e = salida(esp, "rev-parse", "HEAD")
    huella = {r: (esp / r).read_bytes() for r in V1 if (esp / r).is_file()}   # todo lo de la plantilla que está en su espacio
    rc, out = correr("--raiz", str(esp), "--aplicar", "--conservar", "plantillas/objetivos.md")
    tv.preparar_commit = real_pc
    check(rc == 8 and "No he podido preparar el cambio" in out and "Algo falló a mitad" not in out
          and salida(esp, "rev-parse", "HEAD") == cabeza_e
          and {r: (esp / r).read_bytes() for r in huella if (esp / r).is_file()} == huella
          and not (esp / "plantillas" / "metas.md").exists()
          and salida(esp, "status", "--porcelain", "--untracked-files=no") == "",
          "si preparar el commit falla, para con 8 ANTES de escribir: ni un archivo tocado, ni la rama movida")

    # sus ganchos de git no se ejecutan nunca (uno podría subir o colgarse): cada uno deja una marca si corre
    marca = esp / ".git" / "corrio-un-gancho"
    for gancho in ("reference-transaction", "post-checkout", "pre-commit", "post-commit", "post-merge", "post-index-change",
                   "pre-auto-gc", "post-rewrite"):
        h = esp / ".git" / "hooks" / gancho
        h.write_text("#!/bin/sh\necho %s >> '%s'\nexit 0\n" % (gancho, marca.as_posix()), encoding="utf-8", newline="\n")
        h.chmod(0o755)
    g(esp, "update-ref", "refs/prueba/gancho", "HEAD")   # el gancho de verdad corre con un git normal
    gancho_vivo = marca.exists()
    marca.unlink(missing_ok=True)
    subprocess.run(["git", "update-ref", "-d", "refs/prueba/gancho"], cwd=esp, capture_output=True)
    marca.unlink(missing_ok=True)

    print("aplicando, conservando lo suyo")
    rc, out = correr("--raiz", str(esp), "--aplicar", "--conservar", "plantillas/objetivos.md")
    check(gancho_vivo and not marca.exists(),
          "con sus ganchos puestos (y que corren con un git normal), tomar_version no ejecuta ninguno")
    for h in (esp / ".git" / "hooks").iterdir():   # fuera ya: el resto de la prueba no paga un sh por cada orden de git
        if h.is_file() and not h.name.endswith(".sample"):
            h.unlink()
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
    cabeza_t = salida(tercera, "rev-parse", "HEAD")
    for args in ((), ("--aplicar",)):
        rc, out = correr("--raiz", str(tercera), *args)
        check(rc == 4 and "No llego a la plantilla" in out and salida(tercera, "rev-parse", "HEAD") == cabeza_t
              and salida(tercera, "status", "--porcelain", "--untracked-files=no") == "",
              "sin red (no llega a la plantilla): para por ESO (si se ignora el fallo al traer, el motivo es otro) y no toca "
              "nada%s" % (", tampoco con --aplicar" if args else ""))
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
        (tercera / ".armonia" / "enlace").unlink()
    check(REAL == "https://github.com/armoniahub/armonia-mis-proyectos.git", "la dirección escrita en el código es la de armoniahub")
    check(tv.es_suya("../fuera.md") and tv.es_suya("/etc/x") and tv.es_suya("MIS-PROYECTOS/a.md")
          and tv.es_suya("Mensajes/x.md") and not tv.es_suya("Mensajes/README.md") and not tv.es_suya("LLM.md"),
          "H4: rutas con .., absolutas o con otras mayúsculas: nunca")

    # ------------------------------------------------------------------ ARMO-434, segunda vuelta: un caso por guarda
    print("por lo que es en el disco")
    n, molde = 0, espacio(d, pl, "molde")

    def otro():
        global n
        n += 1
        shutil.copytree(molde, d / f"e{n}")
        return d / f"e{n}"

    def foto(e):
        """Todo lo que hay en el disco (sin .git) y lo que git guarda: ramas, índice y ajustes."""
        arch = {}
        for x, _, fs in os.walk(e):
            if ".git" not in pathlib.Path(x).relative_to(e).parts:
                for y in fs:
                    p = pathlib.Path(x) / y
                    arch[p.relative_to(e).as_posix()] = os.readlink(p) if p.is_symlink() else p.read_bytes()
        return arch, salida(e, "for-each-ref"), salida(e, "ls-files", "-s"), (e / ".git/config").read_bytes()

    APLICA = ("--aplicar", "--tomar", "plantillas/objetivos.md")

    def para(e, m, codigo=7, dice=""):
        antes = foto(e)
        rc, out = correr("--raiz", str(e), *APLICA)
        check(rc == codigo and dice in out, f"{m}: para y dice por qué ({rc}: {out.strip()[-110:]})")
        check(foto(e) == antes, f"{m}: no cambia nada")
        return out

    def enlazar(de, a, carpeta=True):
        """Un enlace de carpeta o, en Windows sin permiso, una junction. False si no se puede."""
        try:
            os.symlink(a, de, target_is_directory=carpeta)
            return True
        except OSError:
            return carpeta and os.name == "nt" and subprocess.run(["cmd", "/c", "mklink", "/J", str(de), str(a)],
                                                                  capture_output=True).returncode == 0

    def quitar(f):
        os.unlink(f) if os.path.islink(f) else os.rmdir(f)

    e = otro()
    (e / "plantillas").rename(e / "apartada")
    if enlazar(e / "plantillas", e / "mis-proyectos"):
        g(e, "rm", "-q", "-r", "--cached", "plantillas")
        g(e, "commit", "-q", "-m", "x")
        para(e, "plantillas es un enlace o una junction a mis-proyectos", dice="enlace")
        check(not (e / "mis-proyectos/metas.md").exists(), "y no escribe en mis-proyectos")
        quitar(e / "plantillas")
    else:
        check(False, "no pude crear ni el enlace ni la junction")
    e = otro()
    (e / ".armonia").mkdir()
    quitar(e / ".armonia")
    if enlazar(e / ".armonia", e / "mis-proyectos"):
        para(e, "el registro, por un enlace", dice=".armonia/plantilla")
        quitar(e / ".armonia")
    e = otro()
    (e / "LLM.md").unlink()
    if enlazar(e / "LLM.md", e / "solo-en-mi-computador/metas.md", carpeta=False):
        rc, out = correr("--raiz", str(e), *APLICA)
        check(rc in (3, 6, 7) and leer("solo-en-mi-computador/metas.md", e) == "secreto" + NL, "un archivo que es un enlace a lo suyo: no se escribe")
    e = otro()
    (e / "plantillas/metas.md").unlink(missing_ok=True)
    os.link(e / "solo-en-mi-computador/metas.md", e / "plantillas/metas.md")
    para(e, "un archivo enlazado en duro con lo suyo", 6)
    rc, out = correr("--raiz", str(e), *APLICA, "--tomar", "plantillas/metas.md")
    check(rc == 7 and leer("solo-en-mi-computador/metas.md", e) == "secreto" + NL, "y con --tomar, tampoco se escribe")
    e = otro()
    os.link(e / "README.md", d / "enlazado-fuera")
    para(e, "un archivo enlazado en duro fuera", dice="enlazado")
    e = otro()
    (e / "plantillas").rename(e / "Plantillas-x")
    (e / "Plantillas-x").rename(e / "PLANTILLAS")
    if "PLANTILLAS" in os.listdir(e):
        rc, out = correr("--raiz", str(e), *APLICA)
        check(rc in (3, 6, 7) and leer("LLM.md", e).endswith("guía v1" + NL), "una carpeta con otras mayúsculas en el disco: no escribe")
        check(tv.por_que_no(e.resolve(), "plantillas/x.md", tv.lo_suyo(e.resolve())), "y la comprobación lo dice")
    e = otro()
    escribir(e, "readme.MD" if os.name != "nt" else "Nuevo.MD", "x")
    check(tv.por_que_no(e.resolve(), "README.md" if os.name != "nt" else "nuevo.md", tv.lo_suyo(e.resolve())), "un vecino que solo difiere en mayúsculas: no")
    e = otro()
    (e / "plantillas/metas.md").mkdir()
    para(e, "ahí hay una carpeta", 7, "carpeta")
    e = otro()
    real_scan = tv.os.scandir
    ids = tv.identidad(os.lstat(e / "plantillas"))
    check(tv.por_que_no(e.resolve(), "plantillas/metas.md", {ids}) == "en el disco es algo tuyo", "una carpeta que en el disco es algo suyo (montada dentro): no, por su identidad")
    check(tv.por_que_no(e.resolve(), "LLM.md", {tv.identidad(os.lstat(e / "LLM.md"))}), "y un archivo")
    suyo = tv.lo_suyo(e.resolve())
    for x in ("mis-proyectos", "mis-proyectos/mapa.md", "solo-en-mi-computador", "solo-en-mi-computador/metas.md", "objetivos.md", ".git", ".git/HEAD",
              "mensajes/2026-11-29-de-ana-hola.md"):
        check(tv.identidad(os.lstat(e / x)) in suyo, f"lo suyo, por identidad: {x}")
    for x in ("LLM.md", "mensajes", "mensajes/README.md", "plantillas"):
        check(tv.identidad(os.lstat(e / x)) not in suyo, f"no es lo suyo, por identidad: {x}")
    if os.name == "nt":
        for x in ("MIS-PR~1/x.md", "plantillas/METAS~1.MD"):
            check(tv.por_que_no(e.resolve(), x, suyo), f"un nombre corto de Windows: {x}")

    print("los nombres")
    for x in ("mis-proyectos./x", "objetivos.md.", "objetivos.md ", "objetivos.md::DATA", "objetivos.md::$DATA", "MIS-PR~1/x", "mis-proyectos\\x", "solo-en-mi-computador./x",
              "plantillas/a b.md", "plantillas/á.md", "plantillas/á.md", "con", "plantillas/nul.md", "COM1.txt", "a//b", "./a", "a/", "plantillas/..", "lpt1", "aux.md"):
        check(tv.nombre_raro(x) or tv.es_suya(x), f"un nombre que no se toma: {x!r}")
        check(tv.por_que_no(e.resolve(), x, suyo) is not None, f"y no se escribe: {x!r}")
    for x in ("LLM.md", ".gitignore", ".claude/settings.json", "README.en.md", "herramientas/tomar_version.py", "console.md", "auxiliar.md"):
        check(not tv.nombre_raro(x), f"un nombre normal: {x}")
    for x in ("mis-proyectos/a", "solo-en-mi-computador/a", "decisiones/a", "mensajes/a.md", "fuentes/a", ".git/config", ".armonia/otra", "objetivos.md", "acordado.md",
              "portafolio.md", "perfil.md", "para-david.md", "mapa.md", "siguiente.md"):
        for y in (x, x.upper(), x.capitalize(), x.replace("/", "./"), x.replace("/", " /"), x.replace("/", "\\"), x.split("/")[0] + "::$DATA", x.replace("m", "ｍ")):
            check(tv.es_suya(y), f"es suya: {y!r}")
        check(tv.por_que_no(e.resolve(), x, set()) is not None, f"y no se escribe aunque no exista: {x}")
    check(not tv.es_suya("mensajes/README.md") and tv.es_suya("mensajes./README.md") and tv.es_suya("mensajes/README.md."), "de mensajes/, solo su README, escrito así")
    check(not tv.ruta_dentro(e.resolve(), ".armonia/otra") and not tv.ruta_segura(e.resolve(), ".armonia/plantilla"), "el registro es una ruta, y solo esa")

    def plantilla_con(nombre, modo="100644"):
        """La plantilla v2 con una ruta más, puesta en el árbol sin pasar por el disco."""
        p2 = d / f"pl{abs(hash((nombre, modo)))}"
        g(d, "clone", "-q", "--bare", str(pl), str(p2))
        sha = subprocess.run(["git", "hash-object", "-w", "--stdin"], cwd=p2, input=b"x", capture_output=True).stdout.decode().strip()
        if modo == "160000":
            sha = salida(p2, "rev-parse", "HEAD").strip()
        ent = {**os.environ, "GIT_INDEX_FILE": str(p2 / "ind")}
        for a, i in ((["read-tree", "HEAD"], None), (["-c", "core.protectNTFS=false", "update-index", "-z", "--add", "--index-info"], f"{modo} {sha}\t{nombre}\0".encode())):
            r = subprocess.run(["git", *a], cwd=p2, input=i, capture_output=True, env=ent)
            if r.returncode:
                return None
        arb = subprocess.run(["git", "-c", "core.protectNTFS=false", "write-tree"], cwd=p2, capture_output=True, env=ent, text=True).stdout.strip()
        c = subprocess.run(["git", "-c", "user.name=p", "-c", "user.email=p@e", "commit-tree", arb, "-p", "HEAD", "-m", "v3"], cwd=p2, capture_output=True, text=True).stdout.strip()
        subprocess.run(["git", "update-ref", "refs/heads/main", c], cwd=p2, check=True)
        return p2

    def con_plantilla(p2, f):
        a, b = tv.PLANTILLA, tv.FUENTES
        tv.PLANTILLA, tv.FUENTES = p2.as_posix(), {p2.as_posix().lower()}
        try:
            return f()
        finally:
            tv.PLANTILLA, tv.FUENTES = a, b

    for x, modo in (("mis-proyectos./x.md", "100644"), ("objetivos.md.", "100644"), ("plantillas/a b.md", "100644"), ("á.md", "100644"), ("enlace.md", "120000"), ("sub", "160000"), ("nul.md", "100644")):
        p2 = plantilla_con(x, modo)
        if p2 is None:
            check(True, f"git ya no deja llevar {x!r} en una plantilla")
            continue
        e = con_plantilla(p2, lambda: espacio(d, pl, f"raro{abs(hash(x))}"))
        con_plantilla(p2, lambda: para(e, f"la plantilla trae {x!r} ({modo})", 7, "no tomo"))

    print("el repo, la rama y el entorno")
    e = otro()
    g(e, "worktree", "add", "-q", str(d / "wt"), "-b", "otra-rama")
    rc, out = correr("--raiz", str(d / "wt"), *APLICA)
    check(rc == 9 and "carpeta principal" in out, "un worktree: para y lo dice")
    check(correr("--raiz", str(d / "wt"), "--mirar")[0] == 9, "y al mirar, también")
    rc, out = correr("--raiz", str(e / "plantillas"), *APLICA)
    check(rc == 9, "una carpeta dentro del repo: para")
    e = otro()
    dentro = e / "dentro"
    dentro.mkdir()
    (dentro / ".git").mkdir()
    rc, out = correr("--raiz", str(dentro), *APLICA)
    check(rc == 9, "una carpeta con un .git que no es un repo, dentro de otro: para")
    e = otro()
    g(e, "config", "core.worktree", str(d))
    rc, _ = correr("--raiz", str(e), *APLICA)
    check(rc == 9, "con core.worktree a otro sitio: para")
    e = otro()
    g(e, "checkout", "-q", "--detach")
    para(e, "sin rama", 9)
    for x in ("MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD"):
        e = otro()
        (e / ".git" / x).write_text(salida(e, "rev-parse", "HEAD"))
        para(e, f"con {x}", 9)
    for x in ("rebase-merge", "rebase-apply"):
        e = otro()
        (e / ".git" / x).mkdir()
        para(e, f"con {x}", 9)
    e, ajeno = otro(), d / "ajeno"
    ajeno.mkdir()
    g(ajeno, "init", "-q", "-b", "main")
    escribir(ajeno, "x", "x")
    g(ajeno, "add", "-A")
    g(ajeno, "commit", "-q", "-m", "x")
    for var in ({"GIT_DIR": str(ajeno / ".git")}, {"GIT_DIR": str(ajeno / ".git"), "GIT_WORK_TREE": str(ajeno)}, {"GIT_INDEX_FILE": str(ajeno / ".git/index")},
                {"GIT_OBJECT_DIRECTORY": str(ajeno / ".git/objects")}, {"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "core.worktree", "GIT_CONFIG_VALUE_0": str(ajeno)},
                {"GIT_NAMESPACE": "x"}, {"GIT_CONFIG_PARAMETERS": f"'core.worktree={ajeno.as_posix()}'"}):
        e = otro()
        a = foto(ajeno)
        guardado = dict(os.environ)
        os.environ.update(var)
        try:
            rc, out = correr("--raiz", str(e), *APLICA)
        finally:
            os.environ.clear()
            os.environ.update(guardado)
        check(rc == 0 and leer("LLM.md", e).endswith("guía v2" + NL) and "Tomo la versión" in salida(e, "log", "-1", "--format=%s"), f"con {'+'.join(var)} de fuera: lo hace en su carpeta ({rc}: {out.strip()[-80:]})")
        check(foto(ajeno) == a, f"con {'+'.join(var)} de fuera: el otro repo no cambia")

    print("el commit: solo eso, sin ganchos y sin subir")
    e = otro()
    origen = d / "origen.git"
    g(d, "clone", "-q", "--bare", str(e), str(origen))
    g(e, "remote", "add", "origin", str(origen))
    g(e, "config", "branch.main.remote", "origin")
    g(e, "config", "branch.main.merge", "refs/heads/main")
    h = d / "ganchos"
    h.mkdir()
    for x in ("pre-commit", "commit-msg", "post-commit", "reference-transaction", "post-index-change", "pre-push", "post-checkout", "prepare-commit-msg"):
        (h / x).write_text(f"#!/bin/sh\ntouch '{(d / ('canario-' + x)).as_posix()}'\ngit push -q origin HEAD:main\n", newline="\n")
        (h / x).chmod(0o755)
        (e / ".git/hooks").mkdir(exist_ok=True)
        (e / ".git/hooks" / x).write_text((h / x).read_text(), newline="\n")
        (e / ".git/hooks" / x).chmod(0o755)
    if os.name != "nt" or True:
        g(e, "config", "core.hooksPath", h.as_posix())
    g(e, "config", "core.fsmonitor", f"sh -c 'touch {(d / 'canario-fs').as_posix()}; exit 1'")
    ref, cab = salida(origen, "for-each-ref"), salida(e, "rev-parse", "HEAD").strip()
    escribir(e, "suelto.txt", "sin añadir")
    cfg = (e / ".git/config").read_bytes()
    antes_indice = set(salida(e, "-c", "core.fsmonitor=false", "ls-files", "-s").splitlines())
    for x in d.glob("canario-*"):
        x.unlink()
    rc, out = correr("--raiz", str(e), *APLICA)
    check(rc == 0, f"lo hace ({out.strip()[-80:]})")
    canarios = sorted(x.name for x in d.glob("canario-*"))
    check(canarios == [], f"no corre ningún gancho ni vigilante ({canarios})")
    check(salida(origen, "for-each-ref") == ref, "no sube nada")
    check((e / ".git/config").read_bytes() == cfg, "no toca .git/config")
    ESPERADO = {".claude/settings.json", ".armonia/plantilla", "LLM.md", "README.md", "mensajes/README.md", "plantillas/metas.md", "plantillas/objetivos.md", "viejo.md"}
    check(set(salida(e, "diff", "--name-only", cab, "HEAD").split()) == ESPERADO, "el commit lleva solo esos archivos")
    check(salida(e, "rev-list", "--count", f"{cab}..HEAD").strip() == "1" and salida(e, "rev-parse", "HEAD^").strip() == cab, "un solo commit, sobre el que había")
    check(salida(e, "-c", "core.fsmonitor=false", "status", "--porcelain").split("\n")[:-1] == ["?? mis-proyectos/", "?? suelto.txt"], "el índice queda al día, sin cambios al revés, y lo suelto, suelto: "
          + repr(salida(e, "-c", "core.fsmonitor=false", "status", "--porcelain")))
    cambiadas = {x.split("\t")[1] for x in antes_indice ^ set(salida(e, "-c", "core.fsmonitor=false", "ls-files", "-s").splitlines())}
    check(cambiadas == ESPERADO, "del índice solo cambian esas rutas")
    check(not any("FETCH_HEAD" in x for x in os.listdir(e / ".git")), "no deja FETCH_HEAD: la traída es en otro sitio")
    e = otro()
    escribir(e, "suyo-nuevo.md", "x")
    g(e, "add", "suyo-nuevo.md")
    para(e, "con algo preparado", 3, "suyo-nuevo.md")
    e = otro()
    escribir(e, "LLM.md", "x")
    g(e, "add", "LLM.md")
    para(e, "con una de esas rutas preparada", 3, "LLM.md")
    e = otro()
    real = tv.preparar_commit
    check_c = []
    for mal in ({"suyo": b"x"}, ):
        cab = salida(e, "rev-parse", "HEAD").strip()
        tv._OBJETOS.clear()
        otro_git = tv.git

        def git_con_mas(*a, **k):
            r = otro_git(*a, **k)
            if a and a[0] == "read-tree":   # el índice temporal trae algo más que nadie pidió
                otro_git("update-index", "-z", "--index-info", raiz=k["raiz"], entrada=tv.linea_indice("100644", salida(e, "rev-parse", "HEAD:LLM.md").strip(), "colado.md"),
                         GIT_INDEX_FILE=k["GIT_INDEX_FILE"])
            return r

        tv.git = git_con_mas
        try:
            real(e.resolve(), cab, {"LLM.md": b"nuevo"}, {"LLM.md": "100644"}, "x")
            check(False, "si el commit llevaría otra cosa, no se hace")
        except RuntimeError as x:
            check("otra cosa" in str(x), "si el commit llevaría otra cosa, no se hace")
        finally:
            tv.git = otro_git

    print("todo o nada, en cada punto")
    for punto in ("hash-object", "hash-object -w", "ls-tree", "status", "read-tree", "update-index", "write-tree", "diff-tree", "commit-tree", "update-ref", "poner", "indice-real", "cabeza", "por_que_no", "cambio"):
        e = otro()
        antes = foto(e)
        rg, rp, rq = tv.git, tv.poner, tv.por_que_no
        cuenta = []

        def git_roto(*a, **k):
            if a and a[0] == punto or (punto == "hash-object -w" and a[:2] == ("hash-object", "-w")) or (punto == "indice-real" and a and a[0] == "update-index" and "GIT_INDEX_FILE" not in k) \
                    or (punto == "cabeza" and a[:2] == ("rev-parse", "HEAD") and len(a) == 2):
                cuenta.append(1)
                if len(cuenta) == 1:
                    raise RuntimeError("roto a propósito")
            return rg(*a, **k)

        def poner_roto(*a, **k):
            cuenta.append(1)
            if len(cuenta) == 4:
                raise OSError("disco lleno")
            return rp(*a, **k)

        def no_roto(raiz, r, s):
            cuenta.append(1)
            if len(cuenta) == len(ESPERADO) + 3:
                return "cambió"
            return rq(raiz, r, s)

        def poner_que_cambia(raiz, r, b, c):
            cuenta.append(1)
            rp(raiz, r, b, c)
            if len(cuenta) == 1:
                (e / "README.md").write_bytes(b"lo acaba de cambiar ella")

        if punto == "poner":
            tv.poner = poner_roto
        elif punto == "por_que_no":
            tv.por_que_no = no_roto
        elif punto == "cambio":
            tv.poner = poner_que_cambia
        else:
            tv.git = git_roto
        try:
            rc, out = correr("--raiz", str(e), *APLICA)
        finally:
            tv.git, tv.poner, tv.por_que_no = rg, rp, rq
        desp = foto(e)
        if punto == "cambio":
            check(rc == 8 and "cambió mientras tanto" in out, f"si un archivo cambia mientras tanto, para ({rc})")
            check(leer("README.md", e) == "lo acaba de cambiar ella", "y lo que acaba de cambiar ella no se pisa")
            check({k: v for k, v in desp[0].items() if k != "README.md"} == {k: v for k, v in antes[0].items() if k != "README.md"}, "lo demás, como estaba")
        else:
            check(rc == 8 and cuenta and desp == antes, f"si falla {punto}: todo como estaba ({rc}: {out.strip()[-90:]})")
        check(salida(e, "log", "-1", "--format=%s").strip() == "lo de ella", f"si falla {punto}: sin commit")
    e = otro()
    rg = tv.git

    def mueve(*a, **k):
        if a and a[0] == "update-ref" and not (e / "ya").exists():
            (e / "ya").write_text("")
            g(e, "commit", "-q", "--allow-empty", "-m", "alguien commiteó mientras tanto")
        return rg(*a, **k)

    tv.git = mueve
    rc, out = correr("--raiz", str(e), *APLICA)
    tv.git = rg
    check(rc == 8 and "alguien" in salida(e, "log", "-1", "--format=%s") and leer("LLM.md", e).endswith("guía v1" + NL), "si alguien movió la rama mientras tanto, no la pisa")
    e = otro()
    rp = tv.poner
    cuenta = []

    def poner_y_no_vuelve(raiz, r, b, c):
        cuenta.append(1)
        if len(cuenta) >= 3:
            raise OSError("disco lleno")
        return rp(raiz, r, b, c)

    tv.poner = poner_y_no_vuelve
    rc, out = correr("--raiz", str(e), *APLICA)
    tv.poner = rp
    check(rc == 8 and "NO he podido dejar como estaba" in out, "si no puede volver atrás, lo dice y con qué")
    e = otro()
    f = e / "LLM.md"
    destino = e / "solo-en-mi-computador/metas.md"
    if os.name != "nt":
        f.unlink()
        f.symlink_to(destino)
        tv.poner(e, "LLM.md", b"x", [])
        check(destino.read_text() == "secreto" + NL and not f.is_symlink(), "poner sustituye un enlace puesto en el último momento, no lo atraviesa")
    e = otro()
    rp, rr = tv.poner, tv.git
    cuenta = []

    def poner_y_ella_cambia(raiz, r, b, c):
        rp(raiz, r, b, c)
        if r == "LLM.md" and not cuenta:
            cuenta.append(1)
            (e / "LLM.md").write_bytes(b"lo cambia ella despues de escribirlo yo")

    def ref_rota(*a, **k):
        if a and a[0] == "update-ref":
            raise RuntimeError("roto")
        return rr(*a, **k)

    tv.poner, tv.git = poner_y_ella_cambia, ref_rota
    rc, out = correr("--raiz", str(e), *APLICA)
    tv.poner, tv.git = rp, rr
    check(rc == 8 and "NO he podido dejar como estaba: LLM.md" in out and (e / "LLM.md").read_bytes() == b"lo cambia ella despues de escribirlo yo",
          "si ella cambia un archivo después de escribirlo, no se pisa y se dice cuál")
    check(leer("README.md", e) == "privado v1" + NL, "y los demás vuelven")
    e = otro()
    rf = tv.os.replace

    def replace_roto(*a):
        raise OSError("disco lleno")

    antes = foto(e)
    tv.os.replace = replace_roto
    rc, out = correr("--raiz", str(e), *APLICA)
    tv.os.replace = rf
    check(rc == 8 and foto(e) == antes, "si no puede escribir, no queda ni un archivo a medias ni un temporal")
    if os.name != "nt":
        e = otro()
        os.chmod(e / "LLM.md", 0o640)
        correr("--raiz", str(e), *APLICA)
        check(os.stat(e / "LLM.md").st_mode & 0o777 == 0o640, "los permisos del archivo, como estaban")
    e = otro()
    for x in ("en seco",):
        antes = foto(e)
        rc, out = correr("--raiz", str(e), "--tomar", "plantillas/objetivos.md")
        check(rc == 0 and foto(e) == antes and "en seco" in out, "en seco no escribe nada")

    print("la traída")
    e = otro()
    g(e, "config", "--add", "remote.plantilla.url", "https://github.com/otro/cosa.git")
    para(e, "el remoto plantilla con dos direcciones, una de otro", 5)
    e = otro()
    glob = d / "global.cfg"
    falsa = plantilla_con("colado.md")
    for nombre, var, cfg in (("global", {"GIT_CONFIG_GLOBAL": str(glob)}, True), ("HOME", {"HOME": str(d), "USERPROFILE": str(d), "XDG_CONFIG_HOME": str(d)}, True),
                             ("GIT_CONFIG_COUNT", {"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": f"url.{falsa.as_posix()}.insteadOf", "GIT_CONFIG_VALUE_0": tv.PLANTILLA}, False)):
        (glob if nombre == "global" else d / ".gitconfig").write_text(f'[url "{falsa.as_posix()}"]\n\tinsteadOf = {tv.PLANTILLA}\n[user]\n\tname=p\n\temail=p@e\n')
        guardado = dict(os.environ)
        os.environ.update(var)
        try:
            tv._OBJETOS.clear()
            x = tv.traer(e.resolve())
        finally:
            os.environ.clear()
            os.environ.update(guardado)
            (d / ".gitconfig").unlink(missing_ok=True)
        check(x == salida(pl, "rev-parse", "main").strip(), f"con un insteadOf por {nombre}, trae de la dirección escrita")
    g(e, "config", f"url.{falsa.as_posix()}.insteadOf", tv.PLANTILLA)
    tv._OBJETOS.clear()
    check(tv.traer(e.resolve()) == salida(pl, "rev-parse", "main").strip(), "con un insteadOf en su carpeta, también")
    g(e, "config", "--unset-all", f"url.{falsa.as_posix()}.insteadOf")
    vistas = []
    rr = tv.subprocess.run

    def espia(a, *x, **k):
        vistas.append((a, k.get("env") or {}))
        return rr(a, *x, **k)

    tv.subprocess.run = espia
    tv._OBJETOS.clear()
    tv.traer(e.resolve())
    tv.subprocess.run = rr
    for a, env in vistas:
        check("push" not in a and "commit" not in a, f"ninguna orden sube ni commitea: {a[1:4]}")
    fetch = [(a, env) for a, env in vistas if "fetch" in a]
    check(len(fetch) == 1 and fetch[0][0][-2:] == [tv.PLANTILLA, "main"], "trae de la dirección escrita, su rama main")
    env = fetch[0][1]
    pares = {env[f"GIT_CONFIG_KEY_{i}"]: env[f"GIT_CONFIG_VALUE_{i}"] for i in range(int(env["GIT_CONFIG_COUNT"]))}
    check(pares.get("http.followRedirects") == "false" and pares.get("credential.helper") == "" and env["GIT_CONFIG_NOSYSTEM"] == "1", "sin redirecciones, sin ayudantes y sin la del sistema")
    check(env["GIT_ALLOW_PROTOCOL"] == "file" and REAL_PROTOCOLO == "https", "solo por https (aquí, por file)")
    rg = tv._git
    for v, vale in (("git version 2.31.9", False), ("git version 1.40.0", False), ("raro", False), ("git version 2.32.0", True), ("git version 3.0.0", True)):
        tv._git = lambda a, *x, **k: subprocess.CompletedProcess(a, 0, v.encode(), b"") if a == ["--version"] else rg(a, *x, **k)
        try:
            tv.traer(e.resolve())
            ok = True
        except tv.Para as x:
            ok = False
            check(x.codigo == 9 and "2.32" in x.texto, f"{v}: lo dice")
        tv._git = rg
        check(ok is vale, f"{v}: {'sigue' if vale else 'para'}")
    e = otro()
    escribir(e, ".armonia/plantilla", "f" * 40 + NL)
    g(e, "add", "-f", ".armonia/plantilla")
    g(e, "commit", "-q", "-m", "registro falso")
    b, nv = tv.preparar(e.resolve())
    check(b == salida(pl, "rev-list", "--max-parents=0", "HEAD").strip(), "un registro que no es de la plantilla no se cree")
    e = otro()
    (e / ".git" / tv.MIRADO).unlink(missing_ok=True)
    if os.name != "nt":
        (e / ".git" / tv.MIRADO).symlink_to(e / "objetivos.md")
        correr("--raiz", str(e), "--mirar")
        check(leer("objetivos.md", e) == "mis objetivos" + NL, "la marca de «mirado», nunca a través de un enlace")

print("F1 (ARQV-579): los permisos del agente en la copia de prueba y en el espacio privado")
import json  # noqa: E402
RAIZ = AQUI.parent
publica = json.loads((RAIZ / ".claude" / "settings.json").read_text(encoding="utf-8"))["permissions"]["deny"]
privada = json.loads((RAIZ / "variante-privada" / ".claude" / "settings.json").read_text(encoding="utf-8"))["permissions"]["deny"]
NO_GIT = ["Bash(git push*)", "Bash(git commit*)", "Read(.env*)"]
EDIT = ["Edit(/" + x + ")" for x in ("mis-proyectos/**", "solo-en-mi-computador/**", "objetivos.md", "portafolio.md", "para-david.md", "acordado.md",
                                     "decisiones/**", "mensajes/**", "fuentes/**", "perfil.md", "mapa.md", "siguiente.md")]
for x in NO_GIT + EDIT:
    check(x in publica, f"copia de prueba, regla por regla: {x} (un cinturón: un guion de terminal escribe igual)")
check(sorted(publica) == sorted(NO_GIT + EDIT), "y ninguna regla más ni de menos")
check("allow" not in json.loads((RAIZ / ".claude" / "settings.json").read_text(encoding="utf-8"))["permissions"], "en la copia de prueba no se permite nada de antemano")
PRIVADA = ["Bash(git push --force*)", "Bash(git push -f*)", "Read(.env*)", "Bash(git add -f*)", "Bash(git add --force*)", "Bash(git add solo-en-mi-computador*)"]
for x in PRIVADA:
    check(x in privada, f"espacio privado, regla por regla: {x}")
check(sorted(privada) == sorted(PRIVADA), "y ninguna más: en su espacio el agente sí escribe lo suyo")
for x in EDIT:
    check(x not in privada, f"el espacio privado no hereda {x}")
nunca = {x + ("/**" if x in tv.NUNCA_CARPETAS else "") for x in tv.NUNCA_CARPETAS + tv.NUNCA_ARCHIVOS} - {".git/**", ".armonia/**"}
check({x[6:-1] for x in EDIT} == nunca, "lo que no se escribe en la copia de prueba es lo que tomar_version tiene por suyo")
with tempfile.TemporaryDirectory() as d:
    d = pathlib.Path(d)
    for carpeta, ignorados, no in ((RAIZ, sorted(nunca), ["LLM.md", "README.md", "plantillas/objetivos.md", "variante-privada/mensajes/README.md", "herramientas/vista_sitios.py"]),
                                   (RAIZ / "variante-privada", ["solo-en-mi-computador/**", ".env"], ["mis-proyectos/mapa.md", "objetivos.md", "mensajes/README.md", "decisiones/x.md"])):
        r = d / carpeta.name
        r.mkdir()
        g(r, "init", "-q")
        shutil.copy(carpeta / ".gitignore", r / ".gitignore")
        ign = lambda x: subprocess.run(["git", "check-ignore", "-q", "--no-index", x], cwd=r).returncode == 0
        for x in ignorados:
            check(ign(x.replace("**", "x.md")), f"git no sube, en {carpeta.name if carpeta != RAIZ else 'la copia de prueba'}: {x}")
        for x in no:
            check(not ign(x), f"git sí ve: {x}")

if FALLOS:
    print(f"FALLA prueba_tomar_version: {len(FALLOS)}")
    sys.exit(1)
print("todo bien")
