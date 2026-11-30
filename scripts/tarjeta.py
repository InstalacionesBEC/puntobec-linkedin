"""Genera la imagen de una publicación de PuntoBEC (PNG 1080x1350, formato 4:5 del feed de LinkedIn).

Objetivo: que con un vistazo de 2 segundos se entienda de qué va el post. Por eso cada estilo es VISUAL
(iconos, barras, pictogramas, anillos, pasos) y lleva muy poco texto.

Uso:
    python3.13 tarjeta.py entrada.json salida.png
    python3.13 tarjeta.py --buscar dinero        # lista nombres de iconos que contienen "dinero"/"money"...

Iconos: Tabler Icons (MIT, scripts/iconos/). Nombres en https://tabler.io/icons (p. ej. "clock", "brain",
"users", "coin", "target"). Si un nombre no existe, el script falla y sugiere nombres parecidos.

Campos comunes del JSON (UTF-8):
  "estilo":    "icono" | "comparacion" | "barras" | "personas" | "pasos" | "lista" | "dato"
  "etiqueta":  categoría corta, p. ej. "FOCO"              (máx. ~20 caracteres)
  "titular":   la idea del post en 3-9 palabras
  "pregunta":  opcional, pregunta corta del pie
  "fuente":    opcional pero OBLIGATORIA si hay cifras, p. ej. "Deloitte, 2026"
  "tema":      "claro" | "oscuro" (opcional)

Por estilo:
  icono        "icono": "brain", "subtitulo": "frase corta opcional"
  comparacion  "bloques": [{"icono","titulo","cifra"(opc.),"texto"(opc.)}, {...}]   exactamente 2 (antes/después, mito/realidad)
  barras       "barras": [{"icono"(opc.),"etiqueta","valor": 71}, ...]  2-4 barras; "max": 100, "sufijo": "%"
  personas     "valor": 7, "de": 10, "icono": "user", "texto": "dice que ..."            pictograma "7 de cada 10"
  pasos        "bloques": [{"icono","titulo","texto"(opc.)}, ...]  3-4 pasos numerados y unidos por una línea
  lista        "bloques": [{"icono","titulo","texto"(opc.)}, ...]  2-4 ideas con icono
  dato         "dato": "71%", "porcentaje": 71 (opc., dibuja un anillo), "icono" (opc.), "dato_texto": "..."
"""
import datetime
import difflib
import glob
import json
import os
import sys

from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1350
M = 80
AQUI = os.path.dirname(os.path.abspath(__file__))
ICON_TTF = os.path.join(AQUI, "iconos", "tabler-icons.ttf")
ICON_MAP = json.load(open(os.path.join(AQUI, "iconos", "iconos.json"), encoding="utf-8"))


def _primera(*cands):
    for c in cands:
        hits = glob.glob(c, recursive=True)
        if hits:
            return hits[0]
    return None


# Fuentes: Windows (Segoe UI) o Linux (DejaVu / Liberation / Noto). Sin fuentes del sistema → fuente por defecto de Pillow.
F_BOLD = _primera("C:/Windows/Fonts/segoeuib.ttf", "/usr/share/fonts/**/DejaVuSans-Bold.ttf",
                  "/usr/share/fonts/**/LiberationSans-Bold.ttf", "/usr/share/fonts/**/NotoSans-Bold.ttf")
F_REG = _primera("C:/Windows/Fonts/segoeui.ttf", "/usr/share/fonts/**/DejaVuSans.ttf",
                 "/usr/share/fonts/**/LiberationSans-Regular.ttf", "/usr/share/fonts/**/NotoSans-Regular.ttf")
F_SEMI = _primera("C:/Windows/Fonts/seguisb.ttf", "/usr/share/fonts/**/DejaVuSans-Bold.ttf",
                  "/usr/share/fonts/**/LiberationSans-Bold.ttf") or F_BOLD

LIMA = (184, 214, 52)
NEGRO = (17, 17, 17)
BLANCO = (255, 255, 255)
CREMA = (246, 245, 239)


class Paleta:
    def __init__(self, tema):
        if tema == "oscuro":
            self.bg, self.fg, self.sub = NEGRO, BLANCO, (190, 190, 190)
            self.carta, self.pista = (38, 38, 38), (60, 60, 60)
        else:
            self.bg, self.fg, self.sub = CREMA, NEGRO, (95, 95, 95)
            self.carta, self.pista = (232, 231, 222), (214, 213, 204)


def font(path, size):
    try:
        return ImageFont.truetype(path, int(size))
    except (OSError, TypeError, AttributeError):
        return ImageFont.load_default(size=int(size))


def icono_cp(nombre):
    nombre = (nombre or "").strip().lower()
    if nombre.startswith("ti-"):
        nombre = nombre[3:]
    if nombre not in ICON_MAP:
        sug = difflib.get_close_matches(nombre, ICON_MAP.keys(), n=8, cutoff=0.5)
        sys.exit(f"ERROR: el icono '{nombre}' no existe. Parecidos: {', '.join(sug) or 'ninguno'}. "
                 f"Busca con: python3.13 scripts/tarjeta.py --buscar <palabra>")
    return chr(ICON_MAP[nombre])


def dibujar_icono(dr, nombre, cx, cy, size, fill):
    ch = icono_cp(nombre)
    f = font(ICON_TTF, size)
    x0, y0, x1, y1 = dr.textbbox((0, 0), ch, font=f)
    dr.text((cx - (x0 + x1) / 2, cy - (y0 + y1) / 2), ch, font=f, fill=fill)


def icono_en_circulo(dr, nombre, cx, cy, diam, fondo, color, escala=0.56):
    r = diam / 2
    dr.ellipse((cx - r, cy - r, cx + r, cy + r), fill=fondo)
    dibujar_icono(dr, nombre, cx, cy, diam * escala, color)


def wrap(dr, text, fnt, width):
    words, lines, cur = str(text).split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if dr.textlength(t, font=fnt) <= width:
            cur = t
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def fit(dr, text, path, width, max_h, start, minimum, spacing=1.15):
    size = start
    while size >= minimum:
        f = font(path, size)
        lines = wrap(dr, text, f, width)
        if len(lines) * size * spacing <= max_h and all(dr.textlength(l, font=f) <= width for l in lines):
            return f, lines, size
        size -= 2
    f = font(path, minimum)
    return f, wrap(dr, text, f, width), minimum


def lineas(dr, lines, fnt, size, x, y, fill, spacing=1.15, centro=None):
    for ln in lines:
        if centro is not None:
            dr.text((centro - dr.textlength(ln, font=fnt) / 2, y), ln, font=fnt, fill=fill)
        else:
            dr.text((x, y), ln, font=fnt, fill=fill)
        y += size * spacing
    return y


def texto(dr, t, path, x, y, width, max_h, start, minimum, fill, spacing=1.15, centro=None):
    """Ajusta y dibuja; devuelve la y final."""
    if not t:
        return y
    f, ls, s = fit(dr, t, path, width, max_h, start, minimum, spacing)
    return lineas(dr, ls, f, s, x, y, fill, spacing, centro)


def alto_texto(dr, t, path, width, max_h, start, minimum, spacing=1.15):
    if not t:
        return 0
    _, ls, s = fit(dr, t, path, width, max_h, start, minimum, spacing)
    return len(ls) * s * spacing


# ---------------------------------------------------------------- estilos

def e_icono(dr, d, p, y0, y1):
    cw = W - 2 * M
    sub = d.get("subtitulo", "")
    h_sub = alto_texto(dr, sub, F_SEMI, cw, 160, 46, 30) if sub else 0
    diam = min(y1 - y0 - h_sub - (110 if sub else 40), 540)
    cy = y0 + 26 + diam / 2
    # halo + círculo
    r = diam / 2 + 26
    dr.ellipse((W / 2 - r, cy - r, W / 2 + r, cy + r), outline=LIMA, width=6)
    icono_en_circulo(dr, d.get("icono", "bulb"), W / 2, cy, diam, LIMA, NEGRO)
    if sub:
        texto(dr, sub, F_SEMI, M, y0 + diam + 90, cw, 160, 46, 30, p.sub, centro=W / 2)


def e_comparacion(dr, d, p, y0, y1):
    bl = (d.get("bloques") or [])[:2]
    if len(bl) < 2:
        sys.exit("ERROR: 'comparacion' necesita exactamente 2 bloques")
    cw = W - 2 * M
    gap = 40
    bw = (cw - gap) / 2
    bh = y1 - y0
    for i, b in enumerate(bl):
        x = M + i * (bw + gap)
        lima = i == 1
        fondo = LIMA if lima else p.carta
        tc = NEGRO if lima else p.fg
        dr.rounded_rectangle((x, y0, x + bw, y0 + bh), radius=34, fill=fondo)
        cx = x + bw / 2
        diam = min(250, bh * 0.4)
        # alto total del contenido para centrarlo en vertical
        h_tit = alto_texto(dr, b.get("titulo", ""), F_BOLD, bw - 60, 120, 46, 28)
        h_cif = alto_texto(dr, b.get("cifra", ""), F_BOLD, bw - 60, 150, 120, 60, 1.0) + 14 if b.get("cifra") else 0
        h_txt = alto_texto(dr, b.get("texto", ""), F_REG, bw - 60, 200, 36, 22) if b.get("texto") else 0
        total = diam + 36 + h_tit + 12 + h_cif + h_txt
        top = y0 + max(36, (bh - total) / 2)
        icy = top + diam / 2
        icono_en_circulo(dr, b.get("icono", "circle"), cx, icy, diam,
                         NEGRO if lima else p.bg, LIMA if lima else p.fg)
        y = top + diam + 36
        y = texto(dr, b.get("titulo", ""), F_BOLD, x + 30, y, bw - 60, 120, 46, 28, tc, centro=cx) + 12
        if b.get("cifra"):
            y = texto(dr, b["cifra"], F_BOLD, x + 30, y, bw - 60, 150, 120, 60, tc, 1.0, centro=cx) + 14
        if b.get("texto"):
            texto(dr, b["texto"], F_REG, x + 30, y, bw - 60, 200, 36, 22, tc, centro=cx)
    # "vs" a la altura de los iconos
    cx, cy = M + bw + gap / 2, icy
    dr.ellipse((cx - 42, cy - 42, cx + 42, cy + 42), fill=p.bg)
    fv = font(F_BOLD, 34)
    dr.text((cx - dr.textlength("vs", font=fv) / 2, cy - 24), "vs", font=fv, fill=p.fg)


def e_barras(dr, d, p, y0, y1):
    items = (d.get("barras") or [])[:4]
    if len(items) < 1:
        sys.exit("ERROR: 'barras' necesita entre 1 y 4 barras")
    cw = W - 2 * M
    mx = float(d.get("max", 100))
    suf = d.get("sufijo", "%")
    fila = min((y1 - y0) / len(items), 300)
    y0 = y0 + ((y1 - y0) - fila * len(items)) / 2  # grupo centrado en vertical
    track_h = min(70, fila * 0.3)
    top_i = max(range(len(items)), key=lambda k: float(items[k].get("valor", 0)))
    for i, it in enumerate(items):
        destacado = i == top_i
        y = y0 + i * fila + (fila - (110 + 22 + track_h)) / 2
        cyl = y + 55  # centro de la línea de cabecera
        x = M
        if it.get("icono"):
            icono_en_circulo(dr, it["icono"], M + 55, cyl, 110, LIMA if destacado else p.carta,
                             NEGRO if destacado else p.fg)
            x = M + 140
        val = float(it.get("valor", 0))
        num = (f"{val:g}" if val % 1 else f"{int(val)}") + suf
        fn = font(F_BOLD, 84)
        nb = dr.textbbox((0, 0), num, font=fn)
        nw = nb[2] - nb[0]
        dr.text((W - M - nb[2], cyl - (nb[1] + nb[3]) / 2), num, font=fn, fill=LIMA if destacado else p.fg)
        ancho_et = W - M - nw - 30 - x
        h_et = alto_texto(dr, it.get("etiqueta", ""), F_SEMI, ancho_et, 100, 40, 24, 1.05)
        texto(dr, it.get("etiqueta", ""), F_SEMI, x, cyl - h_et / 2 - 4, ancho_et, 100, 40, 24, p.fg, 1.05)
        ty = y + 110 + 22
        dr.rounded_rectangle((M, ty, M + cw, ty + track_h), radius=track_h / 2, fill=p.pista)
        ancho = max(track_h, cw * max(0.0, min(1.0, val / mx)))
        dr.rounded_rectangle((M, ty, M + ancho, ty + track_h), radius=track_h / 2,
                             fill=LIMA if destacado else p.fg)


def e_personas(dr, d, p, y0, y1):
    cw = W - 2 * M
    de = int(d.get("de", 10))
    val = float(d.get("valor", 0))
    ic = d.get("icono", "user-filled")
    numtxt = f"{val:g} de cada {de}"
    y = texto(dr, numtxt, F_BOLD, M, y0, cw, 140, 110, 60, LIMA, 1.0, centro=W / 2) + 20
    t = d.get("texto", "")
    h_t = alto_texto(dr, t, F_SEMI, cw, 150, 42, 28) if t else 0
    cols = 5 if de <= 10 else 10
    filas = -(-de // cols)
    zona = y1 - y - h_t - 40
    paso = min(cw / cols, zona / filas)
    gx = W / 2 - paso * cols / 2
    for k in range(de):
        r, c = divmod(k, cols)
        cx, cy = gx + paso * (c + 0.5), y + paso * (r + 0.5)
        lleno = k + 1 <= val + 1e-9
        parcial = (not lleno) and k < val
        color = LIMA if lleno or parcial else p.pista
        dibujar_icono(dr, ic, cx, cy, paso * 0.92, color)
    if t:
        texto(dr, t, F_SEMI, M, y + paso * filas + 30, cw, 150, 42, 28, p.fg, centro=W / 2)


def _filas_con_icono(dr, d, p, y0, y1, numerado):
    bl = (d.get("bloques") or [])[:4]
    if len(bl) < 2:
        sys.exit("ERROR: este estilo necesita entre 2 y 4 bloques")
    fila = (y1 - y0) / len(bl)
    diam = min(130, fila * 0.78)
    cx = M + diam / 2
    if numerado:
        dr.line((cx, y0 + fila / 2, cx, y1 - fila / 2), fill=LIMA, width=8)
    xt = M + diam + 40
    wt = W - M - xt
    for i, b in enumerate(bl):
        cy = y0 + fila * (i + 0.5)
        icono_en_circulo(dr, b.get("icono", "check"), cx, cy, diam, LIMA, NEGRO)
        if numerado:
            n = str(i + 1)
            fb = font(F_BOLD, 28)
            bx, by = cx + diam * 0.36, cy - diam * 0.36
            dr.ellipse((bx - 22, by - 22, bx + 22, by + 22), fill=p.fg)
            dr.text((bx - dr.textlength(n, font=fb) / 2, by - 18), n, font=fb, fill=p.bg)
        h1 = alto_texto(dr, b.get("titulo", ""), F_BOLD, wt, fila * 0.5, 50, 30)
        h2 = alto_texto(dr, b.get("texto", ""), F_REG, wt, fila * 0.42, 34, 24) if b.get("texto") else 0
        y = cy - (h1 + h2 + (8 if h2 else 0)) / 2
        y = texto(dr, b.get("titulo", ""), F_BOLD, xt, y, wt, fila * 0.5, 50, 30, p.fg) + 8
        if b.get("texto"):
            texto(dr, b["texto"], F_REG, xt, y, wt, fila * 0.42, 34, 24, p.sub)


def e_pasos(dr, d, p, y0, y1):
    _filas_con_icono(dr, d, p, y0, y1, True)


def e_lista(dr, d, p, y0, y1):
    _filas_con_icono(dr, d, p, y0, y1, False)


def e_dato(dr, d, p, y0, y1):
    cw = W - 2 * M
    dt = d.get("dato_texto", "")
    h_t = alto_texto(dr, dt, F_SEMI, cw, 160, 42, 28) if dt else 0
    diam = min(y1 - y0 - h_t - 50, 600)
    cx, cy = W / 2, y0 + diam / 2
    box = (cx - diam / 2, cy - diam / 2, cx + diam / 2, cy + diam / 2)
    grosor = int(diam * 0.1)
    pct = d.get("porcentaje")
    if pct is not None:
        dr.ellipse(box, outline=p.pista, width=grosor)
        dr.arc(box, start=-90, end=-90 + 360 * max(0.0, min(100.0, float(pct))) / 100, fill=LIMA, width=grosor)
    else:
        dr.ellipse(box, fill=p.carta)
    interior = diam - 2 * grosor  # diámetro del hueco
    num_cy = cy
    if d.get("icono"):
        dibujar_icono(dr, d["icono"], cx, cy - interior * 0.2, interior * 0.22, LIMA if pct is None else p.fg)
        num_cy = cy + interior * 0.12
    # cifra en una sola línea, que quepa dentro del hueco
    dato = str(d.get("dato", ""))
    size = 180
    while size > 40:
        fn = font(F_BOLD, size)
        bb = dr.textbbox((0, 0), dato, font=fn)
        if bb[2] - bb[0] <= interior * 0.72 and bb[3] - bb[1] <= interior * 0.3:
            break
        size -= 4
    dr.text((cx - (bb[0] + bb[2]) / 2, num_cy - (bb[1] + bb[3]) / 2), dato, font=fn, fill=p.fg)
    if dt:
        texto(dr, dt, F_SEMI, M, y0 + diam + 40, cw, 160, 42, 28, p.fg, centro=W / 2)


ESTILOS = {"icono": e_icono, "comparacion": e_comparacion, "barras": e_barras, "personas": e_personas,
           "pasos": e_pasos, "lista": e_lista, "dato": e_dato,
           "titular": e_icono}  # "titular" (antiguo) → icono


def main(inp, out):
    d = json.load(open(inp, encoding="utf-8"))
    estilo = d.get("estilo", "icono")
    if estilo not in ESTILOS:
        sys.exit(f"ERROR: estilo '{estilo}' no existe. Usa: {', '.join(k for k in ESTILOS if k != 'titular')}")
    tema = d.get("tema") or ("oscuro" if datetime.date.today().toordinal() % 2 else "claro")
    p = Paleta(tema)
    img = Image.new("RGB", (W, H), p.bg)
    dr = ImageDraw.Draw(img)
    cw = W - 2 * M

    # Cabecera: marca + etiqueta
    fb = font(F_BOLD, 40)
    dr.ellipse((M, M + 12, M + 22, M + 34), fill=LIMA)
    dr.text((M + 34, M), "Punto", font=fb, fill=p.fg)
    dr.text((M + 34 + dr.textlength("Punto", font=fb) + 6, M), "BEC", font=fb, fill=LIMA)
    et = d.get("etiqueta", "").upper()
    if et:
        fe = font(F_BOLD, 28)
        tw = dr.textlength(et, font=fe)
        dr.rounded_rectangle((W - M - tw - 40, M + 2, W - M, M + 52), radius=26, fill=LIMA)
        dr.text((W - M - tw - 20, M + 8), et, font=fe, fill=NEGRO)

    # Titular (corto y grande)
    y = texto(dr, d.get("titular", ""), F_BOLD, M, M + 100, cw, 230, 80, 46, p.fg, 1.08) + 46

    # Pie: pregunta + fuente
    q, fuente = d.get("pregunta"), d.get("fuente")
    pie_top = H - M - (150 if q else 40)
    if q:
        dr.line((M, pie_top, W - M, pie_top), fill=LIMA, width=4)
        texto(dr, q, F_SEMI, M, pie_top + 22, cw, 84, 36, 24, p.fg)
    if fuente:
        ff = font(F_REG, 24)
        ft = "Fuente: " + fuente
        dr.text((W - M - dr.textlength(ft, font=ff), H - M + 10), ft, font=ff, fill=p.sub)

    ESTILOS[estilo](dr, d, p, y, pie_top - 40)
    img.save(out, "PNG", optimize=True)
    print(out)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--buscar":
        q = sys.argv[2].lower()
        print(" ".join(sorted(k for k in ICON_MAP if q in k)[:120]) or "sin resultados (los nombres están en inglés)")
    else:
        main(sys.argv[1], sys.argv[2])
