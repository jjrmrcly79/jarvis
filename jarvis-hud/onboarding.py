"""onboarding.py — Entrevista inicial del segundo cerebro de J.A.R.V.I.S.

El bot entrevista a Juan (6 pasos) y con las respuestas escribe el NÚCLEO del
segundo cerebro en el vault: Personal/Segundo Cerebro/Perfil (Jarvis).md.
Ese perfil después se inyecta como contexto en los briefs y el estatus del día
(profile_context), para que Jarvis priorice según las metas reales de Juan.

Diseño "no alucinar": el perfil es literal lo que Juan contestó (sin LLM);
re-correr /onboarding regenera el archivo (las respuestas viejas se conservan
al final como historial fechado).
"""
import os
import re
from datetime import datetime
from pathlib import Path

VAULT = Path(os.environ.get(
    "VAULT",
    str(Path.home() / "Library/Mobile Documents/iCloud~md~obsidian/Documents")))
PROFILE = VAULT / "Personal" / "Segundo Cerebro" / "Perfil (Jarvis).md"

STEPS = [
    {"key": "metas", "title": "🎯 Metas del trimestre",
     "q": "1/6 · 🎯 ¿Cuáles son tus 3 metas principales de este trimestre, Juanchi? "
          "(una por línea)"},
    {"key": "nexia", "title": "🏭 Nexia — prioridades",
     "q": "2/6 · 🏭 En NEXIA, ¿qué es lo más importante ahora? "
          "(clientes/proyectos prioritarios y por qué)"},
    {"key": "personal", "title": "🏠 Personal — qué cuidar",
     "q": "3/6 · 🏠 En lo PERSONAL (salud, familia, finanzas), "
          "¿qué quiere cuidar o lograr?"},
    {"key": "villacatania", "title": "🏘️ Villa Catania",
     "q": "4/6 · 🏘️ En VILLA CATANIA, ¿cuál es su rol y qué hay pendiente?"},
    {"key": "personas", "title": "👥 Personas clave",
     "q": "5/6 · 👥 ¿Quiénes son las personas clave con las que trata? "
          "(«nombre — quién es», una por línea)"},
    {"key": "vigilar", "title": "🛡️ Qué debo vigilar",
     "q": "6/6 · 🛡️ ¿Qué quiere que yo vigile y le recuerde sin que me lo pida? "
          "(ej. pendientes vencidos, correos de alguien, hábitos, cobros)"},
]


def profile_exists() -> bool:
    return PROFILE.exists()


def write_profile(data: dict) -> dict:
    """Escribe/regenera el perfil. Si ya existía, conserva el anterior al final
    como historial fechado (nunca se pierde una respuesta vieja)."""
    now = datetime.now()
    old_body = ""
    if PROFILE.exists():
        try:
            old = PROFILE.read_text(encoding="utf-8")
            # quita frontmatter e historiales previos anidados para no crecer sin fin
            old = re.sub(r"^---[\s\S]*?---\n", "", old).strip()
            old = old.split("\n## 📜 Historial")[0].strip()
            if old:
                old_body = (f"\n## 📜 Historial (perfil anterior, "
                            f"reemplazado {now:%Y-%m-%d})\n\n"
                            + "\n".join("> " + ln for ln in old.splitlines()) + "\n")
        except OSError:
            pass

    secs = []
    for step in STEPS:
        ans = (data.get(step["key"]) or "").strip()
        secs.append(f"## {step['title']}\n{ans if ans else '*(sin respuesta)*'}\n")

    md = (f"---\ntipo: perfil-jarvis\nactualizado: {now:%Y-%m-%d %H:%M}\n---\n\n"
          f"# Perfil (Jarvis) — núcleo del segundo cerebro\n\n"
          f"> Generado por el onboarding de J.A.R.V.I.S. Re-correr `/onboarding` "
          f"lo actualiza (el anterior queda en el historial).\n\n"
          + "\n".join(secs) + old_body)
    try:
        PROFILE.parent.mkdir(parents=True, exist_ok=True)
        PROFILE.write_text(md, encoding="utf-8")
    except Exception as e:
        return {"ok": False, "error": str(e)}
    return {"ok": True, "path": str(PROFILE), "rel": str(PROFILE.relative_to(VAULT))}


VISION_DIR = VAULT / "Personal" / "00-Vision"
APRENDIZAJES = VAULT / "Personal" / "07-Aprendizajes"


def _read(p: Path) -> str:
    try:
        return p.read_text(encoding="utf-8")
    except OSError:
        return ""


def _table_rows(md: str, header_starts: str):
    """Renglones (lista de celdas) de la primera tabla cuyo encabezado empieza
    con header_starts. Sin dependencias: Markdown de tubos tal cual."""
    rows, inside = [], False
    for ln in md.splitlines():
        s = ln.strip()
        if not inside:
            if s.startswith("|") and s.strip("| ").startswith(header_starts):
                inside = True
            continue
        if not s.startswith("|"):
            break
        cells = [c.strip() for c in s.strip("|").split("|")]
        if cells and set(cells[0]) <= set("-: "):
            continue   # separador |---|
        rows.append(cells)
    return rows


def _clean(t: str, n: int = 70) -> str:
    """Celda de Markdown → texto corto para el LLM."""
    t = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", t)
    t = t.replace("**", "").replace("*", "").replace("_( )_", "sin dato")
    t = re.sub(r"\s+", " ", t).strip()
    return t if len(t) <= n else t[:n - 1] + "…"


def vision_context(today=None, max_chars: int = 2200):
    """Métricas de la Visión 2031 leídas del vault (Personal/00-Vision y
    07-Aprendizajes): propósito, metas del año, salud, lectura y curso CS 329Z.
    Literal de las notas (no inventa); None si no hay nada que leer."""
    today = today or datetime.now().date()
    out = []

    vis = _read(VISION_DIR / "Visión 2031.md")
    m = re.search(r"## 🎯 Para qué.*?\n\s*>\s*(.+)", vis)
    if m:
        out.append("PROPÓSITO: " + m.group(1).replace("**", "").strip())
    if vis:
        out.append("META 2031: ≥ $100k/mes fuera de Mabe (dic-2031), con cuerpo y "
                   "mente mejor que hoy.")

    metas = _read(VISION_DIR / "Metas por año 2027-2031.md")
    for yr in (today.year, today.year + 1):   # en diciembre ya manda el año que viene
        sec = re.search(rf"^## {yr}\b.*?\n(.*?)(?=^## |\Z)", metas, re.S | re.M)
        if sec:
            items = [_clean(ln.strip("- "), 200) for ln in sec.group(1).splitlines()
                     if ln.startswith("- ") and "Resultado del año" not in ln]
            out.append(f"METAS {yr}: " + " | ".join(items))
            break

    salud = _read(VISION_DIR / "Salud y ejercicio - Metas.md")
    filas = _table_rows(salud, "Área")
    if filas:
        out.append("SALUD (meta → hoy): " + " | ".join(
            f"{_clean(f[0], 25)}: meta {_clean(f[2], 45)} → hoy {_clean(f[3], 55)}"
            for f in filas if len(f) >= 4))

    lect = _read(APRENDIZAJES / "Lecturas 2027.md")
    libros = _table_rows(lect, "#")
    if libros:
        leyendo = [f"{_clean(f[1])} ({f[2]})" for f in libros if len(f) > 3 and "📖" in f[3]]
        hechos = sum(1 for f in libros if len(f) > 3 and "✅" in f[3])
        out.append(f"LECTURA: {hechos}/{len(libros)} libros terminados"
                   + (f"; leyendo {', '.join(leyendo)}" if leyendo else ""))

    curso = _read(APRENDIZAJES / "Curso CS 329Z (Stanford).md")
    lecs = _table_rows(curso, "Lección")
    if lecs:
        hechas = [f[0] for f in lecs if len(f) > 2 and "✅" in f[2]]
        sig = next((f for f in lecs if len(f) > 2 and "✅" not in f[2]), None)
        txt = f"CURSO CS 329Z (Stanford): {len(hechas)}/{len(lecs)} lecciones hechas"
        if sig:
            txt += (f"; sigue la {sig[0]} (guía {sig[1].lower()})")
        out.append(txt + "; ritmo objetivo 1 por semana.")

    if not out:
        return None
    body = "\n".join(out)
    if len(body) > max_chars:
        body = body[:max_chars] + "\n(…recortado)"
    return ("VISIÓN 2031 de Juan (sus metas de vida, leídas de su bóveda). En el "
            "brief, cierra con UNA línea «🎯 Norte» que conecte el día con una de "
            "estas metas (salud, lectura, curso, dinero o propósito); no las listes "
            "todas:\n" + body)


def profile_context(max_chars: int = 3200):
    """Bloque de contexto con el perfil para inyectar en briefs/estatus.
    None si no hay perfil todavía."""
    if not PROFILE.exists():
        return None
    try:
        body = PROFILE.read_text(encoding="utf-8")
    except OSError:
        return None
    body = re.sub(r"^---[\s\S]*?---\n", "", body)
    body = body.split("\n## 📜 Historial")[0].strip()   # solo el perfil vigente
    if len(body) > max_chars:
        body = body[:max_chars] + "\n(…recortado)"
    return ("PERFIL REAL de Juan (núcleo de su segundo cerebro — metas y "
            "prioridades que ÉL definió). Úsalo como lente para priorizar y "
            "relacionar lo demás; no lo repitas completo:\n" + body)
