# -*- coding: utf-8 -*-
"""
Monitor FDM - Previsione modi e creazione STL
Fase 1: solo interfaccia grafica (GUI), tema nero / oro / argento.

Struttura della finestra (dallo schizzo):
  - colonna sinistra : anteprima 3D della cassa + parametri geometrici e di stampa
  - colonna destra   : materiale, crossover, grafico in frequenza, risultati

Per ora vengono calcolati solo il volume interno e l'anteprima 3D.
I modi naturali dei pannelli e l'export STL arrivano nelle fasi successive:
le funzioni che li riguardano sono già predisposte (vedi "PUNTI DI AGGANCIO").

Dipendenze: numpy, matplotlib (tkinter è incluso in Python per Windows).
"""

import json
import logging
import os
import re
import subprocess
import sys
from pathlib import Path
import tkinter as tk
import tkinter.font as tkfont
from tkinter import filedialog

import numpy as np
import matplotlib
matplotlib.use("TkAgg")
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.ticker import FixedLocator, FuncFormatter, NullLocator
from matplotlib.patches import FancyBboxPatch
from matplotlib.path import Path as PercorsoMpl
from mpl_toolkits.mplot3d import proj3d
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
from PIL import Image, ImageDraw, ImageFont, ImageTk

logging.getLogger("matplotlib.font_manager").setLevel(logging.ERROR)


# ----------------------------------------------------------------------------
# TEMA (colori e caratteri) - tutto lo stile si cambia da qui
# ----------------------------------------------------------------------------
NERO        = "#000000"
NERO_CAMPO  = "#0b0a08"     # sfondo dei campi di testo
ORO         = "#d4af37"     # scritte
ORO_CHIARO  = "#f3dc8c"     # riflesso / evidenziazione
ORO_MEDIO   = "#a8873a"
ORO_SCURO   = "#4a3b17"
ORO_FONDO   = "#2a2210"     # pulsante selezionato
ARGENTO     = "#e6e8eb"     # numeri
ARGENTO_SC  = "#9aa0a6"
GRIGIO_DIS  = "#4d4532"     # elementi disattivati
ROSSO_ERR   = "#e0705c"

# sfumatura dei bordi: dall'esterno (scuro) al filo centrale chiaro e ritorno
SFUMATURA_BORDO = ["#120e05", "#3a2e12", "#7d6528", "#c9a54e", "#f3dc8c", "#c9a54e", "#5e4b1e"]

COLORI_MODI = {"Laterali": "#ff8a65", "Sopra/Sotto": "#64b5f6", "Fronte/Retro": "#81c784"}

FONT_TITOLI = ["Cinzel", "Trajan Pro", "Palatino Linotype", "Book Antiqua", "Georgia", "Cardo", "DejaVu Serif"]
FONT_TESTO = ["Courier New", "Nimbus Mono PS", "Liberation Mono", "DejaVu Sans Mono"]   # scritte in minuscolo, macchina da scrivere
FONT_NUMERI = ["Segoe UI", "Bahnschrift", "Fira Sans", "DejaVu Sans"]

TESTO_SEL = ORO_CHIARO       # scritta sui pulsanti selezionati
FONT_SANS = ["Segoe UI", "Bahnschrift", "Fira Sans", "DejaVu Sans"]

# Due temi per tutta l'interfaccia. "Orokin": nero e oro (quello di sempre).
# "Olografico": blu notte, cassa di vetro luminosa, scritte chiare senza grazie,
# fili d'oro con angoli decorati. Il tema si sceglie con la scritta in basso a
# sinistra della vista 3D (Bianco → Nero → Olografico) e l'app si ridisegna.
TEMI = {
    "Orokin": dict(NERO=NERO, NERO_CAMPO=NERO_CAMPO, ORO=ORO, ORO_CHIARO=ORO_CHIARO, ORO_MEDIO=ORO_MEDIO,
                   ORO_SCURO=ORO_SCURO, ORO_FONDO=ORO_FONDO, ARGENTO=ARGENTO, ARGENTO_SC=ARGENTO_SC,
                   GRIGIO_DIS=GRIGIO_DIS, SFUMATURA_BORDO=SFUMATURA_BORDO, TESTO_SEL=ORO_CHIARO),
    "Olografico": dict(NERO="#070b10", NERO_CAMPO="#0f1d2b", ORO="#e3dfd3", ORO_CHIARO="#ffffff",
                       ORO_MEDIO="#c2a466", ORO_SCURO="#2f4050", ORO_FONDO="#eadfc2",
                       ARGENTO="#f4f7fa", ARGENTO_SC="#8fa0b0", GRIGIO_DIS="#3b4856",
                       SFUMATURA_BORDO=["#070b10", "#14191c", "#3d3524", "#8f7848", "#d9bf80",
                                        "#8f7848", "#2c271c"],
                       TESTO_SEL="#15120c"),
    # scheda ELETTRICA: stesso stile olografico, ma su fondo avorio; l'oro è più
    # scuro e le scritte sono bruno scuro, così si leggono sul chiaro
    "Avorio": dict(NERO="#fefff0", NERO_CAMPO="#f6f2dc", ORO="#3d3220", ORO_CHIARO="#1c1609",
                   ORO_MEDIO="#a8822a", ORO_SCURO="#d8caa0", ORO_FONDO="#e6d39c",
                   ARGENTO="#24201a", ARGENTO_SC="#8a8068", GRIGIO_DIS="#d2c9ae",
                   SFUMATURA_BORDO=["#fefff0", "#f1e7c4", "#d9be72", "#b8912e", "#8c6a1a",
                                    "#b8912e", "#e4d5a2"],
                   TESTO_SEL="#1c1609"),
    # scheda ELETTRICA: blu oltremare scuro, stesse scritte chiare e fili d'oro
    "Oltremare": dict(NERO="#04112b", NERO_CAMPO="#0b1f44", ORO="#e3dfd3", ORO_CHIARO="#ffffff",
                      ORO_MEDIO="#c2a466", ORO_SCURO="#22406e", ORO_FONDO="#eadfc2",
                      ARGENTO="#f4f7fa", ARGENTO_SC="#8fa5c4", GRIGIO_DIS="#2f466e",
                      SFUMATURA_BORDO=["#04112b", "#121a2e", "#3d3524", "#8f7848", "#d9bf80",
                                       "#8f7848", "#2c271c"],
                      TESTO_SEL="#15120c"),
}
# colori scritti in chiaro nel codice → equivalente sul blu oltremare
MAPPA_OLTREMARE = {
    "#1a160b": "#0c1d3c", "#2e2817": "#1a2d50", "#7d6528": "#8a7446", "#2a2210": "#1c3058",
    "#3a2e12": "#26406a", "#151109": "#0d1f42", "#a8873a": "#b89a5e", "#5e4b1e": "#5b7096",
    "#1d180c": "#0c1c3c", "#3a3220": "#223658", "#15120b": "#081734", "#14110a": "#081734",
    "#5c4a1a": "#8a7446", "#2b2418": "#12244a", "#3d2f0c": "#0d1f40", "#2a2418": "#10224a",
    "#1c1f22": "#0e1a34", "#f4f1e8": "#eaf2ff", "#ffffff": "#eaf2ff",
    "#3b3424": "#4a4532", "#54482d": "#665a38", "#6b5a36": "#857047",   # arabeschi d'oro sul blu
}
# colori scritti in chiaro nel codice → loro equivalente sul fondo avorio
MAPPA_AVORIO = {
    "#1a160b": "#f3ecd2", "#2e2817": "#e9dfbd", "#7d6528": "#b8912e", "#2a2210": "#eadcb0",
    "#3a2e12": "#e2d4a8", "#151109": "#f4eed6", "#a8873a": "#a8822a", "#5e4b1e": "#c9b27a",
    "#1d180c": "#f3ecd2", "#3a3220": "#e6dcbc", "#15120b": "#f7f2de", "#14110a": "#f7f2de",
    "#5c4a1a": "#b8912e", "#2b2418": "#efe6c8", "#3d2f0c": "#f3ecd2", "#2a2418": "#efe6c8",
    "#1c1f22": "#efe9d4", "#f4f1e8": "#2a2210", "#ffffff": "#1c1609",
    "#c9ad6e": "#a8822a", "#f1dea6": "#7a5a12",                  # ornamenti degli angoli
    "#3b3424": "#e8dcb2", "#54482d": "#dfcf9c", "#6b5a36": "#d6c38a",   # arabeschi
}
# colori scritti direttamente nei widget (tema Orokin) e il loro corrispondente olografico
MAPPA_OLOGRAFICO = {
    "#1a160b": "#0f1924", "#2e2817": "#1e2a36", "#7d6528": "#8a7446", "#2a2210": "#24323f",
    "#3a2e12": "#2e3d4b", "#151109": "#13212e", "#a8873a": "#b89a5e", "#5e4b1e": "#5d6e80",
    "#1d180c": "#0f1c29", "#3a3220": "#26323e", "#15120b": "#0b1622", "#14110a": "#0b1622",
    "#5c4a1a": "#8a7446", "#2b2418": "#16222f", "#3d2f0c": "#10202e", "#2a2418": "#14202b",
    "#1c1f22": "#11181f", "#f4f1e8": "#eaf6ff", "#ffffff": "#eaf6ff",
}
TEMA = "Orokin"


def T(colore):
    """Colore del tema attivo per un colore scritto in chiaro nel codice."""
    if TEMA == "Olografico":
        return MAPPA_OLOGRAFICO.get(colore, colore)
    if TEMA == "Avorio":
        return MAPPA_AVORIO.get(colore, colore)
    if TEMA == "Oltremare":
        return MAPPA_OLTREMARE.get(colore, colore)
    return colore


def holo():
    """Stile olografico (pillole, angoli decorati, arabeschi, titoli a cerchi):
    vale per il tema scuro e per quello avorio della scheda ELETTRICA."""
    return TEMA in ("Olografico", "Avorio", "Oltremare")


_CHIAVI_TEMA = ("NERO", "NERO_CAMPO", "ORO", "ORO_CHIARO", "ORO_MEDIO", "ORO_SCURO", "ORO_FONDO",
                "ARGENTO", "ARGENTO_SC", "GRIGIO_DIS", "SFUMATURA_BORDO", "TESTO_SEL", "TEMA")


class tema:
    """with tema("Oltremare"): ... → per quel blocco i colori globali sono quelli del
    tema indicato, poi tornano quelli di prima."""

    def __init__(self, nome):
        self.nome = nome

    def __enter__(self):
        g = globals()
        self._prima = {k: g[k] for k in _CHIAVI_TEMA}
        if self.nome != g["TEMA"]:
            g.update(TEMI[self.nome])
            g["TEMA"] = self.nome
        return self

    def __exit__(self, *_a):
        globals().update(self._prima)
        return False


def lega_tema(classe):
    """Ogni widget ricorda il tema con cui è nato e ridisegna sempre con quello
    (così sulla scheda avorio i pulsanti restano avorio anche quando cambiano)."""
    for nome, funz in list(vars(classe).items()):
        if not callable(funz) or isinstance(funz, (staticmethod, classmethod, type)):
            continue
        if nome.startswith("__") and nome != "__init__":
            continue

        def avvolta(self, *a, _f=funz, **kw):
            if "_tema" not in self.__dict__:
                self.__dict__["_tema"] = TEMA
            with tema(self.__dict__["_tema"]):
                return _f(self, *a, **kw)
        avvolta.__name__, avvolta.__doc__ = funz.__name__, funz.__doc__
        setattr(classe, nome, avvolta)
    return classe


TESTO_K = 1.5        # fattore di tutti i caratteri (titoli, etichette, numeri, grafici)


def imposta_tema(nome):
    """Cambia i colori globali dell'interfaccia (prima di costruire la finestra)."""
    global TEMA
    TEMA = nome if nome in TEMI else "Orokin"
    globals().update(TEMI[TEMA])
    sans = TEMA in ("Olografico", "Avorio", "Oltremare")
    matplotlib.rcParams.update({
        "font.family": "sans-serif" if sans else "serif",
        "font.serif": FONT_TITOLI,
        "font.sans-serif": FONT_SANS,
        "text.color": globals()["ORO"],
        "axes.labelcolor": globals()["ORO"],
        "xtick.color": globals()["ARGENTO_SC"],
        "ytick.color": globals()["ARGENTO_SC"],
        "font.size": 10 * TESTO_K,
    })


imposta_tema("Olografico")


# ----------------------------------------------------------------------------
# DATI
# ----------------------------------------------------------------------------
# Materiali selezionabili. "stampabile" = False disattiva i campi di infill.
# Le proprietà meccaniche (E, nu, rho) verranno aggiunte nella fase dei modi.
# Proprietà indicative (pezzo pieno): E [GPa], densità [kg/m³], Poisson.
# PA6-CF: E nel piano X-Y dal datasheet Bambu (4430 ± 310 MPa). Gli altri sono
# valori tipici: si possono correggere nei campi E, ρ, ν dell'interfaccia.
MATERIALI = {
    "PETG":    {"stampabile": True,  "E": 2.0,  "rho": 1270, "nu": 0.38},
    "PA6-CF":  {"stampabile": True,  "E": 4.43, "rho": 1090, "nu": 0.38},   # come Bambu_PA6-CF.xml di Ansys
    "PC":      {"stampabile": True,  "E": 2.3,  "rho": 1200, "nu": 0.37},
    "Betulla": {"stampabile": False, "E": 9.0,  "rho": 680,  "nu": 0.30},
}

TIPI_INFILL = ["Grid", "Gyroid", "Celle"]

# Valori iniziali (mm, %, Hz)
DEFAULT = {
    "X": 200.0, "Y": 170.0, "Z": 350.0,   # larghezza, profondità, altezza
    "spessore": 8.0,
    "guscio": 1.2,                          # spessore dei perimetri (pareti piene) di ogni muro
    "infill": 20.0,
    "linea": 0.45,                          # larghezza di linea dell'infill (mm) = spessore costole
    "cella": 30.0,                          # infill "Celle": passo delle costole (mm)
    "raccordo": 5.0,
    "triangoli": 0.0,                       # cateto dei rinforzi angolari triangolari (mm), 0 = niente
    "bracci": 40.0,
    "guida_h": 2.0,                         # guide d'incollaggio: altezza della guida maschio (mm)
    "guida_w": 3.0,                         # larghezza della traccia (mm)
    "guida_d": 2.5,                         # distanza della guida dal bordo esterno (mm)
    "gioco": 0.2,                           # gioco per lato tra maschio e femmina (mm)                         # lunghezza di ogni braccio dall'angolo lungo lo spigolo (mm), 0 = tutto lo spigolo
    "E": 2.0, "rho": 1270.0, "nu": 0.38,    # proprietà del materiale (GPa, kg/m³, -)
    "porta_d": 0.0, "porta_l": 100.0,       # porta reflex: diametro e lunghezza (mm), 0 = cassa chiusa
    "fc1": 400.0,                           # woofer / medio
    "fc2": 3000.0,                          # medio / tweeter
}


# Driver: tipo, centro (x, y, z) in mm, Ø foro, Ø flangia, spessore flangia.
# Valori di partenza indicativi: vanno sostituiti con quelli dei datasheet.
TIPI_DRIVER = ["Tweeter", "Mid", "Woofer"]
MAX_DRIVER = 4
# Driver: centro (x, y, z), Ø foro, Ø flangia, spessore flangia e, se c'è,
# camera chiusa cilindrica coassiale che attraversa la cassa da parte a parte
# (Ø interno e spessore della parete). Valori indicativi: usare i datasheet.
CAMPI_DRIVER = ["x", "y", "z", "foro", "flangia", "sp", "d_camera", "sp_camera", "massa", "baricentro"]
DRIVER_DEFAULT = [
    # SIG180-4: foro 145, Ø 180 mm, ~1,65 kg (peso di spedizione Dayton)
    {"tipo": "Woofer",  "x": 100, "y": 0, "z": 95,  "foro": 145, "flangia": 180, "sp": 6,
     "camera": False, "d_camera": 150, "sp_camera": 3, "massa": 1.65, "baricentro": 45},
    # RS100P-4: foro 77,2, Ø 98 mm, ~0,64 kg (peso di spedizione Dayton)
    {"tipo": "Mid",     "x": 100, "y": 0, "z": 235, "foro": 77.2, "flangia": 98, "sp": 5,
     "camera": True,  "d_camera": 80,  "sp_camera": 3, "massa": 0.64, "baricentro": 30},
    # TD20F-4: foro 38, Ø 65 mm, ~0,09 kg
    {"tipo": "Tweeter", "x": 100, "y": 0, "z": 315, "foro": 38, "flangia": 65, "sp": 4,
     "camera": False, "d_camera": 42,  "sp_camera": 2, "massa": 0.09, "baricentro": 15},
    {"tipo": "Tweeter", "x": 150, "y": 0, "z": 60,  "foro": 38, "flangia": 65, "sp": 4,
     "camera": False, "d_camera": 42,  "sp_camera": 2, "massa": 0.09, "baricentro": 15},
]
N_DRIVER_DEFAULT = 3

# facce della cassa: normale uscente e coordinate (u, v) sul piano della faccia
NORMALI = {"fronte": (0, -1, 0), "retro": (0, 1, 0), "sx": (-1, 0, 0),
           "dx": (1, 0, 0), "sotto": (0, 0, -1), "sopra": (0, 0, 1)}
# per ogni faccia: (asse perpendicolare, asse di u, asse di v)
ASSI_FACCIA = {"fronte": (1, 0, 2), "retro": (1, 0, 2), "sx": (0, 1, 2),
               "dx": (0, 1, 2), "sotto": (2, 0, 1), "sopra": (2, 0, 1)}
NOMI_FACCE = {"fronte": "Pannello fronte", "retro": "Pannello retro", "sx": "Pannello sinistro",
              "dx": "Pannello destro", "sotto": "Pannello sotto", "sopra": "Pannello sopra"}


def valore_driver_default(d, k):
    """Valore iniziale di un campo driver come testo ('1'/'0' per la camera)."""
    if k == "camera":
        return "1" if d[k] else "0"
    if k == "baricentro" and k not in d:
        return "0"
    return d[k] if k == "tipo" else f"{d[k]:g}"


def faccia_driver(X, Y, Z, x, y, z):
    """Faccia più vicina al centro del driver, coordinate (u, v) su di essa,
    misure (U, V) della faccia e distanza del centro dal piano della faccia."""
    distanze = {"sx": abs(x), "dx": abs(X - x), "fronte": abs(y),
                "retro": abs(Y - y), "sotto": abs(z), "sopra": abs(Z - z)}
    f = min(distanze, key=distanze.get)
    if f in ("fronte", "retro"):
        u, v, U, V = x, z, X, Z
    elif f in ("sx", "dx"):
        u, v, U, V = y, z, Y, Z
    else:
        u, v, U, V = x, y, X, Y
    return f, u, v, U, V, distanze[f]


def cartella_configurazioni():
    """Cartella dove si salvano le configurazioni: Documenti\\StudioMonitor FDM\\Configurazioni.
    Sta fuori dalla cartella del programma, così aggiornamenti e git non la toccano."""
    base = Path.home() / "Documents"
    if not base.exists():
        base = Path.home()
    cartella = base / "StudioMonitor FDM" / "Configurazioni"
    cartella.mkdir(parents=True, exist_ok=True)
    return cartella


# ----------------------------------------------------------------------------
# SCALA DELL'INTERFACCIA
# Tutto il layout è disegnato per uno schermo di riferimento (96 dpi). SCALA lo
# ingrandisce o rimpicciolisce in blocco: font (tramite "tk scaling"), grafici
# matplotlib (seguono tk scaling), caselle, pulsanti, margini e spaziature.
# main() sceglie SCALA in modo che l'app riempia lo schermo su cui si apre,
# qualunque sia la risoluzione.
# ----------------------------------------------------------------------------
SCALA = 1.0


def px(v):
    """Misura in pixel del layout di riferimento → pixel veri con la SCALA attuale."""
    return int(round(v * SCALA))


def _scala_pad(v):
    if isinstance(v, (int, float)):
        return px(v)
    if isinstance(v, (tuple, list)) and all(isinstance(x, (int, float)) for x in v):
        return tuple(px(x) for x in v)
    return v


def _installa_scala_spaziature():
    """grid/pack: padx, pady, ipadx, ipady scritti nel codice sono misure di
    riferimento; qui vengono moltiplicati per SCALA, così non serve toccare
    ogni singola chiamata."""
    if getattr(tk, "_spaziature_scalate", False):
        return
    for classe, nome in ((tk.Grid, "grid_configure"), (tk.Pack, "pack_configure")):
        originale = getattr(classe, nome)

        def nuovo(self, cnf={}, _orig=originale, **kw):
            for k in ("padx", "pady", "ipadx", "ipady"):
                if k in kw:
                    kw[k] = _scala_pad(kw[k])
            return _orig(self, cnf, **kw)
        setattr(classe, nome, nuovo)
        setattr(classe, nome.split("_")[0], nuovo)
    tk._spaziature_scalate = True


def area_di_lavoro(x=0, y=0):
    """Area utile (senza barra delle applicazioni) del monitor che contiene il
    punto (x, y), in pixel veri: (larghezza, altezza, dpi). Fuori da Windows: None."""
    if sys.platform != "win32":
        return None
    import ctypes
    from ctypes import wintypes
    try:
        class INFO(ctypes.Structure):
            _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT),
                        ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]
        monitor = ctypes.windll.user32.MonitorFromPoint(wintypes.POINT(int(x), int(y)), 2)
        info = INFO()
        info.cbSize = ctypes.sizeof(INFO)
        ctypes.windll.user32.GetMonitorInfoW(monitor, ctypes.byref(info))
        r = info.rcWork
        dpi = ctypes.c_uint(96)
        try:
            ctypes.windll.shcore.GetDpiForMonitor(monitor, 0, ctypes.byref(dpi), ctypes.byref(ctypes.c_uint()))
        except (AttributeError, OSError):
            pass
        return r.right - r.left, r.bottom - r.top, int(dpi.value) or 96
    except (AttributeError, OSError):
        return None


def attiva_dpi_per_monitor():
    """Windows: imposta come l'app gestisce la scala dello schermo. Va chiamata
    prima di creare la finestra."""
    if sys.platform != "win32":
        return
    import ctypes
    # "system aware": l'app disegna nitida alla scala del monitor principale e,
    # se la sposti su un monitor con un'altra scala, Windows la ingrandisce o
    # rimpicciolisce da solo (senza riavvii; al massimo un filo meno nitida).
    try:
        ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-2))
    except (AttributeError, OSError):
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except (AttributeError, OSError):
            pass


def dpi_finestra(finestra):
    """DPI del monitor su cui sta la finestra (Windows), None altrove."""
    if sys.platform != "win32":
        return None
    import ctypes
    try:
        finestra.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(finestra.winfo_id()) or finestra.winfo_id()
        dpi = ctypes.windll.user32.GetDpiForWindow(hwnd)
        return int(dpi) if dpi else None
    except (AttributeError, OSError, tk.TclError):
        return None


def tasto_mouse_premuto():
    if sys.platform != "win32":
        return False
    import ctypes
    try:
        return bool(ctypes.windll.user32.GetAsyncKeyState(0x01) & 0x8000)
    except (AttributeError, OSError):
        return False


def file_impostazioni():
    return cartella_configurazioni().parent / "impostazioni.json"


def leggi_impostazioni():
    try:
        return json.loads(file_impostazioni().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def scrivi_impostazioni(**valori):
    dati = leggi_impostazioni()
    dati.update(valori)
    try:
        file_impostazioni().write_text(json.dumps(dati, indent=2), encoding="utf-8")
    except OSError:
        pass


def leggi_numero(testo):
    """Converte il testo di un campo in float (accetta anche la virgola)."""
    return float(testo.strip().replace(",", "."))


def primo_font_disponibile(radice, candidati):
    disponibili = set(tkfont.families(radice))
    for nome in candidati:
        if nome in disponibili:
            return nome
    return candidati[-1]


def barra_titolo_scura(finestra):
    """Solo Windows: barra del titolo nera con testo e bordo dorati.
    Windows 11 accetta i colori; Windows 10 applica solo la modalità scura."""
    if sys.platform != "win32":
        return
    try:
        import ctypes
        finestra.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(finestra.winfo_id())
        dwm = ctypes.windll.dwmapi

        def imposta(attributo, valore):
            v = ctypes.c_int(valore)
            dwm.DwmSetWindowAttribute(hwnd, attributo, ctypes.byref(v), ctypes.sizeof(v))

        def bgr(colore):                     # "#RRGGBB" -> 0x00BBGGRR
            r, g, b = int(colore[1:3], 16), int(colore[3:5], 16), int(colore[5:7], 16)
            return (b << 16) | (g << 8) | r

        imposta(20, 1)                       # modalità scura
        imposta(34, bgr(ORO_MEDIO))          # colore bordo finestra
        imposta(35, bgr(NERO))               # colore barra del titolo
        imposta(36, bgr(ORO))                # colore testo del titolo
    except Exception:
        pass


# ----------------------------------------------------------------------------
# WIDGET ARROTONDATI
# Tkinter non disegna angoli arrotondati: i bordi vengono generati come immagini
# (Pillow, già installato con matplotlib), disegnate 4 volte più grandi e poi
# rimpicciolite, così le curve risultano morbide (antialiasing).
# ----------------------------------------------------------------------------
def pil_arrotondata(w, h, raggio, strati, riempimento, sfondo=None, ss=4):
    """Rettangolo arrotondato w*h (immagine Pillow): 'strati' sono i colori del
    bordo dall'esterno verso l'interno (1 px ciascuno), 'riempimento' l'interno."""
    w, h = max(int(w), 2), max(int(h), 2)
    img = Image.new("RGB", (w * ss, h * ss), sfondo or NERO)
    d = ImageDraw.Draw(img)
    for i, colore in enumerate(list(strati) + [riempimento]):
        x0, y0, x1, y1 = i * ss, i * ss, (w - i) * ss - 1, (h - i) * ss - 1
        if x1 - x0 < 2 or y1 - y0 < 2:
            break
        r = max(raggio - i, 1) * ss
        d.rounded_rectangle([x0, y0, x1, y1], radius=r, fill=colore)
    return img.resize((w, h), Image.LANCZOS)


def ornamenti_angoli(img, raggio, ss=4):
    """Angoli decorati (tema Olografico): un arco d'oro più spesso sulla curva
    dell'angolo che prosegue un po' lungo i lati, con due trattini interni."""
    w, h = img.size
    big = img.resize((w * ss, h * ss), Image.LANCZOS)
    d = ImageDraw.Draw(big)
    oro, chiaro = T("#c9ad6e"), T("#f1dea6")
    m = 2 * ss                                     # dentro il filo della cornice
    r = (raggio + 2) * ss
    L = (raggio + 16) * ss                          # quanto prosegue lungo i lati
    s = 3 * ss                                      # spessore
    W, H = w * ss - 1, h * ss - 1
    for (cx, cy, sx, sy, a0) in ((m, m, 1, 1, 180), (W - m, m, -1, 1, 270),
                                 (W - m, H - m, -1, -1, 0), (m, H - m, 1, -1, 90)):
        box = [min(cx, cx + sx * 2 * r), min(cy, cy + sy * 2 * r), max(cx, cx + sx * 2 * r), max(cy, cy + sy * 2 * r)]
        d.arc(box, a0, a0 + 90, fill=chiaro, width=s)
        d.line([(cx, cy + sy * r), (cx, cy + sy * L)], fill=oro, width=s)
        d.line([(cx + sx * r, cy), (cx + sx * L, cy)], fill=oro, width=s)
        # due trattini paralleli ai lati, poco dentro
        k = 7 * ss
        d.line([(cx + sx * k, cy + sy * (r + 2 * ss)), (cx + sx * k, cy + sy * (L - 4 * ss))], fill=oro, width=ss)
        d.line([(cx + sx * (r + 2 * ss), cy + sy * k), (cx + sx * (L - 4 * ss), cy + sy * k)], fill=oro, width=ss)
        # rombo sulla diagonale dell'angolo
        q = cx + sx * 9 * ss, cy + sy * 9 * ss
        e = 2 * ss
        d.polygon([(q[0], q[1] - e), (q[0] + e, q[1]), (q[0], q[1] + e), (q[0] - e, q[1])], fill=chiaro)
    img.paste(big.resize((w, h), Image.LANCZOS))


def pil_esagono(w, h, strati, riempimento, ss=4):
    """Pulsante esagonale allungato (punte a destra e a sinistra) con i bordi a
    strati come le cornici, un secondo filo esterno e un rombo su ogni punta."""
    W, H = w * ss, h * ss
    img = Image.new("RGB", (W, H), NERO)
    d = ImageDraw.Draw(img)
    m = 12 * ss                                       # spazio per i rombi sulle punte
    oro, chiaro = "#c9ad6e", "#f1dea6"

    def esagono(i):
        i *= ss
        p = (H / 2) * 0.75
        return [(m + p + i * 0.4, i), (W - m - p - i * 0.4, i), (W - m - i, H / 2),
                (W - m - p - i * 0.4, H - 1 - i), (m + p + i * 0.4, H - 1 - i), (m + i, H / 2)]
    # filo esterno sottile, staccato di poco
    p = (H / 2) * 0.75
    est = [(m + p - 4 * ss, 0), (W - m - p + 4 * ss, 0), (W - m + 4 * ss, H / 2),
           (W - m - p + 4 * ss, H - 1), (m + p - 4 * ss, H - 1), (m - 4 * ss, H / 2)]
    d.line(est + [est[0]], fill=oro, width=ss, joint="curve")
    for i, colore in enumerate(list(strati) + [riempimento]):
        d.polygon(esagono(i + 2), fill=colore)
    for x in (m / 2 - 2 * ss, W - m / 2 + 2 * ss):     # rombi sulle punte
        e = 3 * ss
        d.polygon([(x, H / 2 - e), (x + e, H / 2), (x, H / 2 + e), (x - e, H / 2)], fill=chiaro)
    return img.resize((w, h), Image.LANCZOS)


_CACHE_FILIGRANA = {}


def immagine_filigrana(W, H):
    """Arabeschi dorati dello sfondo (tema Olografico): lunghe curve a S che si
    avvolgono in spirali, molto tenui sul blu notte. Sempre uguali (seme fisso)."""
    if (W, H, TEMA) in _CACHE_FILIGRANA:
        return _CACHE_FILIGRANA[(W, H, TEMA)]
    ss = 2
    img = Image.new("RGB", (W * ss, H * ss), NERO)
    d = ImageDraw.Draw(img)
    rng = np.random.default_rng(11)
    colori = [T("#3b3424"), T("#54482d"), T("#6b5a36")]
    for k in range(9):
        # curva principale: parte da un bordo e ondeggia attraverso la finestra
        x0, y0 = rng.random() * W, rng.random() * H
        ang = rng.random() * 2 * np.pi
        lun = (0.5 + rng.random()) * max(W, H)
        t = np.linspace(0, 1, 260)
        curv = (rng.random() - 0.5) * 6
        th = ang + curv * np.sin(np.pi * t) + 1.2 * np.sin(3 * np.pi * t + rng.random() * 6)
        x = x0 + np.cumsum(np.cos(th)) * lun / len(t)
        y = y0 + np.cumsum(np.sin(th)) * lun / len(t)
        colore = colori[k % len(colori)]
        d.line(list(zip(x * ss, y * ss)), fill=colore, width=int(1.5 * ss), joint="curve")
        # riccioli a spirale lungo la curva
        for j in rng.choice(len(t), 3, replace=False):
            r0 = 10 + rng.random() * 26
            verso = rng.choice([-1, 1])
            a = np.linspace(0, 3.2 * np.pi, 120)
            r = r0 * np.exp(-0.22 * a)
            sx = x[j] + r * np.cos(th[j] + verso * a + np.pi / 2) - r0 * np.cos(th[j] + np.pi / 2)
            sy = y[j] + r * np.sin(th[j] + verso * a + np.pi / 2) - r0 * np.sin(th[j] + np.pi / 2)
            d.line(list(zip(sx * ss, sy * ss)), fill=colore, width=ss, joint="curve")
    img = img.resize((W, H), Image.LANCZOS)
    if len(_CACHE_FILIGRANA) > 4:
        _CACHE_FILIGRANA.clear()
    _CACHE_FILIGRANA[(W, H, TEMA)] = img
    return img


def ornamento_orokin(w, h):
    """Un ornamento unico e simmetrico, tenue: anello con rombo al centro, mezzaluna
    sopra, due fili che scendono ai lati e finiscono in un ricciolo."""
    ss = 3
    img = Image.new("RGB", (w * ss, h * ss), NERO)
    d = ImageDraw.Draw(img)
    tenue, vivo = T("#54482d"), T("#6b5a36")
    cx, cy = w / 2 * ss, h * 0.48 * ss
    R = min(w * 0.30, h * 0.36) * ss
    lw = max(1, int(1.1 * ss))

    def linea(P, col=tenue, lw=lw):
        d.line([tuple(p) for p in P], fill=col, width=lw, joint="curve")

    def rombo(x, y, e, col=vivo):
        d.polygon([(x, y - e), (x + e * 0.6, y), (x, y + e), (x - e * 0.6, y)], fill=col)

    # anello centrale e rombo
    r0 = R * 0.16
    d.ellipse([cx - r0, cy - r0, cx + r0, cy + r0], outline=vivo, width=lw)
    rombo(cx, cy, r0 * 0.55)
    # mezzaluna sopra: due archi concentrici
    for rr, a0, a1 in ((R, 205, 335), (R * 1.07, 228, 312)):
        a = np.radians(np.linspace(a0, a1, 120))
        linea(np.column_stack([cx + rr * np.cos(a), cy + 0.25 * R + rr * np.sin(a)]))
    for a in (205, 335):
        rombo(cx + R * np.cos(np.radians(a)), cy + 0.25 * R + R * np.sin(np.radians(a)), R * 0.035)
    # due fili simmetrici dall'anello, che scendono e finiscono in un ricciolo
    for verso in (-1, 1):
        t = np.linspace(0, 1, 200)
        x = cx + verso * (r0 + t * R * 1.25)
        y = cy + R * 0.55 * np.sin(np.pi * t) ** 2 * t
        linea(np.column_stack([x, y]))
        ang = np.linspace(0, 2.6 * np.pi, 120)
        rr = R * 0.12 * np.exp(-0.25 * ang)
        sx = x[-1] + verso * (rr * np.sin(ang))
        sy = y[-1] - R * 0.12 + rr * np.cos(ang)
        linea(np.column_stack([sx, sy]))
    # filo sottile sotto, con un piccolo rombo
    linea([(cx - R * 0.5, cy + R * 0.42), (cx + R * 0.5, cy + R * 0.42)], lw=max(1, ss))
    rombo(cx, cy + R * 0.42, R * 0.04)
    return img.resize((w, h), Image.LANCZOS)


def sfondo_filigrana(frame, radice):
    """Mette gli arabeschi dietro a un contenitore: un'etichetta con la parte di
    filigrana che cade nella sua posizione, abbassata sotto tutti gli altri widget.
    Si vede negli spazi tra i riquadri, come se la filigrana fosse una sola."""
    etichetta = tk.Label(frame, bd=0, bg=NERO, highlightthickness=0)
    etichetta.place(x=0, y=0, relwidth=1, relheight=1)
    etichetta.lower()
    stato = {"attesa": None, "img": None, "tema": TEMA}

    def aggiorna():
        stato["attesa"] = None
        if not etichetta.winfo_exists():
            return
        w, h = frame.winfo_width(), frame.winfo_height()
        W, H = radice.winfo_width(), radice.winfo_height()
        if w < 2 or h < 2 or W < 2 or H < 2:
            return
        x = frame.winfo_rootx() - radice.winfo_rootx()
        y = frame.winfo_rooty() - radice.winfo_rooty()
        with tema(stato["tema"]):
            tutta = immagine_filigrana(W, H)
        stato["img"] = ImageTk.PhotoImage(tutta.crop((x, y, x + w, y + h)))
        etichetta.configure(image=stato["img"])

    def programma(_e=None):
        if stato["attesa"]:
            frame.after_cancel(stato["attesa"])
        stato["attesa"] = frame.after(120, aggiorna)
    frame.bind("<Configure>", programma, add="+")
    # sulla finestra principale il binding vale per tutti i widget: solo i suoi eventi
    radice.bind("<Configure>", lambda e: programma() if e.widget is radice else None, add="+")
    return etichetta


def immagine_arrotondata(w, h, raggio, strati, riempimento, sfondo=None):
    return ImageTk.PhotoImage(pil_arrotondata(w, h, raggio, strati, riempimento, sfondo))


_CACHE_CERCHI = {}


def immagine_cerchio(diametro, colore, sfondo=None, ss=4):
    sfondo = sfondo or NERO
    """Pallino pieno antialiasato (PhotoImage), con un filo più chiaro sul bordo."""
    chiave = (diametro, colore, sfondo)
    if chiave not in _CACHE_CERCHI:
        n = diametro * ss
        img = Image.new("RGB", (n, n), sfondo)
        d = ImageDraw.Draw(img)
        d.ellipse([0, 0, n - 1, n - 1], fill=ORO_CHIARO)
        d.ellipse([ss, ss, n - 1 - ss, n - 1 - ss], fill=colore)
        _CACHE_CERCHI[chiave] = img.resize((diametro, diametro), Image.LANCZOS)
    return ImageTk.PhotoImage(_CACHE_CERCHI[chiave])


# font per i titoli a lettere cerchiate nere (🅐…🅩, U+1F150…U+1F169): prima i font
# che hanno i glifi veri, poi un sans grassetto per disegnarli a mano se mancano
FONT_CERCHIATI = ["seguisym.ttf", "NotoSansCJK-Bold.ttc", "NotoSansSymbols2-Regular.ttf", "FreeSerif.ttf"]
FONT_SANS_GRASSETTO = ["seguibl.ttf", "segoeuib.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf"]
FONT_SANS_NORMALE = ["segoeui.ttf", "arial.ttf", "DejaVuSans.ttf"]
FONT_TITOLI_PIL = ["bahnschrift.ttf", "seguisb.ttf", "segoeuib.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf"]
_CACHE_FONT_PIL = {}


def font_pil(candidati, px, glifo=None):
    """Primo font TrueType disponibile (cercato tra i font di sistema) che abbia il
    glifo indicato, alla dimensione px. None se nessuno va bene."""
    chiave = (tuple(candidati), px, glifo)
    if chiave in _CACHE_FONT_PIL:
        return _CACHE_FONT_PIL[chiave]
    trovato = None
    for nome in candidati:
        try:
            f = ImageFont.truetype(nome, px)
        except OSError:
            continue
        if glifo is not None:
            m = f.getmask(glifo)
            vuoto = f.getmask("\U0010FFFD")             # glifo "mancante" del font
            if m.getbbox() is None or (m.size == vuoto.size and bytes(m) == bytes(vuoto)):
                continue
        trovato = f
        break
    _CACHE_FONT_PIL[chiave] = trovato
    return trovato


class BarraStato(tk.Canvas):
    """Riga di stato in basso: una barra arrotondata arancio (avviso) o rossa
    (errore) con l'icona ⚠ e il testo bianco; sparisce quando non c'è niente da dire."""

    def __init__(self, genitore, variabile, font, larghezza=820):
        super().__init__(genitore, bg=NERO, highlightthickness=0, bd=0, height=1, width=1)
        self.var, self.font, self.larghezza, self.errore = variabile, font, px(larghezza), False
        self._img = None
        variabile.trace_add("write", lambda *_: self.after_idle(self._ridisegna))

    def config(self, fg=None, **kw):              # compatibile con il vecchio Label
        if fg is not None:
            self.errore = fg == ROSSO_ERR
            self.after_idle(self._ridisegna)
        if kw:
            super().configure(**kw)

    def _ridisegna(self):
        if not self.winfo_exists():
            return
        self.delete("all")
        testo = self.var.get().strip()
        if not testo:
            super().configure(width=1, height=1)
            return
        f = tkfont.Font(root=self, font=self.font)
        id_t = self.create_text(0, 0, text=testo, font=self.font, anchor="nw", width=self.larghezza - px(60))
        x0, y0, x1, y1 = self.bbox(id_t)
        self.delete(id_t)
        w, h = min(self.larghezza, x1 - x0 + px(64)), max(y1 - y0, f.metrics("linespace")) + px(14)
        fondo = "#d9472b" if self.errore else "#e0662c"
        self._img = immagine_arrotondata(w, h, px(9), [T("#7a2a14"), "#f08a5a"], fondo)
        super().configure(width=w, height=h)
        self.create_image(0, 0, image=self._img, anchor="nw")
        self.create_text(px(22), h / 2, text="⚠", font=(self.font[0], self.font[1] + 3, "bold"), fill="#ffffff")
        self.create_text(px(42), h / 2, text=testo, font=self.font, fill="#ffffff", anchor="w",
                         width=self.larghezza - px(60))


class TitoloCerchi(tk.Canvas):
    """Titolo in lettere cerchiate nere, come 🅜🅞🅝🅘🅣🅞🅡: pallino dorato pieno con la
    lettera "scavata" (nera). Usa i glifi Unicode veri se un font di sistema li ha
    (su Windows Segoe UI Symbol), altrimenti li disegna uguali a mano. Tutto è
    disegnato in un'unica immagine ai pixel reali dello schermo (scala di Windows
    inclusa), con ogni lettera centrata sul suo pallino. '\n' va a capo."""

    def __init__(self, genitore, testo, _font=None, diametro=22, colore=None):
        colore = colore or ORO
        super().__init__(genitore, bg=NERO, highlightthickness=0, bd=0)
        scala = SCALA
        D = int(round(diametro * scala))
        passo, spazio, interlinea = D + max(2, round(2 * scala)), int(D * 0.5), D + round(4 * scala)
        sans = font_pil(FONT_SANS_GRASSETTO, int(D * 0.74)) or ImageFont.load_default()
        sottile = font_pil(FONT_SANS_NORMALE, int(D * 0.62)) or sans
        simboli = None
        prova = font_pil(FONT_CERCHIATI, 100, "\U0001F15C")
        if prova is not None:                            # dimensione per cui il pallino è alto D
            x0, y0, x1, y1 = prova.getbbox("\U0001F15C")
            simboli = font_pil(FONT_CERCHIATI, max(6, int(round(100 * D / max(y1 - y0, 1)))), "\U0001F15C")

        righe = testo.split("\n")
        if not holo():                    # Orokin: maiuscole piene, spaziate, d'oro
            fnt = font_pil(FONT_TITOLI_PIL, int(round(D * 0.95))) or sans
            traccia = D * 0.14
            larghezze = [sum(fnt.getlength(ch) + traccia for ch in r) - traccia for r in righe]
            asc, disc = fnt.getmetrics()
            img = Image.new("RGB", (max(1, int(max(larghezze)) + 2), len(righe) * (asc + disc)), NERO)
            dis = ImageDraw.Draw(img)
            for i, riga in enumerate(righe):
                x = 0
                for ch in riga:
                    dis.text((x, i * (asc + disc)), ch, font=fnt, fill=colore)
                    x += fnt.getlength(ch) + traccia
            bb = img.getbbox() or (0, 0, img.width, img.height)
            img = img.crop((0, max(0, bb[1] - 1), img.width, min(img.height, bb[3] + 2)))
            self._immagine = ImageTk.PhotoImage(img)
            self.create_image(0, 0, image=self._immagine, anchor="nw")
            self.configure(width=img.width, height=img.height)
            return

        # tasti da macchina da scrivere: più grandi (TESTO_K), disegnati a 3× e poi ridotti
        ss = 3
        D = int(round(diametro * TESTO_K * scala))
        passo, spazio, interlinea = D + max(2, round(2 * scala)), int(D * 0.45), D + round(5 * scala)
        Ds = D * ss
        lettera = font_pil(FONT_SANS_GRASSETTO, int(Ds * 0.56)) or ImageFont.load_default()
        segno = font_pil(FONT_SANS_GRASSETTO, int(Ds * 0.62)) or lettera
        oro = np.array(matplotlib.colors.to_rgb(colore)) * 255

        def tinta(f):
            return tuple(int(v) for v in np.clip(oro * f, 0, 255))

        def largo(ch):
            if "A" <= ch.upper() <= "Z" or "0" <= ch <= "9":
                return passo
            if ch == " ":
                return spazio
            b = segno.getbbox(ch)
            return (b[2] - b[0]) // ss + max(2, round(2 * scala))
        L = max(sum(largo(ch) for ch in r) for r in righe)
        H = len(righe) * interlinea - (interlinea - D) + max(1, round(scala))   # + ombra
        img = Image.new("RGB", (max(L, 1) * ss, max(H, 1) * ss), NERO)
        dis = ImageDraw.Draw(img)

        def tasto(x, cy, ch):
            """Tasto rotondo: ombra sotto, anello metallico dorato, cappello scuro
            leggermente bombato e lettera chiara al centro."""
            r = Ds / 2
            cx = x + r
            om = max(2, Ds // 14)
            dis.ellipse([x + 1, cy - r + om, x + Ds - 1, cy + r + om], fill=(0, 0, 0))          # ombra
            anello = max(3, Ds // 9)
            dis.ellipse([x, cy - r, x + Ds - 1, cy + r - 1], fill=tinta(0.62))                  # anello
            dis.ellipse([x + 2, cy - r + 1, x + Ds - 3, cy + r - 4], fill=tinta(1.0))           # luce in alto
            dis.ellipse([x + anello * 0.55, cy - r + anello * 0.55, x + Ds - 1 - anello * 0.55,
                         cy + r - 1 - anello * 0.55], fill=tinta(0.78))
            ri = r - anello                                                                       # cappello
            for k in range(6):                                                                    # bombatura
                t = k / 5
                c = tuple(int(v) for v in (np.array([14, 16, 20]) * (1 - t) + np.array([38, 40, 46]) * t))
                rr = ri * (1 - 0.13 * t)
                dy = -ri * 0.10 * t
                dis.ellipse([cx - rr, cy + dy - rr, cx + rr, cy + dy + rr], fill=c)
            b = dis.textbbox((0, 0), ch, font=lettera)
            dis.text((cx - (b[0] + b[2]) / 2, cy - (b[1] + b[3]) / 2 + 1), ch, font=lettera,
                     fill=(236, 228, 206))

        for i, riga in enumerate(righe):
            x, cy = 0, (i * interlinea + D / 2) * ss
            for ch in riga:
                if "A" <= ch.upper() <= "Z" or "0" <= ch <= "9":
                    tasto(x * ss, cy, ch.upper())
                elif ch != " ":
                    b = dis.textbbox((0, 0), ch, font=segno)
                    dis.text((x * ss - b[0], cy - (b[1] + b[3]) / 2), ch, font=segno, fill=tinta(1.0))
                x += largo(ch)
        img = img.resize((max(L, 1), max(H, 1)), Image.LANCZOS)
        self._immagine = ImageTk.PhotoImage(img)
        self.create_image(0, 0, image=self._immagine, anchor="nw")
        self.configure(width=img.width, height=img.height)


def immagine_linguetta(w, h, raggio, strati, riempimento):
    """Linguetta stile foglio Excel: lato superiore aperto, angoli in basso arrotondati."""
    extra = raggio + len(strati) + 2
    img = pil_arrotondata(w, h + extra, raggio, strati, riempimento)
    return ImageTk.PhotoImage(img.crop((0, extra, w, h + extra)))


class Cornice(tk.Canvas):
    """Cornice dorata sfumata con angoli arrotondati.
    adatta=False: la cornice si allarga con il layout e il contenuto la riempie.
    adatta=True : la cornice prende la misura del contenuto."""

    def __init__(self, genitore, raggio=16, strati=None, margine=0, adatta=False):
        super().__init__(genitore, bg=NERO, highlightthickness=0, bd=0)
        self.raggio = px(raggio)
        self.strati = strati or SFUMATURA_BORDO
        self.adatta = adatta
        self._img = None
        self._attesa = None
        # distanza del contenuto dal bordo: spessore della sfumatura + parte curva
        self.inset = len(self.strati) + px(int(raggio * 0.35) + margine)
        self.interno = tk.Frame(self, bg=NERO)
        if adatta == "altezza":                  # larga quanto il posto, alta quanto il contenuto
            self.interno.place(x=self.inset, y=self.inset, relwidth=1, width=-2 * self.inset)
            self.interno.bind("<Configure>", self._adatta_misura)
        elif adatta:
            self.interno.place(x=self.inset, y=self.inset)
            self.interno.bind("<Configure>", self._adatta_misura)
        else:
            self.interno.place(x=self.inset, y=self.inset, relwidth=1, relheight=1,
                               width=-2 * self.inset, height=-2 * self.inset)
        self.bind("<Configure>", self._programma)

    def _adatta_misura(self, _e=None):
        if self.adatta == "altezza":
            self.configure(height=self.interno.winfo_reqheight() + 2 * self.inset)
            return
        self.configure(width=self.interno.winfo_reqwidth() + 2 * self.inset,
                       height=self.interno.winfo_reqheight() + 2 * self.inset)

    def _programma(self, _e=None):
        if self._attesa:
            self.after_cancel(self._attesa)
        self._attesa = self.after(30, self._ridisegna)

    def _ridisegna(self):
        self._attesa = None
        w, h = self.winfo_width(), self.winfo_height()
        if w < 4 or h < 4:
            return
        img = pil_arrotondata(w, h, self.raggio, self.strati, NERO)
        if holo():
            ornamenti_angoli(img, self.raggio)
        self._img = ImageTk.PhotoImage(img)
        self.delete("bordo")
        self.create_image(0, 0, image=self._img, anchor="nw", tags="bordo")


class Campo(tk.Canvas):
    """Campo di testo con bordo dorato arrotondato (si illumina quando è attivo)."""

    def __init__(self, genitore, variabile, larghezza, font, raggio=7):
        super().__init__(genitore, bg=NERO, highlightthickness=0, bd=0)
        self.e = tk.Entry(self, textvariable=variabile, width=larghezza, justify="right",
                          font=font, bg=NERO_CAMPO, fg=ARGENTO, insertbackground=ORO_CHIARO,
                          relief="flat", bd=0, highlightthickness=0,
                          disabledbackground=NERO_CAMPO, disabledforeground=GRIGIO_DIS,
                          selectbackground=ORO_SCURO, selectforeground=ARGENTO)
        self.raggio = px(raggio)
        self.w = self.e.winfo_reqwidth() + px(16)
        self.h = self.e.winfo_reqheight() + px(10)
        self.configure(width=self.w, height=self.h)
        self.create_window(self.w / 2, self.h / 2, window=self.e)
        self.fuoco, self.attivo, self._img = False, True, None
        self.e.bind("<FocusIn>", lambda _e: self._imposta_fuoco(True))
        self.e.bind("<FocusOut>", lambda _e: self._imposta_fuoco(False))
        self.bind("<Button-1>", lambda _e: self.e.focus_set())
        self._ridisegna()

    def _imposta_fuoco(self, valore):
        self.fuoco = valore
        self._ridisegna()

    def imposta_attivo(self, attivo):
        self.attivo = attivo
        self.e.config(state="normal" if attivo else "disabled")
        self._ridisegna()

    def _ridisegna(self):
        if not self.attivo:
            strati = [T("#1a160b"), T("#2e2817")]
        elif self.fuoco:
            strati = [T("#7d6528"), ORO_CHIARO]
        else:
            strati = [T("#2a2210"), T("#7d6528")]
        self._img = immagine_arrotondata(self.w, self.h, self.raggio, strati, NERO_CAMPO)
        self.delete("bordo")
        self.create_image(0, 0, image=self._img, anchor="nw", tags="bordo")


class Linguetta(tk.Canvas):
    """Linguetta cliccabile (come i fogli di Excel) che pende sotto un pannello."""

    def __init__(self, genitore, testo, font, selezionata, comando, raggio=7, tasto_destro=None):
        super().__init__(genitore, bg=NERO, highlightthickness=0, bd=0, cursor="hand2")
        misura = tkfont.Font(root=genitore, font=font)
        self.w = misura.measure(testo) + px(26)
        self.h = misura.metrics("linespace") + px(10)
        self.configure(width=self.w, height=self.h)
        self.testo, self.font, self.raggio = testo, font, px(raggio)
        self.selezionata, self.sopra, self._img = selezionata, False, None
        self.bind("<Enter>", lambda _e: self._hover(True))
        self.bind("<Leave>", lambda _e: self._hover(False))
        self.bind("<Button-1>", lambda _e: comando())
        if tasto_destro:
            self.bind("<Button-3>", tasto_destro)
        self._ridisegna()

    def _hover(self, valore):
        self.sopra = valore
        self._ridisegna()

    def _ridisegna(self):
        if self.selezionata:
            strati, fondo, testo = [T("#7d6528"), ORO_CHIARO, T("#a8873a")], ORO_FONDO, TESTO_SEL
        elif self.sopra:
            strati, fondo, testo = [T("#3a2e12"), ORO], T("#151109"), ORO_CHIARO
        else:
            strati, fondo, testo = [T("#2a2210"), ORO_SCURO], NERO, ORO_MEDIO
        self._img = immagine_linguetta(self.w, self.h, self.raggio, strati, fondo)
        self.delete("all")
        self.create_image(0, 0, image=self._img, anchor="nw")
        self.create_text(self.w / 2, self.h / 2 - 1, text=self.testo, font=self.font, fill=testo)


class Spunta(tk.Canvas):
    """Casella di spunta dorata: la variabile vale "1" (spuntata) o "0"."""

    def __init__(self, genitore, testo, variabile, font, lato=17):
        super().__init__(genitore, bg=NERO, highlightthickness=0, bd=0, cursor="hand2")
        misura = tkfont.Font(root=genitore, font=font)
        lato = px(lato)
        self.lato, self.testo, self.font, self.var = lato, testo, font, variabile
        self.w = lato + px(8) + misura.measure(testo)
        self.h = max(lato, misura.metrics("linespace")) + px(4)
        self.configure(width=self.w, height=self.h)
        self.sopra, self._img = False, None
        self.bind("<Button-1>", lambda _e: self.var.set("0" if self.var.get() == "1" else "1"))
        self.bind("<Enter>", lambda _e: self._hover(True))
        self.bind("<Leave>", lambda _e: self._hover(False))
        self._traccia = variabile.trace_add("write", lambda *_: self._ridisegna())
        self.bind("<Destroy>", lambda _e: self._stacca())
        self._ridisegna()

    def _stacca(self):
        try:
            self.var.trace_remove("write", self._traccia)
        except tk.TclError:
            pass

    def _hover(self, valore):
        self.sopra = valore
        self._ridisegna()

    def _ridisegna(self):
        if not self.winfo_exists():
            return
        attiva = self.var.get() == "1"
        strati = [T("#5e4b1e"), ORO_CHIARO if (attiva or self.sopra) else ORO_MEDIO]
        self._img = immagine_arrotondata(self.lato, self.lato, px(4), strati, ORO_FONDO if attiva else NERO)
        self.delete("all")
        y = self.h / 2
        y0 = round(y - self.lato / 2)
        self.create_image(0, y0, image=self._img, anchor="nw")
        if attiva:                                 # segno di spunta disegnato, centrato nella casella
            L = self.lato
            self.create_line(0.26 * L, y0 + 0.53 * L, 0.43 * L, y0 + 0.70 * L, 0.75 * L, y0 + 0.32 * L,
                             fill=TESTO_SEL, width=max(2, round(L * 0.13)), capstyle="round", joinstyle="round")
        self.create_text(self.lato + px(8), y, text=self.testo, anchor="w", font=self.font,
                         fill=ORO_CHIARO if self.sopra else ORO)


class Pulsante(tk.Canvas):
    """Pulsante arrotondato. Con 'variabile' e 'valore' funziona da selettore
    esclusivo (come un radiobutton); con 'comando' è un pulsante normale."""

    def __init__(self, genitore, testo, font, larghezza_min=0, variabile=None, valore=None,
                 comando=None, stato="normal", raggio=8, forma="pillola"):
        super().__init__(genitore, bg=NERO, highlightthickness=0, bd=0, cursor="hand2")
        misura = tkfont.Font(root=genitore, font=font)
        self.larghezza_min = px(larghezza_min)
        # forma "esagono" (solo nel tema Olografico): pulsante importante con punte decorate
        self.esagono = forma == "esagono" and holo()
        self.w = max(self.larghezza_min, misura.measure(testo) + px(74 if self.esagono else 30))
        self.h = misura.metrics("linespace") + px(18 if self.esagono else 14)
        self.configure(width=self.w, height=self.h)
        self.testo, self.font, self.raggio = testo, font, px(raggio)
        self.variabile, self.valore, self.comando = variabile, valore, comando
        self.stato, self.sopra, self._img = stato, False, None
        self.bind("<Enter>", lambda _e: self._hover(True))
        self.bind("<Leave>", lambda _e: self._hover(False))
        self.bind("<Button-1>", self._clic)
        if variabile is not None:
            traccia = variabile.trace_add("write", lambda *_: self.winfo_exists() and self._ridisegna())
            self.bind("<Destroy>", lambda _e: self._stacca(variabile, traccia))
        self._ridisegna()

    @staticmethod
    def _stacca(variabile, traccia):
        try:
            variabile.trace_remove("write", traccia)
        except tk.TclError:
            pass

    def imposta_testo(self, testo):
        self.testo = testo
        misura = tkfont.Font(root=self, font=self.font)
        self.w = max(self.larghezza_min, misura.measure(testo) + px(30))
        self.configure(width=self.w)
        self._ridisegna()

    def config_stato(self, stato):
        self.stato = stato
        self.configure(cursor="hand2" if stato == "normal" else "arrow")
        self._ridisegna()

    def _hover(self, valore):
        self.sopra = valore
        self._ridisegna()

    def _clic(self, _e):
        if self.stato != "normal":
            return
        if self.variabile is not None:
            self.variabile.set(self.valore)
        if self.comando:
            self.comando()

    def _ridisegna(self):
        selezionato = self.variabile is not None and self.variabile.get() == self.valore
        if self.stato != "normal":
            strati, fondo, testo = [T("#1a160b"), T("#3a3220")], NERO, GRIGIO_DIS
        elif selezionato:
            strati, fondo, testo = [T("#5e4b1e"), ORO_CHIARO, T("#a8873a")], ORO_FONDO, TESTO_SEL
        elif self.sopra:
            strati, fondo, testo = [T("#5e4b1e"), ORO], T("#151109"), ORO_CHIARO
        else:
            strati, fondo, testo = [T("#3a2e12"), ORO_MEDIO], NERO, ORO
        raggio = self.h // 2 - 1 if holo() else self.raggio      # a pillola
        if self.esagono:
            self._img = ImageTk.PhotoImage(pil_esagono(self.w, self.h, strati, fondo))
        else:
            self._img = immagine_arrotondata(self.w, self.h, raggio, strati, fondo)
        self.delete("all")
        self.create_image(0, 0, image=self._img, anchor="nw")
        self.create_text(self.w / 2, self.h / 2, text=self.testo, font=self.font, fill=testo)


class Dialogo(tk.Toplevel):
    """Finestra di dialogo nel tema nero/oro. Con 'testo_iniziale' mostra anche
    un campo di testo. Dopo la chiusura: .risultato = pulsante premuto (o None),
    .testo = contenuto del campo."""

    def __init__(self, app, titolo, messaggio, pulsanti=("OK",), testo_iniziale=None):
        super().__init__(app)
        self.configure(bg=NERO)
        self.title(titolo)
        self.resizable(False, False)
        self.transient(app)
        self.risultato, self.var = None, tk.StringVar(value=testo_iniziale or "")
        self.testo = self.var.get()

        cornice = Cornice(self, raggio=14, margine=10, adatta=True)
        cornice.pack(padx=10, pady=10)
        f = cornice.interno
        tk.Label(f, text=messaggio, bg=NERO, fg=ORO, font=app.f_etichetta,
                 justify="left", wraplength=px(380)).pack(anchor="w")
        if testo_iniziale is not None:
            campo = Campo(f, self.var, 30, app.f_numero)
            campo.e.config(justify="left")
            campo.pack(anchor="w", pady=(10, 0))
            campo.e.focus_set()
            campo.e.select_range(0, "end")
            campo.e.bind("<Return>", lambda _e: self._chiudi(pulsanti[0]))
        riga = tk.Frame(f, bg=NERO)
        riga.pack(anchor="e", pady=(16, 0))
        for p in pulsanti:
            Pulsante(riga, p, app.f_pulsante, 96, comando=lambda p=p: self._chiudi(p)).pack(side="left", padx=(8, 0))

        self.bind("<Escape>", lambda _e: self._chiudi(None))
        self.protocol("WM_DELETE_WINDOW", lambda: self._chiudi(None))
        self.update_idletasks()
        x = app.winfo_rootx() + (app.winfo_width() - self.winfo_reqwidth()) // 2
        y = app.winfo_rooty() + (app.winfo_height() - self.winfo_reqheight()) // 3
        self.geometry(f"+{max(x, 0)}+{max(y, 0)}")
        barra_titolo_scura(self)
        self.grab_set()
        self.wait_window()

    def _chiudi(self, pulsante):
        self.risultato, self.testo = pulsante, self.var.get()
        self.destroy()


class CuboVista(tk.Canvas):
    """Cubo di navigazione come nei CAD: ruota insieme alla vista; cliccando una
    faccia la vista si allinea a quella faccia (vista 2D), "ISO" torna all'assonometria."""

    # nome: (normale, elevazione, azimut) della vista corrispondente
    FACCE = {
        "FRONTE": ((0, -1, 0), 0, -90),
        "RETRO":  ((0, 1, 0), 0, 90),
        "SX":     ((-1, 0, 0), 0, 180),
        "DX":     ((1, 0, 0), 0, 0),
        "SOPRA":  ((0, 0, 1), 90, -90),
        "SOTTO":  ((0, 0, -1), -90, -90),
    }
    VISTA_ISO = (25, -55)

    def __init__(self, genitore, font, al_clic, lato=118):
        lato = px(lato)
        super().__init__(genitore, width=lato, height=lato + px(22), bg=NERO, highlightthickness=0, bd=0)
        self.font, self.al_clic, self.lato = font, al_clic, lato
        self._vista = self.VISTA_ISO

    def disegna(self, elev, azim):
        self._vista = (elev, azim)
        self.delete("all")
        e, a = np.radians(elev), np.radians(azim)
        cam = np.array([np.cos(e) * np.cos(a), np.cos(e) * np.sin(a), np.sin(e)])
        destra = np.array([-np.sin(a), np.cos(a), 0.0])
        su = np.array([-np.sin(e) * np.cos(a), -np.sin(e) * np.sin(a), np.cos(e)])
        scala, cx, cy = self.lato * 0.27, self.lato / 2, self.lato / 2

        def schermo(p):
            return cx + scala * np.dot(p, destra), cy - scala * np.dot(p, su)

        visibili = []
        for nome, (n, _el, _az) in self.FACCE.items():
            n = np.array(n, dtype=float)
            vis = np.dot(n, cam)
            if vis > 1e-3:
                visibili.append((vis, nome, n))
        for vis, nome, n in sorted(visibili):
            t1 = np.roll(n, 1) if n[2] == 0 else np.array([1.0, 0, 0])
            t2 = np.cross(n, t1)
            angoli = [n + s1 * t1 + s2 * t2 for s1, s2 in [(-1, -1), (1, -1), (1, 1), (-1, 1)]]
            punti = [c for p in angoli for c in schermo(p)]
            self.create_polygon(punti, fill=T("#1d180c"), outline=ORO, width=1,
                                tags=(nome, "p_" + nome))
            if vis > 0.35:
                x, y = schermo(n)
                self.create_text(x, y, text=nome, fill=ORO, font=(self.font[0], round(7 * TESTO_K), "bold"),
                                 tags=(nome, "t_" + nome))
            self.tag_bind(nome, "<Enter>", lambda _e, k=nome: self._evidenzia(k, True))
            self.tag_bind(nome, "<Leave>", lambda _e, k=nome: self._evidenzia(k, False))
            self.tag_bind(nome, "<Button-1>", lambda _e, k=nome: self.al_clic(*self.FACCE[k][1:]))

        # pulsante per tornare alla vista assonometrica
        self.create_text(cx, self.lato + px(10), text="⌂ ISO", fill=ORO, font=(self.font[0], round(8 * TESTO_K), "bold"), tags="iso")
        self.tag_bind("iso", "<Enter>", lambda _e: self.itemconfigure("iso", fill=ORO_CHIARO))
        self.tag_bind("iso", "<Leave>", lambda _e: self.itemconfigure("iso", fill=ORO))
        self.tag_bind("iso", "<Button-1>", lambda _e: self.al_clic(*self.VISTA_ISO))
        self.configure(cursor="hand2")

    def _evidenzia(self, nome, acceso):
        self.itemconfigure("p_" + nome, fill=T("#3a2e12") if acceso else T("#1d180c"))
        self.itemconfigure("t_" + nome, fill=ORO_CHIARO if acceso else ORO)


def colore_sfera(x, y):
    """Colore della sfera nel punto (x, y) del disco unitario.
    - anello esterno (r > 0,86): scala di grigi, dal bianco al nero girando;
    - dentro: la tinta gira attorno al centro; dal centro a metà raggio il colore
      parte dal bianco e si satura, da metà raggio all'anello si scurisce."""
    x, y = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
    r = np.hypot(x, y)
    ang = (np.arctan2(-y, x) / (2 * np.pi)) % 1.0
    k = np.clip(r / 0.86, 0, 1)
    sat = np.clip(k / 0.5, 0, 1)
    val = np.where(k <= 0.5, 1.0, 1.0 - 0.8 * (k - 0.5) / 0.5)
    rgb = matplotlib.colors.hsv_to_rgb(np.stack([ang, sat, val], -1))
    grigio = (1.0 - ang)[..., None] * np.ones(3)
    return np.where((r > 0.86)[..., None], grigio, rgb)


class SferaColori(tk.Canvas):
    """Sfera dei colori: tutte le tinte, chiare e scure, più un anello di grigi
    dal bianco al nero. Clic = colore della cassa (esattamente quello sotto il
    cursore); tasto destro = colore del tema."""

    def __init__(self, genitore, diametro, al_clic):
        super().__init__(genitore, width=diametro + 2, height=diametro + 2, bg=NERO,
                         highlightthickness=0, bd=0, cursor="crosshair")
        self.d, self.al_clic = diametro, al_clic
        ss = 4
        n = diametro * ss
        y, x = (np.mgrid[0:n, 0:n] + 0.5) / n * 2 - 1
        r = np.hypot(x, y)
        rgb = colore_sfera(x, y)
        # solo un riflesso leggero: i colori restano quelli che si scelgono
        rif = np.exp(-((x + 0.35) ** 2 + (y + 0.4) ** 2) / 0.04)[..., None] * 0.22
        rgb = np.clip(rgb + rif, 0, 1)
        sfondo = np.array(matplotlib.colors.to_rgb(NERO))
        img = (np.where((r <= 1)[..., None], rgb, sfondo) * 255).astype(np.uint8)
        pil = Image.fromarray(img).resize((diametro, diametro), Image.LANCZOS)
        self._img = ImageTk.PhotoImage(pil)
        self.create_image(1, 1, image=self._img, anchor="nw")
        self.create_oval(1, 1, diametro, diametro, outline=ORO_MEDIO)
        self.bind("<Button-1>", self._clic)
        self.bind("<B1-Motion>", self._clic)
        self.bind("<Button-3>", lambda _e: self.al_clic(""))

    def _clic(self, e):
        x = (e.x - 1) / self.d * 2 - 1
        y = (e.y - 1) / self.d * 2 - 1
        r = np.hypot(x, y)
        if r > 1.05:
            return
        if r > 1:
            x, y = x / r, y / r
        self.al_clic(matplotlib.colors.to_hex(colore_sfera(x, y)))


class SceltaQuadretti(tk.Canvas):
    """Fila di quadretti (es. gioco 0,1 … 1,0 mm): clic su un quadretto = quel
    valore; si colorano di bianco i quadretti fino a quello scelto."""

    def __init__(self, genitore, variabile, valori, font, lato=13):
        lato = px(lato)
        super().__init__(genitore, width=len(valori) * (lato + 3) + 2, height=lato + 4, bg=NERO,
                         highlightthickness=0, bd=0, cursor="hand2")
        self.var, self.valori, self.lato = variabile, valori, lato
        self._traccia = variabile.trace_add("write", lambda *_: self._ridisegna())
        self.bind("<Destroy>", lambda _e: self._stacca(), add="+")
        self.bind("<Button-1>", self._clic)
        self.bind("<B1-Motion>", self._clic)
        self._ridisegna()

    def _stacca(self):
        try:
            self.var.trace_remove("write", self._traccia)
        except tk.TclError:
            pass

    def _indice(self):
        try:
            v = float(str(self.var.get()).replace(",", "."))
        except ValueError:
            return -1
        return int(np.argmin([abs(v - x) for x in self.valori]))

    def _clic(self, e):
        i = int(min(max((e.x - 1) // (self.lato + 3), 0), len(self.valori) - 1))
        self.var.set(f"{self.valori[i]:g}")

    def _ridisegna(self):
        self.delete("all")
        k = self._indice()
        for i in range(len(self.valori)):
            x = 1 + i * (self.lato + 3)
            pieno = i <= k
            self.create_rectangle(x, 2, x + self.lato, 2 + self.lato, width=1,
                                  outline=ORO_CHIARO if pieno else ORO_SCURO,
                                  fill=T("#f4f1e8") if pieno else NERO_CAMPO)


class CellaValore(tk.Canvas):
    """Casella di sola lettura con il bordo d'oro arrotondato delle cornici: per
    le tabelle di risultati. Si ridisegna da sola quando cambia la variabile."""

    def __init__(self, genitore, variabile, font, larghezza=64, colore=None, grassetto=False):
        f = tkfont.Font(root=genitore, font=font)
        larghezza = px(larghezza * TESTO_K)       # i caratteri sono più grandi: anche la casella
        self.h = f.metrics("linespace") + px(10)
        super().__init__(genitore, width=larghezza, height=self.h, bg=NERO, highlightthickness=0, bd=0)
        self.var, self.font, self.w, self.colore = variabile, font, larghezza, colore
        self.grassetto = grassetto
        # stesso filo d'oro sfumato delle cornici
        self._img = immagine_arrotondata(larghezza, self.h, px(7), SFUMATURA_BORDO[1:6], NERO_CAMPO)
        self._traccia = variabile.trace_add("write", lambda *_: self._ridisegna())
        self.bind("<Destroy>", lambda _e: self._stacca(), add="+")
        self._ridisegna()

    def _stacca(self):
        try:
            self.var.trace_remove("write", self._traccia)
        except tk.TclError:
            pass

    def _ridisegna(self):
        if not self.winfo_exists():
            return
        self.delete("all")
        self.create_image(0, 0, image=self._img, anchor="nw")
        self.create_text(self.w - px(9), self.h / 2, text=self.var.get(), anchor="e", font=self.font,
                         fill=self.colore or (ORO_CHIARO if self.grassetto else ARGENTO))


class SlideOrizzontale(tk.Canvas):
    """Cursore orizzontale a pista dorata: valore intero 0..massimo. Clic,
    trascinamento, rotella e frecce lo spostano di un passo."""

    def __init__(self, genitore, variabile, larghezza, massimo=5, altezza=22):
        larghezza, altezza = px(larghezza), px(altezza)
        super().__init__(genitore, width=larghezza, height=altezza, bg=NERO, highlightthickness=0, bd=0,
                         cursor="hand2")
        self.var, self.massimo, self.w, self.h = variabile, massimo, larghezza, altezza
        self._traccia = variabile.trace_add("write", lambda *_: self._ridisegna())
        self.bind("<Destroy>", lambda _e: self._stacca(), add="+")
        self.bind("<Button-1>", self._da_mouse)
        self.bind("<B1-Motion>", self._da_mouse)
        self.bind("<MouseWheel>", lambda e: self._imposta(self._valore() + (-1 if e.delta > 0 else 1)))
        self.bind("<Button-4>", lambda _e: self._imposta(self._valore() - 1))
        self.bind("<Button-5>", lambda _e: self._imposta(self._valore() + 1))
        self._ridisegna()

    def _stacca(self):
        try:
            self.var.trace_remove("write", self._traccia)
        except tk.TclError:
            pass

    def imposta_massimo(self, massimo):
        if massimo != self.massimo:
            self.massimo = max(1, massimo)
            if self._valore() > self.massimo:
                self.var.set(self.massimo)
            self._ridisegna()

    def _valore(self):
        try:
            return int(self.var.get())
        except (tk.TclError, ValueError):
            return 0

    def _imposta(self, v):
        v = int(min(max(round(v), 0), self.massimo))
        if v != self._valore():
            self.var.set(v)

    def _geometria(self):
        """Pista da x0 a x1 e larghezza del cursore (proporzionale alla parte visibile)."""
        largo = max((self.w - 4) * 5 / (self.massimo + 5), px(24))
        return 2, self.w - 2, largo

    def _da_mouse(self, e):
        x0, x1, largo = self._geometria()
        frazione = (e.x - x0 - largo / 2) / max(x1 - x0 - largo, 1)
        self._imposta(frazione * self.massimo)

    def _ridisegna(self):
        self.delete("all")
        x0, x1, largo = self._geometria()
        ym = self.h / 2
        self.create_line(x0, ym, x1, ym, fill=ORO_SCURO, width=max(1, px(3)), capstyle="round")
        for k in range(self.massimo + 1):           # una tacca per ogni posizione
            xk = x0 + largo / 2 + k * (x1 - x0 - largo) / max(self.massimo, 1)
            self.create_line(xk, ym - px(4), xk, ym + px(4), fill=ORO_SCURO)
        xa = x0 + self._valore() / max(self.massimo, 1) * (x1 - x0 - largo)
        self.create_rectangle(xa, ym - px(6), xa + largo, ym + px(6), outline=ORO_CHIARO, width=1,
                              fill=T("#f4f1e8"))
        self.create_text(xa + largo / 2, ym, text="◂ ▸", fill=NERO, font=("TkDefaultFont", 7))


class SlideVerticale(tk.Canvas):
    """Cursore verticale in stile Orokin. Due aspetti:
    "barra":    riempimento dorato dal basso fino al valore (min..max a passi);
    "blocchi":  una pila di blocchetti, quelli fino al valore si colorano di bianco.
    Clic o trascinamento impostano il valore, la rotella lo cambia di un passo."""

    def __init__(self, genitore, titolo, variabile, minimo, massimo, passo, font, font_numero,
                 stile="barra", unita="", larghezza=74, altezza=260):
        larghezza, altezza = px(larghezza), px(altezza)
        super().__init__(genitore, width=larghezza, height=altezza, bg=NERO, highlightthickness=0, bd=0)
        self.titolo, self.var, self.minimo, self.massimo, self.passo = titolo, variabile, minimo, massimo, passo
        self.font, self.font_numero, self.stile, self.unita = font, font_numero, stile, unita
        self._traccia = variabile.trace_add("write", lambda *_: self._ridisegna())
        self.bind("<Destroy>", lambda _e: self._stacca(), add="+")
        self.bind("<Configure>", lambda _e: self._ridisegna())
        self.bind("<Button-1>", self._da_mouse)
        self.bind("<B1-Motion>", self._da_mouse)
        self.bind("<MouseWheel>", lambda e: self._imposta(self._valore() + (self.passo if e.delta > 0 else -self.passo)))
        self.bind("<Button-4>", lambda _e: self._imposta(self._valore() + self.passo))
        self.bind("<Button-5>", lambda _e: self._imposta(self._valore() - self.passo))
        self.configure(cursor="hand2")

    def _stacca(self):
        try:
            self.var.trace_remove("write", self._traccia)
        except tk.TclError:
            pass

    def _valore(self):
        try:
            return int(self.var.get())
        except (tk.TclError, ValueError):
            return self.minimo

    def _imposta(self, v):
        v = int(round((min(max(v, self.minimo), self.massimo) - self.minimo) / self.passo) * self.passo + self.minimo)
        if v != self._valore():
            self.var.set(v)

    def _pista(self):
        """Rettangolo della pista: (x0, y0, x1, y1)."""
        w, h = self.winfo_width(), self.winfo_height()
        return w / 2 - px(11), px(40), w / 2 + px(11), h - px(26)

    def _da_mouse(self, e):
        _x0, y0, _x1, y1 = self._pista()
        frazione = (y1 - e.y) / max(y1 - y0, 1)
        self._imposta(self.minimo + frazione * (self.massimo - self.minimo))

    def _ridisegna(self):
        self.delete("all")
        w = self.winfo_width()
        if w < 10:
            return
        x0, y0, x1, y1 = self._pista()
        self.create_text(w / 2, 2, text=self.titolo, fill=ORO, font=self.font, anchor="n", justify="center")
        v = self._valore()
        if self.stile == "blocchi":
            n = self.massimo - self.minimo
            passo_y = (y1 - y0) / n
            for i in range(n):
                yb = y1 - i * passo_y
                pieno = i < v - self.minimo
                self.create_rectangle(x0, yb - passo_y + 1.5, x1, yb - 1.5, width=1,
                                      outline=ORO_CHIARO if pieno else ORO_SCURO,
                                      fill=T("#f4f1e8") if pieno else NERO_CAMPO)
        else:
            frazione = (v - self.minimo) / (self.massimo - self.minimo)
            yv = y1 - frazione * (y1 - y0)
            self.create_rectangle(x0, y0, x1, y1, outline=ORO_MEDIO, fill=NERO_CAMPO, width=1)
            # tacche ogni 10 %
            for k in range(0, self.massimo - self.minimo + 1, 10):
                yt = y1 - k / (self.massimo - self.minimo) * (y1 - y0)
                self.create_line(x1 + px(2), yt, x1 + px(6), yt, fill=ORO_SCURO)
            if frazione > 0:
                self.create_rectangle(x0 + 2, yv, x1 - 2, y1 - 2, outline="", fill=ORO_MEDIO)
            self.create_rectangle(x0 - px(4), yv - px(3), x1 + px(4), yv + px(3), outline=ORO_CHIARO, fill=ORO, width=1)
        self.create_text(w / 2, y1 + px(6), text=f"{v}{self.unita}", fill=ARGENTO, font=self.font_numero, anchor="n")


# ----------------------------------------------------------------------------
# DISEGNO
# ----------------------------------------------------------------------------
def cerchio_su_faccia(faccia, u, v, r, scostamento, X, Y, Z, n=72):
    """Punti 3D di un cerchio di raggio r centrato in (u, v) sulla faccia,
    spostato verso l'esterno di 'scostamento' (es. lo spessore della flangia)."""
    t = np.linspace(0, 2 * np.pi, n)
    a, b = u + r * np.cos(t), v + r * np.sin(t)
    if faccia == "fronte":
        return np.column_stack([a, np.full(n, -scostamento), b])
    if faccia == "retro":
        return np.column_stack([a, np.full(n, Y + scostamento), b])
    if faccia == "sx":
        return np.column_stack([np.full(n, -scostamento), a, b])
    if faccia == "dx":
        return np.column_stack([np.full(n, X + scostamento), a, b])
    if faccia == "sotto":
        return np.column_stack([a, b, np.full(n, -scostamento)])
    return np.column_stack([a, b, np.full(n, Z + scostamento)])


# ----------------------------------------------------------------------------
# MODELLO GEOMETRICO DELLA CASSA (guscio con pareti spesse, camere, sezioni)
# Le pareti sono il volume tra il parallelepipedo raccordato esterno e quello
# interno (rientrato dello spessore muri). Nascondere un pannello equivale a
# tagliare il guscio con un piano sulla faccia interna di quel pannello; la
# sezione è un altro piano di taglio. Su ogni piano di taglio si disegna la
# "faccia di taglio": guscio pieno (perimetri) e infill, come in un pezzo stampato.
# ----------------------------------------------------------------------------
# colori della cassa: filamento bianco (avorio) o nero
PALETTE = {
    "Bianco": {"esterno": (0.94, 0.91, 0.85), "interno": (0.86, 0.82, 0.74), "camera": (0.85, 0.78, 0.62),
               "rinforzo": (0.90, 0.85, 0.72), "pieno": (0.95, 0.92, 0.84), "infill": (0.78, 0.71, 0.55),
               "vuoto": (0.16, 0.13, 0.08)},
    "Olografico": {"esterno": (0.36, 0.72, 0.95), "interno": (0.22, 0.50, 0.75), "camera": (0.80, 0.66, 0.38),
                   "rinforzo": (0.40, 0.70, 0.92), "pieno": (0.80, 0.92, 0.99), "infill": (0.42, 0.64, 0.82),
                   "vuoto": (0.04, 0.07, 0.11), "alpha": 0.20, "bordo": (0.62, 0.90, 1.0)},
    "Nero":   {"esterno": (0.27, 0.28, 0.30), "interno": (0.22, 0.22, 0.23), "camera": (0.36, 0.34, 0.31),
               "rinforzo": (0.34, 0.34, 0.35), "pieno": (0.34, 0.34, 0.35), "infill": (0.52, 0.51, 0.48),
               "vuoto": (0.06, 0.06, 0.06), "griglia": 0.62},
}
COLORE_TAGLIO_PIENO = np.array(PALETTE["Bianco"]["pieno"])
COLORE_TAGLIO_INFILL = np.array(PALETTE["Bianco"]["infill"])
COLORE_TAGLIO_VUOTO = np.array(PALETTE["Bianco"]["vuoto"])     # celle vuote dell'infill

# piano di taglio che "toglie" un pannello: (asse, coordinata, verso da tenere)
def piano_pannello(faccia, dim, t):
    asse = ASSI_FACCIA[faccia][0]
    if faccia in ("fronte", "sx", "sotto"):
        return (asse, t, 1.0)
    return (asse, dim[asse] - t, -1.0)


def sdf_scatola(P, basso, alto, r):
    """Distanza con segno dal parallelepipedo [basso, alto] con spigoli raccordati r
    (negativa dentro). P: array (..., 3)."""
    C, H = (basso + alto) / 2, (alto - basso) / 2
    q = np.abs(P - C) - (H - r)
    return np.linalg.norm(np.maximum(q, 0), axis=-1) + np.minimum(q.max(axis=-1), 0) - r


def mesh_cassa_raccordata(dim, r, origine=0.0, n_arco=6, passo=22.0):
    """Quadrilateri della superficie di un parallelepipedo dim (spostato di
    'origine') con tutti gli spigoli raccordati di raggio r. Ogni faccia viene
    suddivisa in griglia (fitta vicino ai bordi); ogni punto q viene arrotondato:
    punto più vicino del parallelepipedo ridotto di r, poi r verso q.
    Restituisce quadrilateri, normali uscenti e nome della faccia di ogni quad."""
    dim = np.asarray(dim, dtype=float)
    r = float(np.clip(r, 0, dim.min() / 2 * 0.98))

    def coordinate(L):
        fascia = np.linspace(0, r, n_arco + 1) if r > 0 else np.array([0.0])
        centro = np.linspace(r, L - r, max(2, int((L - 2 * r) / passo) + 1))
        return np.concatenate([fascia[:-1], centro, (L - fascia[::-1])[1:]])

    nomi = {(0, 0): "sx", (0, 1): "dx", (1, 0): "fronte", (1, 1): "retro",
            (2, 0): "sotto", (2, 1): "sopra"}
    quad, etichette = [], []
    for asse in range(3):
        i, j = [q for q in range(3) if q != asse]
        U, V = np.meshgrid(coordinate(dim[i]), coordinate(dim[j]), indexing="ij")
        for k_lato, lato in enumerate((0.0, dim[asse])):
            q = np.zeros(U.shape + (3,))
            q[..., i], q[..., j], q[..., asse] = U, V, lato
            if r > 0:
                interno = np.clip(q, r, dim - r)
                d = q - interno
                p = interno + r * d / np.linalg.norm(d, axis=-1, keepdims=True)
            else:
                p = q
            qd = griglia_in_quad(p)
            quad.append(qd)
            etichette += [nomi[(asse, k_lato)]] * len(qd)
    quad, etichette = np.concatenate(quad), np.array(etichette)

    n = np.cross(quad[:, 2] - quad[:, 0], quad[:, 3] - quad[:, 1])
    lung = np.linalg.norm(n, axis=1)
    validi = lung > 1e-9
    quad, n, etichette = quad[validi], n[validi] / lung[validi, None], etichette[validi]
    verso = np.sign(np.einsum("ij,ij->i", n, quad.mean(axis=1) - dim / 2))
    n *= np.where(verso == 0, 1, verso)[:, None]
    return quad + origine, n, etichette


def griglia_in_quad(P):
    """Griglia di punti (m, k, 3) -> quadrilateri (N, 4, 3)."""
    return np.stack([P[:-1, :-1], P[1:, :-1], P[1:, 1:], P[:-1, 1:]], axis=2).reshape(-1, 4, 3)


def mesh_cilindro(faccia, u, v, R_in, R_out, dim, t, n=40, passo=25.0):
    """Camera chiusa: tubo coassiale al driver tra le facce interne delle due pareti
    opposte (da t a L - t). Restituisce quadrilateri, normali e una nuvola di punti
    della superficie esterna (per la selezione col mouse)."""
    a, iu, iv = ASSI_FACCIA[faccia]
    s0, s1 = t, dim[a] - t
    th = np.linspace(0, 2 * np.pi, n + 1)
    s = np.linspace(s0, s1, max(2, int((s1 - s0) / passo) + 1))

    def punti(R, TH, S):
        P = np.zeros(np.shape(TH) + (3,))
        P[..., iu], P[..., iv], P[..., a] = u + R * np.cos(TH), v + R * np.sin(TH), S
        return P

    TH, S = np.meshgrid(th, s, indexing="ij")
    quad, normali = [], []
    for R, verso in ((R_out, 1.0), (R_in, -1.0)):           # pareti esterna e interna
        q = griglia_in_quad(punti(R, TH, S))
        ang = q[:, :, [iu, iv]].mean(axis=1) - [u, v]
        nn = np.zeros((len(q), 3))
        nn[:, iu], nn[:, iv] = ang[:, 0], ang[:, 1]
        nn /= np.linalg.norm(nn, axis=1, keepdims=True)
        quad.append(q); normali.append(verso * nn)
    RR, TT = np.meshgrid([R_in, R_out], th, indexing="ij")   # corone alle estremità
    for estremo, verso in ((s0, -1.0), (s1, 1.0)):
        P = np.zeros(RR.shape + (3,))
        P[..., iu], P[..., iv], P[..., a] = u + RR * np.cos(TT), v + RR * np.sin(TT), estremo
        q = griglia_in_quad(P)
        nn = np.zeros((len(q), 3)); nn[:, a] = verso
        quad.append(q); normali.append(nn)
    nuvola = punti(R_out, *np.meshgrid(np.linspace(0, 2 * np.pi, 36), s, indexing="ij")).reshape(-1, 3)
    return np.concatenate(quad), np.concatenate(normali), nuvola


def mesh_anello(faccia, u, v, R_in, R_out, s0, s1, n=48):
    """Anello pieno (corona spessa s1 - s0) coassiale al driver: facce e bordo esterno."""
    a, iu, iv = ASSI_FACCIA[faccia]
    th = np.linspace(0, 2 * np.pi, n + 1)
    quad, normali = [], []
    for quota, verso in ((s0, -1.0), (s1, 1.0)):
        RR, TT = np.meshgrid([R_in, R_out], th, indexing="ij")
        P = np.zeros(RR.shape + (3,))
        P[..., iu], P[..., iv], P[..., a] = u + RR * np.cos(TT), v + RR * np.sin(TT), quota
        q = griglia_in_quad(P)
        nn = np.zeros((len(q), 3)); nn[:, a] = verso
        quad.append(q); normali.append(nn)
    TT, SS = np.meshgrid(th, [s0, s1], indexing="ij")
    P = np.zeros(TT.shape + (3,))
    P[..., iu], P[..., iv], P[..., a] = u + R_out * np.cos(TT), v + R_out * np.sin(TT), SS
    q = griglia_in_quad(P)
    ang = (th[:-1] + th[1:]) / 2
    nn = np.zeros((len(q), 3)); nn[:, iu], nn[:, iv] = np.cos(ang), np.sin(ang)
    quad.append(q); normali.append(nn)
    return np.concatenate(quad), np.concatenate(normali)


def rettangolo_faccia(faccia, dim):
    """I 4 vertici della faccia esterna del parallelepipedo."""
    a, iu, iv = ASSI_FACCIA[faccia]
    vert = []
    for cu, cv in ((0, 0), (1, 0), (1, 1), (0, 1)):
        p = np.zeros(3)
        p[a] = dim[a] if faccia in ("retro", "dx", "sopra") else 0.0
        p[iu], p[iv] = cu * dim[iu], cv * dim[iv]
        vert.append(p)
    return np.array(vert)


def rettangolo_piano(asse, c, dim):
    """I 4 vertici del piano asse = c che attraversa tutta la cassa."""
    i, j = [q for q in range(3) if q != asse]
    vert = []
    for ci, cj in ((0, 0), (1, 0), (1, 1), (0, 1)):
        p = np.zeros(3)
        p[asse], p[i], p[j] = c, ci * dim[i], cj * dim[j]
        vert.append(p)
    return np.array(vert)


def taglia_poligoni(quad, colori, piani, eps=1e-6):
    """Tiene solo la parte dei poligoni dal lato giusto di tutti i piani
    (asse, c, verso): verso * (coordinata - c) >= 0. Restituisce lista di
    poligoni (anche non più quadrilateri) e i loro colori."""
    if not piani or len(quad) == 0:
        return list(quad), colori
    s = np.stack([v * (quad[:, :, k] - c) for k, c, v in piani], axis=-1)   # (N, 4, P)
    dentro = (s >= -eps).all(axis=(1, 2))
    fuori = (s < -eps).all(axis=1).any(axis=1)
    poligoni = [q for q in quad[dentro]]
    tenuti = [colori[dentro]]
    da_tagliare = np.flatnonzero(~dentro & ~fuori)
    extra_col = []
    for idx in da_tagliare:
        poli = quad[idx]
        for k, c, v in piani:
            nuovo = []
            for m in range(len(poli)):
                P, Q = poli[m], poli[(m + 1) % len(poli)]
                sp, sq = v * (P[k] - c), v * (Q[k] - c)
                if sp >= 0:
                    nuovo.append(P)
                if (sp >= 0) != (sq >= 0):
                    nuovo.append(P + sp / (sp - sq) * (Q - P))
            if len(nuovo) < 3:
                poli = None
                break
            poli = np.array(nuovo)
        if poli is not None:
            poligoni.append(poli)
            extra_col.append(colori[idx])
    if extra_col:
        tenuti.append(np.array(extra_col))
    return poligoni, np.concatenate(tenuti) if tenuti else np.zeros((0, 3))


_GIROIDE = {}


def parametri_giroide(densita, w):
    """Numero d'onda k e soglia tau del giroide (|f| < tau) per avere circa la
    densità richiesta con pareti spesse w (larghezza di linea)."""
    chiave = (round(densita, 3), round(w, 3))
    if chiave not in _GIROIDE:
        rng = np.random.default_rng(0)
        P = rng.uniform(0, 2 * np.pi, (60000, 3))
        x, y, z = P.T
        f = np.sin(x) * np.cos(y) + np.sin(y) * np.cos(z) + np.sin(z) * np.cos(x)
        tau = float(np.quantile(np.abs(f), densita))
        gx = np.cos(x) * np.cos(y) - np.sin(z) * np.sin(x)
        gy = -np.sin(x) * np.sin(y) + np.cos(y) * np.cos(z)
        gz = -np.sin(y) * np.sin(z) + np.cos(z) * np.cos(x)
        G = np.sqrt(gx ** 2 + gy ** 2 + gz ** 2)[np.abs(f) < 0.05].mean()
        k = min(2 * tau / (w * G), np.pi / w)
        _GIROIDE[chiave] = (k, tau)
    return _GIROIDE[chiave]


def materiale_infill(P, tipo, densita, w):
    """True dove c'è materiale dell'infill. P sono coordinate locali del pannello
    (u, v nel piano, n nello spessore): il Grid ha pareti perpendicolari al pannello
    a ±45° nel suo piano, il Gyroid è il giroide nelle stesse coordinate."""
    if densita <= 0:
        return np.zeros(P.shape[:-1], dtype=bool)
    if densita >= 0.98:
        return np.ones(P.shape[:-1], dtype=bool)
    x, y, z = P[..., 0], P[..., 1], P[..., 2]
    if tipo == "Gyroid":
        k, tau = parametri_giroide(densita, w)
        f = (np.sin(k * x) * np.cos(k * y) + np.sin(k * y) * np.cos(k * z)
             + np.sin(k * z) * np.cos(k * x))
        return np.abs(f) < tau
    # Grid: due famiglie di pareti verticali a ±45°, passo s tale che 2w/s - (w/s)² = densità
    s = w / (1 - np.sqrt(1 - densita))
    a, b = (x + y) / np.sqrt(2), (x - y) / np.sqrt(2)
    return (np.abs(a - s * np.round(a / s)) < w / 2) | (np.abs(b - s * np.round(b / s)) < w / 2)


def rettangoli_da_maschera(M, h, asse, c, ia, ib):
    """Maschera 2D (righe = asse ib, colonne = asse ia) -> rettangoli 3D sul piano
    asse = c. Ogni riga diventa una serie di segmenti, poi i segmenti uguali in
    righe consecutive vengono fusi in un unico rettangolo."""
    nb, na = M.shape
    if not M.any():
        return np.zeros((0, 4, 3))
    pad = np.zeros((nb, na + 2), dtype=np.int8)
    pad[:, 1:-1] = M
    d = np.diff(pad, axis=1)
    rs, cs = np.nonzero(d == 1)
    _re, ce = np.nonzero(d == -1)
    ordine = np.lexsort((rs, ce, cs))
    rs, cs, ce = rs[ordine], cs[ordine], ce[ordine]
    nuovo = np.ones(len(rs), dtype=bool)
    nuovo[1:] = (cs[1:] != cs[:-1]) | (ce[1:] != ce[:-1]) | (rs[1:] != rs[:-1] + 1)
    inizi = np.flatnonzero(nuovo)
    fini = np.append(inizi[1:], len(rs)) - 1
    a0, a1 = cs[inizi] * h, ce[inizi] * h
    b0, b1 = rs[inizi] * h, (rs[fini] + 1) * h
    R = np.zeros((len(inizi), 4, 3))
    R[:, :, asse] = c
    for m, (aa, bb) in enumerate(((a0, b0), (a1, b0), (a1, b1), (a0, b1))):
        R[:, m, ia], R[:, m, ib] = aa, bb
    return R


_CACHE_TAGLI = {}
ARIA, PIENO, INFILL, VUOTO = 0, 1, 2, 3       # classi di un punto del materiale


def coordinate_pannello(geo, P):
    """Coordinate locali di ogni punto nel pannello a cui appartiene: (u, v) nel
    piano del pannello, n nello spessore (0 sulla faccia esterna). Così l'infill
    è identico su tutti i pannelli, come se ognuno fosse stampato steso.
    Restituisce (array (M, 3) con u, v, n; indice del pannello)."""
    dim = geo["dim"]
    facce = list(NORMALI)
    prof = np.stack([P[:, ASSI_FACCIA[f][0]] if f in ("fronte", "sx", "sotto")
                     else dim[ASSI_FACCIA[f][0]] - P[:, ASSI_FACCIA[f][0]] for f in facce], axis=1)
    pannello = prof.argmin(axis=1)                 # a quale pannello appartiene il punto
    locali = np.zeros_like(P)
    for j, f in enumerate(facce):
        sel = pannello == j
        _a, iu, iv = ASSI_FACCIA[f]
        locali[sel, 0], locali[sel, 1], locali[sel, 2] = P[sel, iu], P[sel, iv], prof[sel, j]
    return locali, pannello


def celle_locali(locali, faccia, dim, t, w, s):
    """Infill "Celle" di un pannello: nucleo vuoto diviso in celle quadrate da
    costole perpendicolari al pannello, spesse w. Le costole sono distribuite in
    modo uniforme tra le facce interne delle pareti adiacenti (passo il più vicino
    possibile a s). locali: coordinate (u, v, n) del pannello."""
    _a, iu, iv = ASSI_FACCIA[faccia]
    materiale = np.zeros(len(locali), dtype=bool)
    for col, q in ((0, iu), (1, iv)):              # costole nelle due direzioni del pannello
        campata = dim[q] - 2 * t
        passo = campata / max(1, round(campata / s))
        coord = locali[:, col] - t
        materiale |= np.abs(coord - passo * np.round(coord / passo)) < w / 2
    return materiale


def parametri_pannello(geo, faccia):
    """Guscio e infill di un pannello: quelli 'custom' se impostati, altrimenti quelli della cassa."""
    return geo.get("pannelli", {}).get(faccia) or {
        "guscio": geo["guscio"], "tipo": geo["tipo_infill"], "infill": geo["infill"],
        "linea": geo["linea"], "cella": geo["cella"]}


def foro_rinforzo(rf, dim, t):
    """Foro centrale del rinforzo: centro (2), semi-lati (2) e raggio degli angoli,
    negli assi del piano del rinforzo. 'foro' è in % della sezione interna."""
    ia, ib = [q for q in range(3) if q != rf["k"]]
    centro = np.array([dim[ia] / 2, dim[ib] / 2])
    semi = (np.array([dim[ia], dim[ib]]) - 2 * t) / 2 * rf["foro"] / 100
    raggio = 0.15 * semi.min()
    return ia, ib, centro, semi, raggio


def sdf_rettangolo(Q, semi, raggio):
    """Distanza con segno da un rettangolo centrato nell'origine con angoli raccordati."""
    q = np.abs(Q) - (semi - raggio)
    return np.linalg.norm(np.maximum(q, 0), axis=-1) + np.minimum(q.max(axis=-1), 0) - raggio


def mesh_rinforzo(rf, dim, t, n_raggi=120):
    """Lastra del rinforzo con il foro centrale: facce sopra/sotto come corona tra
    il bordo esterno (sezione interna della cassa) e il foro, più la parete del foro.
    Costruita con raggi dal centro: entrambi i contorni sono convessi."""
    k = rf["k"]
    ia, ib, centro, semi_f, raggio_f = foro_rinforzo(rf, dim, t)
    semi_e = (np.array([dim[ia], dim[ib]]) - 2 * t) / 2
    th = np.linspace(0, 2 * np.pi, n_raggi + 1)
    d = np.stack([np.cos(th), np.sin(th)], axis=1)
    with np.errstate(divide="ignore"):
        s_est = np.min(np.where(np.abs(d) > 1e-12, semi_e / np.abs(d), np.inf), axis=1)
    if rf["foro"] > 0:                                   # bordo del foro: bisezione lungo ogni raggio
        lo, hi = np.zeros(len(d)), s_est.copy()
        for _ in range(30):
            m = (lo + hi) / 2
            dentro = sdf_rettangolo(d * m[:, None], semi_f, raggio_f) < 0
            lo, hi = np.where(dentro, m, lo), np.where(dentro, hi, m)
        s_for = lo
    else:
        s_for = np.zeros(len(d))
    est, foro = centro + d * s_est[:, None], centro + d * s_for[:, None]

    def punto3d(P2, quota):
        P = np.zeros((len(P2), 3))
        P[:, ia], P[:, ib], P[:, k] = P2[:, 0], P2[:, 1], quota
        return P

    quad, normali = [], []
    z0, z1 = rf["c"] - rf["sp"] / 2, rf["c"] + rf["sp"] / 2
    for quota, verso in ((z0, -1.0), (z1, 1.0)):         # facce della lastra
        E, F = punto3d(est, quota), punto3d(foro, quota)
        q = np.stack([F[:-1], E[:-1], E[1:], F[1:]], axis=1)
        nn = np.zeros((len(q), 3)); nn[:, k] = verso
        quad.append(q); normali.append(nn)
    for contorno, verso in ((foro, -1.0), (est, 1.0)):   # parete del foro e bordo esterno
        A, B = punto3d(contorno, z0), punto3d(contorno, z1)
        q = np.stack([A[:-1], A[1:], B[1:], B[:-1]], axis=1)
        rad = (contorno[:-1] + contorno[1:]) / 2 - centro
        nn = np.zeros((len(q), 3))
        nn[:, ia], nn[:, ib] = rad[:, 0], rad[:, 1]
        nn *= verso / np.maximum(np.linalg.norm(nn, axis=1, keepdims=True), 1e-9)
        quad.append(q); normali.append(nn)
    return np.concatenate(quad), np.concatenate(normali)


def spigoli_interni(dim, t):
    """I 12 spigoli interni della cassa: (asse lungo cui corre, (asse a, lato a), (asse b, lato b)),
    con lato 0 = faccia interna a coordinata t, lato 1 = faccia a coordinata dim - t."""
    spigoli = []
    for asse in range(3):
        a, b = [q for q in range(3) if q != asse]
        for la in (0, 1):
            for lb in (0, 1):
                spigoli.append((asse, (a, la), (b, lb)))
    return spigoli


def tratti_bracci(L_int, bracci):
    """Tratti (inizio, fine) lungo uno spigolo interno lungo L_int coperti dai bracci
    dei rinforzi angolari, misurati dalla faccia interna. bracci = 0: tutto lo spigolo."""
    if bracci <= 0 or 2 * bracci >= L_int:
        return [(0.0, L_int)]
    return [(0.0, bracci), (L_int - bracci, L_int)]


def triangoli_spigoli(P, dim, t, cateto, bracci=0.0):
    """Triangoli di rinforzo lungo gli spigoli interni (sezione triangolare
    rettangola con cateti 'cateto'). Restituisce (maschera dei punti dentro,
    distanza dall'ipotenusa, cioè dalla superficie verso l'interno della cassa)."""
    dentro = np.zeros(P.shape[:-1], dtype=bool)
    d_ipo = np.full(P.shape[:-1], np.inf)
    if cateto <= 0:
        return dentro, d_ipo
    for asse, (a, la), (b, lb) in spigoli_interni(dim, t):
        da = P[..., a] - t if la == 0 else dim[a] - t - P[..., a]
        db = P[..., b] - t if lb == 0 else dim[b] - t - P[..., b]
        s = P[..., asse] - t
        lungo = np.zeros(P.shape[:-1], dtype=bool)
        for q0, q1 in tratti_bracci(dim[asse] - 2 * t, bracci):
            lungo |= (s >= q0) & (s <= q1)
        m = lungo & (da >= 0) & (db >= 0) & (da + db < cateto)
        dentro |= m
        d_ipo = np.where(m, np.minimum(d_ipo, (cateto - da - db) / np.sqrt(2)), d_ipo)
    return dentro, d_ipo


def mesh_triangoli(dim, t, cateto, bracci=0.0):
    """Superfici dei triangoli sugli spigoli interni (l'ipotenusa, la sola faccia a vista)."""
    quad, normali = [], []
    for asse, (a, la), (b, lb) in spigoli_interni(dim, t):
        pa = t if la == 0 else dim[a] - t                    # piano interno della faccia a
        pb = t if lb == 0 else dim[b] - t
        sa, sb = (1 if la == 0 else -1), (1 if lb == 0 else -1)   # verso l'interno della cassa
        s0, s1 = t, dim[asse] - t

        def punto(ca, cb, s):
            P = np.zeros(3)
            P[a], P[b], P[asse] = ca, cb, s
            return P
        n = np.zeros(3); n[a], n[b] = sa, sb
        n /= np.linalg.norm(n)
        # ipotenusa divisa in tratti corti, così l'ordinamento per profondità
        # non la disegna sopra le superfici esterne
        tratti = []
        for b0, b1 in tratti_bracci(s1 - s0, bracci):
            div = np.linspace(s0 + b0, s0 + b1, max(2, int((b1 - b0) / 20.0) + 1))
            tratti += list(zip(div[:-1], div[1:]))
        for q0, q1 in tratti:
            A0, B0 = punto(pa + sa * cateto, pb, q0), punto(pa, pb + sb * cateto, q0)
            A1, B1 = punto(pa + sa * cateto, pb, q1), punto(pa, pb + sb * cateto, q1)
            quad.append([A0, B0, B1, A1]); normali.append(n)
        # le testate cadono sulle facce interne delle pareti perpendicolari: non servono
    return np.array(quad), np.array(normali)


def classifica_punti(geo, P):
    """Per ogni punto P (..., 3) dice cosa c'è nel pezzo stampato:
    ARIA (fuori dalle pareti, fori), PIENO (perimetri/guscio, pareti delle camere),
    INFILL (materiale dell'infill), VUOTO (celle vuote dell'infill)."""
    dim, t, r, g = geo["dim"], geo["t"], geo["r"], geo["guscio"]
    sd_est = sdf_scatola(P, np.zeros(3), dim, r)
    sd_int = sdf_scatola(P, np.full(3, t), dim - t, max(r - t, 0.0))
    parete = (sd_est < 0) & (sd_int > 0)
    # triangoli sugli spigoli interni: fanno parte della parete; la loro superficie
    # verso l'interno è l'ipotenusa (lì ci sono i perimetri del guscio)
    tri, d_ipo = triangoli_spigoli(P, dim, t, geo.get("triangoli", 0.0), geo.get("bracci", 0.0))
    parete |= tri & (sd_int <= 0)
    sd_int = np.where(tri & (sd_int <= 0), d_ipo, sd_int)
    pieno_fori = np.zeros_like(parete)                 # perimetri attorno ai fori dei driver
    concentrico = np.zeros_like(parete)                # zona di infill circolare attorno ai fori
    mat_concentrico = np.zeros_like(parete)
    camere = np.zeros_like(parete)
    tubi = np.zeros_like(parete)                       # volume pieno dei tubi delle camere
    for d in geo["drivers"]:
        a_n, iu, iv = ASSI_FACCIA[d["_faccia"]]
        u, v = d["_uv"]
        rad = np.hypot(P[..., iu] - u, P[..., iv] - v)
        prof = P[..., a_n] if d["_faccia"] in ("fronte", "sx", "sotto") else dim[a_n] - P[..., a_n]
        nella_parete = prof < t + 0.5
        R_foro = d["foro"] / 2
        foro = nella_parete & (rad < R_foro)
        # perimetri attorno al foro: guscio del pannello + perimetri in più; poi, fino
        # al bordo della flangia, infill circolare concentrico con la densità scelta
        prm_f = parametri_pannello(geo, d["_faccia"])
        cfg_f = geo.get("fori_pannelli", {}).get(d["_faccia"], {})
        w_f = prm_f["linea"]
        R_pieno = R_foro + prm_f["guscio"] + cfg_f.get("perimetri", 0) * w_f
        pieno_fori |= parete & nella_parete & (rad < R_pieno)
        dens_f = cfg_f.get("densita", 0) / 100
        if dens_f > 0:
            zona = parete & nella_parete & (rad >= R_pieno) & (rad < d["flangia"] / 2)
            passo_f = w_f / dens_f
            anelli = np.mod(rad - R_pieno, passo_f) < w_f
            concentrico |= zona
            mat_concentrico |= zona & anelli
        parete &= ~foro
        if d.get("camera"):
            R_in = d["d_camera"] / 2
            lungo = (prof >= t) & (prof <= dim[a_n] - t)
            camere |= (rad >= R_in) & (rad <= R_in + d["sp_camera"]) & lungo
            tubi |= (rad <= R_in + d["sp_camera"]) & lungo
    classi = np.full(parete.shape, ARIA, dtype=np.int8)
    if not geo["stampabile"]:                               # legno: parete piena
        classi[parete] = PIENO
    else:
        # ogni punto di parete usa guscio e infill del proprio pannello (custom o
        # della cassa), nelle coordinate locali del pannello
        sub = np.flatnonzero(parete.ravel())
        Pf = P.reshape(-1, 3)[sub]
        locali, pannello = coordinate_pannello(geo, Pf)
        sde, sdi = sd_est.ravel()[sub], sd_int.ravel()[sub]
        pf = pieno_fori.ravel()[sub]
        cz, cm = concentrico.ravel()[sub], mat_concentrico.ravel()[sub]
        valori = np.full(len(sub), VUOTO, dtype=np.int8)
        for j, f in enumerate(NORMALI):
            sel = pannello == j
            if not sel.any():
                continue
            prm = parametri_pannello(geo, f)
            gg = prm["guscio"]
            pieno_j = (-sde[sel] < gg) | (sdi[sel] < gg) | pf[sel]
            nuc = ~pieno_j
            materiale = np.zeros(sel.sum(), dtype=bool)
            loc = locali[sel][nuc]
            if prm["tipo"] == "Celle":
                materiale[nuc] = celle_locali(loc, f, dim, t, prm["linea"], prm["cella"])
            else:
                materiale[nuc] = materiale_infill(loc, prm["tipo"], prm["infill"] / 100, prm["linea"])
            materiale = np.where(cz[sel], cm[sel], materiale)       # infill circolare attorno ai fori
            valori[sel] = np.where(pieno_j, PIENO, np.where(materiale, INFILL, VUOTO))
        classi.reshape(-1)[sub] = valori
    classi[camere] = PIENO

    # pannelli di rinforzo: lastra sul piano scelto che riempie tutta la sezione
    # interna della cassa, con il suo guscio e il suo infill (i tubi delle camere la attraversano)
    cavita = (sd_int < 0) & ~tubi & ~tri
    for rf in geo.get("rinforzi", []):
        k, c, sp, gr = rf["k"], rf["c"], rf["sp"], rf["guscio"]
        n = P[..., k] - (c - sp / 2)                   # coordinata nello spessore del rinforzo
        ia_f, ib_f, centro_f, semi_f, raggio_f = foro_rinforzo(rf, dim, t)
        if rf["foro"] > 0:
            d_foro = sdf_rettangolo(np.stack([P[..., ia_f] - centro_f[0], P[..., ib_f] - centro_f[1]], -1),
                                    semi_f, raggio_f)
        else:
            d_foro = np.full(n.shape, np.inf)
        lastra = cavita & (n >= 0) & (n <= sp) & (classi == ARIA)
        # anello pieno attorno a ogni camera chiusa che attraversa il rinforzo:
        # contiene il tubo anche dove c'è il foro (largo quanto 'anello')
        anello = np.zeros_like(lastra)
        for d in geo["drivers"]:
            if not d.get("camera") or rf["anello"] <= 0:
                continue
            a_n, iu, iv = ASSI_FACCIA[d["_faccia"]]
            u, v = d["_uv"]
            rad = np.hypot(P[..., iu] - u, P[..., iv] - v)
            prof = P[..., a_n] if d["_faccia"] in ("fronte", "sx", "sotto") else dim[a_n] - P[..., a_n]
            R_est = d["d_camera"] / 2 + d["sp_camera"]
            anello |= (rad >= R_est) & (rad < R_est + rf["anello"]) & (prof >= t) & (prof <= dim[a_n] - t)
        anello &= lastra
        classi[anello] = PIENO
        dentro = lastra & ~anello & (d_foro > 0)
        if not dentro.any():
            continue
        if not geo["stampabile"]:
            classi[dentro] = PIENO
            continue
        guscio = dentro & ((n < gr) | (n > sp - gr) | (d_foro < gr))   # perimetri anche attorno al foro
        nucleo = dentro & ~guscio
        ia, ib = [q for q in range(3) if q != k]
        locali = np.stack([P[..., ia][nucleo], P[..., ib][nucleo], n[nucleo]], axis=-1)
        if rf["tipo"] == "Celle":
            materiale = np.zeros(len(locali), dtype=bool)
            for col, q in ((0, ia), (1, ib)):
                campata = dim[q] - 2 * t
                passo = campata / max(1, round(campata / rf["cella"]))
                coord = locali[:, col] - t
                materiale |= np.abs(coord - passo * np.round(coord / passo)) < rf["linea"] / 2
        else:
            materiale = materiale_infill(locali, rf["tipo"], rf["infill"] / 100, rf["linea"])
        valori = np.where(materiale, INFILL, VUOTO).astype(np.int8)
        classi[nucleo] = valori
        classi[guscio] = PIENO
    return classi


def faccia_di_taglio(geo, piano, altri_piani):
    """Rettangoli e classe (PIENO/INFILL/VUOTO) della faccia di taglio sul piano (asse, c, verso):
    perimetri pieni (guscio), infill, pareti delle camere; vuoto dove c'è aria."""
    chiave = (geo["chiave"], tuple(np.round(piano, 2)), tuple(tuple(np.round(p, 2)) for p in altri_piani))
    if chiave in _CACHE_TAGLI:
        return _CACHE_TAGLI[chiave]
    dim, t, r, g = geo["dim"], geo["t"], geo["r"], geo["guscio"]
    asse, c, _verso = piano
    ia, ib = [q for q in range(3) if q != asse]
    La, Lb = dim[ia], dim[ib]
    h = max(0.2, np.sqrt(La * Lb / 1.2e6))                 # risoluzione (mm per cella)
    A = (np.arange(int(np.ceil(La / h))) + 0.5) * h
    B = (np.arange(int(np.ceil(Lb / h))) + 0.5) * h
    P = np.zeros((len(B), len(A), 3))
    P[..., asse], P[..., ia], P[..., ib] = c, A[None, :], B[:, None]

    classi = classifica_punti(geo, P)
    tieni = np.ones(classi.shape, dtype=bool)
    for k2, c2, v2 in altri_piani:
        tieni &= v2 * (P[..., k2] - c2) >= -1e-6
    rett_pieni = rettangoli_da_maschera((classi == PIENO) & tieni, h, asse, c, ia, ib)
    rett_infill = rettangoli_da_maschera((classi == INFILL) & tieni, h, asse, c, ia, ib)
    rett_vuoti = rettangoli_da_maschera((classi == VUOTO) & tieni, h, asse, c, ia, ib)
    rettangoli = np.concatenate([rett_pieni, rett_infill, rett_vuoti])
    colori = np.concatenate([np.full(len(rett_pieni), PIENO), np.full(len(rett_infill), INFILL),
                             np.full(len(rett_vuoti), VUOTO)]).astype(np.int8)   # classe di ogni rettangolo
    if len(_CACHE_TAGLI) > 40:
        _CACHE_TAGLI.clear()
    _CACHE_TAGLI[chiave] = (rettangoli, colori)
    return rettangoli, colori


def semplifica_mesh(P, massimo):
    """Riduce i triangoli raggruppando i vertici su una griglia (vertex
    clustering): ogni gruppo diventa un vertice (la media), i triangoli che
    collassano spariscono. La superficie resta chiusa, senza i buchi che
    lascerebbe il prendere un triangolo ogni k."""
    if len(P) <= massimo:
        return P
    V = P.reshape(-1, 3)
    lato = max(np.ptp(V, axis=0).max(), 1e-9) / 80
    for _giro in range(15):
        _u, inv = np.unique(np.round(V / lato).astype(np.int64), axis=0, return_inverse=True)
        inv = inv.ravel()
        idx = inv.reshape(-1, 3)
        idx = idx[(idx[:, 0] != idx[:, 1]) & (idx[:, 1] != idx[:, 2]) & (idx[:, 0] != idx[:, 2])]
        _k, primo = np.unique(np.sort(idx, axis=1), axis=0, return_index=True)
        idx = idx[np.sort(primo)]
        if len(idx) <= massimo:
            break
        lato *= 1.25
    medie = np.zeros((inv.max() + 1, 3))
    np.add.at(medie, inv, V)
    medie /= np.bincount(inv, minlength=len(medie))[:, None]
    return medie[idx]


_CACHE_STL = {}


def disegna_stl_driver(ax, X, Y, Z, d, tri, cam, massimo=9000):
    """'Driver reali': il modello STL del driver al suo posto sulla cassa, con
    l'asse sulla normale della faccia, il cono verso l'esterno e la flangia
    appoggiata sul pannello (come il disco della flangia nella vista normale)."""
    f, u, v, _U, _V, _dist = faccia_driver(X, Y, Z, d["x"], d["y"], d["z"])
    chiave = (id(tri), len(tri), massimo)            # orientare e semplificare costa: una volta sola
    if chiave not in _CACHE_STL:
        if len(_CACHE_STL) > 6:
            _CACHE_STL.clear()
        _CACHE_STL[chiave] = semplifica_mesh(orienta_driver(tri - tri.reshape(-1, 3).mean(axis=0)), massimo)
    P = _CACHE_STL[chiave]
    # scala automatica: gli STL dei costruttori sono spesso in metri o pollici;
    # si porta il diametro del modello a quello della flangia scritto nella scheda
    diam = max(np.ptp(P[..., 0]), np.ptp(P[..., 1]))
    if diam > 1e-9 and d.get("flangia", 0) > 0:
        P = P * (d["flangia"] / diam)
    zmax = P[..., 2].max()
    cx = (P[..., 0].max() + P[..., 0].min()) / 2
    cy = (P[..., 1].max() + P[..., 1].min()) / 2
    a_n, iu, iv = ASSI_FACCIA[f]
    n = NORMALI[f][a_n]
    piano = 0.0 if n < 0 else (X, Y, Z)[a_n]
    W = np.empty_like(P)
    W[..., iu] = u + (P[..., 0] - cx)
    W[..., iv] = v + (P[..., 1] - cy)
    W[..., a_n] = piano + n * (P[..., 2] - zmax + d["sp"])      # fronte della flangia a +sp dal pannello
    nrm = np.cross(W[:, 1] - W[:, 0], W[:, 2] - W[:, 0])
    nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-12)
    luce = cam + np.array([0.2, -0.3, 0.6])
    luce /= np.linalg.norm(luce)
    lum = 0.3 + 0.7 * np.abs(nrm @ luce)
    base = np.array(matplotlib.colors.to_rgb("#b9a37a"))
    return W, np.clip(base[None, :] * lum[:, None], 0, 1)


def disegna_driver(ax, X, Y, Z, d, numero, cam, stile=None, sezione=None):
    """Flangia, foro/cono e parapolvere (o cupola) di un driver sulla sua faccia.
    stile: None, "hover" o "sel". 'sezione' (asse, c, verso) taglia il driver.
    Restituisce il contorno 3D della flangia, o None se non è visibile."""
    f, u, v, _U, _V, _dist = faccia_driver(X, Y, Z, d["x"], d["y"], d["z"])
    if np.dot(NORMALI[f], cam) <= 1e-3:       # faccia non visibile (o vista di taglio)
        return None
    sp = d["sp"]
    if holo():
        colore_flangia = {"hover": T("#7d6528"), "sel": ORO}.get(stile, T("#2a2210"))
    else:                                          # flangia d'oro piena
        colore_flangia = {"hover": "#e6c76a", "sel": "#f3dc8c"}.get(stile, "#c39a3c")
    piani = [sezione] if sezione else []

    def disco(r, off, fc, ec, lw, z):
        poli, _ = taglia_poligoni(cerchio_su_faccia(f, u, v, r, off, X, Y, Z)[None], np.zeros((1, 3)), piani)
        if poli:
            pc = Poly3DCollection(poli, facecolors=fc, edgecolors=ec, linewidths=lw)
            pc.set_zorder(z)
            ax.add_collection3d(pc)

    def anello(r, off, col, lw, z):
        p = cerchio_su_faccia(f, u, v, r, off, X, Y, Z)
        if sezione:
            k, c, vv = sezione
            p = p.copy()
            p[vv * (p[:, k] - c) < 0] = np.nan
        ax.plot(p[:, 0], p[:, 1], p[:, 2], color=col, linewidth=lw, zorder=z)

    R_fl, R_foro = d["flangia"] / 2, d["foro"] / 2
    if sp > 0:
        anello(R_fl, 0, ORO_SCURO, 0.8, 20)                  # base della flangia
    disco(R_fl, sp, colore_flangia, ORO, 1.3, 21)             # flangia
    if d["tipo"] == "Tweeter":
        disco(R_foro * 0.9, sp + 0.1, T("#15120b"), ORO_MEDIO, 0.9, 22)
        disco(R_foro * 0.5, sp + 0.2, T("#c9a54e"), ORO_CHIARO, 0.9, 23)   # cupola
    else:
        disco(R_foro * 0.92, sp + 0.1, T("#14110a"), ORO_MEDIO, 0.9, 22)    # cono
        anello(R_foro * 0.68, sp + 0.15, T("#5c4a1a") if holo() else "#c39a3c",
               0.8 if holo() else 1.6, 23)
        disco(R_foro * 0.26, sp + 0.2, T("#2b2418"), ORO, 0.9 if holo() else 1.6, 24)  # parapolvere

    # numero del driver accanto alla flangia, per riconoscerlo nelle linguette
    p = cerchio_su_faccia(f, u, v, R_fl * 1.12, sp, X, Y, Z, n=8)[1]
    if not sezione or sezione[2] * (p[sezione[0]] - sezione[1]) >= 0:
        ax.text(p[0], p[1], p[2], str(numero), color=ORO_CHIARO, fontsize=8 * TESTO_K, fontweight="bold",
                zorder=30, ha="center", va="center",
                bbox=dict(boxstyle="circle,pad=0.25", fc=NERO, ec=ORO, lw=1))
    return cerchio_su_faccia(f, u, v, R_fl, sp, X, Y, Z, n=48)


def disegna_cassa(ax, geo, nascosti=frozenset(), evidenziati=None, sezione=None, anteprima=None,
                  limiti=None):
    """Disegna la cassa: guscio con pareti spesse, camere chiuse, driver,
    pannelli nascosti (tagliati), sezione e anteprima tratteggiata del piano.
    geo        : dati geometrici (vedi App._geometria)
    nascosti   : corpi nascosti, es. ("pannello", "fronte"), ("driver", 2), ("camera", 2)
    evidenziati: {corpo: "hover" | "sel"}
    sezione    : (asse, c, verso) piano di sezione attivo, o None
    anteprima  : (asse, c) piano da mostrare tratteggiato, o None
    limiti     : [(x0, x1), (y0, y1), (z0, z1)] per lo zoom, o None (tutta la cassa)
    Restituisce i corpi visibili per la selezione col mouse:
    lista di (corpo, punti 3D, "piano" | "nuvola", nome leggibile)."""
    evidenziati = evidenziati or {}
    dim, t, r = geo["dim"], geo["t"], geo["r"]
    X, Y, Z = dim
    elev, azim = getattr(ax, "elev", 25), getattr(ax, "azim", -55)
    ax.clear()
    ax.computed_zorder = False
    e, a = np.radians(elev), np.radians(azim)
    cam = np.array([np.cos(e) * np.cos(a), np.cos(e) * np.sin(a), np.sin(e)])

    pannelli_nascosti = [f for f in NORMALI if ("pannello", f) in nascosti]
    piani = [piano_pannello(f, dim, t) for f in pannelli_nascosti]
    if sezione:
        piani.append(sezione)

    # superfici: esterna, interna (le pareti hanno spessore) e camere chiuse
    Q, N, C, corpi = [], [], [], []
    tinte = dict(PALETTE[geo.get("colore", "Bianco")])
    if geo.get("colore_cassa"):                    # colore scelto con la sfera dei colori
        rgb = np.array(matplotlib.colors.to_rgb(geo["colore_cassa"]))
        tinte["esterno"], tinte["interno"] = tuple(rgb), tuple(rgb * 0.8)
        if "bordo" in tinte:
            tinte["bordo"] = tuple(rgb + (1 - rgb) * 0.55)
    for quad, norm, etich, colore in (
            (*mesh_cassa_raccordata(dim, r), tinte["esterno"]),
            (*mesh_cassa_raccordata(dim - 2 * t, max(r - t, 0.0), origine=t), tinte["interno"])):
        tieni = ~np.isin(etich, pannelli_nascosti)
        Q.append(quad[tieni]); N.append(norm[tieni])
        C.append(np.tile(colore, (tieni.sum(), 1)))
        corpi += [("pannello", f) for f in etich[tieni]]
    if geo.get("triangoli", 0.0) > 0:                 # triangoli sugli spigoli interni
        q, nn = mesh_triangoli(dim, t, geo["triangoli"], geo.get("bracci", 0.0))
        Q.append(q); N.append(nn); C.append(np.tile(tinte["interno"], (len(q), 1)))
        corpi += [("triangoli", 0)] * len(q)
    selezionabili = [(("pannello", f), rettangolo_faccia(f, dim), "piano", NOMI_FACCE[f])
                     for f in NORMALI if f not in pannelli_nascosti]
    for d in geo["drivers"]:
        corpo = ("camera", d["numero"])
        if d.get("camera") and corpo not in nascosti:
            R_in = d["d_camera"] / 2
            q, nn, nuvola = mesh_cilindro(d["_faccia"], *d["_uv"], R_in, R_in + d["sp_camera"], dim, t)
            Q.append(q); N.append(nn); C.append(np.tile(tinte["camera"], (len(q), 1)))
            corpi += [corpo] * len(q)
            selezionabili.append((corpo, nuvola, "nuvola", f"Camera chiusa {d['numero']}"))
    for rf in geo.get("rinforzi", []):                # pannelli di rinforzo interni
        corpo = ("rinforzo", rf["numero"])
        if corpo in nascosti:
            continue
        q, nn = mesh_rinforzo(rf, dim, t)
        for d in geo["drivers"]:                     # anelli attorno alle camere
            a_n = ASSI_FACCIA[d["_faccia"]][0]
            if d.get("camera") and rf["anello"] > 0 and a_n == rf["k"] and t <= rf["c"] <= dim[a_n] - t:
                R_est = d["d_camera"] / 2 + d["sp_camera"]
                qa, na = mesh_anello(d["_faccia"], *d["_uv"], R_est, R_est + rf["anello"],
                                     rf["c"] - rf["sp"] / 2, rf["c"] + rf["sp"] / 2)
                q, nn = np.concatenate([q, qa]), np.concatenate([nn, na])
        Q.append(q); N.append(nn); C.append(np.tile(tinte["rinforzo"], (len(q), 1)))
        corpi += [corpo] * len(q)
        faccia = rettangolo_piano(rf["k"], rf["c"] + np.sign(cam[rf["k"]] or 1) * rf["sp"] / 2, dim)
        ia, ib = [q2 for q2 in range(3) if q2 != rf["k"]]
        faccia[:, ia] = np.clip(faccia[:, ia], t, dim[ia] - t)
        faccia[:, ib] = np.clip(faccia[:, ib], t, dim[ib] - t)
        selezionabili.append((corpo, faccia, "piano", f"Rinforzo: {rf['nome']}"))

    quad, normali, colori = np.concatenate(Q), np.concatenate(N), np.concatenate(C)
    for corpo, stile in evidenziati.items():
        maschera = np.array([cc == corpo for cc in corpi], dtype=bool).reshape(-1)
        if maschera.any():
            colori[maschera] = {"hover": [0.98, 0.86, 0.50], "giallo": [1.0, 0.86, 0.05]}.get(
                stile, [0.83, 0.66, 0.20])
    luce = np.array([-0.35, -0.75, 0.55])
    luce /= np.linalg.norm(luce)
    colori = (0.55 + 0.45 * np.abs(normali @ luce))[:, None] * colori
    poligoni, colori = taglia_poligoni(quad, colori, piani)

    if geo.get("vista_cassa") == "Pieno":           # cassa piena: niente trasparenza
        if tinte.pop("alpha", None) is not None and not geo.get("colore_cassa"):
            # il vetro olografico pieno sarebbe troppo chiaro: blu più profondo
            tinte["esterno"] = tuple(np.array(tinte["esterno"]) * 0.62)
            tinte["interno"] = tuple(np.array(tinte["interno"]) * 0.62)
    if poligoni and "alpha" in tinte:              # vetro olografico: facce trasparenti
        rgba = np.column_stack([np.clip(colori, 0, 1), np.full(len(colori), tinte["alpha"])])
        pc = Poly3DCollection(poligoni, facecolors=rgba, edgecolors="none", linewidths=0)
        pc.set_zorder(1)
        ax.add_collection3d(pc)
    elif poligoni and "griglia" in tinte:          # facce con la griglia della mesh in vista
        pc = Poly3DCollection(poligoni, facecolors=colori, edgecolors=np.clip(colori, 0, 1) * tinte["griglia"],
                              linewidths=0.6)
        pc.set_zorder(1)
        ax.add_collection3d(pc)
    elif poligoni:
        pc = Poly3DCollection(poligoni, facecolors=colori, edgecolors=colori, linewidths=0.3)
        pc.set_zorder(1)
        ax.add_collection3d(pc)
    if "bordo" in tinte and geo.get("bordi", True):
        disegna_bagliore(ax, dim, tinte["bordo"], cam, solo_davanti=geo.get("vista_cassa") == "Pieno")

    # facce di taglio (bordi delle pareti con perimetri e infill). Sono migliaia di
    # rettangoli sottili che si toccano: vanno disegnati SENZA antialiasing, altrimenti
    # le strisce più sottili di un pixel diventano semitrasparenti e il muro sembra vuoto.
    # Una faccia rivolta verso chi guarda va sopra la cassa, una rivolta all'indietro sotto.
    for i, piano in enumerate(piani):
        rett, classi_rett = faccia_di_taglio(geo, piano, piani[:i] + piani[i + 1:])
        if len(rett) == 0:
            continue
        tavolozza = np.array([(0, 0, 0), tinte["pieno"], tinte["infill"], tinte["vuoto"]])
        col = tavolozza[classi_rett]
        k, _c, v = piano
        verso_chi_guarda = -v * cam[k] > 1e-6
        pc = Poly3DCollection(list(rett), facecolors=col, edgecolors="none",
                              linewidths=0, antialiased=False)
        pc.set_zorder(2 if verso_chi_guarda else 0)
        ax.add_collection3d(pc)
    if sezione:
        k, c, _v = sezione
        nome = {0: "YZ", 1: "ZX", 2: "XY"}[k]
        selezionabili.append((("taglio", k), rettangolo_piano(k, c, dim), "piano", f"Sezione {nome}"))

    reali_tri, reali_col = [], []
    for d in geo["drivers"]:
        corpo = ("driver", d["numero"])
        if corpo in nascosti:
            continue
        if geo.get("stl_reali", {}).get(d["tipo"]) is not None:      # modalità Driver reali
            W, col = disegna_stl_driver(ax, X, Y, Z, d, geo["stl_reali"][d["tipo"]], cam)
            reali_tri.append(W)
            reali_col.append(col)
            continue
        contorno = disegna_driver(ax, X, Y, Z, d, d["numero"], cam, evidenziati.get(corpo), sezione)
        if contorno is not None:
            selezionabili.append((corpo, contorno, "piano", f"Driver {d['numero']} ({d['tipo']})"))

    if reali_tri:
        # tutti i driver reali in UNA collezione: così matplotlib ordina insieme i
        # loro triangoli per profondità e uno non si disegna sopra l'altro per errore
        pc = Poly3DCollection(np.concatenate(reali_tri), facecolors=np.concatenate(reali_col),
                              edgecolors="none", linewidths=0)
        pc.set_zorder(21)
        ax.add_collection3d(pc)

    if anteprima is not None:                     # piano di sezione tratteggiato
        k, c = anteprima
        rett = rettangolo_piano(k, c, dim)
        pc = Poly3DCollection([rett], facecolors=(0.83, 0.69, 0.22, 0.13), edgecolors=ORO_CHIARO,
                              linewidths=1.5, linestyles="--")
        pc.set_zorder(50)
        ax.add_collection3d(pc)

    lim = limiti or [(0, X), (0, Y), (0, Z)]
    ax.set_xlim(*lim[0]); ax.set_ylim(*lim[1]); ax.set_zlim(*lim[2])
    ax.set_box_aspect([l1 - l0 for l0, l1 in lim], zoom=0.8)
    ax.set_xlabel("x", labelpad=-8); ax.set_ylabel("y", labelpad=-8); ax.set_zlabel("z", labelpad=-8)
    ax.tick_params(labelsize=7 * TESTO_K, pad=-2, colors=ARGENTO_SC)
    for asse in (ax.xaxis, ax.yaxis, ax.zaxis):
        asse.set_pane_color((0, 0, 0, 0))
        asse.pane.set_edgecolor(ORO_SCURO)
        asse.line.set_color(ORO_MEDIO)
        asse._axinfo["grid"].update(color=(0.83, 0.69, 0.22, 0.12), linewidth=0.6)
    ax.set_facecolor(NERO)
    for i, asse in enumerate((ax.xaxis, ax.yaxis, ax.zaxis)):
        if abs(cam[i]) > 0.99:                    # vista 2D: asse verso chi guarda senza numeri
            asse.set_ticks([])
            asse.set_label_text("")
    ax.set_proj_type("ortho")                     # proiezione ortogonale, come nei CAD
    ax.view_init(elev=elev, azim=azim)
    return selezionabili


def disegna_bagliore(ax, dim, colore, cam, solo_davanti=False):
    """Tema Olografico: spigoli luminosi della cassa (alone largo e tenue + filo chiaro).
    Gli spigoli sul retro (entrambe le facce vicine girate dall'altra parte) si vedono
    attraverso il vetro ma più tenui e SOTTO i driver, che li coprono."""
    X, Y, Z = dim
    v = np.array([[x, y, z] for x in (0, X) for y in (0, Y) for z in (0, Z)], dtype=float)
    spigoli = [(i, j) for i in range(8) for j in range(i + 1, 8) if np.count_nonzero(v[i] != v[j]) == 1]
    for i, j in spigoli:
        P = v[[i, j]]
        davanti = False
        for k in np.flatnonzero(P[0] == P[1]):          # le due facce che si incontrano qui
            normale = -1.0 if P[0][k] == 0 else 1.0
            davanti |= normale * cam[k] > 1e-6
        if solo_davanti and not davanti:               # cassa piena: gli spigoli dietro non si vedono
            continue
        scala, z = (1.0, 30) if davanti else (0.35, 15)
        for lw, a in ((7, 0.07), (3.5, 0.16), (1.2, 0.95)):
            ax.plot(P[:, 0], P[:, 1], P[:, 2], color=colore, lw=lw, alpha=a * scala, zorder=z,
                    solid_capstyle="round")


def problemi_guide(p):
    """Le guide servono solo per la stampa: se non stanno nel muro lo si dice
    nell'anteprima STAMPA 3D, senza bloccare il resto dell'app."""
    t = p["spessore"]
    if p["guida_h"] <= 0 or p["guida_w"] <= 0 or p["guida_d"] < 0:
        return "altezza e larghezza > 0, distanza dal bordo ≥ 0"
    if p["guida_d"] - p["gioco"] < 0.5 or p["guida_d"] + p["guida_w"] + p["gioco"] > t - 0.5:
        return (f"la scanalatura ({p['guida_d'] - p['gioco']:g} … {p['guida_d'] + p['guida_w'] + p['gioco']:g} mm "
                f"dal bordo) non sta nel muro da {t:g} mm")
    if p["guida_h"] + p["gioco"] >= t:
        return "altezza + gioco deve essere minore dello spessore del muro"
    return None


def pezzi_stampa(dim, t, gd, gw, gh, gioco):
    """Cassa divisa in pannelli da stampare, come parallelepipedi (x0,x1,y0,y1,z0,z1)
    con un tipo: "corpo", "maschio" (guida in rilievo) o "femmina" (fondo della
    scanalatura, per colorarla).
      sopra / sotto: lastre X × Y × t con la scanalatura (femmina) sul lato interno:
                     un anello rettangolare a distanza gd - gioco dal bordo, largo
                     gw + 2·gioco e profondo gh + gioco;
      fronte / retro: X × t × (Z - 2t); fianchi: t × (Y - 2t) × (Z - 2t):
                     guida maschio sopra e sotto, alta gh, larga gw, a gd dal bordo.
    Le guide di tutti i pannelli centrali formano lo stesso anello chiuso."""
    X, Y, Z = dim

    def anello(d, w):
        """L'anello largo w a distanza d dal bordo, come 4 rettangoli (x0, x1, y0, y1)."""
        return [(d, X - d, d, d + w), (d, X - d, Y - d - w, Y - d),
                (d, d + w, d + w, Y - d - w), (X - d - w, X - d, d + w, Y - d - w)]

    def taglia(r, f):
        x0, x1, y0, y1 = max(r[0], f[0]), min(r[1], f[1]), max(r[2], f[2]), min(r[3], f[3])
        return (x0, x1, y0, y1) if x1 - x0 > 1e-6 and y1 - y0 > 1e-6 else None

    impronte = {"fronte": (0, X, 0, t), "retro": (0, X, Y - t, Y), "sx": (0, t, t, Y - t), "dx": (X - t, X, t, Y - t)}
    pezzi = {}
    for f, (x0, x1, y0, y1) in impronte.items():
        lista = [((x0, x1, y0, y1, t, Z - t), "corpo")]
        for r in anello(gd, gw):
            q = taglia(r, (x0, x1, y0, y1))
            if q:
                lista.append(((*q, Z - t, Z - t + gh), "maschio"))
                lista.append(((*q, t - gh, t), "maschio"))
        pezzi[f] = lista
    # lastre con la scanalatura: sotto la parte piena, la fascia forata dall'anello
    gf, wf, hf = gd - gioco, gw + 2 * gioco, gh + gioco
    for f, (zp0, zp1, zs0, zs1) in {"sopra": (Z - t + hf, Z, Z - t, Z - t + hf),
                                    "sotto": (0, t - hf, t - hf, t)}.items():
        lista = [((0, X, 0, Y, zp0, zp1), "corpo")]
        # fuori dall'anello: cornice; dentro: rettangolo centrale
        lista += [((0, X, 0, gf, zs0, zs1), "corpo"), ((0, X, Y - gf, Y, zs0, zs1), "corpo"),
                  ((0, gf, gf, Y - gf, zs0, zs1), "corpo"), ((X - gf, X, gf, Y - gf, zs0, zs1), "corpo"),
                  ((gf + wf, X - gf - wf, gf + wf, Y - gf - wf, zs0, zs1), "corpo")]
        fondo = zs1 - 0.05 if f == "sopra" else zs0 + 0.05
        for r in anello(gf, wf):
            lista.append(((r[0], r[1], r[2], r[3], fondo, fondo), "femmina"))
        pezzi[f] = lista
    return pezzi


def disegna_pezzo(ax, geo, faccia, pezzi, cam, colore_base, limiti=None):
    """Il pannello scelto in STAMPA 3D: corpo, guide maschio in oro, fondo della
    scanalatura femmina in rosso scuro, fori dei driver."""
    ax.clear()
    ax.set_axis_off()
    ax.set_facecolor(NERO)
    tinte = {"corpo": np.array(colore_base), "maschio": np.array(matplotlib.colors.to_rgb("#d9b45a")),
             "femmina": np.array(matplotlib.colors.to_rgb("#b0402c"))}
    luce = np.array([0.35, -0.55, 0.75]); luce /= np.linalg.norm(luce)
    quad, colori = [], []
    tutti = []
    for (x0, x1, y0, y1, z0, z1), tipo in pezzi:
        v = np.array([[x, y, z] for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)], dtype=float)
        tutti.append(v)
        facce = [((0, 1, 3, 2), (-1, 0, 0)), ((4, 5, 7, 6), (1, 0, 0)), ((0, 1, 5, 4), (0, -1, 0)),
                 ((2, 3, 7, 6), (0, 1, 0)), ((0, 2, 6, 4), (0, 0, -1)), ((1, 3, 7, 5), (0, 0, 1))]
        for idx, n in facce:
            n = np.array(n, dtype=float)
            if n @ cam <= 0 and tipo != "femmina":          # facce girate dall'altra parte: non servono
                continue
            P = v[list(idx)]
            if np.ptp(P, axis=0).min() < 1e-9 and np.count_nonzero(np.ptp(P, axis=0) > 1e-9) < 2:
                continue
            quad.append(P)
            colori.append(np.clip(tinte[tipo] * (0.55 + 0.45 * abs(n @ luce)), 0, 1))
    ax.computed_zorder = False
    pc = Poly3DCollection(quad, facecolors=colori, edgecolors=[tuple(c * 0.6) for c in colori], linewidths=0.4)
    pc.set_zorder(1)
    ax.add_collection3d(pc)
    # fori dei driver: sulla faccia del pannello rivolta verso chi guarda, appena sopra
    for d in geo["drivers"]:
        if d["_faccia"] != faccia:
            continue
        a_n, iu, iv = ASSI_FACCIA[faccia]
        segno = NORMALI[faccia][a_n]                     # -1: faccia esterna a coordinata 0
        est = 0.0 if segno < 0 else geo["dim"][a_n]
        intn = geo["t"] if segno < 0 else geo["dim"][a_n] - geo["t"]
        c_n = est + segno * 0.6 if segno * cam[a_n] > 0 else intn - segno * 0.6
        th = np.linspace(0, 2 * np.pi, 48)
        P = np.zeros((48, 3))
        P[:, a_n] = c_n
        P[:, iu] = d["_uv"][0] + d["foro"] / 2 * np.cos(th)
        P[:, iv] = d["_uv"][1] + d["foro"] / 2 * np.sin(th)
        buco = Poly3DCollection([P], facecolors=[(0.03, 0.04, 0.06)], edgecolors=[ORO_MEDIO], linewidths=0.8)
        buco.set_zorder(2)
        ax.add_collection3d(buco)
    V = np.vstack(tutti)
    lo, hi = V.min(axis=0), V.max(axis=0)
    # cubo con lo stesso lato su tutti gli assi: il pezzo ruota senza deformarsi
    # e senza uscire dal riquadro; limiti = zoom/spostamento scelti con la rotella
    if limiti is None:
        c, L = (lo + hi) / 2, (hi - lo).max() * 0.55
        limiti = np.column_stack([c - L, c + L])
    ax.set_xlim(*limiti[0])
    ax.set_ylim(*limiti[1])
    ax.set_zlim(*limiti[2])
    ax.set_box_aspect((1, 1, 1), zoom=1.0)
    for artista in ax.get_children():
        artista.set_clip_on(False)


def inviluppo_convesso(P):
    """Inviluppo convesso 2D (algoritmo della catena monotona)."""
    P = np.unique(np.round(P, 3), axis=0)
    if len(P) < 3:
        return P
    P = P[np.lexsort((P[:, 1], P[:, 0]))]

    def catena(punti):
        h = []
        for p in punti:
            while len(h) >= 2 and ((h[-1][0] - h[-2][0]) * (p[1] - h[-2][1]) -
                                   (h[-1][1] - h[-2][1]) * (p[0] - h[-2][0])) <= 0:
                h.pop()
            h.append(p)
        return h

    basso, alto = catena(P), catena(P[::-1])
    return np.array(basso[:-1] + alto[:-1])


def disegna_spettro(ax, fc1, fc2, modi):
    """Asse delle frequenze (log) con le bande delle vie, i crossover e i modi."""
    ax.clear()
    ax.set_facecolor(NERO)
    ax.set_xscale("log")
    ax.set_xlim(20, 20000)
    ax.set_ylim(0, 1)
    ax.yaxis.set_major_locator(NullLocator())
    for lato in ax.spines.values():
        lato.set_visible(False)

    # bande delle tre vie: sfumature scure di oro, bronzo e argento
    ax.axvspan(20, fc1, color=T("#3d2f0c"), alpha=0.9, lw=0)
    ax.axvspan(fc1, fc2, color=T("#2a2418"), alpha=0.9, lw=0)
    ax.axvspan(fc2, 20000, color=T("#1c1f22"), alpha=0.9, lw=0)
    # griglia verticale leggera sulle frequenze principali
    for fg in (50, 100, 200, 500, 1000, 2000, 5000, 10000):
        ax.axvline(fg, color=ARGENTO_SC, lw=0.5, alpha=0.18, zorder=0.5)
    # curve di risonanza: per ogni gruppo la somma delle risposte dei suoi modi
    # (oscillatore smorzato, Q = 8) sul primo modo -> un picco per modo
    fx = np.logspace(np.log10(20), np.log10(20000), 900)
    Q = 4.0
    for gruppo, frequenze in modi.items():
        fn = np.array([q for q in frequenze[:12] if 20 <= q <= 20000])
        if len(fn) == 0:
            continue
        r = fx[:, None] / fn[None, :]
        H = ((r / Q) / np.sqrt((1 - r ** 2) ** 2 + (r / Q) ** 2)).sum(axis=1)   # passa-banda: 0 lontano dal modo
        H = 0.7 * H / H.max()
        colore = COLORI_MODI.get(gruppo) or COLORI_ALTRI[gruppo]
        if holo():
            ax.fill_between(fx, 0, H, color=colore, alpha=0.14, lw=0)
        ax.plot(fx, H, color=colore, lw=1.3, alpha=0.9)
    for x0, x1, nome in [(20, fc1, "WOOFER"), (fc1, fc2, "MEDIO"), (fc2, 20000, "TWEETER")]:
        ax.text(np.sqrt(x0 * x1), 0.93, nome, ha="center", va="top", fontsize=8 * TESTO_K, color=ORO)

    # crossover: filo chiaro con alone dorato; 1' e 2' entrambi in alto
    for fc in (fc1, fc2):
        ax.axvline(fc, color=ORO_MEDIO, lw=5, alpha=0.35)
        ax.axvline(fc, color=ORO_CHIARO, lw=1.4)

    # pannelli in alto, aria interna in basso, porta reflex su tutta l'altezza
    fasce = {"Aria interna": (0.05, 0.38), "Porta reflex": (0.0, 1.0)}
    for gruppo, frequenze in modi.items():
        colore = COLORI_MODI.get(gruppo) or COLORI_ALTRI[gruppo]
        y0, y1 = fasce.get(gruppo, (0.45, 0.82))
        for f in frequenze[:12 if gruppo != "Aria interna" else 10]:
            if 20 <= f <= 20000:
                ax.axvline(f, ymin=y0, ymax=y1, color=colore, lw=1.8 if gruppo == "Porta reflex" else 1.4,
                           ls="--" if gruppo == "Porta reflex" else "-")

    # riquadro del grafico con angoli arrotondati: tutto il contenuto viene
    # ritagliato sulla sua forma. mutation_aspect = larghezza/altezza in pixel
    # serve a rendere gli angoli circolari e non ellittici.
    fig = ax.figure
    h_px = fig.get_figheight() * fig.dpi
    if h_px > px(120):                                    # spazio fisso per i tasti in alto e le scritte
        fig.subplots_adjust(top=1 - px(40) / h_px, bottom=px(46) / h_px,
                            left=px(14) / (fig.get_figwidth() * fig.dpi),
                            right=1 - px(14) / (fig.get_figwidth() * fig.dpi))
    bb = ax.get_window_extent()
    aspetto = bb.width / bb.height if bb.height > 0 else 3.0
    raggio_px = px(10)
    riquadro = FancyBboxPatch((0, 0), 1, 1, transform=ax.transAxes,
                              boxstyle=f"round,pad=0,rounding_size={raggio_px / max(bb.width, 1):.5f}",
                              mutation_aspect=aspetto, facecolor="none",
                              edgecolor=ORO_MEDIO, linewidth=1.2, zorder=5, clip_on=False)
    ax.add_patch(riquadro)
    for artista in ax.patches + ax.lines:
        if artista is not riquadro:
            artista.set_clip_path(riquadro)

    tacche = [20, 50, 100, 200, 500, 1000, 2000, 5000, 10000, 20000]
    ax.xaxis.set_major_locator(FixedLocator(tacche))
    ax.xaxis.set_minor_locator(NullLocator())
    ax.xaxis.set_major_formatter(FuncFormatter(lambda f, _: f"{f/1000:g}k" if f >= 1000 else f"{f:g}"))
    ax.tick_params(axis="x", labelsize=8 * TESTO_K, colors=ARGENTO, length=3)
    for et in ax.get_xticklabels():
        et.set_fontfamily("sans-serif")
    ax.set_xlabel("FREQUENZA [Hz]", fontsize=8 * TESTO_K, labelpad=20, color=ORO)


# ----------------------------------------------------------------------------
# APPLICAZIONE
# ----------------------------------------------------------------------------
# ----------------------------------------------------------------------------
# MODI NATURALI (piastre, aria interna, porta reflex)
# Stesso modello del programma "frequenze_cassa_app.py", esteso a:
#  - pareti a sandwich stampate (guscio pieno + nucleo di infill)
#  - bordi appoggiati (soluzione esatta) o incastrati (formula di Warburton)
#  - pannelli divisi in campi dai rinforzi (linee di appoggio)
# ----------------------------------------------------------------------------
C_ARIA = 343.0                      # velocità del suono nell'aria [m/s]
VINCOLI = ["Pareti reali", "Incastrati", "Appoggiati"]
# "Pareti reali": i bordi esterni sono incastri ELASTICI. La parete accanto (stesso
# spessore, campata L nella direzione della profondità del pannello) resiste alla
# rotazione con k = K · D_adiacente / L, K = 4 (trave con l'altro estremo
# incastrato). Verificato con Ansys (cassa free-air con pannello a croce: i modi
# dei pannelli 859–928 Hz, l'app 814–966 Hz).
# I bordi sui rinforzi interni restano appoggi. Si calcola alle differenze finite.
K_PARETE = 4.0
METODI = ["Rayleigh", "Differenze finite"]
COLORI_ALTRI = {"Aria interna": "#b388ff", "Porta reflex": "#ffb74d"}


def rigidezza_parete(h, g, E, rho, nu, stampabile, tipo, densita, w, cella):
    """Rigidezza flessionale D [N·m] e massa per unità di superficie m'' [kg/m²]
    di una parete spessa h (tutto in unità SI).
    Parete stampata = sandwich: due gusci pieni spessi g e un nucleo spesso
    h_c = h - 2g con modulo e densità equivalenti dell'infill:
        D   = [E (h³ - h_c³) + E_c h_c³] / [12 (1 - ν²)]
        m'' = ρ·2g + ρ_c·h_c
    Modulo equivalente del nucleo (stime da scaffold/lattice, indicative):
        Celle  : costole allineate alla flessione  -> E_c = E·w/s,   φ = 1 - (1 - w/s)²
        Grid   : pareti a ±45° (domina la flessione delle pareti) -> E_c ≈ E·φ/4
        Gyroid : reticolo a flessione (Gibson-Ashby)               -> E_c ≈ E·φ²"""
    if not stampabile:                                 # legno/pannello pieno
        return E * h ** 3 / (12 * (1 - nu ** 2)), rho * h
    g = min(g, h / 2)
    hc = h - 2 * g
    if tipo == "Celle":
        frazione = min(w / cella, 1.0)
        phi, Ec = 1 - (1 - frazione) ** 2, E * frazione
    elif tipo == "Gyroid":
        phi = densita
        Ec = E * phi ** 2
    else:
        phi = densita
        Ec = E * phi / 4
    D = (E * (h ** 3 - hc ** 3) + Ec * hc ** 3) / (12 * (1 - nu ** 2))
    return D, rho * 2 * g + rho * phi * hc


def bande_fori(h, g, E, rho, nu, D, ms, r_foro, r_flangia, perimetri, densita, w):
    """Corone attorno a un foro con rigidezza e massa diverse dal pannello
    (in rapporto a D e m'' del pannello). Unità SI.
      1) perimetri pieni: da r_foro a r_foro + g + N·w, parete tutta piena
         D = E h³ / [12 (1 - ν²)],  m'' = ρ h
      2) infill circolare concentrico fino alla flangia, densità φ: anelli tangenziali,
         rigidi solo in direzione circonferenziale -> in media E_c ≈ E φ / 2
    Restituisce lista di (r_in, r_out, D_banda/D, m_banda/m'')."""
    bande = []
    r1 = r_foro + g + perimetri * w
    if perimetri > 0:
        bande.append((r_foro, r1, E * h ** 3 / (12 * (1 - nu ** 2)) / D, rho * h / ms))
    if densita > 0 and r_flangia > r1:
        hc = h - 2 * min(g, h / 2)
        Dc = (E * (h ** 3 - hc ** 3) + E * densita / 2 * hc ** 3) / (12 * (1 - nu ** 2))
        mc = rho * (h - hc) + rho * densita * hc
        bande.append((max(r1, r_foro), r_flangia, Dc / D, mc / ms))
    return bande


def rigidezza_taglio(h, g, E, nu, stampabile, tipo, densita, w, cella):
    """Rigidezza a taglio trasversale S [N/m] della parete (unità SI).
    Sandwich: S = G_c d² / h_c, con d = h - g distanza tra i piani medi dei gusci
    e h_c = h - 2g il nucleo. Modulo a taglio del nucleo G_c:
        Celle : costole verticali che lavorano a taglio     -> G_c = G·w/s
        Grid  : pareti a ±45° (taglio per metà)             -> G_c = G·φ/2
        Gyroid: reticolo a flessione (Gibson-Ashby)         -> G_c = 3/8·E·φ²
    Parete piena: S = 5/6·G·h (Mindlin)."""
    G = E / (2 * (1 + nu))
    g = min(g, h / 2)
    hc = h - 2 * g
    if not stampabile or hc <= 1e-6:
        return 5 / 6 * G * h
    if tipo == "Celle":
        Gc = G * min(w / cella, 1.0)
    elif tipo == "Gyroid":
        Gc = 3 / 8 * E * densita ** 2
    else:
        Gc = G * densita / 2
    Gc = max(Gc, 1e-3 * G)
    return Gc * (h - g) ** 2 / hc


def corregge_taglio(f, D, ms, S):
    """Frequenza corretta per la deformazione a taglio del nucleo (sandwich):
    1/ω² = 1/ω_flessione² + 1/ω_taglio²,  con ω_taglio² = S k²/m'' e il numero
    d'onda k dal modo a flessione (k² = ω √(m''/D)):
        ω² = ω_f² / (1 + ω_f √(D m'') / S)
    Nelle pareti stampate a celle larghe il nucleo è poco rigido a taglio e
    questa correzione abbassa i modi anche del 20-30 %."""
    w = 2 * np.pi * f
    return f / np.sqrt(1 + w * np.sqrt(D * ms) / S)


def modi_piastra(a, b, D, ms, nu, vincolo="Appoggiati", n_max=5):
    """Frequenze [Hz] di una piastra rettangolare a × b [m] con rigidezza D e
    massa m''. Formula di Warburton:
        f = (π/2) √(D/m'') · √(G_m⁴/a⁴ + G_n⁴/b⁴ + 2(ν H_m H_n + (1-ν) J_m J_n)/(a² b²))
    Appoggiati: G = m, H = J = m²  (coincide con la soluzione esatta di Navier)
    Incastrati: G_1 = 1.506, H_1 = J_1 = 1.248;  m ≥ 2: G = m + ½, H = J = G²(1 - 2/(Gπ))
    Restituisce lista ordinata di (f, m, n)."""
    def coeff(m):
        if vincolo == "Appoggiati":
            return m, m * m, m * m
        if m == 1:
            return 1.506, 1.248, 1.248
        G = m + 0.5
        H = G * G * (1 - 2 / (G * np.pi))
        return G, H, H
    k = np.pi / 2 * np.sqrt(D / ms)
    modi = []
    for m in range(1, n_max + 1):
        Gm, Hm, Jm = coeff(m)
        for n in range(1, n_max + 1):
            Gn, Hn, Jn = coeff(n)
            radice = (Gm / a) ** 4 + (Gn / b) ** 4 + 2 * (nu * Hm * Hn + (1 - nu) * Jm * Jn) / (a * b) ** 2
            modi.append((k * np.sqrt(radice), m, n))
    return sorted(modi)


def forma_1d(L, m, vincolo, x):
    """Forma modale lungo un lato e le sue derivate (prima e seconda).
    Appoggiato: sin(mπx/L). Incastrato (approssimata, valore e pendenza nulli
    ai bordi): sin(mπx/L)·sin(πx/L)."""
    k, k1 = m * np.pi / L, np.pi / L
    s, c = np.sin(k * x), np.cos(k * x)
    if vincolo == "Appoggiati":
        return s, k * c, -k * k * s
    s1, c1 = np.sin(k1 * x), np.cos(k1 * x)
    f = s * s1
    d1 = k * c * s1 + k1 * s * c1
    d2 = -(k * k + k1 * k1) * s * s1 + 2 * k * k1 * c * c1
    return f, d1, d2


def frazione_corona(xc, yc, r_in, r_out, a, b, nr=16, nt=96):
    """Frazione dell'area della corona r_in…r_out (centro xc, yc) che cade nel
    rettangolo 0…a × 0…b. Serve quando un rinforzo passa sotto la flangia di un
    driver: ogni campo porta solo la sua parte della massa del driver."""
    r_in = min(r_in, r_out * 0.999)
    r = r_in + (np.arange(nr) + 0.5) / nr * (r_out - r_in)
    th = (np.arange(nt) + 0.5) / nt * 2 * np.pi
    R_, TH = np.meshgrid(r, th)
    x, y = xc + R_ * np.cos(TH), yc + R_ * np.sin(TH)
    dentro = (x >= 0) & (x <= a) & (y >= 0) & (y <= b)
    return float((R_ * dentro).sum() / R_.sum())


def fattore_fori(a, b, fori, m, n, nu, vincolo, ms, N=90):
    """Correzione di Rayleigh della frequenza per fori e masse dei driver.
    Con la forma modale w = X(x)·Y(y):
        U = D ∫ [(w_xx + w_yy)² - 2(1-ν)(w_xx w_yy - w_xy²)] dA    (energia di deformazione)
        T = m'' ∫ w² dA + Σ M_i ⟨w²⟩_flangia,i                      (energia cinetica)
    I fori tolgono rigidezza e massa della piastra; la massa M_i di ogni driver
    è distribuita sulla corona della flangia (tra foro e Ø flangia), dove il
    driver appoggia sul pannello. Il rapporto delle frequenze è
        f / f_piena = √[(U / U_piena) / (T / T_piena)].
    Le corone di bande_fori (perimetri e infill circolare attorno ai fori) pesano
    l'energia di deformazione con D_banda/D e quella cinetica con m_banda/m''.
    fori: lista di (x, y, raggio foro, raggio flangia, massa[, bande]) in m e kg,
    nelle coordinate del campo; ms = massa per unità di superficie [kg/m²]."""
    x = (np.arange(N) + 0.5) * a / N
    y = (np.arange(N) + 0.5) * b / N
    dA = a * b / N ** 2
    X, X1, X2 = forma_1d(a, m, vincolo, x)
    Y, Y1, Y2 = forma_1d(b, n, vincolo, y)
    wxx, wyy, wxy = np.outer(Y, X2), np.outer(Y2, X), np.outer(Y1, X1)
    w2 = np.outer(Y, X) ** 2
    energia = (wxx + wyy) ** 2 - 2 * (1 - nu) * (wxx * wyy - wxy ** 2)
    pieno = np.ones_like(w2, dtype=bool)
    peso_D, peso_m = np.ones_like(w2), np.ones_like(w2)
    massa_driver = 0.0
    wx, wy = np.outer(Y, X1), np.outer(Y1, X)            # pendenze: rotazione del driver
    for xc, yc, r, r_fl, M, *extra in fori:
        db = extra[0] if extra and not isinstance(extra[0], (list, tuple)) else 0.0
        bande = extra[-1] if extra and isinstance(extra[-1], (list, tuple)) else ()
        d2 = (x[None, :] - xc) ** 2 + (y[:, None] - yc) ** 2
        pieno &= d2 > r * r
        for r_in, r_out, kD, km in bande:
            banda = (d2 > r_in * r_in) & (d2 <= r_out * r_out)
            peso_D[banda], peso_m[banda] = kD, km
        if M > 0:
            corona = (d2 > r * r) & (d2 <= r_fl * r_fl)
            if corona.any():
                massa_driver += M * w2[corona].mean()
                # baricentro dietro la flangia (magnete): ruotando con il pannello il
                # driver sposta il baricentro di d·θ nel piano -> energia M d² θ²
                if db > 0:
                    massa_driver += M * db ** 2 * (wx[corona].mean() ** 2 + wy[corona].mean() ** 2)
            else:                                   # corona più piccola della griglia: punto più vicino
                massa_driver += M * w2.flat[np.argmin(d2)]
    if pieno.all() and massa_driver == 0 and (peso_D == 1).all() and (peso_m == 1).all():
        return 1.0
    U = (energia * peso_D)[pieno].sum() / energia.sum()
    T_piena = ms * w2.sum() * dA
    T = (ms * (w2 * peso_m)[pieno].sum() * dA + massa_driver) / T_piena
    return float(np.sqrt(U / T)) if T > 0 else 1.0


_CACHE_FD = {}


def modi_piastra_fd(a, b, D, ms, vincolo="Incastrati", dischi=(), n_modi=12, n_lato=30, molle=(),
                    corone=(), linee=(), bordi=None, driver_rigidi=False):
    """Modi di una piastra rettangolare a × b [m] con differenze finite.
    Equazione di Kirchhoff  D ∇⁴w = ω² m'' w  su griglia regolare: stencil a 13
    punti del bilaplaciano; bordo con w = 0 e nodo fantasma speculare (incastro:
    w_fantasma = +w, pendenza nulla) o antisimmetrico (appoggio: -w, momento nullo).
    I driver sono dischi RIGIDI grandi quanto la flangia: i nodi al loro interno
    seguono un moto rigido w = w0 + θu (u - uc) + θv (v - vc); la massa del driver
    si aggiunge a w0 e la sua inerzia (disco, M r²/4) alle rotazioni. Dentro il
    foro la piastra non ha massa.
    dischi: lista di (uc, vc, raggio foro, raggio flangia, massa) [m, kg].
    molle: camere chiuse incollate al pannello, lista di (uc, vc, raggio medio,
    mezzo spessore, rigidezza assiale k [N/m], massa del tubo che grava qui [kg]):
    k e massa si distribuiscono sui nodi dell'anello dove il tubo tocca il pannello.
    corone: driver che stanno solo in parte nel campo (un rinforzo passa sotto la
    flangia), lista di (uc, vc, raggio foro, raggio flangia, massa della parte nel
    campo): niente disco rigido, la massa si spalma sui nodi della corona.
    linee: rinforzi intagliati attorno ai driver, lista di (asse 0=u/1=v, coordinata,
    mezzo spessore) [m]: i nodi sulla linea sono fermi (w = 0) tranne dove c'è la
    flangia di un driver, dove il rinforzo non tocca il pannello.
    bordi: vincolo di ciascun lato (u = 0, u = a, v = 0, v = b): "Incastrati",
    "Appoggiati" oppure un numero k [N·m/rad per m] = incastro elastico (pareti
    vere che ruotano un po'): con w = 0 sul bordo e momento D w'' = k θ il nodo
    fantasma vale w₋₁ = r w₁, r = (k h - 2D) / (k h + 2D) (r = -1 appoggio, +1 incastro).
    driver_rigidi=False: il driver NON irrigidisce la flangia (come un cestello
    avvitato, o una Point Mass "deformable" di Ansys): la sua massa M segue il moto
    medio dell'anello della flangia e la sua inerzia M (r²/4 + d²) la rotazione media
    dell'anello (d = baricentro dietro la flangia). True: disco rigido (vecchio modello).
    Restituisce lista ordinata di (f [Hz], numero del modo)."""
    chiave = (round(a, 5), round(b, 5), round(D, 6), round(ms, 6), vincolo,
              tuple(tuple(round(x, 5) for x in d) for d in dischi), n_modi, n_lato,
              tuple(tuple(round(x, 6) for x in m) for m in molle),
              tuple(tuple(round(x, 6) for x in c) for c in corone),
              tuple(tuple(round(x, 6) for x in l) for l in linee),
              tuple(bordi) if bordi else None, driver_rigidi)
    if chiave in _CACHE_FD:
        return _CACHE_FD[chiave]
    nx = max(8, int(round(n_lato * a / max(a, b))))
    ny = max(8, int(round(n_lato * b / max(a, b))))
    hx, hy = a / nx, b / ny
    Ni, Nj = nx - 1, ny - 1
    n = Ni * Nj
    def fattore(tipo, h):
        if tipo is None:
            tipo = vincolo
        if tipo == "Incastrati":
            return 1.0
        if isinstance(tipo, (int, float)):
            return (tipo * h - 2 * D) / (tipo * h + 2 * D)
        return -1.0
    fu0, fu1, fv0, fv1 = [fattore(tb, hx if q < 2 else hy) for q, tb in enumerate(bordi or (None,) * 4)]

    def nodo(i, j):
        """Indice e fattore del nodo (i, j), con bordi (w = 0) e nodi fantasma."""
        f = 1.0
        if i == -1:
            i, f = 1, f * fu0
        elif i == nx + 1:
            i, f = nx - 1, f * fu1
        if j == -1:
            j, f = 1, f * fv0
        elif j == ny + 1:
            j, f = ny - 1, f * fv1
        if i <= 0 or i >= nx or j <= 0 or j >= ny:
            return None
        return (i - 1) * Nj + (j - 1), f

    cx, cy, cxy = 1 / hx ** 4, 1 / hy ** 4, 2 / (hx * hx * hy * hy)
    stencil = [(-2, 0, cx), (-1, 0, -4 * cx - 2 * cxy), (1, 0, -4 * cx - 2 * cxy), (2, 0, cx),
               (0, -2, cy), (0, -1, -4 * cy - 2 * cxy), (0, 1, -4 * cy - 2 * cxy), (0, 2, cy),
               (1, 1, cxy), (1, -1, cxy), (-1, 1, cxy), (-1, -1, cxy),
               (0, 0, 6 * cx + 6 * cy + 4 * cxy)]
    L = np.zeros((n, n))
    for i in range(1, nx):
        for j in range(1, ny):
            r = (i - 1) * Nj + (j - 1)
            for di, dj, c in stencil:
                q = nodo(i + di, j + dj)
                if q is not None:
                    L[r, q[0]] += c * q[1]
    A = hx * hy
    K = D * A * (L + L.T) / 2                                  # energia di deformazione
    u = np.repeat(np.arange(1, nx) * hx, Nj)
    v = np.tile(np.arange(1, ny) * hy, Ni)
    massa_nodi = np.full(n, ms * A)

    # trasformazione per i dischi rigidi: q = [nodi liberi, (w0, θu, θv) per disco]
    vincolato = np.full(n, -1)
    masse_puntuali = []
    dischi_rigidi = []
    M_extra = None
    tutti_i_driver = list(dischi)
    for uc, vc, r_foro, r_fl, M, *resto in dischi:
        d2 = (u - uc) ** 2 + (v - vc) ** 2
        if not driver_rigidi:
            # driver "appeso" all'anello della flangia (come un RBE3): massa sul moto
            # medio dell'anello, inerzia sulla sua rotazione media; il pannello resta flessibile
            massa_nodi[d2 < r_foro ** 2] = 0.0
            idx = np.flatnonzero((d2 >= r_foro ** 2) & (d2 <= r_fl ** 2))
            if len(idx) < 3:
                masse_puntuali.append((int(np.argmin(d2)), M))
                continue
            db = resto[0] if resto else 0.0
            media = np.full(len(idx), 1.0 / len(idx))
            du, dv = u[idx] - uc, v[idx] - vc
            gu = du / (du @ du) if du @ du > 0 else np.zeros_like(du)      # pendenza media (minimi quadrati)
            gv = dv / (dv @ dv) if dv @ dv > 0 else np.zeros_like(dv)
            I = M * (r_fl ** 2 / 4 + db ** 2)
            if M_extra is None:
                M_extra = np.zeros((n, n))
            M_extra[np.ix_(idx, idx)] += M * np.outer(media, media) + I * (np.outer(gu, gu) + np.outer(gv, gv))
            continue
        dentro = (d2 <= r_fl ** 2) & (vincolato < 0)
        if dentro.sum() < 4:
            # disco più piccolo della maglia: solo massa sul nodo più vicino
            masse_puntuali.append((int(np.argmin(d2)), M))
            continue
        vincolato[dentro] = len(dischi_rigidi)
        massa_nodi[d2 < r_foro ** 2] = 0.0                        # foro: niente piastra
        dischi_rigidi.append((uc, vc, r_foro, r_fl, M, resto[0] if resto else 0.0))
    for i_nodo, M in masse_puntuali:
        massa_nodi[i_nodo] += M
    for uc, vc, r_foro, r_fl, M in corone:
        d2 = (u - uc) ** 2 + (v - vc) ** 2
        massa_nodi[d2 < r_foro ** 2] = 0.0
        idx = np.flatnonzero((d2 >= r_foro ** 2) & (d2 <= r_fl ** 2))
        if len(idx):
            massa_nodi[idx] += M / len(idx)
    # camere chiuse: il tubo spinge sul pannello lungo l'anello di contatto
    for uc, vc, Rm, ds, k, m_tubo in molle:
        rad = np.hypot(u - uc, v - vc)
        idx = np.flatnonzero(np.abs(rad - Rm) <= max(ds, 0.75 * max(hx, hy)))
        if len(idx):
            K[idx, idx] += k / len(idx)
            massa_nodi[idx] += m_tubo / len(idx)
    dischi = dischi_rigidi
    # rinforzi intagliati: appoggio lungo la loro linea, interrotto sotto le flange
    if linee:
        sotto_flange = np.zeros(n, dtype=bool)
        for uc, vc, _rf, r_fl, *_ in tutti_i_driver + list(corone):
            sotto_flange |= (u - uc) ** 2 + (v - vc) ** 2 <= (r_fl * 1.03) ** 2
        for asse, c, mezzo in linee:
            coord, h = (u, hx) if asse == 0 else (v, hy)
            fermo = (np.abs(coord - c) <= max(mezzo, 0.5 * h)) & ~sotto_flange
            vincolato[fermo & (vincolato < 0)] = -2         # -2 = nodo fermo, nessun grado di libertà
    liberi = np.flatnonzero(vincolato == -1)
    T = np.zeros((n, len(liberi) + 3 * len(dischi)))
    T[liberi, np.arange(len(liberi))] = 1.0
    for k, (uc, vc, _rf, _rfl, _M, _db) in enumerate(dischi):
        idx = np.flatnonzero(vincolato == k)
        c0 = len(liberi) + 3 * k
        T[idx, c0], T[idx, c0 + 1], T[idx, c0 + 2] = 1.0, u[idx] - uc, v[idx] - vc
    Kr = T.T @ K @ T
    Mr = T.T @ (massa_nodi[:, None] * T)
    if M_extra is not None:
        Mr += T.T @ M_extra @ T
    for k, (_uc, _vc, _rf, r_fl, M, db) in enumerate(dischi):
        c0 = len(liberi) + 3 * k
        Mr[c0, c0] += M
        I = M * (r_fl ** 2 / 4 + db ** 2)      # disco + baricentro arretrato (magnete)
        Mr[c0 + 1, c0 + 1] += I
        Mr[c0 + 2, c0 + 2] += I
    # gradi di libertà senza massa (nodi dentro un foro, disco vuoto): si eliminano
    # per condensazione statica, K* = Kmm - Kms Kss⁻¹ Ksm, che è esatta per nodi
    # senza massa. Con una "massa di sicurezza" il problema diventava mal
    # condizionato e poteva uscire un modo fasullo a 0 Hz.
    diag = np.diag(Mr)
    con_massa = diag > ms * A * 1e-6
    if not con_massa.all():
        m_, s_ = np.flatnonzero(con_massa), np.flatnonzero(~con_massa)
        if len(m_) == 0:                         # campo tutto foro: nessun modo del pannello
            _CACHE_FD[chiave] = []
            return []
        Kss = Kr[np.ix_(s_, s_)]
        Ksm = Kr[np.ix_(s_, m_)]
        try:
            Kr = Kr[np.ix_(m_, m_)] - Ksm.T @ np.linalg.solve(Kss, Ksm)
        except np.linalg.LinAlgError:
            Kr = Kr[np.ix_(m_, m_)]
        Mr = Mr[np.ix_(m_, m_)]
        Kr = (Kr + Kr.T) / 2
    # problema agli autovalori generalizzato K q = ω² M q (Cholesky di M)
    C = np.linalg.cholesky(Mr)
    Ci = np.linalg.inv(C)
    autovalori = np.linalg.eigvalsh(Ci @ Kr @ Ci.T)
    # un autovalore ~0 o negativo è solo errore numerico: non è un modo vero
    autovalori = autovalori[autovalori > (2 * np.pi * 1.0) ** 2]
    f = np.sqrt(autovalori) / (2 * np.pi)
    risultato = [(fi, k + 1) for k, fi in enumerate(np.sort(f)[:n_modi])]
    if len(_CACHE_FD) > 200:
        _CACHE_FD.clear()
    _CACHE_FD[chiave] = risultato
    return risultato


def modi_aria(Lx, Ly, Lz, n_max=4):
    """Modi acustici dell'aria in una scatola rigida [m]: f = c/2 √((nx/Lx)² + (ny/Ly)² + (nz/Lz)²)."""
    modi = []
    for nx in range(n_max + 1):
        for ny in range(n_max + 1):
            for nz in range(n_max + 1):
                if nx or ny or nz:
                    f = C_ARIA / 2 * np.sqrt((nx / Lx) ** 2 + (ny / Ly) ** 2 + (nz / Lz) ** 2)
                    modi.append((f, nx, ny, nz))
    return sorted(modi)


def freq_porta(V, d, L):
    """Accordo reflex (Helmholtz). V [m³], d diametro [m], L lunghezza [m]:
    f_b = c/(2π) √(S / (V L_eff)),  L_eff = L + 1.463·d/2."""
    S = np.pi * d ** 2 / 4
    return C_ARIA / (2 * np.pi) * np.sqrt(S / (V * (L + 1.463 * d / 2)))


def campi_pannello(L, t, rinforzi, asse, cateto=0.0):
    """Tratti liberi lungo un lato interno del pannello (lungo l'asse 'asse'), tra
    le pareti (accorciati del cateto dei triangoli sugli spigoli) e i rinforzi
    perpendicolari a quell'asse. Ingresso in mm, uscita lista di (inizio [mm], lunghezza [m])."""
    tagli = sorted((rf["c"] - rf["sp"] / 2, rf["c"] + rf["sp"] / 2) for rf in rinforzi if rf["k"] == asse)
    campi, inizio = [], t + cateto
    L = L - cateto                                   # così 'L - t' è la fine del tratto libero
    for c0, c1 in tagli:
        if c0 > inizio:
            campi.append((inizio, (c0 - inizio) / 1000))
        inizio = max(inizio, c1)
    if L - t > inizio:
        campi.append((inizio, (L - t - inizio) / 1000))
    return [c for c in campi if c[1] > 1e-3]


def calcola_modi(p, rinforzi, volume_l, drivers=(), custom=None, fori_pannelli=None, n_modi=5):
    """Tutti i modi della cassa. p: parametri della GUI (mm, GPa, kg/m³);
    rinforzi: lista dei rinforzi validi; drivers: driver validi (per i fori). Restituisce dizionario con le liste
    di (f, descrizione) per gruppo, ordinate per frequenza."""
    X, Y, Z, t = p["X"], p["Y"], p["Z"], p["spessore"]
    custom = custom or {}
    fori_pannelli = fori_pannelli or {}
    globali = {"guscio": p["guscio"], "tipo": p["tipo_infill"], "infill": p["infill"],
               "linea": p["linea"], "cella": p["cella"]}

    def taglio(faccia):
        prm = custom.get(faccia, globali)
        return rigidezza_taglio(t / 1000, prm["guscio"] / 1000, p["E"] * 1e9, p["nu"],
                                MATERIALI[p["materiale"]]["stampabile"], prm["tipo"],
                                prm["infill"] / 100, prm["linea"] / 1000, prm["cella"] / 1000)

    def rigidezza(faccia):
        prm = custom.get(faccia, globali)
        return rigidezza_parete(t / 1000, prm["guscio"] / 1000, p["E"] * 1e9, p["rho"], p["nu"],
                                MATERIALI[p["materiale"]]["stampabile"], prm["tipo"],
                                prm["infill"] / 100, prm["linea"], prm["cella"])
    dim = (X, Y, Z)
    # gruppi di pannelli: assi del piano e le due facce; una faccia con fori
    # di driver viene calcolata a parte (correzione di Rayleigh)
    gruppi = {"Laterali": ((1, 2), ("sx", "dx")), "Sopra/Sotto": ((0, 1), ("sotto", "sopra")),
              "Fronte/Retro": ((0, 2), ("fronte", "retro"))}
    nomi_faccia = {"sx": "Sinistro", "dx": "Destro", "sotto": "Sotto", "sopra": "Sopra",
                   "fronte": "Fronte", "retro": "Retro"}
    # camere chiuse: tubo incollato al pannello del driver e a quello opposto.
    # Rigidezza assiale k = E·A/L (A = corona del tubo, L = profondità interna);
    # metà della massa del tubo grava su ciascun pannello.
    opposta = {"fronte": "retro", "retro": "fronte", "sx": "dx", "dx": "sx", "sotto": "sopra", "sopra": "sotto"}
    molle_faccia = {f: [] for f in opposta}
    for d in drivers:
        if not d.get("camera"):
            continue
        R_in, sp_c = d["d_camera"] / 2, d["sp_camera"]
        L = dim[ASSI_FACCIA[d["_faccia"]][0]] - 2 * t
        A_t = np.pi * ((R_in + sp_c) ** 2 - R_in ** 2) * 1e-6
        k = p["E"] * 1e9 * A_t / (L / 1000)
        m_tubo = p["rho"] * A_t * L / 1000
        for f in (d["_faccia"], opposta[d["_faccia"]]):
            molle_faccia[f].append((d["_uv"][0], d["_uv"][1], R_in + sp_c / 2, sp_c / 2, k, m_tubo / 2))
    # pareti reali: rigidezza alla rotazione che le pareti vicine danno ai bordi
    pareti_reali = p["vincolo"] == "Pareti reali"
    facce_asse = {0: ("sx", "dx"), 1: ("fronte", "retro"), 2: ("sotto", "sopra")}
    D_faccia = {f: rigidezza(f)[0] for fs in facce_asse.values() for f in fs}
    risultato = {}
    for nome, ((ia, ib), facce) in gruppi.items():
        a_n = 3 - ia - ib                                  # asse normale ai pannelli del gruppo
        L_adiacente = (dim[a_n] - 2 * t) / 1000             # campata delle pareti che li toccano
        k_bordo = {q: K_PARETE * np.mean([D_faccia[f] for f in facce_asse[q]]) / L_adiacente
                   for q in (ia, ib)}
        # (u, v, r foro, r flangia, massa, profondità del baricentro dietro la flangia, corone)
        fori_per_faccia = {f: [(d["_uv"][0], d["_uv"][1], d["foro"] / 2, d["flangia"] / 2, d.get("massa", 0.0),
                                d.get("baricentro", 0.0), ())
                               for d in drivers if d["_faccia"] == f] for f in facce}
        # le due facce si calcolano una volta sola se sono uguali (niente fori, stesso infill)
        chiave = {f: (tuple(fori_per_faccia[f]), tuple(molle_faccia[f]), tuple(sorted(custom.get(f, globali).items())),
                      tuple(sorted(fori_pannelli.get(f, {}).items())) if fori_per_faccia[f] else ())
                  for f in facce}
        if chiave[facce[0]] == chiave[facce[1]]:
            da_calcolare = [(nome, fori_per_faccia[facce[0]], facce[0])]
        else:
            da_calcolare = [(nomi_faccia[f] + (" custom" if f in custom else ""), fori_per_faccia[f], f)
                            for f in facce]
        # i triangoli accorciano le campate solo se corrono lungo tutto lo spigolo;
        # i rinforzi angolari corti irrigidiscono gli angoli, dove i modi hanno ampiezza quasi nulla
        def cateto_eff(L_lato):
            c = p.get("triangoli", 0.0)
            return c if len(tratti_bracci(L_lato - 2 * t, p.get("bracci", 0.0))) == 1 else 0.0
        modi = []
        for etichetta_faccia, fori, faccia in da_calcolare:
            # un rinforzo che passerebbe sotto la flangia (o dentro il foro) di un driver
            # di questa faccia non può toccare il pannello lì: andrebbe intagliato
            # attorno al cestello. Per questo pannello non lo si conta come appoggio.
            def tocca_driver(rf):
                for u, v, r, r_fl, *_ in fori:
                    centro = u if rf["k"] == ia else v
                    if abs(rf["c"] - centro) < r_fl + rf["sp"] / 2:
                        return True
                return False
            rinf_f = [rf for rf in rinforzi if not tocca_driver(rf)]
            rinf_intagliati = [rf for rf in rinforzi if rf["k"] in (ia, ib) and tocca_driver(rf)]
            campi_a = campi_pannello(dim[ia], t, rinf_f, ia, cateto_eff(dim[ib]))
            campi_b = campi_pannello(dim[ib], t, rinf_f, ib, cateto_eff(dim[ia]))
            multipli = len(campi_a) * len(campi_b) > 1
            D, ms = rigidezza(faccia)
            S = taglio(faccia)
            prm_f, cfg_f = custom.get(faccia, globali), fori_pannelli.get(faccia, {})
            if MATERIALI[p["materiale"]]["stampabile"] and (cfg_f.get("perimetri", 0) or cfg_f.get("densita", 0)):
                fori = [(u, v, r, rf, M, db, [(r0 * 1000, r1 * 1000, kD, km) for r0, r1, kD, km in bande_fori(
                            t / 1000, prm_f["guscio"] / 1000, p["E"] * 1e9, p["rho"], p["nu"], D, ms,
                            r / 1000, rf / 1000, cfg_f.get("perimetri", 0), cfg_f.get("densita", 0) / 100,
                            prm_f["linea"] / 1000)])
                        for u, v, r, rf, M, db, _b in fori]
            for i, (a0, a) in enumerate(campi_a):
                for j, (b0, b) in enumerate(campi_b):
                    campo = f" campo {i + 1}·{j + 1}" if multipli else ""
                    # bordi del campo: pareti esterne elastiche, linee dei rinforzi appoggiate
                    bordi = None
                    if pareti_reali:
                        bordi = (k_bordo[ia] if i == 0 else "Appoggiati",
                                 k_bordo[ia] if i == len(campi_a) - 1 else "Appoggiati",
                                 k_bordo[ib] if j == 0 else "Appoggiati",
                                 k_bordo[ib] if j == len(campi_b) - 1 else "Appoggiati")
                    # massa di ogni driver divisa tra i campi in proporzione alla parte
                    # di flangia che appoggia su ciascuno (un rinforzo può passarci sotto)
                    fori_campo = [((u - a0) / 1000, (v - b0) / 1000, r / 1000, rf / 1000,
                                   M * frazione_corona(u - a0, v - b0, r, rf, a * 1000, b * 1000), db / 1000,
                                   [(r0 / 1000, r1 / 1000, kD, km) for r0, r1, kD, km in bande])
                                  for u, v, r, rf, M, db, bande in fori]
                    molle = [((u - a0) / 1000, (v - b0) / 1000, Rm / 1000, ds / 1000, k, mt)
                             for u, v, Rm, ds, k, mt in molle_faccia[faccia]
                             if -Rm < u - a0 < a * 1000 + Rm and -Rm < v - b0 < b * 1000 + Rm]
                    # le camere chiuse sono un appoggio ad anello dentro il pannello: la
                    # correzione di Rayleigh (forma modale fissa) non le può seguire, quindi
                    # i campi con una camera si calcolano sempre alle differenze finite
                    # rinforzi intagliati attorno ai driver che passano in questo campo
                    linee = []
                    for rf in rinf_intagliati:
                        if rf["k"] == ia and a0 < rf["c"] < a0 + a * 1000:
                            linee.append((0, (rf["c"] - a0) / 1000, rf["sp"] / 2000))
                        elif rf["k"] == ib and b0 < rf["c"] < b0 + b * 1000:
                            linee.append((1, (rf["c"] - b0) / 1000, rf["sp"] / 2000))
                    if p.get("metodo") == "Differenze finite" or molle or linee or pareti_reali:
                        # driver appesi alla flangia (massa e inerzia, flangia flessibile)
                        vicini = [d[:6] for d in fori_campo if -d[3] < d[0] < a + d[3] and -d[3] < d[1] < b + d[3]]
                        # disco rigido solo se la flangia sta tutta nel campo; se un
                        # rinforzo ci passa sotto, quella parte di flangia è solo massa
                        dentro = [d for d in vicini if d[3] <= d[0] <= a - d[3] and d[3] <= d[1] <= b - d[3]]
                        corone = [d[:5] for d in vicini if d not in dentro and d[4] > 0]
                        extra = " con driver" if dentro else ""
                        extra += " e camera" if molle else ""
                        extra += " e rinforzo intagliato" if linee else ""
                        metodo_txt = ("FD" if p.get("metodo") == "Differenze finite" else
                                      "FD, pareti reali" if pareti_reali else
                                      "FD per la camera" if molle else "FD per il rinforzo")
                        for f, k in modi_piastra_fd(a, b, D, ms, p["vincolo"], dentro, n_modi=max(12, n_modi + 4),
                                                    molle=molle, corone=corone, linee=linee, bordi=bordi):
                            f = corregge_taglio(f, D, ms, S)
                            modi.append((f, f"{etichetta_faccia}{campo}{extra} ({metodo_txt}, modo {k}) "
                                            f"{a * 1000:.0f}×{b * 1000:.0f} mm"))
                        continue
                    for f, m, n in modi_piastra(a, b, D, ms, p["nu"], p["vincolo"],
                                                n_max=5 if n_modi <= 5 else 7):
                        if fori_campo:
                            f *= fattore_fori(a, b, fori_campo, m, n, p["nu"], p["vincolo"], ms)
                        f = corregge_taglio(f, D, ms, S)
                        foro = ""
                        if fori_campo:
                            foro = " con fori e driver" if any(d[4] > 0 for d in fori_campo) else " con fori"
                        modi.append((f, f"{etichetta_faccia}{campo}{foro} ({m},{n}) {a * 1000:.0f}×{b * 1000:.0f} mm"))
        risultato[nome] = sorted(modi)
    Lx, Ly, Lz = [(L - 2 * t) / 1000 for L in dim]
    risultato["Aria interna"] = [(f, f"Aria ({x},{y},{z})") for f, x, y, z in modi_aria(Lx, Ly, Lz)]
    risultato["Porta reflex"] = []
    if p["porta_d"] > 0 and p["porta_l"] > 0 and volume_l > 0:
        fb = freq_porta(volume_l / 1000, p["porta_d"] / 1000, p["porta_l"] / 1000)
        risultato["Porta reflex"] = [(fb, f"Porta reflex Ø{p['porta_d']:g}×{p['porta_l']:g} mm")]
    return risultato


def modi_vicini_ai_crossover(modi, crossover):
    """Per ogni crossover, i modi entro ±1/3 d'ottava: prima pannelli e porta
    (elencati), poi l'aria interna (solo il numero di modi)."""
    r = 2 ** (1 / 3)
    righe = []
    for fx in crossover:
        def vicini(gruppi):
            return sorted((f, d) for g in gruppi for f, d in modi.get(g, []) if fx / r <= f <= fx * r)
        strutturali = vicini(list(COLORI_MODI) + ["Porta reflex"])
        aria = vicini(["Aria interna"])
        parti = [f"{d.split(' (')[0]} {f:.0f} Hz" for f, d in strutturali[:4]]
        if len(strutturali) > 4:
            parti.append(f"+{len(strutturali) - 4} modi pannelli")
        if aria:
            parti.append(f"{len(aria)} modi dell'aria")
        righe.append(f"Xover {fx:g} Hz: " + (", ".join(parti) if parti else "nessun modo entro ±1/3 d'ottava"))
    return righe


for _classe in (BarraStato, TitoloCerchi, Cornice, Campo, Linguetta, Spunta, Pulsante, CuboVista,
               SferaColori, SceltaQuadretti, CellaValore, SlideOrizzontale, SlideVerticale):
    lega_tema(_classe)


# ----------------------------------------------------------------------------
# ACUSTICA (scheda ELETTRICA): FRD, cassa chiusa/reflex dai T/S, diffrazione
# del frontale. Le formule sono spiegate nel documento "Scheda Elettrica –
# come si calcolano Enclosure e Diffraction".
# ----------------------------------------------------------------------------
RHO0, C_SUONO = 1.204, 343.0
GRIGLIA_F = np.geomspace(10.0, 40000.0, int(48 * np.log2(4000.0)) + 1)   # 48 punti per ottava


def leggi_frd(percorso):
    """FRD/ZMA: righe 'frequenza valore [fase]'; salta commenti e intestazioni.
    Restituisce (f, valore, fase o None)."""
    righe = []
    with open(percorso, encoding="utf-8", errors="replace") as fh:
        for r in fh:
            r = r.strip()
            if not r or r[0] in "*;#\"'":
                continue
            parti = re.split(r"[\s,;]+", r.replace("\t", " "))
            try:
                numeri = [float(x) for x in parti if x]
            except ValueError:
                continue                                    # riga di intestazione
            if len(numeri) >= 2 and numeri[0] > 0:
                righe.append(numeri[:3])
    if len(righe) < 3:
        raise ValueError("nel file non ci sono almeno 3 righe di dati")
    righe.sort(key=lambda x: x[0])
    a = np.array([r + [np.nan] * (3 - len(r)) for r in righe])
    fase = a[:, 2] if np.isfinite(a[:, 2]).all() and np.any(a[:, 2] != 0) else None
    return a[:, 0], a[:, 1], fase


def su_griglia(f, y, griglia=GRIGLIA_F):
    """Interpolazione lineare nel logaritmo della frequenza; fuori dai dati: bordo."""
    return np.interp(np.log(griglia), np.log(f), y)


def su_griglia_db(f, mag_db, griglia=GRIGLIA_F):
    """Modulo in dB sulla griglia: fuori dai dati del file NON piatto ma con la
    pendenza della prima/ultima ottava misurata (in basso tra 0 e +24 dB/ott, in alto
    tra −24 e 0). Un FRD di tweeter che parte da 300 Hz, allungato piatto, falsava
    la fase minima di una ventina di gradi proprio vicino al taglio."""
    g = su_griglia(f, mag_db, griglia)
    lf, lg = np.log2(f), np.log2(griglia)
    k0, k1 = lf <= lf[0] + 1, lf >= lf[-1] - 1
    p0 = np.clip(np.polyfit(lf[k0], mag_db[k0], 1)[0], 0, 24) if k0.sum() > 2 else 0.0
    p1 = np.clip(np.polyfit(lf[k1], mag_db[k1], 1)[0], -24, 0) if k1.sum() > 2 else 0.0
    sotto, sopra = lg < lf[0], lg > lf[-1]
    g[sotto] = mag_db[0] + p0 * (lg[sotto] - lf[0])
    g[sopra] = mag_db[-1] + p1 * (lg[sopra] - lf[-1])
    return g


def fase_minima(griglia, mag_db):
    """Fase minima dal modulo (cepstro reale): stesso |H|, fase in gradi."""
    n = 2 ** 16
    fl = np.linspace(0, 96000.0, n // 2 + 1)
    lg, lf = np.log(griglia), np.log(np.maximum(fl, 1.0))
    m = np.interp(lf, lg, mag_db)
    # fuori dalla griglia si prosegue con la pendenza dell'ultima ottava (non piatto)
    k = min(48, len(griglia) - 1)
    p0 = (mag_db[k] - mag_db[0]) / (lg[k] - lg[0])
    p1 = (mag_db[-1] - mag_db[-1 - k]) / (lg[-1] - lg[-1 - k])
    sotto, sopra = lf < lg[0], lf > lg[-1]
    m[sotto] = mag_db[0] + p0 * (lf[sotto] - lg[0])
    m[sopra] = mag_db[-1] + p1 * (lf[sopra] - lg[-1])
    log_h = m / 20.0 * np.log(10.0)
    spettro = np.concatenate([log_h, log_h[-2:0:-1]])
    cep = np.fft.ifft(spettro).real
    piega = np.zeros(n)
    piega[0], piega[n // 2] = cep[0], cep[n // 2]
    piega[1:n // 2] = 2 * cep[1:n // 2]
    hmin = np.exp(np.fft.fft(piega))[: n // 2 + 1]
    fase = np.unwrap(np.angle(hmin))
    return np.degrees(np.interp(griglia, fl, fase))


def complesso(mag_db, fase_gradi):
    return 10 ** (np.asarray(mag_db) / 20.0) * np.exp(1j * np.radians(fase_gradi))


# ------------------------------------------------------------------ CROSSOVER
XO_ASSI = [(1, 0), (0, 1), (-1, 0), (0, -1)]


def morsetti_componente(c):
    """Morsetti di un componente dello schema (in passi di griglia): A, B (la massa solo A)."""
    if c["tipo"] == "M":
        return [(c["x"], c["y"])]
    dx, dy = XO_ASSI[c["rot"] % 4]
    return [(c["x"], c["y"]), (c["x"] + 4 * dx, c["y"] + 4 * dy)]


def impedenza_driver(zma, ts, f=GRIGLIA_F):
    """Impedenza complessa del driver: dal file ZMA (modulo + fase; senza fase si usa
    la fase minima del modulo) oppure dal modello T/S Re + jωLe + Res/(1 + jQms(f/fs − fs/f))."""
    if zma is not None:
        fz, mod, fase = zma
        m = su_griglia(fz, np.maximum(mod, 1e-6), f)
        if fase is not None:
            ph = su_griglia(fz, fase, f)
        else:
            ph = fase_minima(f, 20 * np.log10(m))
        return m * np.exp(1j * np.radians(ph))
    t = ts_completi(ts)
    if not all(k in t for k in ("Re", "Fs", "Qms", "Qes")):
        return None
    w = 2 * np.pi * f
    Res = t["Re"] * t["Qms"] / t["Qes"]
    Le = t.get("Le", 0.0) * 1e-3
    return t["Re"] + 1j * w * Le + Res / (1 + 1j * t["Qms"] * (f / t["Fs"] - t["Fs"] / f))


def impedenza_in_cassa(z_aria, ts, info, f=GRIGLIA_F, Qa=100.0, Ql=7.0):
    """Impedenza del driver montato nella cassa (chiusa o reflex) dai T/S.
    Parte motionale come rete in parallelo Res, Lces, Cmes; la cassa aggiunge in
    parallelo Lceb = Lces/α (aria del box) e, nel reflex, in serie a Lceb la Cmep
    della porta (accordata a fb). Se c'è lo ZMA in aria libera: modello nel box in
    basso, file misurato in alto, raccordati tra 2 e 4 volte la risonanza nel box."""
    t = ts_completi(ts)
    alfa = (info or {}).get("alfa")
    if not alfa or not all(k in t for k in ("Re", "Fs", "Qms", "Qes")):
        return None
    w, ws = 2 * np.pi * f, 2 * np.pi * t["Fs"]
    Res = t["Re"] * t["Qms"] / t["Qes"]
    Lces, Cmes = Res / (t["Qms"] * ws), t["Qms"] / (Res * ws)
    Ymot = 1 / Res + 1j * w * Cmes + 1 / (1j * w * Lces)
    Lceb = Lces / alfa
    if info.get("tipo") == "reflex":
        wb = 2 * np.pi * info["fb"]
        Cmep = 1 / (wb ** 2 * Lceb)
        ramo = wb * Lceb / Ql + 1j * w * Lceb + 1 / (1j * w * Cmep)      # aria del box + porta + perdite
        Ybox = 1 / ramo
    else:
        wc = ws * np.sqrt(1 + alfa)
        Ybox = 1 / (1j * w * Lceb) + 1 / (Qa * wc * Lceb)                # aria del box + assorbimento
    Zmot_cassa = 1 / (Ymot + Ybox)
    Z_modello = t["Re"] + 1j * w * t.get("Le", 0.0) * 1e-3 + Zmot_cassa
    if z_aria is None:
        return Z_modello
    # con lo ZMA: sotto f1 il modello nel box, sopra f2 il file misurato (bobina vera),
    # in mezzo un passaggio graduale (in log f). Sottrarre il modello dal file
    # lascerebbe un picco spurio a fs, perché fs e Qms veri non coincidono mai col datasheet.
    f_ris = max(t["Fs"] * np.sqrt(1 + alfa), info.get("fb") or 0, t["Fs"])
    f1, f2 = 2.0 * f_ris, 4.0 * f_ris
    x = np.clip(np.log(f / f1) / np.log(f2 / f1), 0, 1)
    peso = 0.5 - 0.5 * np.cos(np.pi * x)                 # 0 = modello, 1 = ZMA
    return (1 - peso) * Z_modello + peso * z_aria


def simula_crossover(comp, fili, impedenze, f=GRIGLIA_F):
    """Analisi nodale modificata (MNA) del circuito disegnato, a ogni frequenza.
    comp: componenti dello schema; fili: segmenti [x1, y1, x2, y2];
    impedenze: nome driver -> Z complessa. Restituisce (tensioni, errori):
    tensioni = lista di (indice componente, nome driver, V ai capi col segno del +)."""
    errori = []
    # 1) nodi: punti uniti dai fili (anche a T, a metà di un filo)
    padre = {}

    def trova(a):
        padre.setdefault(a, a)
        while padre[a] != a:
            padre[a] = padre[padre[a]]
            a = padre[a]
        return a

    def unisci(a, b):
        padre[trova(a)] = trova(b)
    punti = set()
    for c in comp:
        punti.update(morsetti_componente(c))
    for x1, y1, x2, y2 in fili:
        punti.update([(x1, y1), (x2, y2)])
        unisci((x1, y1), (x2, y2))
    for (x, y) in punti:
        for x1, y1, x2, y2 in fili:
            if (x1 == x2 == x and min(y1, y2) <= y <= max(y1, y2)) or \
               (y1 == y2 == y and min(x1, x2) <= x <= max(x1, x2)):
                unisci((x, y), (x1, y1))
    for q in punti:
        trova(q)
    # 2) massa: le masse disegnate, altrimenti il morsetto − del generatore
    generatori = [c for c in comp if c["tipo"] == "G"]
    if not generatori:
        return [], ["manca il generatore"]
    masse = {trova(morsetti_componente(c)[0]) for c in comp if c["tipo"] == "M"}
    if not masse:
        masse = {trova(morsetti_componente(generatori[0])[1])}
    nodi = sorted({trova(q) for q in punti} - masse)
    indice = {n: i for i, n in enumerate(nodi)}
    for m_ in masse:
        indice[m_] = -1
    n, F = len(nodi), len(f)
    N = n + len(generatori)
    A = np.zeros((F, N, N), complex)
    b = np.zeros((F, N), complex)
    A[:, range(n), range(n)] += 1e-9                     # nodi isolati: niente matrice singolare
    w = 2 * np.pi * f

    def ammettenza(i, j, y):
        if i >= 0:
            A[:, i, i] += y
        if j >= 0:
            A[:, j, j] += y
        if i >= 0 and j >= 0:
            A[:, i, j] -= y
            A[:, j, i] -= y
    driver = []
    for k, c in enumerate(comp):
        if c["tipo"] in ("M", "G"):
            continue
        pa, pb = (indice[trova(q)] for q in morsetti_componente(c))
        if c["tipo"] == "S":
            Z = impedenze.get(c["nome"])
            if c["nome"] not in impedenze:
                errori.append(f"{c['nome']}: scegli il driver (doppio clic)")
                continue
            if Z is None:
                errori.append(f"{c['nome']}: manca lo ZMA o i T/S (Re, Fs, Qms, Qes)")
                continue
            ammettenza(pa, pb, 1 / Z)
            driver.append((k, c, pa, pb))
            continue
        try:
            v = float(c["valore"])
        except (KeyError, ValueError):
            errori.append(f"{c['nome']}: valore ND")
            continue
        try:
            dcr = float(c.get("dcr", 0) or 0)
        except ValueError:
            dcr = 0.0
        y = {"R": lambda: np.full(F, 1 / v, complex), "L": lambda: 1 / (dcr + 1j * w * v * 1e-3),
             "C": lambda: 1j * w * v * 1e-6}[c["tipo"]]()
        ammettenza(pa, pb, y)
    for g, c in enumerate(generatori):
        pa, pb = (indice[trova(q)] for q in morsetti_componente(c))
        try:
            vin = float(c["valore"])
        except (KeyError, ValueError):
            vin = 2.83                                   # ND: 2,83 V (1 W su 8 Ω), come le misure SPL
        r_ = n + g
        for p_, s_ in ((pa, 1), (pb, -1)):
            if p_ >= 0:
                A[:, p_, r_] += s_
                A[:, r_, p_] += s_
        b[:, r_] = vin
    if errori:
        return [], errori
    try:
        X = np.linalg.solve(A, b[..., None])[..., 0]
    except np.linalg.LinAlgError:
        return [], ["circuito non risolvibile (generatore in corto?)"]
    if not np.all(np.isfinite(X)):
        return [], ["circuito non risolvibile"]

    def tensione(i):
        return np.zeros(F, complex) if i < 0 else X[:, i]
    # potenza attiva erogata dai generatori (V e I efficaci): P = |Re(V·I*)|
    simula_crossover.potenza_in = sum(np.abs(np.real(b[:, n + g] * np.conj(X[:, n + g])))
                                      for g in range(len(generatori)))
    risultati = []
    for k, c, pa, pb in driver:
        V = tensione(pa) - tensione(pb)
        if c.get("inverti"):                              # il + del driver è sul morsetto B
            V = -V
        risultati.append((k, c["nome"], V))
    return risultati, []


def ts_completi(ts):
    """Completa i T/S che si possono ricavare (unità del pannello: L, mm/N, cm², mH, g)."""
    t = {k: v for k, v in ts.items() if v is not None}
    if "Qts" not in t and "Qes" in t and "Qms" in t:
        t["Qts"] = 1 / (1 / t["Qes"] + 1 / t["Qms"])
    if "Qes" not in t and "Qts" in t and "Qms" in t and t["Qms"] > t["Qts"]:
        t["Qes"] = 1 / (1 / t["Qts"] - 1 / t["Qms"])
    if "Vas" not in t and "Cms" in t and "Sd" in t:
        t["Vas"] = RHO0 * C_SUONO ** 2 * (t["Cms"] * 1e-3) * (t["Sd"] * 1e-4) ** 2 * 1e3
    return t


def risposta_enclosure(ts, Vb_l, f=GRIGLIA_F, porta=None, Qa=100.0, Ql=7.0):
    """Risposta in cassa dai T/S, in semispazio a 2,83 V / 1 m: complesso con
    20·log10|H| = dB SPL. Vb_l = None → schermo infinito (nessuna cassa).
    porta = (diametro_mm, lunghezza_mm) → reflex. Restituisce (H, info)."""
    t = ts_completi(ts)
    for k in ("Fs", "Qts", "Qes", "Vas", "Re"):
        if k not in t or not t[k] or t[k] <= 0:
            raise ValueError(f"manca {k}")
    fs, Qts, Qes, Re = t["Fs"], t["Qts"], t["Qes"], t["Re"]
    Qms = t.get("Qms") or 1 / max(1 / Qts - 1 / Qes, 1e-9)
    Vas = t["Vas"] / 1e3
    s = 2j * np.pi * np.asarray(f, dtype=float)
    info = {}
    if Vb_l is None or Vb_l <= 0:
        alfa = 0.0
    else:
        alfa = Vas / (Vb_l / 1e3)
    if porta and porta[0] > 0 and Vb_l:
        r = porta[0] / 2e3
        Leff = porta[1] / 1e3 + 1.463 * r
        fb = C_SUONO / (2 * np.pi) * np.sqrt(np.pi * r ** 2 / (Vb_l / 1e3 * Leff))
        h = fb / fs
        T0 = 1 / np.sqrt((2 * np.pi * fs) * (2 * np.pi * fb))
        a1 = (Ql + h * Qts) / (np.sqrt(h) * Ql * Qts)
        a2 = (h + (alfa + 1 + h ** 2) * Ql * Qts) / (h * Ql * Qts)
        a3 = (h * Ql + Qts) / (np.sqrt(h) * Ql * Qts)
        x = s * T0
        G = x ** 4 / (x ** 4 + a1 * x ** 3 + a2 * x ** 2 + a3 * x + 1)
        info.update(tipo="reflex", fb=fb, fc=fb, alfa=alfa)
    else:
        k = np.sqrt(1 + alfa)
        fc = fs * k
        Qtc = 1 / (1 / (Qes * k) + 1 / (Qms * k) + 1 / Qa)
        wc = 2 * np.pi * fc
        G = (s / wc) ** 2 / ((s / wc) ** 2 + s / (Qtc * wc) + 1)
        info.update(tipo="chiusa" if alfa else "schermo infinito", fc=fc, Qtc=Qtc, alfa=alfa)
    eta0 = 4 * np.pi ** 2 / C_SUONO ** 3 * fs ** 3 * Vas / Qes
    L283 = 112.0 + 10 * np.log10(eta0) + 10 * np.log10(8 / Re)
    Le = (t.get("Le") or 0) / 1e3
    H = 10 ** (L283 / 20) * G * (Re / (Re + s * Le))
    info.update(L283=L283, Vas=t["Vas"], Vb=Vb_l)
    return H, info


def _j1(x):
    """Funzione di Bessel J1 (integrale di Bessel, senza scipy)."""
    tau = np.linspace(0, np.pi, 97)
    x = np.atleast_1d(x)[:, None]
    return np.trapezoid(np.cos(tau - x * np.sin(tau)), tau, axis=1) / np.pi


def diffrazione(f, W_mm, H_mm, u_mm, v_mm, Dd_mm, raggio_mm=0.0, distanza_m=1.0, passo_mm=2.0):
    """Fattore complesso D(f) del frontale W × H con il driver in (u, v):
    sorgenti secondarie sugli spigoli, ampiezza −1/2, pesi angolari (modello di
    Vanderkooy), direttività del pistone a 90° e raccordo come passa-basso."""
    W, H, u, v = W_mm / 1e3, H_mm / 1e3, u_mm / 1e3, v_mm / 1e3
    L = distanza_m
    # punti del perimetro (in senso antiorario), divisi in tratti di 'passo'
    angoli = np.array([[0, 0], [W, 0], [W, H], [0, H], [0, 0]])
    punti = []
    for a, b in zip(angoli[:-1], angoli[1:]):
        n = max(int(np.hypot(*(b - a)) / (passo_mm / 1e3)), 1)
        t = np.linspace(0, 1, n, endpoint=False)
        punti.append(a + np.outer(t, b - a))
    P = np.vstack(punti + [angoli[:1]])
    rel = P - np.array([u, v])
    th = np.unwrap(np.arctan2(rel[:, 1], rel[:, 0]))
    w = np.abs(np.diff(th)) / (2 * np.pi)                      # peso di ogni tratto
    mezzo = (P[:-1] + P[1:]) / 2 - np.array([u, v])
    r = np.hypot(mezzo[:, 0], mezzo[:, 1])
    d = np.sqrt(r ** 2 + L ** 2)
    f = np.asarray(f, dtype=float)
    k = 2 * np.pi * f / C_SUONO
    a = Dd_mm / 2e3
    ka = np.maximum(k * a, 1e-6)
    P90 = 2 * _j1(ka) / ka
    B = 1 / (1 + 1j * f / (C_SUONO / (2 * np.pi * raggio_mm / 1e3))) if raggio_mm > 0 else 1.0
    somma = (w[None, :] * (L / d)[None, :] * np.exp(-1j * k[:, None] * (r + d - L)[None, :])).sum(axis=1)
    return 1 - 0.5 * P90 * B * somma


def leggi_stl(percorso, massimo=200000):
    """Triangoli (n, 3, 3) di un STL binario o ASCII. Oltre 'massimo' triangoli
    ne tiene uno ogni k (per l'anteprima basta)."""
    dati = Path(percorso).read_bytes()
    n = int.from_bytes(dati[80:84], "little") if len(dati) >= 84 else 0
    if len(dati) == 84 + 50 * n and n > 0:                 # binario
        rec = np.frombuffer(dati, dtype=np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")]),
                            count=n, offset=84)
        tri = rec["v"].astype(float)
    else:                                                    # ASCII
        testo = dati.decode("utf-8", errors="replace")
        v = re.findall(r"vertex\s+([-+\d.eE]+)\s+([-+\d.eE]+)\s+([-+\d.eE]+)", testo)
        if len(v) < 3:
            raise ValueError("nessun triangolo trovato")
        tri = np.array(v, dtype=float)[: len(v) // 3 * 3].reshape(-1, 3, 3)
    if len(tri) > massimo:
        tri = tri[:: int(np.ceil(len(tri) / massimo))]
    return tri


def orienta_driver(P):
    """Ruota i triangoli di un driver in modo che il suo asse sia z e il cono
    guardi verso +z, comunque sia orientato l'STL. L'asse è la direzione in cui
    il pezzo è più corto (un altoparlante è più largo che profondo); il davanti è
    l'estremità dove i punti stanno più lontani dall'asse (flangia e cono), il
    dietro quella stretta (magnete)."""
    V = P.reshape(-1, 3)
    _u, _s, vt = np.linalg.svd(V - V.mean(axis=0), full_matrices=False)
    e1, e2, asse = vt[0], vt[1], vt[2]                  # asse = varianza minima
    t = V @ asse
    r = np.hypot(V @ e1, V @ e2)
    # raggio massimo (95° percentile) nelle due estremità: davanti c'è la flangia,
    # larga; dietro il magnete, stretto. Il massimo non risente dei tanti
    # triangoli piccoli di cono e parapolvere vicino all'asse.
    lo, hi = np.percentile(t, 15), np.percentile(t, 85)
    r_alto = np.percentile(r[t >= hi], 95) if np.any(t >= hi) else 0
    r_basso = np.percentile(r[t <= lo], 95) if np.any(t <= lo) else 0
    if r_basso > r_alto:                               # il cono sta dalla parte delle t basse
        asse, e2 = -asse, -e2
    Rm = np.vstack([e1, e2, asse])
    if np.linalg.det(Rm) < 0:
        Rm[0] = -Rm[0]
    return P @ Rm.T


def immagine_stl(tri, w, h, sfondo, colore, ss=2):
    """Anteprima ombreggiata di un STL (vista assonometrica, algoritmo del pittore)."""
    W, H = max(w, 2) * ss, max(h, 2) * ss
    img = Image.new("RGB", (W, H), sfondo)
    if tri is None or len(tri) == 0:
        return img.resize((max(w, 2), max(h, 2)))
    P = tri - tri.reshape(-1, 3).mean(axis=0)
    P = orienta_driver(P)                         # asse del driver su +z, cono verso chi guarda
    # vista di tre quarti dal davanti: un po' da destra e dall'alto
    vz = np.array([0.30, 0.38, 0.875])
    vz /= np.linalg.norm(vz)
    vx = np.cross([0.0, 1.0, 0.0], vz)
    vx /= np.linalg.norm(vx)
    vy = np.cross(vz, vx)
    X, Y, Z = P @ vx, P @ vy, P @ vz
    span = max(np.ptp(X), np.ptp(Y), 1e-9)
    scala = 0.86 * min(W, H) / span
    cx, cy = (X.max() + X.min()) / 2, (Y.max() + Y.min()) / 2
    sx = W / 2 + (X - cx) * scala
    sy = H / 2 - (Y - cy) * scala
    nrm = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
    nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-12)
    luce = 0.55 * vz + 0.6 * vy + 0.35 * vx
    luce /= np.linalg.norm(luce)
    lum = 0.25 + 0.75 * np.abs(nrm @ luce)
    ordine = np.argsort(Z.mean(axis=1))                     # dal più lontano al più vicino
    base = np.array(matplotlib.colors.to_rgb(colore)) * 255
    d = ImageDraw.Draw(img)
    for i in ordine:
        c = tuple(int(x) for x in np.clip(base * lum[i], 0, 255))
        d.polygon([(sx[i, 0], sy[i, 0]), (sx[i, 1], sy[i, 1]), (sx[i, 2], sy[i, 2])], fill=c)
    return img.resize((max(w, 2), max(h, 2)), Image.LANCZOS)


def unisci(H_enc, H_frd, f, fm):
    """Merger: sotto fm la curva T/S (portata al livello dell'FRD in fm), sopra
    l'FRD, con una dissolvenza di mezza ottava."""
    i = int(np.argmin(np.abs(f - fm)))
    delta = np.abs(H_frd[i]) / max(np.abs(H_enc[i]), 1e-12)
    x = np.log2(f / fm) / 0.5 + 0.5                        # 0 → 1 in mezza ottava
    m = np.clip(x, 0, 1)
    m = m * m * (3 - 2 * m)
    return (1 - m) * H_enc * delta + m * H_frd


# Parametri Thiele-Small mostrati per ogni driver nella scheda ELETTRICA
CAMPI_TS = [("Fs", "Hz"), ("Qts", ""), ("Qes", ""), ("Qms", ""), ("Vas", "L"), ("Re", "Ω"),
            ("Le", "mH"), ("Sd", "cm²"), ("Mms", "g"), ("Cms", "mm/N"), ("BL", "T·m"), ("Xmax", "mm")]
# valori di partenza dalle schede Dayton (vuoto = da inserire)
TS_DEFAULT = {
    "Woofer": {"Fs": 40.5, "Qts": 0.38, "Qes": 0.41, "Qms": 5.19, "Re": 3.7, "Le": 0.47, "Sd": 143,
               "Mms": 19.2, "Cms": 0.81},
    "Midwoofer": {"Fs": 84.8, "Qts": 0.54, "Qes": 0.67, "Qms": 2.67, "Vas": 1.86, "Re": 3.0, "Le": 0.26,
                  "Cms": 0.95, "Xmax": 4},
    "Tweeter": {},
}


class App(tk.Tk):
    def __init__(self, ripristino=None):
        super().__init__()
        self.withdraw()                     # si mostra solo a layout finito (vedi main)
        # font e grafici seguono "tk scaling": 96 dpi × SCALA
        self.tk.call("tk", "scaling", SCALA * 96 / 72)
        self._riavvio = None
        self.title("Monitor FDM – Previsione modi e STL")
        self.geometry("1760x880")
        if ripristino and ripristino.get("pos"):     # riapre sullo stesso monitor di prima
            self.geometry("+%d+%d" % tuple(ripristino["pos"]))
        self._dpi = None          # la scala la sceglie main() in base allo schermo
        self.minsize(px(900), px(600))
        self.configure(bg=NERO)

        ft = primo_font_disponibile(self, FONT_TITOLI)
        fn = primo_font_disponibile(self, FONT_NUMERI)
        fm = primo_font_disponibile(self, FONT_TESTO)
        if holo():                    # tutto senza grazie, come nel mockup
            ft = fm = primo_font_disponibile(self, FONT_SANS)
        K = TESTO_K                   # tutti i caratteri ingranditi (richiesta: +50 %)
        self.f_etichetta = (fm, round(11 * K), "bold")
        self.f_mono_p = (fm, round(9 * K), "bold")
        self.f_titolo = (ft, round(12 * K), "bold")
        self.f_numero = (fn, round(11 * K), "bold")
        self.f_risultato = (fn, round(12 * K), "bold")
        self.f_pulsante = (ft, round(10 * K), "bold")
        self.f_piccolo = (ft, round(9 * K), "bold")
        if holo():                    # tratto più leggero
            self.f_etichetta, self.f_mono_p = (fm, round(11 * K)), (fm, round(9 * K))
            self.f_numero, self.f_pulsante, self.f_piccolo = (fn, round(11 * K)), (ft, round(10 * K)), (ft, round(9 * K))

        self.v = {k: tk.StringVar(value=f"{val:g}") for k, val in DEFAULT.items()}
        self.materiale = tk.StringVar(value="PETG")
        self.tipo_infill = tk.StringVar(value=TIPI_INFILL[0])
        self.risultati = {k: tk.StringVar(value="—") for k in list(COLORI_MODI) + list(COLORI_ALTRI)}
        self.risultati_n = {k: [tk.StringVar(value="") for _ in range(4)]
                            for k in list(COLORI_MODI) + list(COLORI_ALTRI)}
        self.n_modi = tk.StringVar(value="5")      # quanti modi per gruppo: 5, 10 o 20
        self.scorri_modi = tk.IntVar(value=0)     # primo modo mostrato nella tabella
        self._distinti = {}
        self.vincolo = tk.StringVar(value=VINCOLI[0])
        self.metodo = tk.StringVar(value=METODI[0])
        self.avvisi_crossover = tk.StringVar(value="")
        self._ultimi_modi = None
        self._modi_vecchi = tk.StringVar(value="")   # "si": parametri cambiati, premere RICALCOLA
        self.volume = tk.StringVar(value="—")
        self.stato = tk.StringVar(value="")
        self.modi = {k: [] for k in list(COLORI_MODI) + list(COLORI_ALTRI)}

        # driver: un set di variabili per ognuno dei MAX_DRIVER possibili
        self.n_driver = tk.IntVar(value=N_DRIVER_DEFAULT)
        self.driver_vars = []
        for d in DRIVER_DEFAULT[:MAX_DRIVER]:
            dv = {k: tk.StringVar(value=valore_driver_default(d, k))
                  for k in ["tipo", "camera"] + CAMPI_DRIVER}
            self.driver_vars.append(dv)
        self.driver_corrente = 0

        self.colore = tk.StringVar(value="Olografico")      # stile unico dell'app
        self.vista_cassa = tk.StringVar(value="Trasparente")  # "Trasparente" | "Pieno"
        self.bordi_cassa = tk.StringVar(value="si")           # "si" = spigoli luminosi visibili
        self.export_stl = tk.StringVar(value="Pannelli")      # "Solido unico" | "Pannelli"
        self.driver_reali = tk.BooleanVar(value=False)       # vista con gli STL veri dei driver
        self.driver_reali_txt = tk.StringVar(value="")       # "si" = pulsante acceso
        self.modo_stampa = tk.StringVar(value="")             # "attivo" in modalità STAMPA 3D
        self.pannello_stampa = None
        self.ax_stampa = None
        self.colore_cassa = tk.StringVar(value="")     # "" = colore del tema, altrimenti "#rrggbb"
        self.rinforzi = []                  # lista di dizionari di StringVar
        self.custom = {}                    # faccia -> variabili dell'infill custom del pannello
        self.fori_pannelli = {}             # faccia -> {"densita": %, "perimetri": n} attorno ai fori
        self.var_densita_fori = tk.IntVar(value=0)
        self.var_perimetri_fori = tk.IntVar(value=0)
        self._carico_slide = False
        self.nome_config = None
        self._istantanea = self.configurazione()
        self._storia, self._indice, self._ripristinando = [], -1, False

        # parti nascoste nella vista 3D e modalità "nascondi"
        self.nascosti, self.selezionati = set(), set()
        self.modo_nascondi = tk.StringVar(value="")
        self._sotto_cursore = None
        self._selezionabili = []
        self._ultimo_disegno = None
        self._pressione = None
        # sezione: modalità, piano scelto (XY, YZ, ZX), taglio attivo e anteprima
        self.modo_sezione = tk.StringVar(value="")
        self.piano_sezione = tk.StringVar(value="XY")
        self.sezione = None
        self._anteprima = None
        self._attesa_anteprima = None
        self._limiti = None                 # zoom della vista 3D (None = tutta la cassa)
        # seleziona: pannello scelto e piano della sua sezione nella sotto-finestra
        self.modo_seleziona = tk.StringVar(value="")
        self.pannello_scelto = None
        self.piano_pannello = tk.StringVar(value="XY")
        self._vista_pannello = None         # limiti di zoom della sotto-finestra
        self._dettaglio = None              # immagine ad alta risoluzione della parte visibile
        self._attesa_dettaglio = None
        self._trasposta_pannello = False
        self._finestra_corrente = None

        self._costruisci()
        self._aggiornamento_pendente = None
        variabili = list(self.v.values()) + [self.materiale, self.tipo_infill, self.n_driver]
        for dv in self.driver_vars:
            variabili += list(dv.values())
            dv["tipo"].trace_add("write", lambda *_: self.after_idle(self._ricostruisci_linguette))
            dv["camera"].trace_add("write", lambda *_: self.after_idle(self._aggiorna_campi_camera))
        variabili += [self.colore, self.colore_cassa, self.vista_cassa, self.bordi_cassa, self.vincolo, self.metodo]
        self.materiale.trace_add("write", lambda *_: self._proprieta_materiale())
        for var in variabili:
            var.trace_add("write", lambda *_: self._programma_aggiornamento())
        if ripristino is None:
            self.colore.set("Olografico")
            self._istantanea = self.configurazione()
        if ripristino:                             # riaperta dopo un cambio di tema
            self.applica_configurazione(ripristino["config"])
            self.nome_config, self._istantanea = ripristino["nome"], ripristino["istantanea"]
            if not ripristino.get("zoomed"):
                self.geometry(ripristino["geometria"])
            self._aggiorna_nome()
        self.colore.trace_add("write", lambda *_: self._controlla_tema())

        # all'avvio i modi si calcolano una volta, a finestra già pronta
        self._primo_calcolo = self.after(1, lambda: self.aggiorna(modi=True))
        barra_titolo_scura(self)

    # ------------------------------------------------ scala dell'interfaccia
    def misura_naturale(self):
        """Larghezza e altezza minime (in pixel veri) che servono perché nessun
        riquadro venga tagliato: le cornici "elastiche" chiedono lo spazio del
        loro contenuto, i grafici una misura minima ragionevole."""
        self.update_idletasks()
        cornici = []

        def cerca(w):
            for c in w.winfo_children():
                cerca(c)
                if isinstance(c, Cornice):
                    cornici.append(c)
        cerca(self)
        for _giro in range(4):                     # cornici dentro cornici: più passate
            for c in cornici:
                if c.winfo_manager():              # quelle nascoste non contano
                    c.configure(width=c.interno.winfo_reqwidth() + 2 * c.inset,
                                height=c.interno.winfo_reqheight() + 2 * c.inset)
            self.update_idletasks()
        return self.winfo_reqwidth(), self.winfo_reqheight()

    def mostra(self):
        """Mostra la finestra a tutto schermo, dopo che main() ha scelto la scala."""
        self.deiconify()
        if sys.platform == "win32":
            self.state("zoomed")
        else:
            larg, alt = self.winfo_screenwidth(), self.winfo_screenheight()
            self.geometry(f"{larg}x{alt - px(60)}+0+0")
        self.after(500, self._avvia_robogioggio)

    def _avvia_robogioggio(self):
        """L'assistente Robogioggio (vedi la sezione ROBOGIOGGIO): se qualcosa va
        storto l'app funziona lo stesso, solo senza di lui."""
        try:
            self.robogioggio = Robogioggio(self)
        except Exception as errore:
            rg_scrivi_errore("all'avvio")
            self.robogioggio = None
            self.stato.set(f"Robogioggio non avviato: {type(errore).__name__}: {errore}")

    # ---------------------------------------------------- mattoncini grafici
    def _frame(self, genitore, **kw):
        f = tk.Frame(genitore, bg=NERO, **kw)
        if holo():
            # arabeschi dietro ai contenitori fuori dai riquadri (dentro restano lisci)
            w, dentro = genitore, False
            while w is not None:
                if isinstance(w, (Cornice, tk.Canvas)):
                    dentro = True
                    break
                w = w.master
            if not dentro:
                sfondo_filigrana(f, self)
        return f

    def _etichetta(self, genitore, testo, **kw):
        kw.setdefault("font", self.f_etichetta)
        kw.setdefault("fg", ORO)
        return tk.Label(genitore, text=testo, bg=NERO, **kw)

    def _valore(self, genitore, variabile, **kw):
        kw.setdefault("font", self.f_risultato)
        return tk.Label(genitore, textvariable=variabile, bg=NERO, fg=ARGENTO, **kw)

    def _entry(self, genitore, chiave, larghezza=8):
        return Campo(genitore, self.v[chiave], larghezza, self.f_numero)

    def _pulsante(self, genitore, testo, variabile, larghezza_px):
        return Pulsante(genitore, testo, self.f_pulsante, larghezza_px, variabile=variabile, valore=testo)

    def _campo(self, genitore, riga, etichetta, chiave, unita):
        self._etichetta(genitore, etichetta).grid(row=riga, column=0, sticky="w", pady=4)
        e = self._entry(genitore, chiave)
        e.grid(row=riga, column=1, sticky="w", pady=4)
        self._etichetta(genitore, unita).grid(row=riga, column=2, sticky="w", padx=(6, 0))
        return e

    # ---------------------------------------------------------------- layout
    def _costruisci(self):
        self._barra_superiore()
        principale = self._frame(self)
        principale.pack(fill="both", expand=True, padx=14, pady=(10, 14))
        self._pagina_meccanica = principale
        # scheda ELETTRICA: fondo avorio, stesso stile; per ora solo l'interfaccia
        with tema("Oltremare"):
            self._pagina_elettrica = self._frame(self)
            self._costruisci_elettrica(self._pagina_elettrica)
        principale.columnconfigure(0, weight=2, uniform="col")
        principale.columnconfigure(1, weight=1, uniform="col")
        principale.rowconfigure(0, weight=1)

        sx, dx = self._frame(principale), self._frame(principale)
        sx.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        dx.grid(row=0, column=1, sticky="nsew", padx=(12, 0))
        self._colonna_sinistra(sx)
        self._colonna_destra(dx)

        basso = self._frame(principale)
        basso.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(10, 0))
        self.etichetta_stato = BarraStato(basso, self.stato, self.f_numero)
        self.etichetta_stato.pack(side="left")
        Pulsante(basso, "ESPORTA STL", self.f_pulsante, stato="disabled", forma="esagono").pack(side="right")
        Pulsante(basso, "ESPORTA MODI", self.f_pulsante, comando=self._esporta_modi,
                 forma="esagono").pack(side="right", padx=8)
        if holo():                    # arabeschi dorati negli spazi tra i riquadri
            sfondo_filigrana(self, self)            # gli altri contenitori la mettono in _frame

    def _mostra_guide(self, visibile):
        """Box GUIDE: solo in STAMPA 3D, nel riquadro CAD a destra dell'anteprima
        (così non ruba mai spazio ai RINFORZI)."""
        if visibile and self.modo_stampa.get():
            # in alto a destra, subito a sinistra del cubo delle viste
            self._riquadro_guide.place(relx=1.0, y=px(10), x=px(-10) - self.cubo.winfo_reqwidth() - px(16),
                                       anchor="ne")
            tk.Misc.lift(self._riquadro_guide)
        else:
            self._riquadro_guide.place_forget()

    # ================================================== scheda ELETTRICA
    def _costruisci_elettrica(self, pagina):
        """Interfaccia della scheda elettrica (come lo schizzo): risposta in
        frequenza e crossover a sinistra, i tre driver con parametri T/S e file
        FRD/ZMA a destra; sotto cassa, componenti dei filtri e modelli STL.
        Per ora è solo grafica: le funzioni arrivano dopo."""
        self.ve = {}                                   # variabili della scheda elettrica
        corpo = self._frame(pagina)
        corpo.pack(fill="both", expand=True, padx=14, pady=(10, 14))
        corpo.columnconfigure(0, weight=1, uniform="el")
        corpo.columnconfigure(1, weight=1, uniform="el")
        corpo.columnconfigure(2, weight=2, uniform="el")
        corpo.rowconfigure(0, weight=3)
        corpo.rowconfigure(1, weight=2)

        # --- risposta in frequenza
        c = Cornice(corpo, raggio=14, margine=4)
        c.grid(row=0, column=0, columnspan=2, sticky="nsew", padx=(0, 8), pady=(0, 8))
        TitoloCerchi(c.interno, "RISPOSTA IN FREQUENZA", self.f_titolo, 18).pack(anchor="w", pady=(0, 4))
        self.fig_el = Figure(figsize=(4.5, 2.0), dpi=100, facecolor=NERO)
        ax = self.fig_el.add_subplot(111)
        self.ax_el = ax
        self._stile_grafico_el(ax)
        self.canvas_el = FigureCanvasTkAgg(self.fig_el, master=c.interno)
        self.canvas_el.get_tk_widget().configure(bg=NERO, highlightthickness=0)
        self.canvas_el.get_tk_widget().pack(fill="both", expand=True)
        # riquadretto in basso a sinistra: TOTALE = solo la somma dei driver
        # TOTALE = somma dei driver · SINGOLI = curve dei driver (trasparenti se c'è il totale)
        # · Woofer / Midwoofer / Tweeter = quali curve singole si vedono
        fila = tk.Frame(c.interno, bg=NERO)
        fila.place(relx=0.0, rely=1.0, x=px(30), y=px(-1), anchor="sw")
        for chiave, testo, val in (("totale", "Totale", "0"), ("singoli", "Singoli", "1"),
                                   ("vedi_Woofer", "Woofer", "1"), ("vedi_Midwoofer", "Midwoofer", "1"),
                                   ("vedi_Tweeter", "Tweeter", "1"), ("solo_frd", "Solo FRD", "0")):
            self.ve[chiave] = tk.StringVar(value=val)
            # riquadretto sottile: un filo d'oro arrotondato da 1 px (non la cornice spessa)
            riq = tk.Canvas(fila, bg=NERO, highlightthickness=0, bd=0)
            sp = Spunta(riq, testo, self.ve[chiave], self.f_mono_p, lato=13)
            pw, ph = px(7), px(3)
            W, H = int(sp.winfo_reqwidth() + 2 * pw), int(sp.winfo_reqheight() + 2 * ph)
            riq.configure(width=W, height=H)
            rr = px(5)
            x1, y1 = W - 1, H - 1
            for x0_, y0_, a in ((0, 0, 90), (x1 - 2 * rr, 0, 0), (x1 - 2 * rr, y1 - 2 * rr, 270),
                                (0, y1 - 2 * rr, 180)):
                riq.create_arc(x0_, y0_, x0_ + 2 * rr, y0_ + 2 * rr, start=a, extent=90, style="arc",
                               outline=ORO_MEDIO, width=1)
            for xa, ya, xb, yb in ((rr, 0, x1 - rr, 0), (rr, y1, x1 - rr, y1), (0, rr, 0, y1 - rr),
                                   (x1, rr, x1, y1 - rr)):
                riq.create_line(xa, ya, xb, yb, fill=ORO_MEDIO, width=1)
            riq.create_window(pw, ph, window=sp, anchor="nw")
            riq.pack(side="left", padx=(0, px(8)) if chiave in ("singoli", "vedi_Tweeter") else (0, px(3)))
            self.ve[chiave].trace_add("write", lambda *_: (self._disegna_risposta_el(), self._aggiorna_nome()))

        # --- crossover (schema)
        c = Cornice(corpo, raggio=14, margine=4)
        c.grid(row=1, column=0, columnspan=2, sticky="nsew", padx=(0, 8), pady=(0, 8))
        TitoloCerchi(c.interno, "CROSSOVER", self.f_titolo, 18).pack(anchor="w", pady=(0, 4))
        self._costruisci_crossover(c.interno)

        # --- driver: parametri T/S e file FRD / ZMA
        # alto quanto il contenuto: sotto restano liberi gli arabeschi dello sfondo
        c = Cornice(corpo, raggio=14, margine=4, adatta=True)
        c.grid(row=0, column=2, rowspan=2, sticky="new")
        # sotto ai DRIVER: gli arabeschi coi riccioli che cadevano sotto il circuito
        self._corpo_el, self._cornice_driver = corpo, c
        self._fil_destra = tk.Label(corpo, bd=0, bg=NERO, highlightthickness=0)
        self._fil_attesa = None
        for w in (corpo, c):
            w.bind("<Configure>", lambda _e: self._programma_fil_destra(), add="+")
        TitoloCerchi(c.interno, "DRIVER", self.f_titolo, 18).pack(anchor="w", pady=(0, 6))
        self.anteprime_stl = {}
        for i, nome in enumerate(("Woofer", "Midwoofer", "Tweeter"), start=1):
            self._sezione_driver_el(c.interno, i, nome)

        # --- CASSA: il riquadro sta nella scheda Meccanica; qui restano solo le variabili
        for nome, val in (("Qtc", "—"), ("fc", "—"), ("Volume", "—"), ("Fb", "—"), ("Vb ob.", "—"),
                          ("Qa", "100"), ("Ql", "7"), ("Qtc ob.", "0.707")):
            self.ve["cassa_" + nome] = tk.StringVar(value=val)
            if nome in ("Qa", "Ql", "Qtc ob."):
                self.ve["cassa_" + nome].trace_add("write", lambda *_: self._programma_elettrica())

        # --- ANALISI POTENZA: accanto al crossover, stessa misura
        c = Cornice(corpo, raggio=14, margine=4)
        c.grid(row=1, column=2, sticky="nsew", pady=(0, 8))
        self._cornice_potenza = c
        c.bind("<Configure>", lambda _e: self._programma_fil_destra(), add="+")
        TitoloCerchi(c.interno, "ANALISI POTENZA", self.f_titolo, 18).pack(anchor="w", pady=(0, 4))
        self.fig_pot = Figure(figsize=(4.5, 2.0), dpi=100, facecolor=NERO)
        self.ax_pot = self.fig_pot.add_subplot(111)
        self.canvas_pot = FigureCanvasTkAgg(self.fig_pot, master=c.interno)
        self.canvas_pot.get_tk_widget().configure(bg=NERO, highlightthickness=0)
        self.canvas_pot.get_tk_widget().pack(fill="both", expand=True)
        fila = tk.Frame(c.interno, bg=NERO)
        fila.place(relx=0.0, rely=1.0, x=px(30), y=px(-1), anchor="sw")
        for chiave, testo, val in (("pot_totale", "Totale", "1"), ("pot_singoli", "Singoli", "1"),
                                   ("pot_Woofer", "Woofer", "1"), ("pot_Midwoofer", "Midwoofer", "1"),
                                   ("pot_Tweeter", "Tweeter", "1")):
            self.ve[chiave] = tk.StringVar(value=val)
            self._spunta_sottile(fila, testo, self.ve[chiave]).pack(
                side="left", padx=(0, px(8)) if chiave == "pot_singoli" else (0, px(3)))
            self.ve[chiave].trace_add("write", lambda *_: (self._disegna_potenza(), self._aggiorna_nome()))

        # --- COMPONENTI FILTRI: sotto al crossover, largo quanto lui, con lo slide orizzontale
        c = Cornice(corpo, raggio=12, margine=3, adatta="altezza")  # alta quanto l'elenco
        c.grid(row=2, column=0, columnspan=2, sticky="ew", padx=(0, 8))
        self._cornice_componenti = c
        f = c.interno
        TitoloCerchi(f, "COMPONENTI FILTRI", self.f_titolo, 15).pack(anchor="w", pady=(0, 6))
        self._xo_tela_lista = tk.Canvas(f, bg=NERO, highlightthickness=0, bd=0, height=px(60), width=px(300))
        self._xo_tela_lista.pack(fill="both", expand=True)
        self._xo_lista = self._frame(self._xo_tela_lista)
        self._xo_tela_lista.create_window(0, 0, window=self._xo_lista, anchor="nw")
        self._xo_slide = tk.Canvas(f, bg=NERO, highlightthickness=0, bd=0, height=px(12), cursor="hand2")
        self._xo_slide.pack(fill="x", pady=(4, 0))
        self._xo_lista.bind("<Configure>", lambda _e: self._xo_slide_aggiorna())
        self._xo_tela_lista.bind("<Configure>", lambda _e: self._xo_slide_aggiorna())
        self._xo_slide.bind("<Configure>", lambda _e: self._xo_slide_aggiorna())
        self._xo_slide.bind("<Button-1>", self._xo_slide_trascina)
        self._xo_slide.bind("<B1-Motion>", self._xo_slide_trascina)
        for w in (self._xo_tela_lista, self._xo_slide, self._xo_lista):
            w.bind("<MouseWheel>", lambda e: self._xo_slide_rotella(-1 if e.delta > 0 else 1))
            w.bind("<Button-4>", lambda _e: self._xo_slide_rotella(-1))
            w.bind("<Button-5>", lambda _e: self._xo_slide_rotella(1))

    def _spunta_sottile(self, genitore, testo, var):
        """Spunta dentro un riquadretto con filo d'oro da 1 px (come sotto la risposta)."""
        riq = tk.Canvas(genitore, bg=NERO, highlightthickness=0, bd=0)
        sp = Spunta(riq, testo, var, self.f_mono_p, lato=13)
        pw, ph = px(7), px(3)
        W, H = int(sp.winfo_reqwidth() + 2 * pw), int(sp.winfo_reqheight() + 2 * ph)
        riq.configure(width=W, height=H)
        rr = px(5)
        x1, y1 = W - 1, H - 1
        for x0_, y0_, a in ((0, 0, 90), (x1 - 2 * rr, 0, 0), (x1 - 2 * rr, y1 - 2 * rr, 270),
                            (0, y1 - 2 * rr, 180)):
            riq.create_arc(x0_, y0_, x0_ + 2 * rr, y0_ + 2 * rr, start=a, extent=90, style="arc",
                           outline=ORO_MEDIO, width=1)
        for xa, ya, xb, yb in ((rr, 0, x1 - rr, 0), (rr, y1, x1 - rr, y1), (0, rr, 0, y1 - rr),
                               (x1, rr, x1, y1 - rr)):
            riq.create_line(xa, ya, xb, yb, fill=ORO_MEDIO, width=1)
        riq.create_window(pw, ph, window=sp, anchor="nw")
        return riq

    # --- slide orizzontale dei COMPONENTI
    def _xo_slide_aggiorna(self):
        t, sl = self._xo_tela_lista, self._xo_slide
        Wc, Wl = max(t.winfo_width(), 1), max(self._xo_lista.winfo_reqwidth(), 1)
        t.configure(scrollregion=(0, 0, Wl, self._xo_lista.winfo_reqheight()))
        if int(t.cget("height")) != self._xo_lista.winfo_reqheight():      # alta quanto l'elenco
            t.configure(height=max(px(30), self._xo_lista.winfo_reqheight()))
        sl.delete("all")
        if Wl <= Wc:                                   # tutto visibile: niente slide
            t.xview_moveto(0)
            return
        Ws, H = max(sl.winfo_width(), 1), sl.winfo_height()
        a, b_ = t.xview()
        y = H / 2
        sl.create_line(px(4), y, Ws - px(4), y, fill=ORO_SCURO, width=max(1, px(2)), capstyle="round")
        x0, x1 = px(4) + a * (Ws - px(8)), px(4) + b_ * (Ws - px(8))
        sl.create_line(x0, y, x1, y, fill=ORO_MEDIO, width=max(4, px(7)), capstyle="round")

    def _xo_slide_trascina(self, e):
        t, sl = self._xo_tela_lista, self._xo_slide
        a, b_ = t.xview()
        Ws = max(sl.winfo_width() - px(8), 1)
        pos = (e.x - px(4)) / Ws - (b_ - a) / 2
        t.xview_moveto(min(max(pos, 0), 1 - (b_ - a)))
        self._xo_slide_aggiorna()

    def _xo_slide_rotella(self, verso):
        self._xo_tela_lista.xview_scroll(verso * 3, "units")
        self._xo_slide_aggiorna()

    def _disegna_potenza(self):
        """ANALISI POTENZA: potenza attiva su ciascun driver P = |V|²·Re(1/Z) e potenza
        totale erogata dal generatore (comprende quella persa in R e DCR)."""
        if not hasattr(self, "ax_pot"):
            return
        with tema("Oltremare"):
            ax = self.ax_pot
            ax.clear()
            ax.set_facecolor(NERO_CAMPO)
            for lato in ax.spines.values():
                lato.set_color(ORO_MEDIO)
            ax.set_xscale("log")
            ax.set_yscale("log")
            ax.set_xlim(20, 20000)
            ax.set_xticks([20, 50, 100, 200, 500, 1000, 2000, 5000, 10000, 20000])
            ax.set_xticklabels(["20", "50", "100", "200", "500", "1k", "2k", "5k", "10k", "20k"])
            ax.tick_params(colors=ARGENTO_SC, labelsize=8 * TESTO_K)
            ax.grid(True, which="major", color=ORO_SCURO, lw=0.6)
            ax.set_ylabel("W", color=ORO, fontsize=9 * TESTO_K)
            ax.set_xlabel("Hz", color=ORO, fontsize=9 * TESTO_K, loc="right")
            self.fig_pot.subplots_adjust(left=0.10, right=0.98, top=0.95, bottom=0.22)
            sim = self._xo_simula()
            if sim is None or sim[1]:
                testo = "metti generatore e driver nel CROSSOVER" if sim is None else \
                    "potenza non calcolata: " + "; ".join(sim[1][:2])
                ax.set_yscale("linear")
                ax.set_yticks([])
                ax.text(0.5, 0.5, testo, transform=ax.transAxes, ha="center", va="center",
                        color=ARGENTO_SC, fontsize=9 * TESTO_K)
                self.canvas_pot.draw_idle()
                return
            risultati, _err, impedenze, p_in = sim
            curve = []
            if self.ve["pot_singoli"].get() == "1":
                for _k, nome, V in risultati:
                    if self.ve.get(f"pot_{nome}", tk.StringVar(value="1")).get() != "1":
                        continue
                    P = np.abs(V) ** 2 * np.real(1 / impedenze[nome])
                    ax.plot(GRIGLIA_F, np.maximum(P, 1e-9), color=self.COLORI_EL.get(nome, ORO), lw=1.6,
                            label=nome)
                    curve.append(P)
            if self.ve["pot_totale"].get() == "1" and p_in is not None:
                ax.plot(GRIGLIA_F, np.maximum(p_in, 1e-9), color="#f1dea6", lw=1.9, label="Totale", zorder=5)
                curve.append(p_in)
            if curve:
                alto = max(float(np.max(c_)) for c_ in curve)
                ax.set_ylim(alto / 1e4, alto * 2)
                vin = next((float(c_.get("valore", 2.83)) for c_ in self.circuito["comp"] if c_["tipo"] == "G"),
                           2.83)
                ax.text(0.01, 0.98, f"potenza attiva con Vin = {vin:g} V", transform=ax.transAxes,
                        ha="left", va="top", fontsize=8 * TESTO_K, color=ORO)
                leg = ax.legend(loc="lower center", fontsize=8 * TESTO_K, frameon=False, ncol=4)
                for t in leg.get_texts():
                    t.set_color(ARGENTO)
            self.canvas_pot.draw_idle()


    def _stile_grafico_el(self, ax):
        """Grafico della risposta: assi su fondo avorio, griglia dorata leggera."""
        ax.clear()
        ax.set_facecolor(NERO_CAMPO)
        for lato in ax.spines.values():
            lato.set_color(ORO_MEDIO)
        ax.set_xscale("log")
        ax.set_xlim(20, 20000)
        ax.set_ylim(60, 100)
        ax.set_xticks([20, 50, 100, 200, 500, 1000, 2000, 5000, 10000, 20000])
        ax.set_xticklabels(["20", "50", "100", "200", "500", "1k", "2k", "5k", "10k", "20k"])
        ax.tick_params(colors=ARGENTO_SC, labelsize=8 * TESTO_K)
        ax.grid(True, which="major", color=ORO_SCURO, lw=0.6)
        ax.grid(True, which="minor", axis="x", color=ORO_SCURO, lw=0.3, alpha=0.6)
        ax.set_ylabel("dB", color=ORO, fontsize=9 * TESTO_K)
        ax.set_xlabel("Hz", color=ORO, fontsize=9 * TESTO_K, loc="right")   # al centro ci sono le spunte
        ax.text(0.5, 0.5, "carica i file FRD dei driver", transform=ax.transAxes, ha="center", va="center",
                color=ARGENTO_SC, fontsize=10 * TESTO_K)
        self.fig_el.subplots_adjust(left=0.07, right=0.98, top=0.95, bottom=0.18)

    def _sezione_driver_el(self, genitore, n, nome):
        """Un driver: titolo, parametri T/S in griglia, a destra i file FRD e ZMA."""
        sez = self._frame(genitore)
        sez.pack(fill="x", pady=(2, 6))
        sez.columnconfigure(1, weight=1)
        testa = self._frame(sez)
        testa.grid(row=0, column=0, sticky="w")
        # triangolino nero: apre/chiude la tendina con le tre curve del driver
        freccia = tk.Label(testa, text="▼", bg=NERO, fg=ORO_CHIARO, font=(self.f_etichetta[0], round(12 * TESTO_K)),
                           cursor="hand2")
        freccia.pack(side="left", padx=(0, 6))
        tk.Label(testa, text=f"DRIVER {n} · {nome.upper()}", bg=NERO, fg=ORO_CHIARO,
                 font=self.f_etichetta).pack(side="left")
        tendina = self._frame(sez)
        self._tendine = getattr(self, "_tendine", {})
        self._tendine[nome] = {"frame": tendina, "freccia": freccia, "aperta": False, "fig": None}
        freccia.bind("<Button-1>", lambda _e: self._apri_tendina(nome))
        griglia = self._frame(sez)
        griglia.grid(row=1, column=0, sticky="w", pady=(4, 0))
        self._tendine[nome]["griglia"] = griglia
        for k, (par, unita) in enumerate(CAMPI_TS):
            r, cc = divmod(k, 4)
            chiave = f"{nome}_{par}"
            val = TS_DEFAULT.get(nome, {}).get(par)
            self.ve[chiave] = tk.StringVar(value="" if val is None else f"{val:g}")
            self._etichetta(griglia, par, font=self.f_mono_p).grid(row=r, column=3 * cc, sticky="e",
                                                                   padx=(8 if cc else 0, 4), pady=1)
            Campo(griglia, self.ve[chiave], 5, self.f_numero).grid(row=r, column=3 * cc + 1, pady=1)
            self._etichetta(griglia, unita, font=self.f_mono_p, fg=ARGENTO_SC).grid(row=r, column=3 * cc + 2,
                                                                                   sticky="w", padx=(3, 0))
        sez.columnconfigure(1, weight=0)
        sez.columnconfigure(3, weight=1)
        file_f = self._frame(sez)                     # subito dopo la tabella dei T/S
        file_f.grid(row=1, column=1, sticky="nw", padx=(12, 0), pady=(4, 0))
        for tipo in ("FRD", "ZMA"):                   # pulsante + nome del file caricato
            self.ve[f"{nome}_{tipo}"] = tk.StringVar(value="nessun file")
            r = self._frame(file_f)
            r.pack(anchor="w", pady=(0, 6))
            Pulsante(r, tipo, self.f_piccolo, 52,
                     comando=lambda t=tipo: self._carica_file_driver(nome, t)).pack(side="left")
            tk.Label(r, textvariable=self.ve[f"{nome}_{tipo}"], bg=NERO, fg=ARGENTO_SC, font=self.f_mono_p,
                     width=14, anchor="w").pack(side="left", padx=(6, 0))
        # impedenza nel box (dai T/S + volume) al posto di quella in aria libera, per il crossover
        self.ve[f"{nome}_zma_cassa"] = tk.StringVar(value="0")
        Spunta(file_f, "ZMA in cassa", self.ve[f"{nome}_zma_cassa"], self.f_mono_p, lato=13).pack(
            anchor="w", pady=(0, 2))
        self.ve[f"{nome}_zma_cassa"].trace_add("write", lambda *_: (self._disegna_risposta_el(),
                                                                   self._aggiorna_nome()))
        for par, _u in CAMPI_TS:
            self.ve[f"{nome}_{par}"].trace_add("write", lambda *_: self._programma_elettrica())
        # icona del driver: mostra l'STL in 3D; clic = scegli il file, al passaggio si scurisce
        chiave_stl = {"Woofer": "WOOFER", "Midwoofer": "MID", "Tweeter": "TWEETER"}[nome]
        self.ve[f"stl_nome_{chiave_stl}"] = tk.StringVar(value="")
        riq = Cornice(sez, raggio=10, margine=2)
        riq.grid(row=0, column=2, rowspan=2, sticky="nsew", padx=(10, 0))
        sez.columnconfigure(2, weight=1, minsize=px(124))
        sez.columnconfigure(3, weight=0)
        tela = tk.Canvas(riq.interno, bg=NERO, highlightthickness=0, bd=0, width=px(104), height=px(96),
                         cursor="hand2")
        tela.pack(fill="both", expand=True)
        tipo_icona = {"Woofer": "woofer", "Midwoofer": "medio", "Tweeter": "tweeter"}[nome]
        tema_t = TEMA
        tela.bind("<Configure>", lambda e, k=chiave_stl, t=tipo_icona, tt=tema_t: self._anteprima_stl(k, t, tt))
        tela.bind("<Enter>", lambda e: e.widget.create_rectangle(
            0, 0, e.widget.winfo_width(), e.widget.winfo_height(), fill="#000000", stipple="gray25",
            outline="", tags="ombra"))
        tela.bind("<Leave>", lambda e: e.widget.delete("ombra"))
        tela.bind("<Button-1>", lambda e, k=chiave_stl: self._carica_stl(k))
        self.anteprime_stl[chiave_stl] = tela
        self._tendine[nome]["stl"] = riq

    def _carica_file_driver(self, nome, tipo):
        """Sceglie il file FRD (risposta) o ZMA (impedenza) di un driver.
        Per ora ne ricorda solo il nome: la lettura arriva con le funzioni."""
        percorso = filedialog.askopenfilename(
            title=f"{tipo} – {nome}", filetypes=[(f"File {tipo}", f"*.{tipo.lower()}"), ("Tutti i file", "*.*")])
        if percorso:
            try:
                dati = leggi_frd(percorso)
            except (OSError, ValueError) as ex:
                Dialogo(self, "File non letto", f"{Path(percorso).name}: {ex}", [("OK", None)])
                return
            self.ve[f"{nome}_{tipo}"].set(Path(percorso).name)
            self.ve[f"{nome}_{tipo}_percorso"] = percorso
            self.ve[f"{nome}_{tipo}_dati"] = dati
            self._programma_elettrica()

    def _apri_tendina(self, nome):
        """Apre o chiude la tendina del driver: datasheet, enclosure, diffraction."""
        td = self._tendine[nome]
        td["aperta"] = not td["aperta"]
        if td["aperta"]:                     # una tendina alla volta: il riquadro non trabocca
            for altro, t2 in self._tendine.items():
                if altro != nome and t2["aperta"]:
                    self._apri_tendina(altro)
        with tema("Oltremare"):
            if td["aperta"]:
                td["freccia"].configure(text="▲")
                if td["fig"] is None:
                    riq = Cornice(td["frame"], raggio=10, margine=2)
                    riq.pack(fill="both", expand=True)
                    td["fig"] = Figure(figsize=(5.2, 1.8), dpi=100, facecolor=NERO)
                    td["ax"] = td["fig"].add_subplot(111)
                    td["canvas"] = FigureCanvasTkAgg(td["fig"], master=riq.interno)
                    td["canvas"].get_tk_widget().configure(bg=NERO, highlightthickness=0)
                    td["canvas"].get_tk_widget().pack(fill="both", expand=True)
                td["frame"].grid(row=2, column=0, columnspan=3, sticky="ew", pady=(6, 0))
                self._disegna_tendina(nome)
            else:
                td["freccia"].configure(text="▼")
                td["frame"].grid_remove()
        # con una tendina aperta gli altri driver mostrano solo il titolo (tutto entra nel riquadro)
        aperta = any(t2["aperta"] for t2 in self._tendine.values())
        for altro, t2 in self._tendine.items():
            if aperta and not t2["aperta"]:
                t2["griglia"].grid_remove()
                t2["stl"].grid_remove()
            else:
                t2["griglia"].grid()
                t2["stl"].grid()

    def _programma_elettrica(self):
        if getattr(self, "_attesa_el", None):
            self.after_cancel(self._attesa_el)
        self._attesa_el = self.after(250, self._calcola_elettrica)

    def _ts_driver(self, nome):
        ts = {}
        for par, _u in CAMPI_TS:
            try:
                ts[par] = float(self.ve[f"{nome}_{par}"].get().replace(",", "."))
            except ValueError:
                ts[par] = None
        return ts

    def _calcola_elettrica(self):
        """Per ogni driver: FRD del datasheet, risposta in cassa (T/S + volume
        dalla scheda Meccanica), diffrazione del frontale e curva finale."""
        self._attesa_el = None
        f = GRIGLIA_F
        p, err = self.leggi_parametri()
        if p is None or err:
            return
        drivers, _e, _a = self.leggi_driver(p["X"], p["Y"], p["Z"], p["raccordo"], p["spessore"])
        dim = (p["X"], p["Y"], p["Z"])
        t = p["spessore"]
        try:
            vol = float(self.volume.get())
        except ValueError:
            vol = None
        try:
            Qa = float(self.ve["cassa_Qa"].get().replace(",", "."))
            Ql = float(self.ve["cassa_Ql"].get().replace(",", "."))
        except ValueError:
            Qa, Ql = 100.0, 7.0
        porta = (p["porta_d"], p["porta_l"]) if p.get("porta_d", 0) > 0 else None
        self._curve_el = {}
        for i, nome in enumerate(("Woofer", "Midwoofer", "Tweeter")):
            ts = self._ts_driver(nome)
            d = drivers[i][1] if i < len(drivers) else None
            curve, note = {}, []
            # volume della cassa per questo driver
            if nome == "Tweeter":
                Vb, porta_d = None, None                      # retro chiuso: schermo infinito
            elif d is not None and d.get("camera"):
                a_n = ASSI_FACCIA[d["_faccia"]][0]
                Vb = np.pi * (d["d_camera"] / 2) ** 2 * max(dim[a_n] - 2 * t, 0) / 1e6
                porta_d = None
            else:
                Vb, porta_d = vol, porta
            # datasheet
            dati = self.ve.get(f"{nome}_FRD_dati")
            if dati is not None:
                fr, mag, fase = dati
                mg = su_griglia_db(fr, mag)
                ph = su_griglia(fr, np.degrees(np.unwrap(np.radians(fase)))) if fase is not None else fase_minima(f, mg)
                curve["datasheet"] = complesso(mg, ph)
                curve["_range"] = (fr[0], fr[-1])
            # enclosure
            try:
                H, info = risposta_enclosure(ts, Vb, f, porta_d, Qa, Ql)
                curve["enclosure"] = H
                curve["_info"] = info
            except ValueError as ex:
                note.append(f"enclosure: {ex}")
            # diffrazione del frontale (faccia su cui sta il driver)
            if d is not None:
                _a_n, iu, iv = ASSI_FACCIA[d["_faccia"]]
                Sd = ts.get("Sd")
                Dd = 2 * np.sqrt(Sd * 100 / np.pi) if Sd else 0.8 * d["foro"]
                D = diffrazione(f, dim[iu], dim[iv], d["_uv"][0], d["_uv"][1], Dd, p["raccordo"])
                curve["D"] = D
                if "datasheet" in curve:
                    curve["diffraction"] = curve["datasheet"] * D
                # curva finale: unione T/S + FRD, poi il frontale
                if "enclosure" in curve and "datasheet" in curve:
                    fc = curve["_info"].get("fb") or curve["_info"].get("fc") or 50
                    fm = float(np.clip(3 * fc, 1.2 * curve["_range"][0], 500))
                    curve["finale"] = unisci(curve["enclosure"], curve["datasheet"], f, fm) * D
                    curve["_fm"] = fm
                elif "enclosure" in curve:
                    curve["finale"] = curve["enclosure"] * D
                elif "datasheet" in curve:
                    curve["finale"] = curve["diffraction"]
            # fase della curva finale = fase MINIMA del suo modulo, come fanno i merger
            # (VituixCAD compreso): la fase dei file FRD contiene spesso un ritardo di
            # misura arbitrario, diverso per ogni driver, che nella somma crea buchi finti
            if "finale" in curve:
                mdb = 20 * np.log10(np.maximum(np.abs(curve["finale"]), 1e-9))
                curve["finale"] = complesso(mdb, fase_minima(f, mdb))
            curve["_note"] = note
            self._curve_el[nome] = curve
        # riquadro CASSA: woofer
        info = self._curve_el["Woofer"].get("_info", {})
        self.ve["cassa_Qtc"].set(f"{info['Qtc']:.2f}" if "Qtc" in info else "—")
        self.ve["cassa_fc"].set(f"{info['fc']:.0f}" if "fc" in info and "fb" not in info else "—")
        # volume per il Qtc obiettivo: Vb = Vas / ((Qtc/Qts)² − 1)
        try:
            qob = float(self.ve["cassa_Qtc ob."].get().replace(",", "."))
            tw = ts_completi(self._ts_driver("Woofer"))
            rap = (qob / tw["Qts"]) ** 2 - 1
            self.ve["cassa_Vb ob."].set(f"{tw['Vas'] / rap:.1f}" if rap > 0 else "—")
        except (ValueError, KeyError, ZeroDivisionError):
            self.ve["cassa_Vb ob."].set("—")
        self.ve["cassa_Volume"].set(f"{vol:.2f}" if vol else "—")
        # Fb esiste solo con la porta reflex (Ø porta > 0 nella scheda Meccanica)
        self.ve["cassa_Fb"].set(f"{info['fb']:.1f}" if "fb" in info else ("chiusa" if info else "—"))
        self._disegna_risposta_el()
        for nome, td in getattr(self, "_tendine", {}).items():
            if td["aperta"]:
                self._disegna_tendina(nome)
        if hasattr(self, "_istantanea"):
            self._aggiorna_nome()                # l'asterisco delle modifiche vale anche qui

    COLORI_EL = {"Woofer": "#ff8a65", "Midwoofer": "#64b5f6", "Tweeter": "#81c784"}

    def _limiti_db(self, curve):
        livelli = [20 * np.log10(np.maximum(np.abs(c), 1e-9)) for c in curve]
        if not livelli:
            return 60, 100
        top = max(np.percentile(l[(GRIGLIA_F > 30) & (GRIGLIA_F < 15000)], 99) for l in livelli)
        top = 5 * np.ceil((top + 4) / 5)
        return top - 40, top

    def _disegna_risposta_el(self):
        """Grafico grande: la curva finale di ogni driver."""
        with tema("Oltremare"):
            ax = self.ax_el
            self._stile_grafico_el(ax)
            for t in list(ax.texts):
                t.remove()
            tracciate = []
            # Solo FRD: il file del datasheet così com'è (come un driver in VituixCAD senza
            # cassa né frontale); altrimenti la curva finale (FRD + cassa + diffraction)
            chiave_curva = "datasheet" if self.ve["solo_frd"].get() == "1" else "finale"
            finali = {nome: curve.get(chiave_curva, curve.get("finale"))
                      for nome, curve in self._curve_el.items() if "finale" in curve}
            finali, avviso, col_crossover = self._xo_applica(finali)
            totale = self.ve["totale"].get() == "1" and finali
            if self.ve["singoli"].get() == "1":
                for nome, H in finali.items():
                    if self.ve[f"vedi_{nome.split(' ')[0]}"].get() != "1":
                        continue
                    ax.plot(GRIGLIA_F, 20 * np.log10(np.maximum(np.abs(H), 1e-9)),
                            color=self.COLORI_EL[nome.split(" ")[0]],
                            lw=1.3 if totale else 1.6, alpha=0.4 if totale else 1.0, label=nome)
                    tracciate.append(H)
            if totale:
                # somma complessa (con la fase) delle risposte di tutti i driver
                # senza crossover la polarità si applica qui; col crossover è già nella tensione
                invertiti = set() if col_crossover else \
                    {c["nome"] for c in self.circuito["comp"] if c["tipo"] == "S" and c.get("inverti")}
                somma = np.sum([-H if nome in invertiti else H for nome, H in finali.items()], axis=0)
                ax.plot(GRIGLIA_F, 20 * np.log10(np.maximum(np.abs(somma), 1e-9)), color="#f1dea6",
                        lw=1.9, label="Totale", zorder=5)
                tracciate.append(somma)
            if tracciate:
                ax.set_ylim(*self._limiti_db(tracciate))
                leg = ax.legend(loc="lower center", fontsize=8 * TESTO_K, frameon=False, ncol=4)
                errore = avviso.startswith("crossover non calcolato")
                ax.text(0.01, 0.98, (avviso + " — curve SENZA filtro") if errore else avviso,
                        transform=ax.transAxes, ha="left", va="top", fontsize=10 * TESTO_K if errore else 8,
                        fontweight="bold" if errore else "normal",
                        color="#ff8a65" if errore else ORO if col_crossover else ARGENTO_SC,
                        bbox=dict(boxstyle="round,pad=0.35", fc=NERO, ec="#ff8a65", lw=1) if errore else None)
                for t in leg.get_texts():
                    t.set_color(ORO)
            else:
                ax.text(0.5, 0.5, "spunta Totale o Singoli per vedere le curve" if finali else
                        "inserisci i T/S o carica i file FRD dei driver", transform=ax.transAxes,
                        ha="center", va="center", color=ARGENTO_SC, fontsize=10 * TESTO_K)
            self.canvas_el.draw_idle()
            self.after_idle(self._disegna_potenza)

    def _disegna_tendina(self, nome):
        td = self._tendine[nome]
        if td["fig"] is None:
            return
        curve = getattr(self, "_curve_el", {}).get(nome, {})
        with tema("Oltremare"):
            ax = td["ax"]
            ax.clear()
            ax.set_facecolor(NERO_CAMPO)
            for lato in ax.spines.values():
                lato.set_color(ORO_MEDIO)
            ax.set_xscale("log")
            ax.set_xlim(20, 20000)
            ax.set_xticks([20, 50, 100, 200, 500, 1000, 2000, 5000, 10000, 20000])
            ax.set_xticklabels(["20", "50", "100", "200", "500", "1k", "2k", "5k", "10k", "20k"])
            ax.tick_params(colors=ARGENTO_SC, labelsize=7 * TESTO_K)
            ax.grid(True, which="major", color=ORO_SCURO, lw=0.5)
            stili = [("datasheet", "Datasheet", "#c9c2ae", "-", 1.2),
                     ("enclosure", "Enclosure (T/S)", "#ff8a65", "--", 1.4),
                     ("diffraction", "Diffraction", "#64b5f6", "-", 1.6)]
            presenti = []
            for chiave, etich, col, ls, lw in stili:
                if chiave in curve:
                    ax.plot(GRIGLIA_F, 20 * np.log10(np.abs(curve[chiave])), color=col, ls=ls, lw=lw, label=etich)
                    presenti.append(curve[chiave])
            ax.set_ylim(60, 100)
            if presenti:
                ax.set_ylim(*self._limiti_db(presenti))
                leg = ax.legend(loc="lower right", fontsize=7 * TESTO_K, frameon=False)
                for t in leg.get_texts():
                    t.set_color(ORO)
            info = curve.get("_info", {})
            righe = []
            if info:
                righe.append(f"{info['tipo']}" + (f" · fc {info['fc']:.0f} Hz" if 'fc' in info and info['tipo'] != 'reflex' else "")
                             + (f" · Qtc {info['Qtc']:.2f}" if 'Qtc' in info else "")
                             + (f" · Fb {info['fb']:.0f} Hz" if 'fb' in info else "")
                             + f" · {info['L283']:.1f} dB a 2,83 V")
            if "datasheet" not in curve:
                righe.append("carica il file FRD per datasheet e diffraction")
            righe += curve.get("_note", [])
            ax.text(0.01, 0.97, "\n".join(righe), transform=ax.transAxes, ha="left", va="top", fontsize=7 * TESTO_K,
                    color=ORO)
            ax.set_ylabel("dB", color=ORO, fontsize=8 * TESTO_K)
            td["fig"].subplots_adjust(left=0.08, right=0.99, top=0.95, bottom=0.2)
            td["canvas"].draw_idle()

    def _carica_stl(self, nome):
        """Sceglie il modello STL di un driver (anteprima in arrivo)."""
        percorso = filedialog.askopenfilename(title=f"STL – {nome}",
                                              filetypes=[("Modelli STL", "*.stl"), ("Tutti i file", "*.*")])
        if not percorso:
            return
        try:
            tri = leggi_stl(percorso)
        except (OSError, ValueError) as ex:
            Dialogo(self, "STL non letto", f"{Path(percorso).name}: {ex}", [("OK", None)])
            return
        self.ve[f"stl_{nome}"] = percorso
        self.ve[f"stl_tri_{nome}"] = tri
        if f"stl_nome_{nome}" in self.ve:
            self.ve[f"stl_nome_{nome}"].set(Path(percorso).name)
        if self.driver_reali.get():
            self._ridisegna_3d()
        self._aggiorna_nome()
        self._anteprima_stl(nome, None, "Oltremare")

    def _anteprima_stl(self, nome, tipo, nome_tema):
        """Riquadro del driver: anteprima dell'STL caricato, altrimenti l'icona."""
        tela = self.anteprime_stl[nome]
        tri = self.ve.get(f"stl_tri_{nome}")
        if tri is None:
            self._icona_driver(tela, tipo or {"WOOFER": "woofer", "MID": "medio"}.get(nome, "tweeter"), nome_tema)
            return
        with tema(nome_tema):
            w, h = tela.winfo_width(), tela.winfo_height()
            if w < 10 or h < 10:
                return
            img = immagine_stl(tri, w, h, NERO, "#c9a86a")
            tela.delete("all")
            tela._img = ImageTk.PhotoImage(img)
            tela.create_image(0, 0, image=tela._img, anchor="nw")

    def _icona_driver(self, tela, tipo, nome_tema):
        """Disegno segnaposto del driver nel riquadro STL (cerchi concentrici)."""
        with tema(nome_tema):
            tela.delete("icona")
            w, h = tela.winfo_width(), tela.winfo_height()
            cx, cy = w / 2, h / 2 - px(4)
            R = min(w, h) * (0.38 if tipo == "woofer" else 0.32 if tipo == "medio" else 0.24)
            for fr, col, lw in ((1.0, ORO_MEDIO, 2), (0.78, ORO_SCURO, 1), (0.55, ORO_MEDIO, 1),
                                (0.22, ORO, 1)):
                r = R * fr
                tela.create_oval(cx - r, cy - r, cx + r, cy + r, outline=col, width=px(lw), tags="icona")
            tela.create_text(cx, cy + R + px(10), text="carica STL", fill=ARGENTO_SC,
                             font=self.f_mono_p, tags="icona")

    # ------------------------------------------------ editor del CROSSOVER
    def _costruisci_crossover(self, genitore):
        """A sinistra la tavolozza dei componenti (riquadri blu, simbolo d'oro),
        a destra il foglio del circuito. Clic su un simbolo e poi nel foglio =
        lo si posiziona; trascinando un componente lo si sposta; trascinando dal
        vuoto si tira un filo; doppio clic = ruota; tasto destro = elimina."""
        self._tema_xo = TEMA
        self.circuito = {"comp": [], "fili": []}
        self._xo_azzera_storia()
        self._xo_strumento = None
        self._xo_azione = None
        self._xo_sotto = None
        riga = self._frame(genitore)
        riga.pack(fill="both", expand=True)
        tav = self._frame(riga)
        tav.pack(side="left", fill="y", padx=(0, 8))
        self._xo_tessere = {}
        lato = px(50)
        for i, tipo in enumerate(("G", "L", "R", "C", "S", "M")):
            t = tk.Canvas(tav, width=lato, height=lato, bg=NERO, highlightthickness=0, bd=0, cursor="hand2")
            t.grid(row=i // 2, column=i % 2, padx=px(2), pady=px(2))
            t.bind("<Enter>", lambda e, k=tipo: self._disegna_tessera(k, sopra=True))
            t.bind("<Leave>", lambda e, k=tipo: self._disegna_tessera(k))
            t.bind("<Button-1>", lambda e, k=tipo: self._scegli_strumento(k))
            self._xo_tessere[tipo] = t
            self._disegna_tessera(tipo)
        self.tela_schema = tk.Canvas(riga, bg=NERO, highlightthickness=0, bd=0,
                                     width=px(300), height=px(150))
        self.tela_schema.pack(side="left", fill="both", expand=True)
        ts = self.tela_schema
        ts.bind("<Configure>", lambda e: self._disegna_circuito())
        ts.bind("<Button-1>", self._xo_premi)
        ts.bind("<B1-Motion>", self._xo_trascina)
        ts.bind("<ButtonRelease-1>", self._xo_rilascia)
        ts.bind("<Double-Button-1>", self._xo_doppio)
        # rotella sopra un componente = valore su/giù (Ctrl = passi 10 volte più fini)
        ts.bind("<MouseWheel>", lambda e: self._xo_rotella(e, 1 if e.delta > 0 else -1))
        ts.bind("<Button-4>", lambda e: self._xo_rotella(e, 1))
        ts.bind("<Button-5>", lambda e: self._xo_rotella(e, -1))
        self._xo_rotella_attesa = None
        self.bind_all("<KeyPress-r>", self._xo_tasto_r, add="+")
        self.bind_all("<KeyPress-R>", self._xo_tasto_r, add="+")
        self._xo_editor = None
        ts.bind("<Button-3>", self._xo_elimina)
        ts.bind("<Motion>", self._xo_muovi)
        ts.bind("<Leave>", lambda e: self._xo_muovi(None))

    XO_NOMI = {"G": "Generatore", "L": "Induttanza", "R": "Resistenza", "C": "Condensatore",
               "S": "Altoparlante", "M": "Massa"}
    XO_ROT = {"G": 1, "L": 0, "R": 0, "C": 1, "S": 1, "M": 1}     # orientamento di partenza

    @staticmethod
    def _xo_linee(tipo, inverti=False):
        """Simbolo come polilinee in coordinate locali (s lungo i morsetti, n di
        traverso), in passi di griglia. I due morsetti stanno in s=0 e s=4
        (la massa ne ha uno solo, in s=0)."""
        if tipo == "L":
            pts = [(0, 0), (0.6, 0)]
            for k in range(4):
                c = 0.95 + 0.7 * k
                for a in np.linspace(np.pi, 0, 12):
                    pts.append((c + 0.35 * np.cos(a), -0.45 * np.sin(a)))
            return [pts + [(3.4, 0), (4, 0)]]
        if tipo == "R":
            zig = [(1 + k / 6 * 2, (0.35 if k % 2 else -0.35) if 0 < k < 7 else 0) for k in range(0, 7)]
            return [[(0, 0)] + zig + [(3, 0), (4, 0)]]
        if tipo == "C":
            return [[(0, 0), (1.8, 0)], [(1.8, -0.6), (1.8, 0.6)], [(2.2, -0.6), (2.2, 0.6)], [(2.2, 0), (4, 0)]]
        if tipo == "G":
            a = np.linspace(0, 2 * np.pi, 33)
            cerchio = list(zip(2 + 0.7 * np.cos(a), 0.7 * np.sin(a)))
            n = np.linspace(-0.42, 0.42, 17)
            onda = list(zip(2 - 0.22 * np.sin(n / 0.42 * np.pi), n))
            return [[(0, 0), (1.3, 0)], cerchio, onda, [(2.7, 0), (4, 0)],
                    [(0.75, 0.35), (0.75, 0.65)], [(0.6, 0.5), (0.9, 0.5)]]
        if tipo == "S":
            sp = 3.25 if inverti else 0.75             # il "+" sul morsetto collegato al +
            linee = [[(0, 0), (1.5, 0)], [(2.5, 0), (4, 0)],
                     [(1.5, 0.3), (2.5, 0.3), (2.5, -0.3), (1.5, -0.3), (1.5, 0.3)],
                     [(1.5, -0.3), (1.0, -1.0), (3.0, -1.0), (2.5, -0.3)],
                     [(sp, 0.35), (sp, 0.65)], [(sp - 0.15, 0.5), (sp + 0.15, 0.5)]]
            for rr in (0.35, 0.65):
                a = np.linspace(-0.7, 0.7, 9)
                linee.append(list(zip(2 + (0.6 + rr) * np.sin(a), -1.0 - rr * np.cos(a) * 0.9)))
            return linee
        # massa
        return [[(0, 0), (0.8, 0)], [(0.8, -0.6), (0.8, 0.6)], [(1.05, -0.4), (1.05, 0.4)],
                [(1.3, -0.2), (1.3, 0.2)]]

    @staticmethod
    def _xo_assi(rot):
        d = [(1, 0), (0, 1), (-1, 0), (0, -1)][rot % 4]
        return np.array(d, float), np.array((-d[1], d[0]), float)

    def _xo_traccia(self, tela, tipo, x0, y0, rot, g, colore, lw, tag, inverti=False):
        d, pp = self._xo_assi(rot)
        for linea in self._xo_linee(tipo, inverti):
            P = np.array(linea, float)
            XY = np.column_stack([x0 + (P[:, 0] * d[0] + P[:, 1] * pp[0]) * g,
                                  y0 + (P[:, 0] * d[1] + P[:, 1] * pp[1]) * g])
            tela.create_line(*XY.ravel(), fill=colore, width=lw, capstyle="round", joinstyle="round", tags=tag)

    def _disegna_tessera(self, tipo, sopra=False):
        with tema(self._tema_xo):
            t = self._xo_tessere[tipo]
            t.delete("all")
            S = int(t["width"])
            scelto = self._xo_strumento == tipo
            fondo = "#2a54a3" if scelto else "#1d3f80" if sopra else "#143066"
            r = S * 0.18
            punti = [r, 0, S - r, 0, S, 0, S, r, S, S - r, S, S, S - r, S, r, S, 0, S, 0, S - r, 0, r, 0, 0]
            t.create_polygon(*punti, smooth=True, fill=fondo, outline="")
            g = S / 5.0
            rot = self.XO_ROT[tipo]
            d, pp = self._xo_assi(rot)
            meta = 0.65 if tipo == "M" else 2.0
            spost = -0.4 if tipo == "S" else 0.0                  # il cono sporge: si ricentra
            x0 = S / 2 - (meta * d[0] + spost * pp[0]) * g
            y0 = S / 2 - (meta * d[1] + spost * pp[1]) * g
            self._xo_traccia(t, tipo, x0, y0, rot, g, ORO_CHIARO if scelto or sopra else ORO_MEDIO,
                             max(1, px(1.6)), "s")

    def _scegli_strumento(self, tipo):
        self._xo_strumento = None if self._xo_strumento == tipo else tipo
        for k in self._xo_tessere:
            self._disegna_tessera(k)
        self.tela_schema.configure(cursor="crosshair" if self._xo_strumento else "")
        self._disegna_circuito()

    # --- geometria del circuito (in passi di griglia)
    def _xo_passo(self):
        return px(18)

    def _xo_morsetti(self, c):
        if c["tipo"] == "M":
            return [(c["x"], c["y"])]
        d, _ = self._xo_assi(c["rot"])
        return [(c["x"], c["y"]), (c["x"] + 4 * int(d[0]), c["y"] + 4 * int(d[1]))]

    def _xo_griglia(self, ex, ey):
        g = self._xo_passo()
        return int(round(ex / g)), int(round(ey / g))

    def _xo_componente_sotto(self, ex, ey):
        g = self._xo_passo()
        for i in range(len(self.circuito["comp"]) - 1, -1, -1):
            c = self.circuito["comp"][i]
            d, pp = self._xo_assi(c["rot"])
            v = np.array([ex / g - c["x"], ey / g - c["y"]])
            s_, n_ = v @ d, v @ pp
            lung = 1.4 if c["tipo"] == "M" else 4.0
            if 0.4 <= s_ <= lung - (0 if c["tipo"] == "M" else 0.4) and -1.1 <= n_ <= 0.9:
                return ("comp", i)
        for i, (x1, y1, x2, y2) in enumerate(self.circuito["fili"]):
            P = np.array([ex / g, ey / g]); A = np.array([x1, y1], float); B = np.array([x2, y2], float)
            AB = B - A
            t = 0 if not AB.any() else np.clip((P - A) @ AB / (AB @ AB), 0, 1)
            if np.hypot(*(A + t * AB - P)) < 0.35:
                return ("filo", i)
        return None

    def _xo_nome_nuovo(self, tipo):
        if tipo == "M":
            return ""
        if tipo == "G":
            return "Vin"
        usati = {c["nome"] for c in self.circuito["comp"]}
        if tipo == "S":
            return "Driver"
        k = 1
        while f"{tipo}{k}" in usati:
            k += 1
        return f"{tipo}{k}"

    # --- mouse
    def _xo_premi(self, e):
        if self._xo_editor:                      # clic sul foglio = conferma il valore che si scriveva
            self._xo_chiudi_editor(salva=True)
            return
        g = self._xo_passo()
        if self._xo_strumento:
            tipo = self._xo_strumento
            rot = self.XO_ROT[tipo]
            d, _ = self._xo_assi(rot)
            meta = 0.65 if tipo == "M" else 2.0
            x, y = int(round(e.x / g - meta * d[0])), int(round(e.y / g - meta * d[1]))
            self.circuito["comp"].append({"tipo": tipo, "x": x, "y": y, "rot": rot,
                                          "nome": self._xo_nome_nuovo(tipo)})
            self._scegli_strumento(tipo)            # ripremendo si spegne
            self._xo_cambiato()
            return
        sotto = self._xo_componente_sotto(e.x, e.y)
        if sotto and sotto[0] == "comp":
            c = self.circuito["comp"][sotto[1]]
            self._xo_azione = ("sposta", sotto[1], e.x / g - c["x"], e.y / g - c["y"], False)
        else:
            self._xo_azione = ("filo", self._xo_griglia(e.x, e.y), None)

    def _xo_trascina(self, e):
        a = self._xo_azione
        if a is None:
            return
        g = self._xo_passo()
        if a[0] == "sposta":
            c = self.circuito["comp"][a[1]]
            x, y = int(round(e.x / g - a[2])), int(round(e.y / g - a[3]))
            if (x, y) != (c["x"], c["y"]):
                c["x"], c["y"] = x, y
                self._xo_azione = a[:4] + (True,)
                self._disegna_circuito()
        else:
            self._xo_azione = ("filo", a[1], self._xo_griglia(e.x, e.y))
            self._disegna_circuito()

    def _xo_rilascia(self, e):
        a, self._xo_azione = self._xo_azione, None
        if a is None:
            return
        if a[0] == "sposta":
            if a[4]:
                self._xo_cambiato()
            return
        if a[2] and a[2] != a[1]:
            self.circuito["fili"] += [list(s) for s in self._xo_segmenti(a[1], a[2])]
            self._xo_cambiato()
        else:
            self._disegna_circuito()

    @staticmethod
    def _xo_segmenti(p1, p2):
        """Filo a L: prima in orizzontale, poi in verticale."""
        (x1, y1), (x2, y2) = p1, p2
        seg = []
        if x1 != x2:
            seg.append((x1, y1, x2, y1))
        if y1 != y2:
            seg.append((x2, y1, x2, y2))
        return seg

    XO_UNITA = {"L": "mH", "C": "µF", "R": "Ω", "G": "V"}
    XO_DRIVER = ("Woofer", "Midwoofer", "Tweeter")

    def _xo_tasto_r(self, e):
        """R col cursore sopra un componente = ruota di 90° (non mentre si scrive)."""
        if self.scheda.get() != "Elettrica" or isinstance(e.widget, tk.Entry):
            return
        if self._xo_sotto and self._xo_sotto[0] == "comp":
            c = self.circuito["comp"][self._xo_sotto[1]]
            c["rot"] = (c["rot"] + 1) % 4
            self._xo_cambiato()

    def _xo_doppio(self, e):
        sotto = self._xo_componente_sotto(e.x, e.y)
        if not sotto or sotto[0] != "comp":
            return
        i = sotto[1]
        c = self.circuito["comp"][i]
        if c["tipo"] == "S":
            self._xo_menu_driver(i, e)
        elif c["tipo"] in self.XO_UNITA:
            self._xo_apri_editor(i)

    def _xo_menu_driver(self, i, e):
        """Tendina col nome del driver: prende FRD e ZMA caricati nella sezione DRIVER."""
        with tema(self._tema_xo):
            menu = tk.Menu(self, tearoff=0, bg=NERO_CAMPO, fg=ARGENTO, activebackground=ORO_SCURO,
                           activeforeground=ORO_CHIARO, font=self.f_pulsante, bd=0)
        for nome in self.XO_DRIVER:
            menu.add_command(label=nome, command=lambda n=nome: self._xo_scegli_driver(i, n))
        menu.tk_popup(e.x_root, e.y_root)

    def _xo_driver_file(self, nome):
        ve = getattr(self, "ve", {})
        return [t for t in ("FRD", "ZMA") if ve.get(f"{nome}_{t}_dati") is not None]

    def _xo_scegli_driver(self, i, nome):
        self.circuito["comp"][i]["nome"] = nome
        self._xo_cambiato()
        presenti = self._xo_driver_file(nome)
        if len(presenti) < 2:
            mancano = [t for t in ("FRD", "ZMA") if t not in presenti]
            testo = "FRD e ZMA non caricati" if len(mancano) == 2 else f"{mancano[0]} non caricato"
            Dialogo(self, nome, testo + f"\n(caricali nella sezione DRIVER, riga {nome})", ["OK"])

    def _xo_apri_editor(self, i):
        """Rettangolino più scuro sopra l'etichetta, dove si scrive il valore."""
        self._xo_chiudi_editor(salva=True)
        c = self.circuito["comp"][i]
        with tema(self._tema_xo):
            var = tk.StringVar(value=c.get("valore", ""))
            ed = tk.Entry(self.tela_schema, textvariable=var, width=7, justify="center", font=self.f_mono_p,
                          bg="#020918", fg=ORO_CHIARO, insertbackground=ORO_CHIARO, relief="flat", bd=0,
                          highlightthickness=1, highlightbackground=ORO_SCURO, highlightcolor=ORO_MEDIO)
        self._xo_editor = (i, ed, var)
        self._disegna_circuito()
        ed.focus_set()
        ed.select_range(0, "end")
        ed.bind("<Return>", lambda _e: self._xo_chiudi_editor(salva=True))
        ed.bind("<KP_Enter>", lambda _e: self._xo_chiudi_editor(salva=True))
        ed.bind("<Escape>", lambda _e: self._xo_chiudi_editor(salva=False))
        ed.bind("<FocusOut>", lambda _e: self._xo_chiudi_editor(salva=True))

    def _xo_chiudi_editor(self, salva):
        if not self._xo_editor:
            return
        i, ed, var = self._xo_editor
        self._xo_editor = None
        testo = var.get().strip().replace(",", ".")
        try:
            ed.destroy()
        except tk.TclError:
            pass
        if not salva or i >= len(self.circuito["comp"]):
            self._disegna_circuito()
            return
        c = self.circuito["comp"][i]
        if testo:
            try:
                v = float(testo)
                if v <= 0:
                    raise ValueError
                testo = f"{v:g}"
            except ValueError:
                self.bell()
                self._disegna_circuito()
                return
        if testo != c.get("valore", ""):
            if testo:
                c["valore"] = testo
            else:
                c.pop("valore", None)
            self._xo_cambiato()
        else:
            self._disegna_circuito()

    def _xo_pos_etichetta(self, c):
        g = self._xo_passo()
        d, pp = self._xo_assi(c["rot"])
        if pp[0] == 0:                       # componente orizzontale: testo sopra (o sotto), staccato
            lato = -2.3 if c["tipo"] == "S" else -0.7
            cx = (c["x"] + 2 * d[0]) * g
            cy = (c["y"] + lato * pp[1]) * g
            return cx, cy, ("s" if lato * pp[1] < 0 else "n")
        lato = -2.3 if c["tipo"] == "S" else -1.05
        cx = (c["x"] + 2 * d[0] + lato * pp[0]) * g
        cy = (c["y"] + 2 * d[1] + lato * pp[1]) * g
        return cx, cy, ("w" if (lato * pp[0]) > 0 else "e")

    def _xo_testo_valore(self, c):
        if c["tipo"] == "S":
            return "ok" if c["nome"] in self.XO_DRIVER and len(self._xo_driver_file(c["nome"])) == 2 else "ND"
        v = c.get("valore")
        return f"{v} {self.XO_UNITA[c['tipo']]}" if v else "ND"

    def _xo_inverti(self, c, valore):
        if not any(x is c for x in self.circuito["comp"]) or bool(c.get("inverti")) == valore:
            return
        if valore:
            c["inverti"] = True
        else:
            c.pop("inverti", None)
        self._xo_cambiato()

    def _xo_applica(self, finali):
        """Se nel CROSSOVER ci sono un generatore e almeno un driver, le curve diventano
        quelle filtrate: SPL del driver × (tensione ai suoi capi / 2,83 V).
        Restituisce (curve, scritta per il grafico, True se filtrate)."""
        sim = self._xo_simula()
        if sim is None:
            return finali, "senza crossover (metti generatore e driver nel CROSSOVER)", False
        risultati, errori, _imp, _p = sim
        note = self._xo_note_cassa
        if errori:
            return finali, "crossover non calcolato: " + "; ".join(errori[:3]), False
        curve = {}
        for _k, nome, V in risultati:
            if nome not in finali:
                return finali, f"crossover non calcolato: {nome} senza risposta (T/S o FRD)", False
            chiave = nome
            while chiave in curve:                       # due driver uguali nel circuito
                chiave += " "
            curve[chiave] = finali[nome] * V / 2.83
        return curve, "con crossover" + (f" · ZMA in cassa: {', '.join(note)}" if note else ""), True

    def _xo_simula(self):
        """Risolve il CROSSOVER: (risultati, errori, impedenze, potenza in ingresso)
        oppure None se mancano generatore o driver."""
        circ = getattr(self, "circuito", {"comp": [], "fili": []})
        comp = circ["comp"]
        self._xo_note_cassa = []
        if not any(c["tipo"] == "G" for c in comp) or not any(c["tipo"] == "S" for c in comp):
            return None
        impedenze, note = {}, self._xo_note_cassa
        for nome in self.XO_DRIVER:
            ts = self._ts_driver(nome)
            Z = impedenza_driver(self.ve.get(f"{nome}_ZMA_dati"), ts)
            if self.ve[f"{nome}_zma_cassa"].get() == "1":
                info = getattr(self, "_curve_el", {}).get(nome, {}).get("_info")
                try:
                    Qa, Ql = (float(self.ve[f"cassa_{k}"].get().replace(",", ".")) for k in ("Qa", "Ql"))
                except ValueError:
                    Qa, Ql = 100.0, 7.0
                Zc = impedenza_in_cassa(Z, ts, info, GRIGLIA_F, Qa, Ql)
                if Zc is not None:
                    Z = Zc
                    note.append(nome)
            impedenze[nome] = Z
        simula_crossover.potenza_in = None
        risultati, errori = simula_crossover(comp, circ["fili"], impedenze)
        return risultati, errori, impedenze, simula_crossover.potenza_in

    XO_PARTENZA = {"L": 1.0, "C": 10.0, "R": 1.0, "G": 2.83}

    def _xo_rotella(self, e, verso):
        """Rotella sul componente: avanti = valore più alto, indietro = più basso.
        Il passo segue la cifra prima della più significativa: 4,3 → 0,1 · 33 → 1 · 470 → 10;
        con Ctrl il passo è 10 volte più fine. ND parte da un valore tipico."""
        sotto = self._xo_componente_sotto(e.x, e.y)
        if not sotto or sotto[0] != "comp":
            return
        c = self.circuito["comp"][sotto[1]]
        if c["tipo"] not in self.XO_PARTENZA:
            return
        if self._xo_editor:
            self._xo_chiudi_editor(salva=True)
        try:
            v = float(c["valore"])
        except (KeyError, ValueError):
            v = None
        if v is None:
            nuovo = self.XO_PARTENZA[c["tipo"]]
        else:
            fine = 2 if (e.state & 0x0004) else 1                    # Ctrl premuto
            rif = v if verso > 0 else v * 0.999                      # scendendo: passo della decade sotto
            passo = 10.0 ** (np.floor(np.log10(rif)) - fine)
            nuovo = round((v + verso * passo) / passo) * passo
            if nuovo <= 0:
                return
            nuovo = float(f"{nuovo:.6g}")
        c["valore"] = f"{nuovo:g}"
        self._disegna_circuito()
        self._xo_ritotale()
        # nella cronologia (Ctrl+Z) e nell'asterisco entra una volta sola, a rotella ferma
        if self._xo_rotella_attesa:
            self.after_cancel(self._xo_rotella_attesa)
        self._xo_rotella_attesa = self.after(500, self._xo_fine_rotella)
        return "break"

    def _xo_fine_rotella(self):
        self._xo_rotella_attesa = None
        self._xo_cambiato()

    def _xo_imposta_dcr(self, c, var):
        """DCR della bobina (Ω): nel calcolo è una resistenza in serie alla L."""
        if not any(x is c for x in self.circuito["comp"]):
            return
        testo = var.get().strip().replace(",", ".")
        if testo:
            try:
                v = float(testo)
                if v < 0:
                    raise ValueError
            except ValueError:
                self.bell()
                var.set(c.get("dcr", ""))
                return
            testo = f"{v:g}"
        if testo == c.get("dcr", ""):
            return
        if testo:
            c["dcr"] = testo
        else:
            c.pop("dcr", None)
        self._xo_cambiato()

    def _xo_aggiorna_lista(self):
        """COMPONENTI FILTRI: nome e valore (ND = non definito) di ogni componente."""
        if not hasattr(self, "_xo_lista"):
            return
        voci = [c for c in self.circuito["comp"] if c["tipo"] != "M"]
        ordine = {"G": 0, "L": 1, "C": 2, "R": 3, "S": 4}
        voci.sort(key=lambda c: (ordine[c["tipo"]], c["nome"]))
        # si rifà solo se cambia qualcosa (il circuito si ridisegna anche passandoci sopra
        # col mouse, e non deve distruggere il campo DCR mentre ci si scrive)
        firma = tuple((id(c), c["nome"], c.get("valore"), c.get("dcr"), c.get("inverti"),
                       self._xo_testo_valore(c)) for c in voci)
        if firma == getattr(self, "_xo_firma_lista", None):
            return
        self._xo_firma_lista = firma
        with tema(self._tema_xo):
            for w in self._xo_lista.winfo_children():
                w.destroy()
            if not voci:
                self._etichetta(self._xo_lista, "nessun componente nel CROSSOVER", font=self.f_mono_p,
                                fg=ARGENTO_SC).grid(row=0, column=0, sticky="w")
                return
            per_colonna, riga, col = 3, 0, 0           # poche righe: si allarga a destra (slide)
            for c in voci:
                alte = 2 if c["tipo"] == "L" else 1            # le induttanze hanno la riga DCR
                if riga + alte > per_colonna:
                    riga, col = 0, col + 2
                self._etichetta(self._xo_lista, c["nome"], font=self.f_mono_p).grid(
                    row=riga, column=col, sticky="w", pady=1, padx=(0 if col == 0 else 14, 6))
                val = self._xo_testo_valore(c)
                cella = self._frame(self._xo_lista)
                cella.grid(row=riga, column=col + 1, sticky="w", pady=1)
                self._etichetta(cella, val, font=self.f_mono_p,
                                fg=ARGENTO_SC if val == "ND" else ORO_CHIARO).pack(side="left")
                if c["tipo"] == "S":                       # polarità del driver
                    var = tk.StringVar(value="1" if c.get("inverti") else "0")
                    var.trace_add("write", lambda *_, c=c, v=var: self.after_idle(
                        lambda: self._xo_inverti(c, v.get() == "1")))
                    Spunta(cella, "Inverti", var, self.f_mono_p, lato=13).pack(side="left", padx=(10, 0))
                if c["tipo"] == "L":                       # resistenza della bobina, sotto il valore
                    riga_dcr = self._frame(self._xo_lista)
                    riga_dcr.grid(row=riga + 1, column=col + 1, sticky="w", pady=(0, 2))
                    var = tk.StringVar(value=c.get("dcr", ""))
                    ed = tk.Entry(riga_dcr, textvariable=var, width=5, justify="right", font=self.f_mono_p,
                                  bg="#020918", fg=ORO_CHIARO, insertbackground=ORO_CHIARO, relief="flat",
                                  bd=0, highlightthickness=1, highlightbackground=ORO_SCURO,
                                  highlightcolor=ORO_MEDIO)
                    ed.pack(side="left")
                    self._etichetta(riga_dcr, "DCR Ω", font=self.f_mono_p, fg=ARGENTO_SC).pack(
                        side="left", padx=(5, 0))
                    salva = (lambda _e=None, c=c, v=var: self._xo_imposta_dcr(c, v))
                    ed.bind("<Return>", salva)
                    ed.bind("<KP_Enter>", salva)
                    ed.bind("<FocusOut>", salva)
                riga += alte

    def _xo_elimina(self, e):
        if self._xo_editor:
            self._xo_chiudi_editor(salva=False)
            return
        if self._xo_strumento:
            self._scegli_strumento(self._xo_strumento)
            return
        sotto = self._xo_componente_sotto(e.x, e.y)
        if sotto:
            del self.circuito["comp" if sotto[0] == "comp" else "fili"][sotto[1]]
            self._xo_sotto = None
            self._xo_cambiato()

    def _xo_muovi(self, e):
        sotto = None if e is None or self._xo_strumento else self._xo_componente_sotto(e.x, e.y)
        if sotto != self._xo_sotto:
            self._xo_sotto = sotto
            self.tela_schema.configure(cursor="crosshair" if self._xo_strumento else
                                       "fleur" if sotto and sotto[0] == "comp" else "")
            self._disegna_circuito()

    def _programma_fil_destra(self):
        if self._fil_attesa:
            self.after_cancel(self._fil_attesa)
        self._fil_attesa = self.after(150, self._disegna_fil_destra)

    def _disegna_fil_destra(self):
        """Nello spazio libero sotto il riquadro DRIVER: un solo ornamento sobrio,
        simmetrico, in stile Orokin (fili d'oro sottili, mezzaluna, riccioli)."""
        self._fil_attesa = None
        corpo, c, lab = self._corpo_el, self._cornice_driver, self._fil_destra
        ts = getattr(self, "tela_schema", None)
        if ts is None or not corpo.winfo_ismapped():
            return
        x0 = c.winfo_x()
        y0 = c.winfo_y() + c.winfo_height() + px(4)
        fondo = self._cornice_potenza.winfo_y() - px(4)             # fino ad ANALISI POTENZA
        w, h = c.winfo_width(), fondo - y0
        # un po' più piccolo dello spazio libero, centrato
        dx, dy = int(w * 0.05), int(h * 0.04)
        x0, y0, w, h = x0 + dx, y0 + dy, w - 2 * dx, h - 2 * dy
        if w < 20 or h < 20:
            lab.place_forget()
            return
        with tema(self._tema_xo):
            self._fil_img = ImageTk.PhotoImage(ornamento_orokin(w, h))
        lab.configure(image=self._fil_img)
        lab.place(x=x0, y=y0, width=w, height=h)
        tk.Misc.lower(lab, c)

    def _xo_filigrana(self, w, h):
        """Pezzo della filigrana della finestra che cade sotto il foglio del circuito,
        un po' attenuato perché i fili d'oro del circuito restino ben leggibili."""
        t = self.tela_schema
        if w < 2 or h < 2 or not t.winfo_ismapped():
            return None
        x = t.winfo_rootx() - self.winfo_rootx()
        y = t.winfo_rooty() - self.winfo_rooty()
        W, H = self.winfo_width(), self.winfo_height()
        chiave = (w, h, x, y, W, H)
        if getattr(self, "_xo_fil_chiave", None) != chiave:
            tutta = immagine_filigrana(W, H)
            pezzo = tutta.crop((x, y, x + w, y + h))
            fondo = Image.new("RGB", pezzo.size, NERO)
            self._xo_fil_img = ImageTk.PhotoImage(Image.blend(fondo, pezzo, 0.7))
            self._xo_fil_chiave = chiave
        return self._xo_fil_img

    def _xo_cambiato(self):
        """Dopo ogni modifica del circuito: ridisegna e salva il passo per Ctrl+Z."""
        stato = self._xo_copia()
        if not self._xo_storia or stato != self._xo_storia[self._xo_indice]:
            del self._xo_storia[self._xo_indice + 1:]
            self._xo_storia.append(stato)
            self._xo_storia = self._xo_storia[-200:]
            self._xo_indice = len(self._xo_storia) - 1
        self._disegna_circuito()
        self._aggiorna_nome()
        self._xo_ritotale()

    def _xo_ritotale(self):
        """Col Totale acceso la polarità dei driver cambia la somma: si ridisegna."""
        if hasattr(self, "_curve_el") and getattr(self, "ve", {}).get("totale") is not None:
            self._disegna_risposta_el()

    def _xo_copia(self):
        return {"comp": [dict(c) for c in self.circuito["comp"]],
                "fili": [list(f) for f in self.circuito["fili"]]}

    def _xo_azzera_storia(self):
        self._xo_storia, self._xo_indice = [self._xo_copia()], 0

    def _xo_vai(self, passo):
        """Ctrl+Z / Ctrl+Y nella scheda Elettrica: passi del circuito."""
        if self._xo_editor:
            self._xo_chiudi_editor(salva=False)
        nuovo = self._xo_indice + passo
        if not 0 <= nuovo < len(self._xo_storia):
            return
        self._xo_indice = nuovo
        st = self._xo_storia[nuovo]
        self.circuito = {"comp": [dict(c) for c in st["comp"]], "fili": [list(f) for f in st["fili"]]}
        self._xo_sotto = None
        self._disegna_circuito()
        self._aggiorna_nome()
        self._xo_ritotale()

    def _disegna_circuito(self):
        with tema(self._tema_xo):
            t = self.tela_schema
            t.delete("all")
            g = self._xo_passo()
            w, h = t.winfo_width(), t.winfo_height()
            lw = max(1, px(1.8))
            for gx in range(1, int(w / g) + 1):              # puntini della griglia
                for gy in range(1, int(h / g) + 1):
                    t.create_rectangle(gx * g, gy * g, gx * g + 1, gy * g + 1, fill="#1a2d50", outline="")
            conta = {}
            for x1, y1, x2, y2 in self.circuito["fili"]:
                for q in ((x1, y1), (x2, y2)):
                    conta[q] = conta.get(q, 0) + 1
            for c in self.circuito["comp"]:
                for q in self._xo_morsetti(c):
                    conta[q] = conta.get(q, 0) + 1
            for i, (x1, y1, x2, y2) in enumerate(self.circuito["fili"]):
                acceso = self._xo_sotto == ("filo", i)
                t.create_line(x1 * g, y1 * g, x2 * g, y2 * g, fill=ORO_CHIARO if acceso else ORO_MEDIO,
                              width=lw * (2 if acceso else 1), capstyle="round")
            for i, c in enumerate(self.circuito["comp"]):
                acceso = self._xo_sotto == ("comp", i) or (self._xo_azione or ("",))[0:2] == ("sposta", i)
                self._xo_traccia(t, c["tipo"], c["x"] * g, c["y"] * g, c["rot"], g,
                                 ORO_CHIARO if acceso else ORO_MEDIO, lw, "c", inverti=bool(c.get("inverti")))
                if c["nome"] and not (self._xo_editor and self._xo_editor[0] == i):
                    cx, cy, anc = self._xo_pos_etichetta(c)
                    val = self._xo_testo_valore(c)
                    testo = c["nome"] if c["tipo"] == "S" else f"{c['nome']}\n{val}"
                    t.create_text(cx, cy, text=testo, fill=ORO, font=self.f_mono_p, anchor=anc,
                                  justify="left" if anc == "w" else "right" if anc == "e" else "center")
            for (x, y) in list(conta):                       # punto a metà di un filo = nodo a T
                for x1, y1, x2, y2 in self.circuito["fili"]:
                    if (x1 == x2 == x and min(y1, y2) < y < max(y1, y2)) or \
                       (y1 == y2 == y and min(x1, x2) < x < max(x1, x2)):
                        conta[(x, y)] += 2
            r = max(2, px(3))
            for (x, y), n in conta.items():
                if n >= 3:                                     # nodo: pallino pieno
                    t.create_oval(x * g - r, y * g - r, x * g + r, y * g + r, fill=ORO_MEDIO, outline="")
                elif n == 1:                                   # morsetto libero: cerchietto
                    t.create_oval(x * g - r, y * g - r, x * g + r, y * g + r, outline=ORO_MEDIO,
                                  fill=NERO, width=1)
            a = self._xo_azione
            if a and a[0] == "filo" and a[2]:                  # filo che si sta tirando
                for x1, y1, x2, y2 in self._xo_segmenti(a[1], a[2]):
                    t.create_line(x1 * g, y1 * g, x2 * g, y2 * g, fill=ORO_CHIARO, width=lw, dash=(4, 3))
            if self._xo_editor and self._xo_editor[0] < len(self.circuito["comp"]):
                ex, ey, anc = self._xo_pos_etichetta(self.circuito["comp"][self._xo_editor[0]])
                t.create_window(ex, ey, window=self._xo_editor[1], anchor=anc)
            self._xo_aggiorna_lista()
            if not self.circuito["comp"] and not self.circuito["fili"]:
                t.create_text(w / 2, h / 2, fill=ARGENTO_SC, font=self.f_mono_p, justify="center",
                              text="clic su un simbolo a sinistra, poi clic qui per posizionarlo\n"
                                   "trascina un componente = sposta · trascina dal vuoto = filo\n"
                                   "cursore sopra + R = ruota · doppio clic = valore / driver\n"
                                   "tasto destro = elimina")

    def _cambia_scheda(self):
        """Mostra la pagina della scheda scelta in alto."""
        if self.scheda.get() == "Elettrica":
            self._pagina_meccanica.pack_forget()
            self._pagina_elettrica.pack(fill="both", expand=True)
            self._programma_fil_destra()
            self._programma_elettrica()          # cassa e frontale presi dalla scheda Meccanica
        else:
            self._pagina_elettrica.pack_forget()
            self._pagina_meccanica.pack(fill="both", expand=True, padx=14, pady=(10, 14))

    # ------------------------------------------------ barra configurazioni
    def _barra_superiore(self):
        barra = self._frame(self)
        barra.pack(fill="x", padx=14, pady=(10, 8))
        TitoloCerchi(barra, "CONFIGURAZIONE", self.f_titolo, 22 if holo() else 24).pack(side="left", padx=(4, 12))
        # schede come i fogli di Excel, nello stile dei tasti materiale (PETG):
        # ELETTRICA (per ora vuota) e MECCANICA (tutta la pagina della cassa)
        self.scheda = tk.StringVar(value="Meccanica")
        schede = self._frame(barra)
        schede.pack(side="left", padx=(0, 18))
        for i, nome in enumerate(("Elettrica", "Meccanica")):
            Pulsante(schede, nome.upper(), self.f_pulsante, 130, variabile=self.scheda,
                     valore=nome).pack(side="left", padx=(0 if i == 0 else 4, 0))
        self.scheda.trace_add("write", lambda *_: self._cambia_scheda())
        self.p_config = Pulsante(barra, "senza nome  ▾", self.f_pulsante, 240,
                                 comando=self._menu_configurazioni)
        self.p_config.pack(side="left")
        for testo, comando in [("NUOVA", self._nuova), ("CARICA…", self._carica_file), ("SALVA", self._salva),
                               ("SALVA COME…", self._salva_come), ("CARTELLA", self._apri_cartella)]:
            Pulsante(barra, testo, self.f_pulsante, 0, comando=comando).pack(side="left", padx=(8, 0))
        # filo dorato sfumato sotto la barra
        for colore in (T("#3a2e12"), ORO_MEDIO, T("#3a2e12")):
            tk.Frame(self, bg=colore, height=1).pack(fill="x", padx=14)
        self.bind_all("<Control-s>", lambda _e: self._salva())
        for tasti in ("<Control-z>", "<Control-Z>"):
            self.bind_all(tasti, self._annulla)
        for tasti in ("<Control-y>", "<Control-Y>", "<Control-Shift-z>", "<Control-Shift-Z>"):
            self.bind_all(tasti, self._ripeti)
        self.protocol("WM_DELETE_WINDOW", self._chiudi_programma)

    def configurazione(self):
        """Stato attuale di tutti i campi, pronto da salvare in JSON."""
        return {
            "versione": 1,
            "parametri": {k: self.v[k].get() for k in DEFAULT},
            "materiale": self.materiale.get(),
            "tipo_infill": self.tipo_infill.get(),
            "n_driver": self.n_driver.get(),
            "driver": [{k: var.get() for k, var in dv.items()} for dv in self.driver_vars],
            "colore": self.colore.get(),
            "colore_cassa": self.colore_cassa.get(),
            "vista_cassa": self.vista_cassa.get(),
            "bordi_cassa": self.bordi_cassa.get(),
            "export_stl": self.export_stl.get(),
            "vincolo": self.vincolo.get(),
            "metodo": self.metodo.get(),
            "pannelli_custom": {f: {k: var.get() for k, var in cv.items()} for f, cv in self.custom.items()},
            "rinforzi": [{k: var.get() for k, var in rv.items() if not k.startswith("_")}
                         for rv in self.rinforzi],
            "fori_pannelli": {f: dict(cfg) for f, cfg in sorted(self.fori_pannelli.items())},
            "elettrica": self._configurazione_elettrica(),
        }

    def _configurazione_elettrica(self):
        """Scheda ELETTRICA: T/S, perdite della cassa, percorsi di FRD, ZMA e STL."""
        ve = getattr(self, "ve", None)
        if not ve:
            return {}
        el = {"ts": {nome: {par: ve[f"{nome}_{par}"].get() for par, _u in CAMPI_TS}
                     for nome in ("Woofer", "Midwoofer", "Tweeter")},
              "cassa": {k: ve[f"cassa_{k}"].get() for k in ("Qa", "Ql", "Qtc ob.")},
              "totale": ve["totale"].get(),
              "vista": {k: ve[k].get() for k in ("singoli", "vedi_Woofer", "vedi_Midwoofer", "vedi_Tweeter")},
              "solo_frd": ve["solo_frd"].get(),
              "zma_cassa": {n: ve[f"{n}_zma_cassa"].get() for n in ("Woofer", "Midwoofer", "Tweeter")},
              "file": {},
              "circuito": {"comp": [dict(c) for c in getattr(self, "circuito", {}).get("comp", [])],
                           "fili": [list(f) for f in getattr(self, "circuito", {}).get("fili", [])]}}
        for nome in ("Woofer", "Midwoofer", "Tweeter"):
            for tipo in ("FRD", "ZMA"):
                if ve.get(f"{nome}_{tipo}_percorso"):
                    el["file"][f"{nome}_{tipo}"] = ve[f"{nome}_{tipo}_percorso"]
        for k in ("WOOFER", "MID", "TWEETER"):
            if ve.get(f"stl_{k}"):
                el["file"][f"stl_{k}"] = ve[f"stl_{k}"]
        return el

    def _applica_elettrica(self, el):
        """Rimette la scheda ELETTRICA come nel file (rilegge FRD, ZMA e STL)."""
        ve = getattr(self, "ve", None)
        if ve is None:
            return
        for nome in ("Woofer", "Midwoofer", "Tweeter"):
            dati = el.get("ts", {}).get(nome)
            for par, _u in CAMPI_TS:
                if dati is not None:
                    ve[f"{nome}_{par}"].set(str(dati.get(par, "")))
                else:                                          # file vecchio: valori Dayton
                    val = TS_DEFAULT.get(nome, {}).get(par)
                    ve[f"{nome}_{par}"].set("" if val is None else f"{val:g}")
            for tipo in ("FRD", "ZMA"):
                for k in (f"{nome}_{tipo}_percorso", f"{nome}_{tipo}_dati"):
                    ve.pop(k, None)
                ve[f"{nome}_{tipo}"].set("nessun file")
                percorso = el.get("file", {}).get(f"{nome}_{tipo}")
                if percorso:
                    try:
                        ve[f"{nome}_{tipo}_dati"] = leggi_frd(percorso)
                        ve[f"{nome}_{tipo}_percorso"] = percorso
                        ve[f"{nome}_{tipo}"].set(Path(percorso).name)
                    except (OSError, ValueError):
                        ve[f"{nome}_{tipo}_percorso"] = percorso     # si ricorda, ma manca
                        ve[f"{nome}_{tipo}"].set("mancante: " + Path(percorso).name)
        for k, val in {"Qa": "100", "Ql": "7", "Qtc ob.": "0.707"}.items():
            ve[f"cassa_{k}"].set(str(el.get("cassa", {}).get(k, val)))
        for k in ("WOOFER", "MID", "TWEETER"):
            ve.pop(f"stl_{k}", None)
            ve.pop(f"stl_tri_{k}", None)
            percorso = el.get("file", {}).get(f"stl_{k}")
            if percorso:
                try:
                    ve[f"stl_tri_{k}"] = leggi_stl(percorso)
                except (OSError, ValueError):
                    pass
                ve[f"stl_{k}"] = percorso
            if k in getattr(self, "anteprime_stl", {}):
                self._anteprima_stl(k, None, "Oltremare")
        ve["totale"].set("1" if el.get("totale") == "1" else "0")
        for k in ("singoli", "vedi_Woofer", "vedi_Midwoofer", "vedi_Tweeter"):
            ve[k].set("0" if el.get("vista", {}).get(k) == "0" else "1")
        ve["solo_frd"].set("1" if el.get("solo_frd") == "1" else "0")
        for n in ("Woofer", "Midwoofer", "Tweeter"):
            ve[f"{n}_zma_cassa"].set("1" if el.get("zma_cassa", {}).get(n) == "1" else "0")
        circ = el.get("circuito") or {}
        self.circuito = {"comp": [dict(c) for c in circ.get("comp", [])],
                         "fili": [list(f) for f in circ.get("fili", [])]}
        if hasattr(self, "tela_schema"):
            if self._xo_editor:
                self._xo_chiudi_editor(salva=False)
            self._xo_azzera_storia()
            self._disegna_circuito()
        self._programma_elettrica()

    @staticmethod
    def configurazione_default():
        return {
            "versione": 1,
            "parametri": {k: f"{val:g}" for k, val in DEFAULT.items()},
            "materiale": "PETG",
            "tipo_infill": TIPI_INFILL[0],
            "n_driver": N_DRIVER_DEFAULT,
            "driver": [{k: valore_driver_default(d, k) for k in ["tipo", "camera"] + CAMPI_DRIVER}
                       for d in DRIVER_DEFAULT[:MAX_DRIVER]],
            "colore": "Olografico",
            "vincolo": VINCOLI[0],
            "metodo": METODI[0],
            "pannelli_custom": {},
            "rinforzi": [],
            "fori_pannelli": {},
            "colore_cassa": "",
            "vista_cassa": "Trasparente",
            "export_stl": "Pannelli",
            "elettrica": {},
        }

    def applica_configurazione(self, c):
        self._caricamento = True
        if c.get("materiale") in MATERIALI:
            self.materiale.set(c["materiale"])
        if not {"E", "rho", "nu"} <= set(c.get("parametri", {})):   # configurazioni vecchie
            self._caricamento = False
            self._proprieta_materiale()
            self._caricamento = True
        if c.get("vincolo") in VINCOLI:
            self.vincolo.set(c["vincolo"])
        if c.get("metodo") in METODI:
            self.metodo.set(c["metodo"])
        for k, val in c.get("parametri", {}).items():
            if k in self.v:
                self.v[k].set(str(val))
        if c.get("materiale") in MATERIALI:
            self.materiale.set(c["materiale"])
        if c.get("tipo_infill") in TIPI_INFILL:
            self.tipo_infill.set(c["tipo_infill"])
        for dv, d in zip(self.driver_vars, c.get("driver", [])):
            for k, var in dv.items():
                if k in d:
                    var.set(str(d[k]))
        self.n_driver.set(max(1, min(MAX_DRIVER, int(c.get("n_driver", N_DRIVER_DEFAULT)))))
        self.driver_corrente = 0
        self._ricostruisci_driver()
        self.colore.set("Olografico")                   # stile unico, qualunque cosa ci sia nel file
        self.vista_cassa.set("Pieno" if c.get("vista_cassa") == "Pieno" else "Trasparente")
        self.bordi_cassa.set("" if c.get("bordi_cassa") == "" else "si")
        self.export_stl.set("Solido unico" if c.get("export_stl") == "Solido unico" else "Pannelli")
        self.colore_cassa.set(c.get("colore_cassa", "") if re.fullmatch(r"#[0-9a-fA-F]{6}", c.get("colore_cassa", "")) else "")
        self._caricamento = False
        self.custom = {}
        for faccia, dati in c.get("pannelli_custom", {}).items():
            if faccia in NORMALI:
                self._variabili_custom(faccia, dati)
        if self.pannello_scelto and self.modo_seleziona.get():
            self._mostra_menu_pannello(self.pannello_scelto)
        self.fori_pannelli = {f: {"densita": int(cfg.get("densita", 0)), "perimetri": int(cfg.get("perimetri", 0))}
                              for f, cfg in c.get("fori_pannelli", {}).items() if f in NORMALI}
        if self.pannello_scelto and self.modo_seleziona.get():
            self._mostra_slide_fori(self.pannello_scelto)
        self.rinforzi = [self._nuove_variabili_rinforzo(dati) for dati in c.get("rinforzi", [])]
        self._ricostruisci_rinforzi()
        if not getattr(self, "_salta_elettrica", False):   # Ctrl+Z della Meccanica: Elettrica intatta
            self._applica_elettrica(c.get("elettrica", {}))
        self._programma_aggiornamento()

    def _proprieta_materiale(self):
        if getattr(self, "_caricamento", False):
            return
        m = MATERIALI[self.materiale.get()]
        for k in ("E", "rho", "nu"):
            self.v[k].set(f"{m[k]:g}")

    def _modificata(self):
        return self.configurazione() != self._istantanea

    def _aggiorna_nome(self):
        nome = self.nome_config or "senza nome"
        self.p_config.imposta_testo(f"{nome}{' *' if self._modificata() else ''}  ▾")
        self.title(f"Monitor FDM – {nome}{' *' if self._modificata() else ''}")

    def _segna_salvato(self, nome):
        self.nome_config = nome
        self._istantanea = self.configurazione()
        self._aggiorna_nome()

    def _ok_perdere_modifiche(self):
        """True se si può proseguire (niente da salvare, salvato, o scelto di scartare)."""
        if not self._modificata():
            return True
        d = Dialogo(self, "Modifiche non salvate",
                    f"La configurazione '{self.nome_config or 'senza nome'}' ha modifiche non salvate.\n"
                    "Vuoi salvarle?", ("Salva", "Non salvare", "Annulla"))
        if d.risultato == "Salva":
            self._salva()
            return not self._modificata()
        return d.risultato == "Non salvare"

    def _menu_configurazioni(self):
        menu = tk.Menu(self, tearoff=0, bg=NERO, fg=ORO, activebackground=ORO_FONDO,
                       activeforeground=ORO_CHIARO, disabledforeground=GRIGIO_DIS,
                       font=self.f_etichetta, bd=0, relief="flat")
        nomi = sorted((p.stem for p in cartella_configurazioni().glob("*.json")), key=str.lower)
        if not nomi:
            menu.add_command(label="(nessuna configurazione salvata)", state="disabled")
        for nome in nomi:
            menu.add_command(label=("◆ " if nome == self.nome_config else "    ") + nome,
                             command=lambda n=nome: self._carica(n))
        x = self.p_config.winfo_rootx()
        y = self.p_config.winfo_rooty() + self.p_config.winfo_height()
        menu.tk_popup(x, y)

    def _carica(self, nome):
        # si rilegge SEMPRE dal disco, anche se ha lo stesso nome di quella aperta
        # (prima, con lo stesso nome e niente asterisco, non faceva nulla)
        if not self._ok_perdere_modifiche():
            return
        try:
            dati = json.loads((cartella_configurazioni() / f"{nome}.json").read_text(encoding="utf-8"))
        except (OSError, ValueError) as errore:
            Dialogo(self, "Errore", f"Impossibile leggere '{nome}':\n{errore}")
            return
        self.applica_configurazione(dati)
        self._azzera_storia()
        self._segna_salvato(nome)

    def _carica_file(self):
        """Apre un .json scelto da qualsiasi cartella (es. un backup vecchio).
        Se sta già nella cartella delle configurazioni è come sceglierlo dal menu;
        se viene da fuori prende il suo nome e resta 'da salvare' (asterisco):
        con SALVA finisce nella cartella delle configurazioni."""
        percorso = filedialog.askopenfilename(
            title="Carica configurazione", initialdir=str(cartella_configurazioni()),
            filetypes=[("Configurazione", "*.json"), ("Tutti i file", "*.*")])
        if not percorso:
            return
        percorso = Path(percorso)
        if percorso.parent.resolve() == cartella_configurazioni().resolve():
            self._carica(percorso.stem)
            return
        if not self._ok_perdere_modifiche():
            return
        try:
            dati = json.loads(percorso.read_text(encoding="utf-8"))
            if not isinstance(dati, dict) or "parametri" not in dati:
                raise ValueError("non è una configurazione di Monitor FDM")
        except (OSError, ValueError) as errore:
            Dialogo(self, "Errore", f"Impossibile leggere '{percorso.name}':\n{errore}")
            return
        self.applica_configurazione(dati)
        self._azzera_storia()
        self.nome_config = percorso.stem
        self._istantanea = {}                       # da salvare nella cartella delle configurazioni
        self._aggiorna_nome()

    def _nuova(self):
        if not self._ok_perdere_modifiche():
            return
        self.applica_configurazione(self.configurazione_default())
        self._azzera_storia()
        self._segna_salvato(None)

    def _azzera_storia(self):
        """Dopo aver aperto una configurazione (o NUOVA) Ctrl+Z non deve tornare a
        quella di prima: la cronologia riparte dalla configurazione appena aperta."""
        if self._aggiornamento_pendente:
            self.after_cancel(self._aggiornamento_pendente)
            self._aggiornamento_pendente = None
            self.aggiorna()                          # registra subito lo stato aperto
        self._storia = [self.configurazione()]
        self._indice = 0
        self._ripristinando = False
        if hasattr(self, "tela_schema"):
            self._xo_azzera_storia()

    def _scrivi(self, nome):
        percorso = cartella_configurazioni() / f"{nome}.json"
        try:
            percorso.write_text(json.dumps(self.configurazione(), indent=2, ensure_ascii=False),
                                encoding="utf-8")
        except OSError as errore:
            Dialogo(self, "Errore", f"Impossibile salvare '{nome}':\n{errore}")
            return False
        self._segna_salvato(nome)
        return True

    def _salva(self):
        if self.nome_config is None:
            self._salva_come()
        else:
            self._scrivi(self.nome_config)

    def _salva_come(self):
        d = Dialogo(self, "Salva configurazione", "Nome della configurazione:",
                    ("Salva", "Annulla"), testo_iniziale=self.nome_config or "Cassa 1")
        if d.risultato != "Salva":
            return
        nome = re.sub(r'[<>:"/\\|?*]', "", d.testo).strip().rstrip(".")
        if not nome:
            return
        if nome != self.nome_config and (cartella_configurazioni() / f"{nome}.json").exists():
            conferma = Dialogo(self, "Sovrascrivere?", f"Esiste già '{nome}'. Sovrascriverla?",
                               ("Sovrascrivi", "Annulla"))
            if conferma.risultato != "Sovrascrivi":
                return
        self._scrivi(nome)

    def _apri_cartella(self):
        cartella = cartella_configurazioni()
        try:
            if sys.platform == "win32":
                os.startfile(cartella)
            else:
                subprocess.Popen(["xdg-open", str(cartella)])
        except OSError:
            Dialogo(self, "Cartella configurazioni", str(cartella))

    def _scegli_colore_cassa(self, colore):
        self.colore_cassa.set(colore)

    def _apri_sfera(self):
        """Sfera grande sopra tutto, nello stesso punto dell'icona (senza uscire dal riquadro)."""
        g = self.sfera_grande
        genitore = g.master
        larg = g.winfo_reqwidth()
        cx = genitore.winfo_width() + self._pos_sfera["x"]
        cx = min(cx, genitore.winfo_width() - px(6) - larg / 2)
        g.place(x=cx, y=self._pos_sfera["y"], anchor="n")
        tk.Misc.lift(g)

    def _chiudi_sfera(self, e):
        g = getattr(self, "sfera_grande", None)
        if g is None or not g.winfo_ismapped():
            return
        if e is not None and e.widget in (g, self.sfera):
            return
        g.place_forget()

    def _controlla_tema(self):
        """Bianco/Nero cambia solo il colore della cassa: si ricorda la scelta, niente riavvio."""
        scrivi_impostazioni(colore=self.colore.get())

    def _riavvia(self, tema):
        self._riavvio = {"tema": tema, "nome": self.nome_config, "istantanea": self._istantanea,
                         "geometria": self.geometry(), "zoomed": self.state() == "zoomed",
                         "pos": [self.winfo_rootx() + 40, self.winfo_rooty() + 40]}
        self.after_idle(self._esegui_riavvio)

    def _esegui_riavvio(self):
        """Riapre il programma in un processo nuovo con il tema scelto e lo stato
        attuale (una seconda finestra Tk nello stesso processo su Windows perde la
        scala dello schermo e sballa il layout)."""
        self._riavvio["config"] = self.configurazione()
        file_stato = cartella_configurazioni().parent / "riavvio.json"
        try:
            file_stato.write_text(json.dumps(self._riavvio), encoding="utf-8")
            if getattr(sys, "frozen", False):          # .exe di PyInstaller
                comando = [sys.executable, "--ripristino", str(file_stato)]
            else:
                comando = [sys.executable, os.path.abspath(__file__), "--ripristino", str(file_stato)]
            ambiente = dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1")
            ambiente.pop("_MEIPASS2", None)
            subprocess.Popen(comando, env=ambiente, close_fds=True)
        except OSError as errore:
            self._riavvio = None
            Dialogo(self, "Tema", f"Non riesco a riaprire il programma:\n{errore}\n"
                                  "Chiudilo e riaprilo a mano per vedere il nuovo tema.")
            return
        for attesa in self.tk.call("after", "info"):       # niente aggiornamenti in sospeso
            try:
                self.after_cancel(attesa)
            except tk.TclError:
                pass
        self.destroy()

    def _chiudi_programma(self):
        if self._ok_perdere_modifiche():
            self.destroy()

    def _rotella(self, evento):
        """Rotella del mouse: zoom verso il punto sotto il cursore."""
        if self._ultimo_disegno is None:
            return
        if self._sul_pezzo(evento):                    # sopra il pezzo di STAMPA 3D: zoom del pezzo
            self._rotella_pezzo(evento)
            return
        dim = self._ultimo_disegno["dim"]
        lim = np.array(self._limiti if self._limiti else [(0, L) for L in dim], dtype=float)
        punto = self._punto_sotto(evento.x, evento.y)
        if punto is None:
            punto = lim.mean(axis=1)
        fattore = 0.8 if evento.button == "up" else 1.25
        nuovo = punto[:, None] + (lim - punto[:, None]) * fattore
        if fattore > 1 and np.all(nuovo[:, 1] - nuovo[:, 0] >= dim * 0.999):
            self._limiti = None                       # tornati alla cassa intera
        elif np.all(nuovo[:, 1] - nuovo[:, 0] > 2.0):  # non oltre ~2 mm di campo
            self._limiti = [tuple(r) for r in nuovo]
        self._ridisegna_3d()

    def _imposta_vista(self, elev, azim):
        if (elev, azim) == CuboVista.VISTA_ISO:
            self._limiti = None                       # ⌂ ISO toglie anche lo zoom
        self.ax3d.view_init(elev=elev, azim=azim)
        self.aggiorna()

    # --------------------------------------------- mostra / nascondi parti
    def _attiva_nascondi(self):
        if getattr(self, "_nascondi_era_attivo", False):      # secondo clic: annulla
            self._esci_nascondi()
            return
        if self.modo_sezione.get():
            self._esci_sezione(ridisegna=False)
        if self.modo_seleziona.get():
            self._esci_seleziona(ridisegna=False)
        self._nascondi_era_attivo = True
        self.modo_nascondi.set("attivo")
        self.selezionati.clear()
        self.canvas3d.get_tk_widget().configure(cursor="crosshair")
        self._mostra_suggerimento()
        self._ridisegna_3d()

    def _esci_nascondi(self):
        self._nascondi_era_attivo = False
        self.modo_nascondi.set("")
        self.selezionati.clear()
        self._sotto_cursore = None
        self.canvas3d.get_tk_widget().configure(cursor="")
        self.suggerimento.place_forget()
        self._ridisegna_3d()

    def _conferma_nascondi(self, _e=None):
        if not self.modo_nascondi.get():
            return
        self.nascosti |= self.selezionati
        self._esci_nascondi()

    def _mostra_tutto(self):
        self.nascosti.clear()
        self._esci_nascondi()

    def _esc(self, _e=None):
        if self.modo_seleziona.get():
            self._esci_seleziona()
        elif self.modo_sezione.get():
            self._esci_sezione()
        elif self.modo_nascondi.get():
            self._esci_nascondi()

    # ---------------------------------------------------------------- sezione
    ASSE_PIANO = {"XY": 2, "YZ": 0, "ZX": 1}           # asse perpendicolare al piano

    def _attiva_sezione(self):
        if getattr(self, "_sezione_era_attiva", False):        # secondo clic: esce
            self._esci_sezione()
            return
        if self.modo_nascondi.get():
            self._esci_nascondi()
        if self.modo_seleziona.get():
            self._esci_seleziona(ridisegna=False)
        self._sezione_era_attiva = True
        self.modo_sezione.set("attivo")
        self.scelta_piano.place(**self._pos_piani)
        self.canvas3d.get_tk_widget().configure(cursor="crosshair")
        self._suggerimento_sezione()
        self._ridisegna_3d()

    def _esci_sezione(self, ridisegna=True):
        self._sezione_era_attiva = False
        self.modo_sezione.set("")
        self.sezione, self._anteprima = None, None
        self.scelta_piano.place_forget()
        self.canvas3d.get_tk_widget().configure(cursor="")
        self.suggerimento.place_forget()
        if ridisegna:
            self._ridisegna_3d()

    def _cambia_piano(self):
        if self.modo_sezione.get():
            self.sezione, self._anteprima = None, None
            self._suggerimento_sezione()
            self._ridisegna_3d()

    def _suggerimento_sezione(self):
        piano = self.piano_sezione.get()
        nome_asse = "xyz"[self.ASSE_PIANO[piano]]
        if self._anteprima is not None:
            riga = f"Piano {piano} a {nome_asse} = {self._anteprima[1]:.1f} mm"
        elif self.sezione is not None:
            riga = f"Sezione {piano} a {nome_asse} = {self.sezione[1]:.1f} mm"
        else:
            riga = f"Piano {piano}: passa sulla cassa per scegliere dove tagliare"
        self.suggerimento.configure(text=f"{riga}\nClic = seziona   ◆   ESC = esci dalla sezione")
        self.suggerimento.place(**self._pos_sugg)

    def _punto_sotto(self, x, y):
        """Punto 3D della superficie visibile (pannelli o faccia di taglio) sotto il cursore."""
        ax = self.ax3d
        e, a = np.radians(ax.elev), np.radians(ax.azim)
        cam = np.array([np.cos(e) * np.cos(a), np.cos(e) * np.sin(a), np.sin(e)])
        M = ax.get_proj()
        geo = self._ultimo_disegno
        piani = [piano_pannello(f, geo["dim"], geo["t"]) for f in NORMALI if ("pannello", f) in self.nascosti]
        if self.sezione:
            piani.append(self.sezione)
        migliore = None
        for corpo, P, tipo, _nome in self._selezionabili:
            if corpo[0] not in ("pannello", "taglio"):
                continue
            xs, ys, _ = proj3d.proj_transform(P[:, 0], P[:, 1], P[:, 2], M)
            S = ax.transData.transform(np.column_stack([xs, ys]))
            if not PercorsoMpl(S).contains_point((x, y)):
                continue
            A = np.column_stack([S, np.ones(len(S))])
            mappa = np.linalg.lstsq(A, P, rcond=None)[0]     # schermo -> 3D (proiezione ortogonale)
            punto = np.array([x, y, 1.0]) @ mappa
            if any(v * (punto[k] - c) < -0.5 for k, c, v in piani if corpo[0] != "taglio"):
                continue
            if migliore is None or punto @ cam > migliore[0]:
                migliore = (punto @ cam, punto)
        return None if migliore is None else migliore[1]

    def _anteprima_sotto(self, x, y):
        punto = self._punto_sotto(x, y)
        if punto is None:
            nuova = None
        else:
            k = self.ASSE_PIANO[self.piano_sezione.get()]
            L = self._ultimo_disegno["dim"][k]
            nuova = (k, float(np.clip(round(punto[k], 1), 0.5, L - 0.5)))
        if nuova != self._anteprima:
            self._anteprima = nuova
            self._suggerimento_sezione()
            if self._attesa_anteprima:
                self.after_cancel(self._attesa_anteprima)
            self._attesa_anteprima = self.after(40, self._ridisegna_3d)

    def _applica_sezione(self):
        if self._anteprima is None:
            return
        k, c = self._anteprima
        e, a = np.radians(self.ax3d.elev), np.radians(self.ax3d.azim)
        cam_k = [np.cos(e) * np.cos(a), np.cos(e) * np.sin(a), np.sin(e)][k]
        # si tiene la metà lontana da chi guarda, così il taglio è rivolto verso lo schermo
        self.sezione = (k, c, -1.0 if cam_k >= 0 else 1.0)
        self._anteprima = None
        self._suggerimento_sezione()
        self._ridisegna_3d()

    # ------------------------------------------------------------ driver reali
    def _attiva_driver_reali(self):
        """Accende/spegne la vista con gli STL dei driver. Accesa, la scheda
        Meccanica diventa di sola visione: niente modifiche ai parametri."""
        acceso = not self.driver_reali.get()
        ve = getattr(self, "ve", {})
        if acceso and not any(ve.get(f"stl_tri_{k}") is not None for k in ("WOOFER", "MID", "TWEETER")):
            Dialogo(self, "Driver reali", "Carica prima gli STL dei driver nella scheda ELETTRICA\n"
                    "(clic sull'icona di ogni driver).", [("OK", None)])
            self.driver_reali_txt.set("")
            return
        if acceso and self.modo_seleziona.get():
            self._esci_seleziona()
        self.driver_reali.set(acceso)
        self.driver_reali_txt.set("si" if acceso else "")
        self._blocca_meccanica(acceso)
        self._ridisegna_3d()

    def _blocca_meccanica(self, blocca):
        """Sola visione: un bindtag davanti a ogni widget della scheda Meccanica
        ferma clic, tastiera e rotella. Restano liberi la vista 3D, i suoi
        pulsanti di visione e il pulsante Driver reali."""
        liberi = {str(self.canvas3d.get_tk_widget()), str(self.p_reali), str(self.p_bordi), str(self.scritta_colore),
                  str(self.cubo), str(self.sfera), str(self.sfera_grande), str(self.riquadro_stampa), str(self.testo_stampa)}
        if not getattr(self, "_blocco_definito", False):
            for ev in ("<Button>", "<ButtonRelease>", "<B1-Motion>", "<Key>", "<MouseWheel>",
                       "<Double-Button-1>", "<Enter>"):
                self.bind_class("SolaVisione", ev, lambda e: "break")
            self._blocco_definito = True

        def giro(w):
            for c in w.winfo_children():
                if str(c) in liberi:
                    continue
                tags = list(c.bindtags())
                if blocca and "SolaVisione" not in tags:
                    c.bindtags(("SolaVisione",) + tuple(tags))
                elif not blocca and "SolaVisione" in tags:
                    tags.remove("SolaVisione")
                    c.bindtags(tuple(tags))
                giro(c)
        giro(self._pagina_meccanica)
        # i pulsanti di sola vista sopra la 3D restano usabili (MOSTRA, NASCONDI, SEZIONE)
        for c in self.canvas3d.get_tk_widget().master.winfo_children():
            if isinstance(c, Pulsante) and c.testo in ("MOSTRA", "NASCONDI", "SEZIONE", "STAMPA 3D"):
                tags = list(c.bindtags())
                if "SolaVisione" in tags:
                    tags.remove("SolaVisione")
                    c.bindtags(tuple(tags))
        if blocca:
            self.stato.set("Driver reali: scheda Meccanica in sola visione (premi di nuovo per modificare)")
        else:
            self.stato.set("")

    # ------------------------------------------------------------ stampa 3D
    def _attiva_stampa(self):
        if self.modo_stampa.get():
            self._esci_stampa()
            return
        if self.modo_seleziona.get():
            self._esci_seleziona(ridisegna=False)
        self.modo_stampa.set("attivo")
        self.testo_stampa.configure(fg=ORO_CHIARO, bg=T("#151109"))
        self.scelta_export.place(relx=1.0, rely=1.0, x=px(-10), y=px(-56), anchor="se")
        self.ax3d.set_position([0.0, 0.0, 0.36, 1.0])      # la cassa piccola a sinistra
        if self.ax_stampa is None:                          # a destra resta il posto per GUIDE
            self.ax_stampa = self.fig3d.add_axes([0.37, 0.06, 0.37, 0.88], projection="3d")
            self.ax_stampa.disable_mouse_rotation()       # la rotazione del pezzo la gestiamo noi
            self._vista_pezzo = None
        self._mostra_guide(True)
        self._ridisegna_3d()

    def _esci_stampa(self):
        self.modo_stampa.set("")
        self.pannello_stampa = None
        self.testo_stampa.configure(fg=ORO, bg=NERO)
        self.scelta_export.place_forget()
        self._mostra_guide(False)
        if self.ax_stampa is not None:
            self.fig3d.delaxes(self.ax_stampa)
            self.ax_stampa = None
        self.ax3d.set_position([0.0, 0.0, 1.0, 1.0])
        self._ridisegna_3d()

    def _disegna_stampa(self):
        """Parte destra della modalità STAMPA 3D."""
        ax = self.ax_stampa
        geo = self._ultimo_disegno
        # vista PROPRIA del pezzo (si ruota trascinando sul pezzo, si zooma con la
        # rotella); alla prima apertura parte da quella della cassa, e il pannello
        # sopra si guarda da sotto, così si vede la scanalatura
        if getattr(self, "_vista_pezzo", None) is None or self._vista_pezzo[2] != self.pannello_stampa:
            elev = -abs(self.ax3d.elev) if self.pannello_stampa == "sopra" else abs(self.ax3d.elev) \
                if self.pannello_stampa == "sotto" else self.ax3d.elev
            self._vista_pezzo = [elev, self.ax3d.azim, self.pannello_stampa]
            self._lim_pezzo = None
        elev, azim = self._vista_pezzo[0], self._vista_pezzo[1]
        ax.view_init(elev=elev, azim=azim)
        ax.set_proj_type("ortho")
        e, a = np.radians(elev), np.radians(azim)
        cam = np.array([np.cos(e) * np.cos(a), np.cos(e) * np.sin(a), np.sin(e)])
        if self.export_stl.get() == "Solido unico":
            ax.clear()
            ax.set_axis_off()
            ax.set_facecolor(NERO)
            ax.text2D(0.5, 0.5, "Solido unico: la cassa si esporta intera,\nsenza guide",
                      transform=ax.transAxes, ha="center", va="center", color=ORO, fontsize=11 * TESTO_K)
            return
        if not self.pannello_stampa:
            ax.clear()
            ax.set_axis_off()
            ax.set_facecolor(NERO)
            ax.text2D(0.5, 0.5, "Premi SELEZIONA e clicca un pannello\nper vederlo con le sue guide",
                      transform=ax.transAxes, ha="center", va="center", color=ORO, fontsize=11 * TESTO_K)
            return
        p, _err = self.leggi_parametri()
        problema = problemi_guide(p) if "guida_h" in p else "parametri delle guide non validi"
        if problema:
            ax.clear()
            ax.set_axis_off()
            ax.set_facecolor(NERO)
            ax.text2D(0.5, 0.5, "Guide: " + problema + "\ncorreggi il box GUIDE",
                      transform=ax.transAxes, ha="center", va="center", color="#e8803a", fontsize=11 * TESTO_K)
            return
        pezzi = pezzi_stampa(geo["dim"], geo["t"], p.get("guida_d", 6), p.get("guida_w", 5),
                             p.get("guida_h", 2), p.get("gioco", 0.2))
        tinte = PALETTE.get(geo.get("colore", "Olografico"), PALETTE["Olografico"])
        base = matplotlib.colors.to_rgb(geo["colore_cassa"]) if geo.get("colore_cassa") else \
            tuple(np.array(tinte["esterno"]) * 0.75)
        disegna_pezzo(ax, geo, self.pannello_stampa, pezzi[self.pannello_stampa], cam, base,
                      getattr(self, "_lim_pezzo", None))
        tipo = "femmina (scanalatura)" if self.pannello_stampa in ("sopra", "sotto") else "maschio (guida)"
        ax.text2D(0.02, 0.98, f"{NOMI_FACCE[self.pannello_stampa]} · {tipo}", transform=ax.transAxes,
                  ha="left", va="top", color=ORO_CHIARO, fontsize=10 * TESTO_K)
        ax.text2D(0.02, 0.01, "trascina = ruota · rotella = zoom · doppio clic = reset",
                  transform=ax.transAxes, ha="left", va="bottom", color=ARGENTO_SC, fontsize=7.5 * TESTO_K)

    def _ridisegna_pezzo(self):
        self._attesa_pezzo = None
        if self.modo_stampa.get() and self.ax_stampa is not None:
            self._disegna_stampa()
            self.canvas3d.draw_idle()

    def _programma_pezzo(self):
        if getattr(self, "_attesa_pezzo", None) is None:
            self._attesa_pezzo = self.after(15, self._ridisegna_pezzo)

    def _rotella_pezzo(self, evento):
        """Zoom del pezzo verso il punto sotto il cursore (proiezione ortografica:
        il punto sul piano di vista passante per il centro che cade sotto il mouse)."""
        ax = self.ax_stampa
        lim = np.array([ax.get_xlim(), ax.get_ylim(), ax.get_zlim()], dtype=float)
        c = lim.mean(axis=1)
        e, a = np.radians(self._vista_pezzo[0]), np.radians(self._vista_pezzo[1])
        dx = np.array([-np.sin(a), np.cos(a), 0.0])                       # destra sullo schermo
        dy = np.array([-np.sin(e) * np.cos(a), -np.sin(e) * np.sin(a), np.cos(e)])   # su
        M = ax.get_proj()

        def schermo(P):
            x, y, _ = proj3d.proj_transform(P[0], P[1], P[2], M)
            return np.array(ax.transData.transform((x, y)))
        s0 = schermo(c)
        A = np.column_stack([schermo(c + dx) - s0, schermo(c + dy) - s0])
        try:
            uv = np.linalg.solve(A, np.array([evento.x, evento.y]) - s0)
            punto = c + uv[0] * dx + uv[1] * dy
        except np.linalg.LinAlgError:
            punto = c
        fattore = 0.8 if evento.button == "up" else 1.25
        nuovo = punto[:, None] + (lim - punto[:, None]) * fattore
        if np.all(nuovo[:, 1] - nuovo[:, 0] > 1.0):
            self._lim_pezzo = nuovo
        self._ridisegna_pezzo()

    # ------------------------------------------- seleziona: sezione di un pannello
    PIANI = {"XY": 2, "YZ": 0, "ZX": 1}                 # piano -> asse perpendicolare

    def _attiva_seleziona(self):
        if getattr(self, "_seleziona_era_attivo", False):      # secondo clic: chiude
            self._esci_seleziona()
            return
        if self.modo_nascondi.get():
            self._esci_nascondi()
        if self.modo_sezione.get():
            self._esci_sezione(ridisegna=False)
        self._seleziona_era_attivo = True
        self.modo_seleziona.set("attivo")
        self.canvas3d.get_tk_widget().configure(cursor="hand2")
        self._suggerimento_seleziona()

    def _esci_seleziona(self, ridisegna=True):
        self._seleziona_era_attivo = False
        self.modo_seleziona.set("")
        self.pannello_scelto = None
        self._sotto_cursore = None
        self.finestra_pannello.place_forget()
        self.slide_densita.place_forget()
        self.slide_perimetri.place_forget()
        self.menu_pannello.pack_forget()
        self._mostra_guide(True)
        self.ax3d.set_position([0.0, 0.0, 0.36 if self.modo_stampa.get() else 1.0, 1.0])
        self.canvas3d.get_tk_widget().configure(cursor="")
        self.suggerimento.place_forget()
        if ridisegna:
            self._ridisegna_3d()

    def _suggerimento_seleziona(self):
        if self.pannello_scelto:
            return
        riga = f"Sotto il cursore: {self._sotto_cursore[1]}" if self._sotto_cursore else "Passa sopra un pannello"
        self.suggerimento.configure(text=f"{riga}\nClic = mostra la sezione del pannello   ◆   ESC = chiudi")
        self.suggerimento.place(**self._pos_sugg)

    def _scegli_pannello(self, faccia):
        if self.modo_stampa.get():                  # STAMPA 3D: il pannello va a destra, in 3D
            self.pannello_scelto = faccia
            self.pannello_stampa = faccia
            self.suggerimento.place_forget()
            self._ridisegna_3d()
            return
        self.pannello_scelto = faccia
        self.suggerimento.place_forget()        # la sotto-finestra dice già tutto
        self._mostra_menu_pannello(faccia)
        normale = ASSI_FACCIA[faccia][0]
        # piano iniziale: il primo perpendicolare al pannello (si vedono guscio e infill nello spessore)
        nome = next(n for n in ("XY", "YZ", "ZX") if self.PIANI[n] != normale)
        self._vista_pannello = None
        self.finestra_pannello.place(relx=1.0, rely=1.0, x=px(-178), y=px(-10), anchor="se",
                                     relwidth=0.52, width=px(-168), relheight=0.64)
        self._mostra_slide_fori(faccia)
        self.ax3d.set_position([0.0, 0.0, 0.5, 1.0])     # la cassa si sposta a sinistra
        if self.piano_pannello.get() == nome:
            self._disegna_pannello()
        else:
            self.piano_pannello.set(nome)           # il trace ridisegna la sotto-finestra
        self._ridisegna_3d()

    # ---------------------------------------- perimetri e infill circolare attorno ai fori
    def _mostra_slide_fori(self, faccia):
        cfg = self.fori_pannelli.get(faccia, {})
        self._carico_slide = True
        self.var_densita_fori.set(int(cfg.get("densita", 0)))
        self.var_perimetri_fori.set(int(cfg.get("perimetri", 0)))
        self._carico_slide = False
        y = px(10) + self.cubo.winfo_reqheight() + int(self.winfo_fpixels("2c"))
        basso = self.riquadro_stampa.winfo_reqheight() + px(20)     # sopra il riquadro STAMPA 3D
        self.slide_perimetri.place(relx=1.0, x=px(-10), y=y, anchor="ne", relheight=1.0, height=-(y + basso))
        self.slide_densita.place(relx=1.0, x=px(-92), y=y, anchor="ne", relheight=1.0, height=-(y + basso))

    def _slide_fori_cambiato(self):
        if self._carico_slide or not self.pannello_scelto:
            return
        cfg = {"densita": self.var_densita_fori.get(), "perimetri": self.var_perimetri_fori.get()}
        if cfg == {"densita": 0, "perimetri": 0}:
            self.fori_pannelli.pop(self.pannello_scelto, None)
        else:
            self.fori_pannelli[self.pannello_scelto] = cfg
        self._programma_aggiornamento()

    # ---------------------------------------- infill custom del pannello scelto
    CAMPI_CUSTOM = ("attivo", "guscio", "tipo", "infill", "linea", "cella")

    def _variabili_custom(self, faccia, dati=None):
        """Variabili dell'infill custom di un pannello (create la prima volta con i
        valori attuali della cassa, così si parte da lì)."""
        if faccia not in self.custom:
            iniziali = {"attivo": "0", "guscio": self.v["guscio"].get(), "tipo": self.tipo_infill.get(),
                        "infill": self.v["infill"].get(), "linea": self.v["linea"].get(),
                        "cella": self.v["cella"].get()}
            iniziali.update({k: str(v) for k, v in (dati or {}).items() if k in self.CAMPI_CUSTOM})
            cv = {k: tk.StringVar(value=iniziali[k]) for k in self.CAMPI_CUSTOM}
            for var in cv.values():
                var.trace_add("write", lambda *_: self._programma_aggiornamento())
            cv["attivo"].trace_add("write", lambda *_: self.after_idle(self._stato_menu_pannello))
            cv["tipo"].trace_add("write", lambda *_: self.after_idle(self._stato_menu_pannello))
            self.custom[faccia] = cv
        return self.custom[faccia]

    def _mostra_menu_pannello(self, faccia):
        f = self._menu_pannello_dentro
        for w in f.winfo_children():
            w.destroy()
        cv = self._variabili_custom(faccia)
        piccolo = self.f_piccolo
        TitoloCerchi(f, NOMI_FACCE[faccia].upper().replace(" ", "\n", 1), self.f_titolo,
                     13 if holo() else 15).grid(
            row=0, column=0, columnspan=2, sticky="w")
        Spunta(f, "Custom infill", cv["attivo"], self.f_etichetta).grid(
            row=1, column=0, columnspan=2, sticky="w", pady=(6, 4))

        def riga(r, testo):
            tk.Label(f, text=testo, bg=NERO, fg=ORO, font=self.f_mono_p).grid(row=r, column=0, sticky="w", pady=2)
            fr = self._frame(f)
            fr.grid(row=r, column=1, sticky="w", padx=(6, 0))
            return fr

        def campo(fr, k, unita):
            c = Campo(fr, cv[k], 3, self.f_numero)
            c.pack(side="left")
            if unita:
                tk.Label(fr, text=unita, bg=NERO, fg=ORO, font=self.f_mono_p).pack(side="left", padx=(3, 0))
            return c

        self._widget_custom = {
            "guscio": campo(riga(2, "Guscio"), "guscio", "mm"),
            "tipo": self._ciclico(riga(3, "Infill"), cv["tipo"], TIPI_INFILL),
            "infill": campo(riga(4, "%"), "infill", "%"),
            "linea": campo(riga(5, "Linea"), "linea", "mm"),
            "cella": campo(riga(6, "Cella"), "cella", "mm"),
        }
        self._widget_custom["tipo"].pack(side="left")
        self._nota_custom = tk.Label(f, text="", bg=NERO, fg=ARGENTO_SC, font=self.f_mono_p, justify="left",
                                     wraplength=px(140))
        self._nota_custom.grid(row=7, column=0, columnspan=2, sticky="w", pady=(6, 0))
        self._faccia_menu = faccia
        if not self.menu_pannello.winfo_ismapped():
            self.menu_pannello.pack(side="left", fill="y", padx=(10, 0), before=self._blocco_centro)
        self._stato_menu_pannello()

    def _stato_menu_pannello(self):
        faccia = getattr(self, "_faccia_menu", None)
        if not faccia or faccia not in self.custom or not self._widget_custom["guscio"].winfo_exists():
            return
        cv = self.custom[faccia]
        attivo = cv["attivo"].get() == "1"
        stampabile = MATERIALI[self.materiale.get()]["stampabile"]
        celle = cv["tipo"].get() == "Celle"
        for k, w in self._widget_custom.items():
            on = attivo and stampabile and not (k == "infill" and celle) and not (k == "cella" and not celle)
            if k == "tipo":
                w.config_stato("normal" if attivo and stampabile else "disabled")
            else:
                w.imposta_attivo(on)
        if not stampabile:
            nota = "Materiale non stampato: pannello pieno."
        elif attivo:
            nota = "Parametri propri: sezioni e modi."
        else:
            nota = "Usa guscio e infill della cassa."
        self._nota_custom.configure(text=nota)

    def leggi_custom(self, p):
        """Parametri custom validi per faccia + errori."""
        risultato, err = {}, []
        for faccia, cv in self.custom.items():
            if cv["attivo"].get() != "1":
                continue
            nome = NOMI_FACCE[faccia]
            try:
                prm = {k: leggi_numero(cv[k].get()) for k in ("guscio", "infill", "linea", "cella")}
            except ValueError:
                err.append(f"{nome}: valore custom non valido")
                continue
            if not 0 <= prm["guscio"] <= p["spessore"] / 2:
                err.append(f"{nome}: guscio tra 0 e metà spessore muri")
                continue
            if not 0 <= prm["infill"] <= 100 or not 0.1 <= prm["linea"] <= 2.0 or \
                    prm["cella"] < 2 or prm["cella"] <= prm["linea"]:
                err.append(f"{nome}: infill custom fuori dai limiti")
                continue
            prm["tipo"] = cv["tipo"].get()
            risultato[faccia] = prm
        return risultato, err

    def _crea_finestra_pannello(self, genitore):
        """Sotto-finestra a destra della vista 3D con la sezione 2D del pannello scelto."""
        self.finestra_pannello = Cornice(genitore, raggio=12, margine=2)
        f = self.finestra_pannello.interno
        testa = self._frame(f)
        testa.pack(fill="x")
        self.titolo_pannello = tk.Label(testa, text="", bg=NERO, fg=ORO, font=self.f_pulsante)
        self.titolo_pannello.pack(side="left")
        Pulsante(testa, "✕", self.f_piccolo, 28, comando=self._esci_seleziona).pack(side="right")
        for nome in ("ZX", "YZ", "XY"):
            Pulsante(testa, nome, self.f_piccolo, 38, variabile=self.piano_pannello,
                     valore=nome).pack(side="right", padx=(0, 4))
        self.piano_pannello.trace_add("write", lambda *_: self._cambia_piano_pannello())

        legenda = self._frame(f)
        legenda.pack(side="bottom", fill="x", pady=(2, 0))
        for nome, col in (("Guscio", COLORE_TAGLIO_PIENO), ("Infill", COLORE_TAGLIO_INFILL),
                          ("Vuoto", COLORE_TAGLIO_VUOTO)):
            esa = "#%02x%02x%02x" % tuple(int(255 * x) for x in col)
            tk.Label(legenda, text="■", bg=NERO, fg=esa, font=self.f_numero).pack(side="left")
            tk.Label(legenda, text=nome, bg=NERO, fg=ORO, font=self.f_mono_p).pack(side="left", padx=(2, 8))
        self.info_pannello = tk.Label(legenda, text="", bg=NERO, fg=ARGENTO_SC, font=self.f_piccolo)
        self.info_pannello.pack(side="right")

        self.fig_pannello = Figure(figsize=(3, 2), dpi=100, facecolor=NERO)
        self.ax_pannello = self.fig_pannello.add_axes([0.11, 0.19, 0.86, 0.77])
        self.canvas_pannello = FigureCanvasTkAgg(self.fig_pannello, master=f)
        w = self.canvas_pannello.get_tk_widget()
        w.configure(bg=NERO, highlightthickness=0)
        w.pack(fill="both", expand=True, pady=(4, 0))
        self.canvas_pannello.mpl_connect("scroll_event", self._rotella_pannello)
        self.canvas_pannello.mpl_connect("button_press_event", self._premi_pannello)
        self.canvas_pannello.mpl_connect("motion_notify_event", self._trascina_pannello)
        self.canvas_pannello.mpl_connect("button_release_event", lambda _e: setattr(self, "_trascinamento", None))
        self._trascinamento = None


    def _cambia_piano_pannello(self):
        self._vista_pannello = None
        self._disegna_pannello()

    def _dati_sezione_pannello(self):
        """Piano (asse k, coordinata c) e finestra della sezione a metà del pannello scelto."""
        geo, f = self._ultimo_disegno, self.pannello_scelto
        dim, t = geo["dim"], geo["t"]
        normale = ASSI_FACCIA[f][0]
        k = self.PIANI[self.piano_pannello.get()]
        ia, ib = [q for q in range(3) if q != k]
        verso_zero = f in ("fronte", "sx", "sotto")
        if k == normale:                                # piano parallelo al pannello: a metà spessore
            c = t / 2 if verso_zero else dim[k] - t / 2
            finestra = [(0.0, dim[ia]), (0.0, dim[ib])]
        else:                                           # piano perpendicolare: a metà pannello
            c = dim[k] / 2
            if geo["tipo_infill"] == "Celle" and geo["stampabile"]:
                # a metà può cadere proprio su una costola: si taglia al centro della cella
                campata = dim[k] - 2 * t
                passo = campata / max(1, round(campata / geo["cella"]))
                c = t + passo * (np.floor((c - t) / passo) + 0.5)
            finestra = []
            for q in (ia, ib):
                if q == normale:                        # spessore del pannello + 3 mm d'aria
                    finestra.append((0.0, t + 3.0) if verso_zero else (dim[q] - t - 3.0, dim[q]))
                else:
                    finestra.append((0.0, dim[q]))
        return k, c, ia, ib, finestra, normale, verso_zero

    def _disegna_pannello(self):
        if not self.pannello_scelto or self._ultimo_disegno is None:
            return
        geo = self._ultimo_disegno
        k, c, ia, ib, finestra, normale, verso_zero = self._dati_sezione_pannello()
        (a0, a1), (b0, b1) = finestra
        h = max(0.04, np.sqrt((a1 - a0) * (b1 - b0) / 1.5e6))      # mm per pixel del calcolo
        img, (ea, eb) = self._immagine_sezione(geo, (a0, a1), (b0, b1), h, 1)

        # asse lungo sempre in orizzontale (la sotto-finestra è più larga che alta)
        estensioni = [ea, eb]
        assi = [ia, ib]
        self._trasposta_pannello = (b1 - b0) > (a1 - a0)
        if self._trasposta_pannello:
            img = img.transpose(1, 0, 2)
            estensioni.reverse()
            assi.reverse()
        (o0, o1), (v0, v1) = estensioni

        ax = self.ax_pannello
        ax.clear()
        self._dettaglio = None
        ax.set_facecolor(NERO)
        ax.imshow(img, origin="lower", extent=(o0, o1, v0, v1), interpolation="nearest", aspect="equal")
        if self._vista_pannello is None:
            vista = [(o0, o1), (v0, v1)]
            if k != normale:
                # taglio perpendicolare: in verticale tutto lo spessore (+3 mm), in
                # orizzontale un tratto al centro del pannello con le stesse proporzioni
                # della finestra, così guscio e infill si vedono subito bene
                bb = ax.get_window_extent()
                rapporto = bb.width / bb.height if bb.height > 0 else 2.0
                semi = (v1 - v0) * rapporto / 2
                centro = (o0 + o1) / 2
                vista[0] = (max(o0, centro - semi), min(o1, centro + semi))
            self._vista_pannello = vista
        ax.set_xlim(*self._vista_pannello[0])
        ax.set_ylim(*self._vista_pannello[1])
        nomi = "xyz"
        ax.set_xlabel(f"{nomi[assi[0]]} [mm]", color=ORO, fontsize=8 * TESTO_K, labelpad=1)
        ax.set_ylabel(f"{nomi[assi[1]]} [mm]", color=ORO, fontsize=8 * TESTO_K, labelpad=1)
        ax.tick_params(colors=ARGENTO_SC, labelsize=7 * TESTO_K)
        for lato in ax.spines.values():
            lato.set_color(ORO_SCURO)
        self.titolo_pannello.configure(
            text=f"{self.pannello_scelto.upper()} · {nomi[k]} = {c:.0f} mm")
        self.info_pannello.configure(text="rotella = zoom · trascina = sposta")
        self._finestra_corrente = ((a0, a1), (b0, b1), h)
        self.canvas_pannello.draw()
        self._dettaglio_pannello()

    def _immagine_sezione(self, geo, intervallo_a, intervallo_b, h, ss):
        """Immagine RGB della sezione del pannello scelto su un rettangolo (assi a, b del
        piano), con pixel di lato h [mm]. ss > 1: ogni pixel è la media di ss×ss punti,
        così i bordi curvi (fori, anelli, gyroid) escono sfumati e non a scalini.
        Restituisce (immagine (nb, na, 3), estensioni reali dei due assi)."""
        k, c, ia, ib, _fin, normale, verso_zero = self._dati_sezione_pannello()
        (a0, a1), (b0, b1) = intervallo_a, intervallo_b
        na, nb = max(1, int(np.ceil((a1 - a0) / h))), max(1, int(np.ceil((b1 - b0) / h)))
        hs = h / ss
        A = a0 + (np.arange(na * ss) + 0.5) * hs
        B = b0 + (np.arange(nb * ss) + 0.5) * hs
        P = np.zeros((len(B), len(A), 3))
        P[..., k], P[..., ia], P[..., ib] = c, A[None, :], B[:, None]
        classi = classifica_punti(geo, P)
        prof = P[..., normale] if verso_zero else geo["dim"][normale] - P[..., normale]
        tavolozza = np.array([[0.03, 0.03, 0.03], COLORE_TAGLIO_PIENO,
                              COLORE_TAGLIO_INFILL, COLORE_TAGLIO_VUOTO])
        img = tavolozza[classi]
        img[(prof > geo["t"] + 1e-6) & (classi != ARIA)] *= 0.4     # pareti di altri pannelli: attenuate
        if ss > 1:
            img = img.reshape(nb, ss, na, ss, 3).mean(axis=(1, 3))
        return img, ((a0, a0 + na * h), (b0, b0 + nb * h))

    def _dettaglio_pannello(self):
        """Ricalcola solo la parte visibile alla risoluzione dello schermo (con
        antialiasing), sopra l'immagine di base: dopo zoom e spostamenti i bordi
        restano netti invece di diventare scalini."""
        self._attesa_dettaglio = None
        if not self.pannello_scelto or self._ultimo_disegno is None or self._vista_pannello is None:
            return
        ax = self.ax_pannello
        (fa, fb, h_base) = self._finestra_corrente
        (x0, x1), (y0, y1) = ax.get_xlim(), ax.get_ylim()
        bb = ax.get_window_extent()
        if bb.width < 10 or bb.height < 10:
            return
        h = max((x1 - x0) / bb.width, (y1 - y0) / bb.height)          # mm per pixel dello schermo
        vis = [(x0, x1), (y0, y1)]
        if self._trasposta_pannello:
            vis.reverse()                                               # torna agli assi (a, b)
        ra = (max(fa[0], vis[0][0]), min(fa[1], vis[0][1]))
        rb = (max(fb[0], vis[1][0]), min(fb[1], vis[1][1]))
        if self._dettaglio is not None:
            self._dettaglio.remove()
            self._dettaglio = None
        if ra[1] <= ra[0] or rb[1] <= rb[0]:
            self.canvas_pannello.draw_idle()
            return
        img, (ea, eb) = self._immagine_sezione(self._ultimo_disegno, ra, rb, h, 3)
        est = [ea, eb]
        if self._trasposta_pannello:
            img = img.transpose(1, 0, 2)
            est.reverse()
        (o0, o1), (v0, v1) = est
        self._dettaglio = ax.imshow(img, origin="lower", extent=(o0, o1, v0, v1),
                                    interpolation="nearest", aspect="equal", zorder=2)
        ax.set_xlim(x0, x1)
        ax.set_ylim(y0, y1)
        self.canvas_pannello.draw_idle()

    def _programma_dettaglio(self):
        if getattr(self, "_attesa_dettaglio", None):
            self.after_cancel(self._attesa_dettaglio)
        self._attesa_dettaglio = self.after(150, self._dettaglio_pannello)

    def _rotella_pannello(self, evento):
        if evento.inaxes is not self.ax_pannello or self._vista_pannello is None:
            return
        f = 0.8 if evento.button == "up" else 1.25
        (x0, x1), (y0, y1) = self._vista_pannello
        x, y = evento.xdata, evento.ydata
        self._vista_pannello = [(x + (x0 - x) * f, x + (x1 - x) * f), (y + (y0 - y) * f, y + (y1 - y) * f)]
        self.ax_pannello.set_xlim(*self._vista_pannello[0])
        self.ax_pannello.set_ylim(*self._vista_pannello[1])
        self.canvas_pannello.draw_idle()
        self._programma_dettaglio()

    def _premi_pannello(self, evento):
        if evento.inaxes is self.ax_pannello:
            self._trascinamento = (evento.x, evento.y, self._vista_pannello)

    def _trascina_pannello(self, evento):
        if not self._trascinamento or not evento.button:
            return
        x0p, y0p, vista = self._trascinamento
        (x0, x1), (y0, y1) = vista
        bb = self.ax_pannello.get_window_extent()
        dx = (evento.x - x0p) / bb.width * (x1 - x0)
        dy = (evento.y - y0p) / bb.height * (y1 - y0)
        self._vista_pannello = [(x0 - dx, x1 - dx), (y0 - dy, y1 - dy)]
        self.ax_pannello.set_xlim(*self._vista_pannello[0])
        self.ax_pannello.set_ylim(*self._vista_pannello[1])
        self.canvas_pannello.draw_idle()
        self._programma_dettaglio()

    def _mostra_suggerimento(self):
        riga = f"Sotto il cursore: {self._sotto_cursore[1]}" if self._sotto_cursore else "Passa sopra una parte"
        self.suggerimento.configure(
            text=f"{riga}\nClic = seleziona ({len(self.selezionati)})   ◆   INVIO = nascondi   ◆   ESC = annulla")
        self.suggerimento.place(**self._pos_sugg)

    def _corpo_sotto(self, x, y, solo_pannelli=False):
        """Corpo visibile più vicino all'osservatore nel punto (x, y) dello schermo."""
        ax = self.ax3d
        e, a = np.radians(ax.elev), np.radians(ax.azim)
        cam = np.array([np.cos(e) * np.cos(a), np.cos(e) * np.sin(a), np.sin(e)])
        M = ax.get_proj()
        migliore = None
        for corpo, P, tipo, nome in self._selezionabili:
            if corpo[0] == "taglio" or (solo_pannelli and corpo[0] != "pannello"):
                continue
            xs, ys, _ = proj3d.proj_transform(P[:, 0], P[:, 1], P[:, 2], M)
            S = ax.transData.transform(np.column_stack([xs, ys]))
            profondita = P @ cam                       # più grande = più vicino
            if tipo == "piano":
                if not PercorsoMpl(S).contains_point((x, y)):
                    continue
                # su un piano la profondità varia linearmente sullo schermo
                A = np.column_stack([S, np.ones(len(S))])
                coeff = np.linalg.lstsq(A, profondita, rcond=None)[0]
                valore = coeff @ [x, y, 1.0]
            else:
                if not PercorsoMpl(inviluppo_convesso(S)).contains_point((x, y)):
                    continue
                d2 = ((S - [x, y]) ** 2).sum(axis=1)
                vicini = d2 < max(64.0, d2.min() + 1)
                valore = profondita[vicini].max()
            if corpo[0] == "driver":
                valore += 0.05                         # il driver sta sopra al suo pannello
            if migliore is None or valore > migliore[0]:
                migliore = (valore, corpo, nome)
        return (migliore[1], migliore[2]) if migliore else None

    def _sul_pezzo(self, evento):
        return (self.modo_stampa.get() and self.ax_stampa is not None and
                evento.inaxes is self.ax_stampa and getattr(self, "_vista_pezzo", None) is not None)

    def _mouse_premuto(self, evento):
        self._pressione = (evento.x, evento.y)
        self._tasto_premuto = evento.button
        self._drag_pezzo = None
        if self._sul_pezzo(evento):
            if evento.dblclick:                        # doppio clic: vista e zoom iniziali
                self._vista_pezzo = None
                self._ridisegna_pezzo()
                return
            self._drag_pezzo = (evento.x, evento.y, self._vista_pezzo[0], self._vista_pezzo[1])

    def _mouse_rilasciato(self, evento):
        if getattr(self, "_drag_pezzo", None) is not None:
            self._drag_pezzo = None
            self._pressione = None
            return
        clic = (self._pressione is not None and
                np.hypot(evento.x - self._pressione[0], evento.y - self._pressione[1]) < 4)
        self._pressione = None
        if self.modo_seleziona.get() and clic:
            trovato = self._corpo_sotto(evento.x, evento.y, solo_pannelli=True)
            if trovato:
                self._scegli_pannello(trovato[0][1])
        elif self.modo_sezione.get() and clic:
            self._applica_sezione()
        elif self.modo_nascondi.get() and clic:
            trovato = self._corpo_sotto(evento.x, evento.y)
            if trovato:
                self.selezionati ^= {trovato[0]}
                self._mostra_suggerimento()
                self._ridisegna_3d()
        elif not clic:
            if getattr(self, "_tasto_premuto", 1) in (2, 3) and self._ultimo_disegno is not None:
                ax = self.ax3d                         # fine spostamento: si tengono i nuovi limiti
                self._limiti = [tuple(ax.get_xlim()), tuple(ax.get_ylim()), tuple(ax.get_zlim())]
            self._ridisegna_3d()                       # fine rotazione: riordina le facce

    def _mouse_mosso(self, evento):
        if getattr(self, "_drag_pezzo", None) is not None and evento.button:   # ruota solo il pezzo
            x0, y0, el0, az0 = self._drag_pezzo
            self._vista_pezzo[0] = float(np.clip(el0 - (evento.y - y0) * 0.4, -90, 90))
            self._vista_pezzo[1] = az0 - (evento.x - x0) * 0.4
            self._programma_pezzo()
            return
        if evento.button:                              # rotazione in corso
            self.cubo.disegna(self.ax3d.elev, self.ax3d.azim)
            return
        if self.modo_sezione.get():
            self._anteprima_sotto(evento.x, evento.y)
            return
        if not (self.modo_nascondi.get() or self.modo_seleziona.get()):
            return
        trovato = self._corpo_sotto(evento.x, evento.y, solo_pannelli=bool(self.modo_seleziona.get()))
        if trovato != self._sotto_cursore:
            self._sotto_cursore = trovato
            if self.modo_seleziona.get():
                self._suggerimento_seleziona()
            else:
                self._mostra_suggerimento()
            self._ridisegna_3d()

    def _ridisegna_3d(self):
        self._attesa_anteprima = None
        if self._ultimo_disegno is None:
            return
        evidenziati = {c: "sel" for c in self.selezionati}
        if self.pannello_scelto and self.modo_seleziona.get():
            evidenziati[("pannello", self.pannello_scelto)] = "sel"
        if self._sotto_cursore and self._sotto_cursore[0] not in self.selezionati:
            evidenziati[self._sotto_cursore[0]] = "hover"
        if self.modo_stampa.get() and self.pannello_stampa:
            evidenziati[("pannello", self.pannello_stampa)] = "sel"
        for faccia in getattr(self, "_guide_evidenziate", set()):    # voce Guide nei RINFORZI
            evidenziati[("pannello", faccia)] = "giallo"
        geo = self._ultimo_disegno
        if self.driver_reali.get():
            ve = getattr(self, "ve", {})
            geo = dict(geo, stl_reali={"Woofer": ve.get("stl_tri_WOOFER"), "Mid": ve.get("stl_tri_MID"),
                                       "Tweeter": ve.get("stl_tri_TWEETER")})
        self._selezionabili = disegna_cassa(self.ax3d, geo, frozenset(self.nascosti),
                                            evidenziati, self.sezione, self._anteprima, self._limiti)
        # mplot3d taglia tutto sul quadrato degli assi: quando la vista occupa tutto
        # il riquadro niente taglio, così zoomando e spostando la cassa riempie lo spazio
        intero = self.ax3d.get_position(original=True).width > 0.99
        for artista in self.ax3d.get_children():
            artista.set_clip_on(not intero)
        if self.modo_stampa.get() and self.ax_stampa is not None:
            self._disegna_stampa()
        self.canvas3d.draw_idle()
        self.cubo.disegna(self.ax3d.elev, self.ax3d.azim)

    def _colonna_sinistra(self, f):
        f.rowconfigure(0, weight=1)
        f.columnconfigure(0, weight=1)

        cornice = Cornice(f)
        interno = cornice.interno
        cornice.grid(row=0, column=0, sticky="nsew")
        self.fig3d = Figure(figsize=(5.2, 3.6), dpi=100, facecolor=NERO)
        self.fig3d.subplots_adjust(0, 0, 1, 1)
        self.ax3d = self.fig3d.add_subplot(projection="3d")
        # sinistro = ruota; destro o centrale = sposta (pan); lo zoom è sulla rotella
        self.ax3d.mouse_init(rotate_btn=1, pan_btn=[2, 3], zoom_btn=[])
        self.canvas3d = FigureCanvasTkAgg(self.fig3d, master=interno)
        w = self.canvas3d.get_tk_widget()
        w.configure(bg=NERO, highlightthickness=0)
        w.pack(fill="both", expand=True)
        self.canvas3d.mpl_connect("button_press_event", self._mouse_premuto)
        self.canvas3d.mpl_connect("button_release_event", self._mouse_rilasciato)
        self.canvas3d.mpl_connect("motion_notify_event", self._mouse_mosso)
        self.canvas3d.mpl_connect("scroll_event", self._rotella)
        self.cubo = CuboVista(interno, self.f_titolo, self._imposta_vista)
        self.cubo.place(relx=1.0, x=px(-10), y=px(10), anchor="ne")
        # sfera dei colori sotto ⌂ ISO, larga quanto la scritta
        larghezza_iso = tkfont.Font(root=self, font=(self.f_titolo[0], round(8 * TESTO_K), "bold")).measure("⌂ ISO")
        # icona piccola: clic = si apre la sfera grande (3,2×) per scegliere con calma;
        # clic altrove = si richiude. Tasto destro sull'icona = colore del tema.
        base = max(18, larghezza_iso)
        self.sfera = SferaColori(interno, base,
                                 lambda c: self._apri_sfera() if c else self._scegli_colore_cassa(""))
        self._pos_sfera = dict(relx=1.0, x=px(-10) - self.cubo.winfo_reqwidth() / 2,
                               y=px(12) + self.cubo.winfo_reqheight(), anchor="n")
        self.sfera.place(**self._pos_sfera)
        self.sfera_grande = SferaColori(interno, int(3.2 * base), self._scegli_colore_cassa)
        self.winfo_toplevel().bind("<Button-1>", self._chiudi_sfera, add="+")
        self.winfo_toplevel().bind("<Escape>", lambda e: self._chiudi_sfera(None), add="+")
        # cursori dei fori del pannello scelto (compaiono con SELEZIONA, 2 cm sotto ⌂ ISO)
        self.slide_densita = SlideVerticale(interno, "Densità\nnei fori", self.var_densita_fori, 0, 90, 5,
                                            (self.f_piccolo[0], 8, "bold"), self.f_numero, "barra", " %")
        self.slide_perimetri = SlideVerticale(interno, "Perimetri\nnei fori", self.var_perimetri_fori, 0, 20, 1,
                                              (self.f_piccolo[0], 8, "bold"), self.f_numero, "blocchi")
        for var in (self.var_densita_fori, self.var_perimetri_fori):
            var.trace_add("write", lambda *_: self._slide_fori_cambiato())

        # pulsanti in alto a sinistra, posizionati uno per uno (un contenitore
        # disegnerebbe un rettangolo nero sopra la cassa)
        # posizioni ricavate dalle misure vere dei pulsanti (crescono col testo)
        p_mo = Pulsante(interno, "MOSTRA", self.f_piccolo, 86, comando=self._mostra_tutto)
        p_na = Pulsante(interno, "NASCONDI", self.f_piccolo, 86, variabile=self.modo_nascondi,
                        valore="attivo", comando=self._attiva_nascondi)
        p_se = Pulsante(interno, "SEZIONE", self.f_piccolo, 86, variabile=self.modo_sezione,
                        valore="attivo", comando=self._attiva_sezione)
        p_sl = Pulsante(interno, "SELEZIONA", self.f_piccolo, 86, variabile=self.modo_seleziona,
                        valore="attivo", comando=self._attiva_seleziona)
        passo_y = p_mo.winfo_reqheight() + px(6)
        p_mo.place(x=px(10), y=px(10))
        p_na.place(x=px(10) + p_mo.winfo_reqwidth() + px(6), y=px(10))
        p_se.place(x=px(10), y=px(10) + passo_y)
        p_sl.place(x=px(10), y=px(10) + 2 * passo_y)
        self._pos_piani = dict(x=px(10) + p_se.winfo_reqwidth() + px(6), y=px(10) + passo_y)
        self._pos_sugg = dict(x=px(12), y=px(10) + 3 * passo_y + px(4))
        self._crea_finestra_pannello(interno)
        self.scelta_piano = self._frame(interno)            # XY / YZ / ZX, visibile solo in sezione
        for i, nome in enumerate(("XY", "YZ", "ZX")):
            Pulsante(self.scelta_piano, nome, self.f_piccolo, 40, variabile=self.piano_sezione,
                     valore=nome).pack(side="left", padx=(0 if i == 0 else 4, 0))
        self.piano_sezione.trace_add("write", lambda *_: self._cambia_piano())
        self.suggerimento = tk.Label(interno, bg=NERO, fg=ORO_CHIARO, font=self.f_numero, justify="left")
        # colore del filamento: scritta in basso a sinistra, oro al passaggio, clic = cambia
        # tasto come quelli dei materiali: cassa di vetro (trasparente) oppure piena
        self.scritta_colore = Pulsante(interno, self.vista_cassa.get(), self.f_pulsante, 112,
                                       comando=lambda: self.vista_cassa.set(
                                           "Pieno" if self.vista_cassa.get() == "Trasparente" else "Trasparente"))
        self.scritta_colore.place(x=px(10), rely=1.0, y=px(-10), anchor="sw")
        self.vista_cassa.trace_add("write", lambda *_: self.scritta_colore.imposta_testo(self.vista_cassa.get()))
        # BORDI: accende/spegne gli spigoli luminosi della cassa
        # (il pulsante scrive "si" nella sua variabile prima del comando: per questo
        # lo stato vero sta in bordi_cassa e bordi_txt serve solo ad accenderlo)
        self.bordi_txt = tk.StringVar(value=self.bordi_cassa.get())
        self.bordi_cassa.trace_add("write", lambda *_: self.bordi_txt.set(self.bordi_cassa.get()))
        self.p_bordi = Pulsante(interno, "Bordi", self.f_pulsante, 112, variabile=self.bordi_txt,
                                valore="si", comando=lambda: self.bordi_cassa.set(
                                    "" if self.bordi_cassa.get() == "si" else "si"))
        x_bordi = px(10) + self.scritta_colore.winfo_reqwidth() + px(8)
        self.p_bordi.place(x=x_bordi, rely=1.0, y=px(-10), anchor="sw")
        # DRIVER REALI: gli STL caricati nella scheda Elettrica al posto dei dischi; solo visione
        self.p_reali = Pulsante(interno, "Driver reali", self.f_pulsante, 112, variabile=self.driver_reali_txt,
                                valore="si", comando=self._attiva_driver_reali)
        self.p_reali.place(x=x_bordi + self.p_bordi.winfo_reqwidth() + px(8), rely=1.0, y=px(-10), anchor="sw")
        # STAMPA 3D: riquadro dorato in basso a destra; a sinistra la cassa piccola,
        # a destra il pannello scelto con SELEZIONA, con le guide d'incollaggio
        self.riquadro_stampa = Cornice(interno, raggio=10, margine=4, adatta=True)
        self.riquadro_stampa.place(relx=1.0, rely=1.0, x=px(-8), y=px(-8), anchor="se")
        self.testo_stampa = tk.Label(self.riquadro_stampa.interno, text="STAMPA 3D", bg=NERO, fg=ORO,
                                     font=(self.f_titolo[0], round(12 * TESTO_K), "bold"), cursor="hand2", padx=10, pady=2)
        self.testo_stampa.pack()
        for w in (self.testo_stampa, self.riquadro_stampa):
            w.bind("<Button-1>", lambda _e: self._attiva_stampa())
        self.testo_stampa.bind("<Enter>", lambda _e: self.testo_stampa.configure(fg=ORO_MEDIO))
        self.testo_stampa.bind("<Leave>", lambda _e: self.testo_stampa.configure(
            fg=ORO_CHIARO if self.modo_stampa.get() else ORO))
        # GUIDE d'incollaggio: compare solo in STAMPA 3D, a destra dell'anteprima del pezzo
        self._riquadro_guide = tk.Frame(interno, bg=NERO)
        self._pannello_guide(self._riquadro_guide)
        self.scelta_export = self._frame(interno)          # solido unico / pannelli (solo in STAMPA 3D)
        for i, nome in enumerate(("Solido unico", "Pannelli")):
            Pulsante(self.scelta_export, nome, self.f_piccolo, 96, variabile=self.export_stl,
                     valore=nome).pack(side="left", padx=(0 if i == 0 else 6, 0))
        self.export_stl.trace_add("write", lambda *_: self._ridisegna_3d())
        self.bind("<Return>", self._conferma_nascondi)
        self.bind("<KP_Enter>", self._conferma_nascondi)
        self.bind("<Escape>", self._esc)

        sotto = self._frame(f)
        sotto.grid(row=1, column=0, sticky="ew", pady=(14, 0))
        par = self._frame(sotto)
        par.pack(side="left", anchor="n", padx=(4, 0))
        drv = self._frame(sotto)
        drv.pack(side="right", anchor="n")
        self._pannello_driver(drv)
        centro = self._frame(sotto)                       # tra parametri e driver
        self._blocco_centro = centro                      # rinforzi + guide
        centro.pack(side="right", fill="both", expand=True, padx=(10, 14))
        centro.columnconfigure(0, weight=1)
        centro.rowconfigure(0, weight=1)
        rinf = self._frame(centro)                        # rinforzi: sempre a tutta larghezza
        rinf.grid(row=0, column=0, sticky="nsew")
        self._pannello_rinforzi(rinf)
        # sotto-menu del pannello scelto con SELEZIONA (a sinistra dei rinforzi)
        self.menu_pannello = Cornice(sotto, raggio=12, margine=2)
        self.menu_pannello.configure(width=px(170))
        self._menu_pannello_dentro = self.menu_pannello.interno

        self._etichetta(par, "Dimensioni").grid(row=0, column=0, sticky="w", pady=4)
        riga_dim = self._frame(par)
        riga_dim.grid(row=0, column=1, columnspan=3, sticky="w")
        for i, k in enumerate(["Z", "Y", "X"]):
            self._etichetta(riga_dim, f"{k}").grid(row=0, column=2 * i, padx=(0 if i == 0 else 10, 4))
            self._entry(riga_dim, k, 4).grid(row=0, column=2 * i + 1)
        self._etichetta(riga_dim, "mm").grid(row=0, column=6, padx=(6, 0))

        self._campo(par, 1, "Spessore muri", "spessore", "mm")
        self._campo(par, 2, "Guscio (perimetri)", "guscio", "mm")

        self._etichetta(par, "Tipo infill").grid(row=3, column=0, sticky="w", pady=4)
        riga_inf = self._frame(par)
        riga_inf.grid(row=3, column=1, columnspan=3, sticky="w")
        self.bottoni_infill = []
        for t in TIPI_INFILL:
            b = self._pulsante(riga_inf, t, self.tipo_infill, 68)
            b.pack(side="left", padx=(0, 5))
            self.bottoni_infill.append(b)

        self.campo_infill = self._campo(par, 4, "% infill", "infill", "%")
        self.campo_linea = self._campo(par, 5, "Linea infill", "linea", "mm")
        self.campo_cella = self._campo(par, 6, "Cella", "cella", "mm")
        self._campo(par, 7, "Raccordo bordi", "raccordo", "mm")
        self._etichetta(par, "Rinforzi angoli").grid(row=8, column=0, sticky="w", pady=4)
        riga_ang = self._frame(par)
        riga_ang.grid(row=8, column=1, columnspan=3, sticky="w")
        self._etichetta(riga_ang, "lato").grid(row=0, column=0, padx=(0, 4))
        self._entry(riga_ang, "triangoli", 4).grid(row=0, column=1)
        self._etichetta(riga_ang, "braccio").grid(row=0, column=2, padx=(10, 4))
        self._entry(riga_ang, "bracci", 4).grid(row=0, column=3)
        self._etichetta(riga_ang, "mm").grid(row=0, column=4, padx=(6, 0))
        par.columnconfigure(0, minsize=132)

    # ------------------------------------------------------ pannello driver
    def _pannello_driver(self, genitore):
        """Micro-menu a fogli: un foglio (linguetta) per ogni driver."""
        cornice = Cornice(genitore, raggio=12, margine=2, adatta=True)
        cornice.pack(anchor="w")
        self.form_driver = cornice.interno
        self.barra_linguette = self._frame(genitore)
        self.barra_linguette.pack(anchor="w", padx=12)
        self._ricostruisci_driver()

    # ------------------------------------------------ pannelli di rinforzo
    CAMPI_RINFORZO = {"nome": "", "piano": "XY", "pos": "100", "sp": "6", "guscio": "1.2",
                      "tipo": "Grid", "infill": "20", "linea": "0.45", "cella": "30", "foro": "60", "anello": "3",
                      "soppresso": "0"}

    def _nuove_variabili_rinforzo(self, dati):
        rv = {k: tk.StringVar(value=str(dati.get(k, v))) for k, v in self.CAMPI_RINFORZO.items()}
        rv["_aperto"] = dati.get("_aperto", False)
        rv["_bordo"] = tk.StringVar(value="")              # larghezza della cornice attorno al foro
        for k, var in rv.items():
            if not k.startswith("_"):
                var.trace_add("write", lambda *_: self._programma_aggiornamento())
        rv["tipo"].trace_add("write", lambda *_: self.after_idle(self._aggiorna_campi_rinforzi))
        rv["soppresso"].trace_add("write", lambda *_: self.after_idle(self._ricostruisci_rinforzi))
        return rv

    def _pannello_guide(self, genitore):
        """Guide lunghe per incollare i pannelli stampati: maschio sui pannelli
        centrali, femmina (scanalatura) su sopra e sotto."""
        cornice = Cornice(genitore, raggio=12, margine=2, adatta=True)
        cornice.pack()
        f = cornice.interno
        TitoloCerchi(f, "GUIDE", self.f_titolo, 15).grid(row=0, column=0, columnspan=3, sticky="w", pady=(2, 8))
        for r, (testo, chiave) in enumerate([("Altezza", "guida_h"), ("Larghezza", "guida_w"),
                                             ("Dal bordo", "guida_d")], start=1):
            self._etichetta(f, testo, font=self.f_mono_p).grid(row=r, column=0, sticky="w", pady=3)
            self._entry(f, chiave, 4).grid(row=r, column=1, sticky="w", padx=(6, 4))
            self._etichetta(f, "mm", font=self.f_mono_p).grid(row=r, column=2, sticky="w")
        self._etichetta(f, "Gioco", font=self.f_mono_p).grid(row=4, column=0, sticky="w", pady=(8, 2))
        tk.Label(f, textvariable=self.v["gioco"], bg=NERO, fg=ARGENTO, font=self.f_numero).grid(
            row=4, column=1, sticky="w", padx=(6, 0), pady=(8, 2))
        self._etichetta(f, "mm", font=self.f_mono_p).grid(row=4, column=2, sticky="w", pady=(8, 2))
        SceltaQuadretti(f, self.v["gioco"], [round(0.1 * i, 1) for i in range(1, 11)], self.f_mono_p).grid(
            row=5, column=0, columnspan=3, sticky="w")
        self._etichetta(f, "maschio sui pannelli centrali,\nfemmina su sopra e sotto", font=self.f_mono_p,
                        fg=ARGENTO_SC, justify="left").grid(row=6, column=0, columnspan=3, sticky="w", pady=(8, 0))

    def _pannello_rinforzi(self, genitore):
        """Sezione 'Pannelli di rinforzo': elenco a tendina (stile sottoassiemi)."""
        cornice = Cornice(genitore, raggio=12, margine=2)
        cornice.pack(fill="both", expand=True)
        f = cornice.interno
        testa = self._frame(f)
        testa.pack(fill="x")
        TitoloCerchi(testa, "RINFORZI", self.f_titolo, 15).pack(side="left", pady=(2, 0))
        Pulsante(testa, "+", self.f_pulsante, 30, comando=self._aggiungi_rinforzo).pack(side="right")

        # area scorrevole con la rotella
        self._tela_rinforzi = tk.Canvas(f, bg=NERO, highlightthickness=0, bd=0, width=px(120), height=px(120))
        self._tela_rinforzi.pack(fill="both", expand=True, pady=(6, 0))
        self.lista_rinforzi = self._frame(self._tela_rinforzi)
        self._tela_rinforzi.create_window(0, 0, window=self.lista_rinforzi, anchor="nw")
        def regione(_e=None):
            tela = self._tela_rinforzi
            tela.configure(scrollregion=(0, 0, self.lista_rinforzi.winfo_reqwidth(),
                                         max(self.lista_rinforzi.winfo_reqheight(), tela.winfo_height())))
            if self.lista_rinforzi.winfo_reqheight() <= tela.winfo_height():
                tela.yview_moveto(0)                 # elenco corto: sempre dall'inizio
        self.lista_rinforzi.bind("<Configure>", regione)
        self._tela_rinforzi.bind("<Configure>", regione, add="+")

        # rotella: un solo gestore globale che scorre l'elenco quando il cursore è
        # sopra l'area dei rinforzi, anche se è sopra un campo o un pulsante
        def rotella(e):
            tela = self._tela_rinforzi
            x, y = self.winfo_pointerxy()
            dentro = (tela.winfo_rootx() <= x < tela.winfo_rootx() + tela.winfo_width() and
                      tela.winfo_rooty() <= y < tela.winfo_rooty() + tela.winfo_height())
            if dentro and self.lista_rinforzi.winfo_reqheight() > tela.winfo_height():
                tela.yview_scroll(-1 if (getattr(e, "delta", 0) > 0 or e.num == 4) else 1, "units")
        self.bind_all("<MouseWheel>", rotella, add="+")
        self.bind_all("<Button-4>", rotella, add="+")
        self.bind_all("<Button-5>", rotella, add="+")
        self._vuoto_rinforzi = tk.Label(f, text="Nessun rinforzo:\npremi +", bg=NERO, fg=GRIGIO_DIS,
                                        font=self.f_mono_p)
        self._ricostruisci_rinforzi()
        # la voce Guide segue i parametri delle guide (ok / da sistemare)
        self._stato_guide_lista = None

        def ricontrolla(*_):
            p, _err = self.leggi_parametri()
            stato = problemi_guide(p) if "guida_h" in p else "x"
            if stato != self._stato_guide_lista:
                self._stato_guide_lista = stato
                self.after_idle(self._ricostruisci_rinforzi)
        for k in ("guida_h", "guida_w", "guida_d", "gioco", "spessore"):
            if k in self.v:
                self.v[k].trace_add("write", ricontrolla)

    def _aggiungi_rinforzo(self):
        dim = self._ultimo_disegno["dim"] if self._ultimo_disegno else np.array([200, 170, 350.0])
        for rv in self.rinforzi:
            rv["_aperto"] = False                    # gli altri si chiudono
        dati = dict(self.CAMPI_RINFORZO, nome=f"Rinforzo {len(self.rinforzi) + 1}",
                    pos=f"{dim[2] / 2:g}", _aperto=True)
        self.rinforzi.append(self._nuove_variabili_rinforzo(dati))
        self._ricostruisci_rinforzi()
        self._programma_aggiornamento()
        self.after(50, lambda: self._tela_rinforzi.yview_moveto(1.0))

    def _togli_rinforzo(self, rv):
        self.rinforzi.remove(rv)
        self._ricostruisci_rinforzi()
        self._programma_aggiornamento()

    def _apri_chiudi_rinforzo(self, rv):
        rv["_aperto"] = not rv["_aperto"]
        self.after_idle(self._ricostruisci_rinforzi)

    NOMI_GUIDE = (("fronte", "Fronte", "maschio"), ("retro", "Retro", "maschio"),
                  ("sx", "Fianco sinistro", "maschio"), ("dx", "Fianco destro", "maschio"),
                  ("sopra", "Sopra", "femmina"), ("sotto", "Sotto", "femmina"))

    def _voce_guide(self):
        """Prima voce dei RINFORZI: i pannelli che hanno le guide d'incollaggio.
        Clic su un pannello = evidenziato in giallo nella vista 3D; riclic = spento."""
        if not hasattr(self, "_guide_evidenziate"):
            self._guide_evidenziate, self._guide_aperto = set(), False
        piccolo = self.f_piccolo
        blocco = self._frame(self.lista_rinforzi)
        blocco.pack(fill="x", pady=(0, 8))
        testa = self._frame(blocco)
        testa.pack(fill="x")
        Pulsante(testa, "−" if self._guide_aperto else "+", piccolo, 24,
                 comando=self._apri_chiudi_guide).pack(side="left")
        tk.Label(testa, text="Guide", bg=NERO, fg=ORO_CHIARO, font=self.f_etichetta,
                 anchor="w").pack(side="left", padx=(6, 0))
        p, _err = self.leggi_parametri()
        problema = problemi_guide(p) if "guida_h" in p else "parametri delle guide non validi"
        tk.Label(testa, text="(da sistemare)" if problema else f"{len(self.NOMI_GUIDE)} pannelli",
                 bg=NERO, fg="#e8803a" if problema else ARGENTO_SC, font=self.f_mono_p).pack(
            side="left", padx=(8, 0))
        if not self._guide_aperto:
            return
        corpo = self._frame(blocco)
        corpo.pack(fill="x", padx=(px(30), 0), pady=(4, 0))
        if problema:
            tk.Label(corpo, text=problema, bg=NERO, fg="#e8803a", font=self.f_mono_p, justify="left",
                     wraplength=px(260)).pack(anchor="w")
            return
        for faccia, nome, tipo in self.NOMI_GUIDE:
            acceso = faccia in self._guide_evidenziate
            riga = tk.Label(corpo, text=f"{'●' if acceso else '○'}  {nome}  ·  guida {tipo}", anchor="w",
                            bg=T("#3a3108") if acceso else NERO, fg="#ffd919" if acceso else ARGENTO,
                            font=self.f_mono_p, cursor="hand2", padx=4)
            riga.pack(fill="x", pady=1)
            riga.bind("<Button-1>", lambda _e, f=faccia: self._evidenzia_guida(f))
            if not acceso:
                riga.bind("<Enter>", lambda e: e.widget.configure(fg=ORO_CHIARO))
                riga.bind("<Leave>", lambda e: e.widget.configure(fg=ARGENTO))

    def _apri_chiudi_guide(self):
        self._guide_aperto = not self._guide_aperto
        if not self._guide_aperto and self._guide_evidenziate:      # chiudendo si spegne il giallo
            self._guide_evidenziate.clear()
            self._ridisegna_3d()
        self.after_idle(self._ricostruisci_rinforzi)

    def _evidenzia_guida(self, faccia):
        if faccia in self._guide_evidenziate:
            self._guide_evidenziate.discard(faccia)
        else:
            self._guide_evidenziate.add(faccia)
        self.after_idle(self._ricostruisci_rinforzi)
        self._ridisegna_3d()

    def _ricostruisci_rinforzi(self):
        for w in self.lista_rinforzi.winfo_children():
            w.destroy()
        self.after_idle(lambda: self._tela_rinforzi.yview_moveto(0))     # intestazione sempre in vista
        self._campi_rinforzi = []
        self._vuoto_rinforzi.place_forget()
        self._voce_guide()
        if not self.rinforzi:
            tk.Label(self.lista_rinforzi, text="Nessun rinforzo: premi +", bg=NERO, fg=GRIGIO_DIS,
                     font=self.f_mono_p).pack(pady=(px(14), 0))
        piccolo = self.f_piccolo
        # colonna "sopprimere": il rinforzo resta nell'elenco ma non entra nel
        # calcolo, nel volume e nel disegno (come sopprimere una feature nel CAD)
        larg_col = tkfont.Font(root=self, font=self.f_mono_p).measure("sopprimere") + px(4)
        larg_x = tkfont.Font(root=self, font=piccolo).measure("✕") + px(30 + 6)
        if self.rinforzi:
            intestazione = self._frame(self.lista_rinforzi)
            intestazione.pack(fill="x")
            tk.Label(intestazione, text="sopprimere", bg=NERO, fg=ARGENTO_SC, font=self.f_mono_p,
                     width=0).pack(side="right", padx=(0, larg_x / SCALA))     # già in pixel veri
        for rv in self.rinforzi:
            soppresso = rv["soppresso"].get() == "1"
            blocco = self._frame(self.lista_rinforzi)
            blocco.pack(fill="x", pady=(0, 6))
            testa = self._frame(blocco)
            testa.pack(fill="x")
            Pulsante(testa, "−" if rv["_aperto"] else "+", piccolo, 24,
                     comando=lambda rv=rv: self._apri_chiudi_rinforzo(rv)).pack(side="left")
            tk.Label(testa, textvariable=rv["nome"], bg=NERO, fg=GRIGIO_DIS if soppresso else ORO,
                     font=self.f_etichetta, anchor="w").pack(side="left", padx=(6, 0))
            Pulsante(testa, "✕", piccolo, 24, comando=lambda rv=rv: self._togli_rinforzo(rv)).pack(side="right")
            colonna = self._frame(testa, width=larg_col, height=px(22))
            colonna.pack(side="right", padx=(0, 6))
            colonna.pack_propagate(False)
            Spunta(colonna, "", rv["soppresso"], self.f_mono_p).place(relx=0.5, rely=0.5, anchor="center")
            if not rv["_aperto"]:
                continue
            corpo = self._frame(blocco)
            corpo.pack(fill="x", padx=(12, 0), pady=(4, 0))

            def riga(r, etichetta):
                tk.Label(corpo, text=etichetta, bg=NERO, fg=ORO, font=self.f_mono_p).grid(row=r, column=0, sticky="w", pady=2)
                fr = self._frame(corpo)
                fr.grid(row=r, column=1, sticky="w", padx=(6, 0))
                return fr

            def unita(fr, testo):
                tk.Label(fr, text=testo, bg=NERO, fg=ORO, font=self.f_mono_p).pack(side="left", padx=(3, 0))

            fr = riga(0, "Nome")
            nome = Campo(fr, rv["nome"], 10, self.f_numero)
            nome.e.config(justify="left")
            nome.pack(side="left")
            fr = riga(1, "Piano")
            self._ciclico(fr, rv["piano"], ("XY", "YZ", "ZX")).pack(side="left")
            fr = riga(2, "Posizione")
            Campo(fr, rv["pos"], 4, self.f_numero).pack(side="left")
            unita(fr, "mm")
            fr = riga(3, "Sp./guscio")
            Campo(fr, rv["sp"], 3, self.f_numero).pack(side="left")
            unita(fr, "/")
            Campo(fr, rv["guscio"], 3, self.f_numero).pack(side="left", padx=(3, 0))
            fr = riga(4, "Foro")
            Campo(fr, rv["foro"], 3, self.f_numero).pack(side="left")
            unita(fr, "%")
            tk.Label(fr, textvariable=rv["_bordo"], bg=NERO, fg=ARGENTO_SC, font=self.f_mono_p).pack(side="left", padx=(6, 0))
            fr = riga(5, "Perim. camera")
            Campo(fr, rv["anello"], 3, self.f_numero).pack(side="left")
            unita(fr, "mm")
            fr = riga(6, "Infill")
            self._ciclico(fr, rv["tipo"], TIPI_INFILL).pack(side="left")
            c_inf = Campo(fr, rv["infill"], 2, self.f_numero)
            c_inf.pack(side="left", padx=(4, 0))
            unita(fr, "%")
            fr = riga(7, "Linea/cella")
            c_lin = Campo(fr, rv["linea"], 3, self.f_numero)
            c_lin.pack(side="left")
            unita(fr, "/")
            c_cel = Campo(fr, rv["cella"], 3, self.f_numero)
            c_cel.pack(side="left", padx=(3, 0))
            self._campi_rinforzi.append((rv, c_inf, c_lin, c_cel))
        self._aggiorna_campi_rinforzi()
        self._stato_menu_pannello()

    def _ciclico(self, genitore, variabile, opzioni, prefisso=""):
        """Pulsante compatto che mostra il valore e a ogni clic passa al successivo."""
        larghezza = max(tkfont.Font(root=self, font=self.f_piccolo).measure(prefisso + o) for o in opzioni) + 34
        pulsante = Pulsante(genitore, prefisso + variabile.get() + " ▸", self.f_piccolo, larghezza,
                            comando=lambda: variabile.set(opzioni[(list(opzioni).index(variabile.get()) + 1)
                                                                  % len(opzioni)]))
        traccia = variabile.trace_add("write", lambda *_: pulsante.winfo_exists() and
                                      pulsante.imposta_testo(prefisso + variabile.get() + " ▸"))
        pulsante.bind("<Destroy>", lambda _e: Pulsante._stacca(variabile, traccia), add="+")
        return pulsante

    def _aggiorna_campi_rinforzi(self):
        stampabile = MATERIALI[self.materiale.get()]["stampabile"]
        for rv, c_inf, c_lin, c_cel in getattr(self, "_campi_rinforzi", []):
            if not c_inf.winfo_exists():
                continue
            celle = rv["tipo"].get() == "Celle"
            c_inf.imposta_attivo(stampabile and not celle)
            c_lin.imposta_attivo(stampabile)
            c_cel.imposta_attivo(stampabile and celle)

    def leggi_rinforzi(self, p):
        """Rinforzi validi come numeri + lista di errori."""
        dim = np.array([p["X"], p["Y"], p["Z"]])
        t = p["spessore"]
        lista, err = [], []
        for i, rv in enumerate(self.rinforzi, start=1):
            if rv["soppresso"].get() == "1":            # soppresso: come se non ci fosse
                continue
            nome = rv["nome"].get().strip() or f"Rinforzo {i}"
            try:
                rf = {k: leggi_numero(rv[k].get()) for k in ("pos", "sp", "guscio", "infill", "linea", "cella", "foro", "anello")}
            except ValueError:
                err.append(f"{nome}: valore non valido")
                continue
            k = self.PIANI[rv["piano"].get()]
            if rf["sp"] <= 0 or not (t + rf["sp"] / 2 <= rf["pos"] <= dim[k] - t - rf["sp"] / 2):
                err.append(f"{nome}: deve stare dentro la cassa (posizione tra "
                           f"{t + rf['sp'] / 2:g} e {dim[k] - t - rf['sp'] / 2:g} mm)")
                continue
            if not 0 <= rf["guscio"] <= rf["sp"] / 2:
                err.append(f"{nome}: guscio tra 0 e metà spessore")
                continue
            if not 0 <= rf["foro"] <= 95:
                err.append(f"{nome}: foro tra 0 e 95 %")
                continue
            ia, ib = [q for q in range(3) if q != k]
            lati = np.array([dim[ia], dim[ib]]) - 2 * t
            bordo = (lati * (1 - rf["foro"] / 100) / 2).min()      # cornice più stretta
            rv["_bordo"].set(f"↔{bordo:.0f}" if rf["foro"] > 0 else "pieno")
            lista.append({"numero": i, "nome": nome, "k": k, "c": rf["pos"], "sp": rf["sp"],
                          "guscio": rf["guscio"], "tipo": rv["tipo"].get(),
                          "infill": float(np.clip(rf["infill"], 0, 100)),
                          "linea": max(rf["linea"], 0.1), "cella": max(rf["cella"], 2.0),
                          "foro": rf["foro"], "anello": max(rf["anello"], 0.0)})
        return lista, err

    def _cambia_numero_driver(self, delta):
        n = max(1, min(MAX_DRIVER, self.n_driver.get() + delta))
        self.n_driver.set(n)
        self.driver_corrente = min(self.driver_corrente, n - 1)
        self.after_idle(self._ricostruisci_driver)

    def _seleziona_driver(self, i):
        self.driver_corrente = i
        self.after_idle(self._ricostruisci_driver)

    def _ricostruisci_driver(self):
        f = self.form_driver
        for w in f.winfo_children():
            w.destroy()
        dv = self.driver_vars[self.driver_corrente]

        # intestazione: titolo + numero di driver (− n +)
        testa = self._frame(f)
        testa.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 4))
        TitoloCerchi(testa, "DRIVER", self.f_titolo, 20 if holo() else 21).pack(side="left")
        Pulsante(testa, "+", self.f_pulsante, 30, comando=lambda: self._cambia_numero_driver(+1),
                 stato="normal" if self.n_driver.get() < MAX_DRIVER else "disabled").pack(side="right")
        tk.Label(testa, text=str(self.n_driver.get()), bg=NERO, fg=ARGENTO,
                 font=self.f_risultato, width=2).pack(side="right")
        Pulsante(testa, "−", self.f_pulsante, 30, comando=lambda: self._cambia_numero_driver(-1),
                 stato="normal" if self.n_driver.get() > 1 else "disabled").pack(side="right")
        self._etichetta(testa, "N°").pack(side="right", padx=(0, 6))

        self._etichetta(f, "Centro").grid(row=1, column=0, sticky="w", pady=2)
        riga = self._frame(f)
        riga.grid(row=1, column=1, sticky="w")
        for i, k in enumerate(["x", "y", "z"]):
            self._etichetta(riga, k).pack(side="left", padx=(0 if i == 0 else 6, 3))
            Campo(riga, dv[k], 4, self.f_numero).pack(side="left")

        def riga_misura(r, k, nome):
            self._etichetta(f, nome).grid(row=r, column=0, sticky="w", pady=2)
            riga = self._frame(f)
            riga.grid(row=r, column=1, sticky="w")
            campo = Campo(riga, dv[k], 5, self.f_numero)
            campo.pack(side="left")
            self._etichetta(riga, "mm").pack(side="left", padx=(6, 0))
            return campo

        riga_misura(2, "foro", "Ø foro")
        riga_misura(3, "flangia", "Ø flangia")
        self._etichetta(f, "Sp./massa").grid(row=4, column=0, sticky="w", pady=2)
        riga = self._frame(f)
        riga.grid(row=4, column=1, sticky="w")
        Campo(riga, dv["sp"], 3, self.f_numero).pack(side="left")
        self._etichetta(riga, "mm", font=self.f_mono_p).pack(side="left", padx=(3, 8))
        Campo(riga, dv["massa"], 4, self.f_numero).pack(side="left")
        self._etichetta(riga, "kg", font=self.f_mono_p).pack(side="left", padx=(3, 0))
        # baricentro del driver dietro il pannello (0 = sulla flangia): pesa il magnete
        SlideVerticale(f, "Pos.rel", dv["baricentro"], 0, 100, 5, (self.f_piccolo[0], 8, "bold"),
                       self.f_numero, "barra", " mm", larghezza=62, altezza=170).grid(
            row=1, column=2, rowspan=6, sticky="n", padx=(10, 0))

        # camera chiusa: cilindro coassiale da parte a parte della cassa
        Spunta(f, "Camera chiusa", dv["camera"], self.f_etichetta).grid(
            row=5, column=0, columnspan=2, sticky="w", pady=(6, 2))
        self._etichetta(f, "Ø / sp.").grid(row=6, column=0, sticky="w", pady=2)
        riga = self._frame(f)
        riga.grid(row=6, column=1, sticky="w")
        self._campi_camera = [Campo(riga, dv["d_camera"], 4, self.f_numero),
                              Campo(riga, dv["sp_camera"], 3, self.f_numero)]
        self._campi_camera[0].pack(side="left")
        self._etichetta(riga, "/").pack(side="left", padx=4)
        self._campi_camera[1].pack(side="left")
        self._etichetta(riga, "mm").pack(side="left", padx=(6, 0))
        # volume d'aria della camera, calcolato da Ø interno e lunghezza della cassa
        self.var_vol_camera = getattr(self, "var_vol_camera", None) or tk.StringVar(value="")
        tk.Label(f, textvariable=self.var_vol_camera, bg=NERO, fg=ARGENTO, font=self.f_numero).grid(
            row=7, column=0, columnspan=2, sticky="w", pady=(2, 0))
        self._aggiorna_campi_camera()
        self._mostra_vol_camera()
        f.columnconfigure(0, minsize=100)

        self._ricostruisci_linguette()

    def _mostra_vol_camera(self):
        var = getattr(self, "var_vol_camera", None)
        if var is None:
            return
        attiva = self.driver_vars[self.driver_corrente]["camera"].get() == "1"
        vol = getattr(self, "_vol_camere", {}).get(self.driver_corrente + 1)
        var.set(f"Volume camera = {vol:.2f} L" if attiva and vol is not None else "")

    def _aggiorna_campi_camera(self):
        attiva = self.driver_vars[self.driver_corrente]["camera"].get() == "1"
        for campo in getattr(self, "_campi_camera", []):
            if campo.winfo_exists():
                campo.imposta_attivo(attiva)

    def _menu_tipo(self, evento, i):
        """Tasto destro su una linguetta: cambia il tipo del driver."""
        menu = tk.Menu(self, tearoff=0, bg=NERO, fg=ORO, activebackground=ORO_FONDO,
                       activeforeground=ORO_CHIARO, selectcolor=ORO_CHIARO,
                       font=self.f_etichetta, bd=0, relief="flat")
        for t in TIPI_DRIVER:
            menu.add_radiobutton(label=t, value=t, variable=self.driver_vars[i]["tipo"])
        menu.tk_popup(evento.x_root, evento.y_root)

    def _ricostruisci_linguette(self):
        for w in self.barra_linguette.winfo_children():
            w.destroy()
        for i in range(self.n_driver.get()):
            testo = f"{i + 1} · {self.driver_vars[i]['tipo'].get()}"
            Linguetta(self.barra_linguette, testo, self.f_piccolo, i == self.driver_corrente,
                      lambda i=i: self._seleziona_driver(i),
                      tasto_destro=lambda e, i=i: self._menu_tipo(e, i)).pack(side="left", padx=(0, 2))

    def leggi_driver(self, X, Y, Z, raccordo=0.0, spessore=0.0):
        """Driver attivi come numeri + lista di errori e avvisi."""
        drivers, err, avvisi = [], [], []
        for i in range(self.n_driver.get()):
            dv = self.driver_vars[i]
            d = {"tipo": dv["tipo"].get(), "camera": dv["camera"].get() == "1"}
            try:
                for k in CAMPI_DRIVER:
                    if k in ("d_camera", "sp_camera") and not d["camera"]:
                        continue                       # camera spenta: campi ignorati
                    d[k] = leggi_numero(dv[k].get())
            except ValueError:
                err.append(f"driver {i + 1}: valore non valido")
                continue
            if d["massa"] < 0:
                err.append(f"driver {i + 1}: la massa non può essere negativa")
                continue
            if d["foro"] <= 0 or d["flangia"] <= d["foro"] or d["sp"] < 0:
                err.append(f"driver {i + 1}: serve 0 < Ø foro < Ø flangia e spessore ≥ 0")
                continue
            f, u, v, U, V, dist = faccia_driver(X, Y, Z, d["x"], d["y"], d["z"])
            R_fl = d["flangia"] / 2
            if dist > 0.5:
                avvisi.append(f"driver {i + 1}: centro non su una faccia (messo su '{f}')")
            # la flangia deve appoggiare sulla parte piana, cioè dentro i raccordi
            rc = max(raccordo, 0.0)
            if u - R_fl < 0 or u + R_fl > U or v - R_fl < 0 or v + R_fl > V:
                avvisi.append(f"driver {i + 1}: flangia fuori dal pannello")
            elif u - R_fl < rc or u + R_fl > U - rc or v - R_fl < rc or v + R_fl > V - rc:
                avvisi.append(f"driver {i + 1}: flangia sopra il raccordo dei bordi")
            if d["camera"]:
                if d["d_camera"] <= 0 or d["sp_camera"] <= 0:
                    err.append(f"driver {i + 1}: Ø e spessore della camera devono essere > 0")
                    continue
                if d["d_camera"] < d["foro"]:
                    avvisi.append(f"driver {i + 1}: camera più stretta del foro")
                R_est = d["d_camera"] / 2 + d["sp_camera"]
                if u - R_est < spessore or u + R_est > U - spessore or \
                        v - R_est < spessore or v + R_est > V - spessore:
                    avvisi.append(f"driver {i + 1}: la camera esce dalle pareti")
            d["_faccia"], d["_uv"] = f, (u, v)
            drivers.append((i + 1, d))
        # flange che si sovrappongono sulla stessa faccia
        for a in range(len(drivers)):
            for b in range(a + 1, len(drivers)):
                (na, da), (nb, db) = drivers[a], drivers[b]
                if da["_faccia"] == db["_faccia"]:
                    distanza = np.hypot(da["_uv"][0] - db["_uv"][0], da["_uv"][1] - db["_uv"][1])
                    if distanza < (da["flangia"] + db["flangia"]) / 2:
                        avvisi.append(f"flange {na} e {nb} sovrapposte")
        return drivers, err, avvisi

    def _menu_materiale(self):
        """Tendina dei materiali, nello stile di quella dei driver del crossover."""
        menu = tk.Menu(self, tearoff=0, bg=NERO_CAMPO, fg=ARGENTO, activebackground=ORO_SCURO,
                       activeforeground=ORO_CHIARO, font=self.f_pulsante, bd=0)
        for nome in MATERIALI:
            menu.add_command(label=("● " if nome == self.materiale.get() else "   ") + nome,
                             command=lambda n=nome: self.materiale.set(n))
        w = self.p_materiale
        menu.tk_popup(w.winfo_rootx(), w.winfo_rooty() + w.winfo_height())

    def _riquadro_cassa_mecc(self, f):
        """Copia del riquadro CASSA della scheda Elettrica (stesse variabili: cambiare
        Qa, Ql o Qtc ob. qui li cambia anche là) più Ø e lunghezza della porta."""
        TitoloCerchi(f, "CASSA", self.f_titolo, 15).grid(row=0, column=0, columnspan=6, sticky="w", pady=(0, 6))
        voci = [(1, 0, "Qtc", ""), (2, 0, "fc", "Hz"), (3, 0, "Volume", "L"), (4, 0, "Fb", "Hz"),
                (1, 3, "Qa", ""), (2, 3, "Ql", ""), (3, 3, "Qtc ob.", ""), (4, 3, "Vb ob.", "L")]
        for r, c0, nome, unita in voci:
            var = self.ve["cassa_" + nome]
            self._etichetta(f, nome, font=self.f_mono_p).grid(row=r, column=c0, sticky="w", pady=2,
                                                             padx=(14 if c0 else 0, 0))
            if nome in ("Qa", "Ql", "Qtc ob."):
                Campo(f, var, 5, self.f_numero).grid(row=r, column=c0 + 1, padx=(6, 3), pady=2)
            else:
                CellaValore(f, var, self.f_numero, 64).grid(row=r, column=c0 + 1, padx=(6, 3), pady=2)
            self._etichetta(f, unita, font=self.f_mono_p).grid(row=r, column=c0 + 2, sticky="w")
        self._etichetta(f, "Porta Ø / L", font=self.f_mono_p).grid(row=5, column=0, sticky="w", pady=(6, 2))
        riga = self._frame(f)
        riga.grid(row=5, column=1, columnspan=5, sticky="w", padx=(6, 0), pady=(6, 2))
        self._entry(riga, "porta_d", 3).pack(side="left")
        self._etichetta(riga, "/", font=self.f_mono_p).pack(side="left", padx=3)
        self._entry(riga, "porta_l", 3).pack(side="left")
        self._etichetta(riga, "mm", font=self.f_mono_p).pack(side="left", padx=(4, 0))

    def _colonna_destra(self, f):
        f.columnconfigure(0, weight=1)

        # Materiale, proprietà e Crossover nella stessa griglia: i riquadri stanno
        # subito dopo il titolo più lungo e restano allineati fra loro
        alto = self._frame(f)
        alto.grid(row=0, column=0, rowspan=2, sticky="ew")
        alto.columnconfigure(3, weight=1)                 # la CASSA prende lo spazio che resta
        # MATERIALE: un solo pulsante con la tendina (come i driver nel crossover),
        # sulla stessa riga del titolo; accanto le proprietà modificabili
        self._etichetta(alto, "Materiale").grid(row=0, column=0, sticky="w")
        self.p_materiale = Pulsante(alto, f"{self.materiale.get()}  ▾", self.f_pulsante, 130,
                                    comando=self._menu_materiale)
        self.p_materiale.grid(row=0, column=1, sticky="w", padx=(10, 0))
        self.materiale.trace_add("write", lambda *_: self.p_materiale.imposta_testo(
            f"{self.materiale.get()}  ▾"))
        cornice = Cornice(alto, raggio=10, margine=2, adatta=True)
        cornice.grid(row=0, column=2, sticky="w", padx=(8, 0))
        tabella = cornice.interno
        for r, (k, nome, unita) in enumerate([("E", "E", "GPa"), ("nu", "ν", "–"), ("rho", "ρ", "kg/m³")]):
            self._etichetta(tabella, nome).grid(row=r, column=0, sticky="w", padx=(0, 6))
            self._entry(tabella, k, 4).grid(row=r, column=1, pady=1)
            self._etichetta(tabella, unita, font=self.f_mono_p).grid(row=r, column=2, sticky="w", padx=(4, 0))

        self._etichetta(alto, "Crossover").grid(row=2, column=0, sticky="nw", pady=(20, 0))
        riga_xo = self._frame(alto)
        riga_xo.grid(row=2, column=1, columnspan=2, sticky="nw", padx=(10, 0), pady=(12, 0))
        cornice = Cornice(riga_xo, raggio=12, margine=4, adatta=True)
        box = cornice.interno
        cornice.pack(side="left", anchor="n")
        for r, (k, nome) in enumerate([("fc1", "1"), ("fc2", "2")]):
            self._etichetta(box, nome).grid(row=r, column=0, sticky="w", padx=(0, 8))
            self._entry(box, k, 6).grid(row=r, column=1, pady=3)
            self._etichetta(box, "Hz").grid(row=r, column=2, padx=(6, 0))

        # CASSA (la stessa della scheda Elettrica: stessi valori, legati) + porta reflex,
        # in tutto lo spazio libero a destra
        cornice = Cornice(alto, raggio=12, margine=4)
        cornice.grid(row=0, column=3, rowspan=3, sticky="nsew", padx=(12, 0))
        self._riquadro_cassa_mecc(cornice.interno)
        # i valori della CASSA seguono volume e porta anche senza aprire la scheda Elettrica
        self.volume.trace_add("write", lambda *_: self._programma_elettrica())
        for k in ("porta_d", "porta_l"):
            self.v[k].trace_add("write", lambda *_: self._programma_elettrica())

        cornice = Cornice(f)
        interno = cornice.interno
        cornice.grid(row=2, column=0, sticky="nsew", pady=(14, 0))
        f.rowconfigure(2, weight=1)
        self.figf = Figure(figsize=(4.5, 1.8), dpi=100, facecolor=NERO)
        self.figf.subplots_adjust(left=0.03, right=0.97, top=0.88, bottom=0.32)
        self.axf = self.figf.add_subplot()
        self.canvasf = FigureCanvasTkAgg(self.figf, master=interno)
        w = self.canvasf.get_tk_widget()
        w.configure(bg=NERO, highlightthickness=0)
        w.pack(fill="both", expand=True)
        # al ridimensionamento ridisegna, così gli angoli restano circolari
        self.canvasf.mpl_connect("resize_event", lambda _e: self._ridisegna_spettro())
        # menu a tendina del metodo di calcolo dei modi dei pannelli
        testa_sp = self._frame(interno)               # bordi dei pannelli e metodo, in alto a sinistra
        testa_sp.place(x=px(6), y=px(4))
        self._ciclico(testa_sp, self.vincolo, VINCOLI, prefisso="Bordi: ").pack(side="left")
        self.p_metodo = Pulsante(testa_sp, f"Metodo: {self.metodo.get()}  ▾", self.f_piccolo, 0,
                                 comando=self._menu_metodo)
        self.p_metodo.pack(side="left", padx=(10, 0))
        self.metodo.trace_add("write", lambda *_: self.p_metodo.imposta_testo(f"Metodo: {self.metodo.get()}  ▾"))
        # ricalcolo forzato di modi, spettro e risultati (svuota anche le cache)
        # si accende quando i parametri sono cambiati e i modi mostrati sono vecchi
        Pulsante(interno, "↻ RICALCOLA", self.f_piccolo, 0, comando=self._ricalcola,
                 variabile=self._modi_vecchi, valore="si").place(
            relx=1.0, x=px(-6), y=px(4), anchor="ne")

        # tabella dei modi dentro una cornice d'oro con gli angoli decorati
        cornice_ris = Cornice(f, raggio=12, margine=6, adatta=True)
        cornice_ris.grid(row=3, column=0, sticky="w", padx=0, pady=(10, 0))
        ris = self._frame(cornice_ris.interno)       # un po' di aria tra tabella e bordo dorato
        ris.pack(padx=(10, 12), pady=(2, 8))
        TitoloCerchi(ris, "MODI NATURALI", self.f_titolo, 20 if holo() else 22).grid(
            row=0, column=0, columnspan=4, sticky="w", pady=(0, 4))
        # quanti modi calcolare per gruppo: 5, 10 o 20 (si ricalcola subito)
        scelta = self._frame(ris)
        scelta.grid(row=0, column=4, columnspan=4, sticky="e", pady=(0, 4))
        for i, n in enumerate(("5", "10", "20")):
            Pulsante(scelta, n, self.f_piccolo, 40, variabile=self.n_modi, valore=n).pack(
                side="left", padx=(0 if i == 0 else 5, 0))
        self.n_modi.trace_add("write", lambda *_: (self.scorri_modi.set(0), self._ricalcola()))
        # tabella: per ogni gruppo 5 modi alla volta in caselle con il bordo d'oro
        colori = dict(COLORI_MODI, **COLORI_ALTRI)
        self._teste_modi = []
        for i in range(5):
            lab = tk.Label(ris, text=f"{i + 1}°", bg=NERO, fg=ARGENTO_SC, font=self.f_mono_p)
            lab.grid(row=1, column=2 + i, pady=(0, 2))
            self._teste_modi.append(lab)
        tk.Label(ris, text="Hz", bg=NERO, fg=ARGENTO_SC, font=self.f_mono_p).grid(row=1, column=7, padx=(4, 0))
        self._celle_modi = {}
        for r, gruppo in enumerate(colori, start=2):
            tk.Label(ris, text="◆", bg=NERO, fg=colori[gruppo]).grid(row=r, column=0, sticky="w")
            self._etichetta(ris, gruppo).grid(row=r, column=1, sticky="w", padx=(6, 10))
            celle = [CellaValore(ris, self.risultati[gruppo], (self.f_numero[0], round(11 * TESTO_K), "bold"), 62, grassetto=True)]
            for i in range(0 if gruppo == "Porta reflex" else 4):      # la porta ha un solo accordo
                celle.append(CellaValore(ris, self.risultati_n[gruppo][i], self.f_numero, 62))
            for i, c in enumerate(celle):
                c.grid(row=r, column=2 + i, padx=2, pady=2)
            self._celle_modi[gruppo] = celle
        r = len(colori) + 2
        # cursore orizzontale per scorrere i modi (solo con 10 o 20)
        self.slide_modi = SlideOrizzontale(ris, self.scorri_modi, 5 * 62 + 4 * 4)
        self.slide_modi.grid(row=r, column=2, columnspan=5, pady=(4, 2))
        self.slide_modi.grid_remove()
        self.scorri_modi.trace_add("write", lambda *_: self._mostra_modi())
        r += 1
        self._etichetta(ris, "Volume interno").grid(row=r, column=1, sticky="w", padx=(6, 10), pady=(6, 0))
        CellaValore(ris, self.volume, (self.f_numero[0], round(11 * TESTO_K), "bold"), 62, grassetto=True).grid(
            row=r, column=2, padx=2, pady=(6, 0))
        self._etichetta(ris, "L").grid(row=r, column=3, sticky="w", padx=(6, 0), pady=(6, 0))

    def _mostra_modi(self):
        """Riempie le 5 colonne della tabella partendo dal modo scelto con il cursore."""
        try:
            n = int(self.n_modi.get())
            k0 = int(self.scorri_modi.get())
        except (ValueError, tk.TclError):
            n, k0 = 5, 0
        k0 = max(0, min(k0, n - 5))
        if n > 5:
            self.slide_modi.imposta_massimo(n - 5)
            self.slide_modi.grid()
        else:
            self.slide_modi.grid_remove()
        for i, lab in enumerate(self._teste_modi):
            lab.configure(text=f"{k0 + i + 1}°")
        for gruppo, celle in self._celle_modi.items():
            lista = self._distinti.get(gruppo, [])
            for i, cella in enumerate(celle):
                k = k0 + i
                testo = str(lista[k]) if k < len(lista) and k < n else ("—" if k == 0 else "")
                cella.grassetto = k == 0                     # in grassetto solo il 1° modo
                cella.font = (self.f_numero[0], round(11 * TESTO_K), "bold") if k == 0 else self.f_numero
                cella.var.set(testo)

    # ---------------------------------------------------------- aggiornamento
    def _programma_aggiornamento(self):
        # aspetta 300 ms dall'ultima modifica, così non ridisegna a ogni tasto
        if self._aggiornamento_pendente:
            self.after_cancel(self._aggiornamento_pendente)
        self._aggiornamento_pendente = self.after(300, self._aggiorna_sicuro)

    def leggi_parametri(self):
        """Legge e controlla i campi. Restituisce (dizionario, lista errori)."""
        p, err = {}, []
        for k in DEFAULT:
            try:
                p[k] = leggi_numero(self.v[k].get())
            except ValueError:
                err.append(f"valore non valido in '{k}'")
        if err:
            return None, err
        if min(p["X"], p["Y"], p["Z"]) <= 0:
            err.append("le dimensioni devono essere positive")
        if p["spessore"] <= 0 or 2 * p["spessore"] >= min(p["X"], p["Y"], p["Z"]):
            err.append("spessore muri non compatibile con le dimensioni")
        if not 0 <= p["guscio"] <= p["spessore"] / 2:
            err.append("guscio tra 0 e metà dello spessore muri")
        if p["E"] <= 0 or p["rho"] <= 0 or not 0 <= p["nu"] < 0.5:
            err.append("materiale: E e ρ > 0, ν tra 0 e 0,5")
        if p["porta_d"] < 0 or p["porta_l"] < 0:
            err.append("porta reflex: valori ≥ 0")
        if not 0.1 <= p["linea"] <= 2.0:
            err.append("linea infill tra 0,1 e 2 mm")
        if p["cella"] < 2 or p["cella"] <= p["linea"]:
            err.append("cella: almeno 2 mm e più grande della linea infill")
        if not 0 <= p["infill"] <= 100:
            err.append("% infill tra 0 e 100")
        if p["triangoli"] < 0 or p["triangoli"] >= (min(p["X"], p["Y"], p["Z"]) - 2 * p["spessore"]) / 2:
            err.append("rinforzi angoli: lato tra 0 e metà della dimensione interna più piccola")
        if p["bracci"] < 0:
            err.append("rinforzi angoli: braccio ≥ 0 (0 = lungo tutto lo spigolo)")
        if p["raccordo"] < 0 or p["raccordo"] > min(p["X"], p["Y"], p["Z"]) / 2:
            err.append("raccordo bordi troppo grande")
        if not 20 <= p["fc1"] < p["fc2"] <= 20000:
            err.append("crossover: serve 20 ≤ 1 < 2 ≤ 20000 Hz")
        p["materiale"] = self.materiale.get()
        p["vincolo"] = self.vincolo.get()
        p["metodo"] = self.metodo.get()
        p["tipo_infill"] = self.tipo_infill.get()
        return p, err

    def _ricalcola(self):
        """Tasto RICALCOLA: butta via tutto ciò che è in memoria e rifà i conti subito."""
        _CACHE_FD.clear()
        _CACHE_TAGLI.clear()
        if self._aggiornamento_pendente:
            self.after_cancel(self._aggiornamento_pendente)
        self._aggiorna_sicuro(modi=True)

    def _aggiorna_sicuro(self, modi=False):
        """aggiorna() senza che un errore blocchi gli aggiornamenti successivi:
        l'errore finisce nella riga di stato in basso e nel log."""
        try:
            self.aggiorna(modi=modi)
        except Exception as errore:          # noqa: BLE001 - qualsiasi errore va mostrato
            self._aggiornamento_pendente = None
            logging.exception("errore nel calcolo")
            self.etichetta_stato.config(fg=ROSSO_ERR)
            self.stato.set(f"Errore nel calcolo: {type(errore).__name__}: {errore}")

    # ------------------------------------------------ annulla / ripeti (Ctrl+Z / Ctrl+Y)
    def _registra_storia(self):
        """Dopo ogni modifica salva lo stato nella cronologia (fino a 200 passi).
        Uno stato appena ripristinato con Ctrl+Z/Ctrl+Y non si registra di nuovo."""
        if self._ripristinando:
            self._ripristinando = False
            return
        stato = self.configurazione()
        if self._storia and stato == self._storia[self._indice]:
            return
        del self._storia[self._indice + 1:]           # una modifica nuova cancella i "ripeti"
        self._storia.append(stato)
        if len(self._storia) > 200:
            self._storia.pop(0)
        self._indice = len(self._storia) - 1

    def _annulla(self, _e=None):
        if self.scheda.get() == "Elettrica":           # nella scheda Elettrica: annulla il circuito
            self._xo_vai(-1)
            return "break"
        if self.driver_reali.get():
            return "break"
        self._vai_alla_storia(-1)
        return "break"

    def _ripeti(self, _e=None):
        if self.scheda.get() == "Elettrica":
            self._xo_vai(+1)
            return "break"
        if self.driver_reali.get():
            return "break"
        self._vai_alla_storia(+1)
        return "break"

    def _vai_alla_storia(self, passo):
        if self._aggiornamento_pendente:              # prima registra la modifica in corso
            self.after_cancel(self._aggiornamento_pendente)
            self._aggiornamento_pendente = None
            self._registra_storia()
        nuovo = self._indice + passo
        if not 0 <= nuovo < len(self._storia):
            return
        self._indice = nuovo
        self._ripristinando = True
        self._salta_elettrica = True
        try:
            self.applica_configurazione(self._storia[nuovo])
        finally:
            self._salta_elettrica = False

    def aggiorna(self, modi=False):
        """Ridisegna cassa, volume e avvisi. I modi naturali (il calcolo lento) si
        rifanno solo con modi=True: all'avvio e col tasto RICALCOLA."""
        self._aggiornamento_pendente = None
        self._registra_storia()
        self._aggiorna_nome()

        attivo = MATERIALI[self.materiale.get()]["stampabile"]
        for b in self.bottoni_infill:
            b.config_stato("normal" if attivo else "disabled")
        celle = self.tipo_infill.get() == "Celle"
        self.campo_infill.imposta_attivo(attivo and not celle)    # con le celle conta il passo
        self.campo_linea.imposta_attivo(attivo)
        self.campo_cella.imposta_attivo(attivo and celle)
        self._aggiorna_campi_rinforzi()

        p, err = self.leggi_parametri()
        if p is None or err:
            self.etichetta_stato.config(fg=ROSSO_ERR)
            self.stato.set("  ◆  ".join(err))
            return

        drivers, err_d, avvisi = self.leggi_driver(p["X"], p["Y"], p["Z"], p["raccordo"], p["spessore"])
        self.etichetta_stato.config(fg=ROSSO_ERR if err_d else T("#e0a050"))
        self.stato.set("  ◆  ".join(err_d + avvisi))

        t = p["spessore"]
        vol_l = (p["X"] - 2 * t) * (p["Y"] - 2 * t) * (p["Z"] - 2 * t) / 1e6
        # rinforzi angolari: 4 spigoli per asse, sezione c²/2 sui tratti coperti dai bracci
        c_tri = p["triangoli"]
        vol_l -= 4 * (c_tri ** 2 / 2) * sum(sum(q1 - q0 for q0, q1 in tratti_bracci(L - 2 * t, p["bracci"]))
                                            for L in (p["X"], p["Y"], p["Z"])) / 1e6
        # le camere chiuse occupano volume interno (Ø esterno × lunghezza interna)
        dim = (p["X"], p["Y"], p["Z"])
        self._vol_camere = {}
        for n_d, d in drivers:
            if d["camera"]:
                R_est = d["d_camera"] / 2 + d["sp_camera"]
                L_int = dim[ASSI_FACCIA[d["_faccia"]][0]] - 2 * t
                vol_l -= np.pi * R_est ** 2 * max(L_int, 0) / 1e6
                # volume d'aria dentro la camera (Ø interno × lunghezza interna)
                self._vol_camere[n_d] = np.pi * (d["d_camera"] / 2) ** 2 * max(L_int, 0) / 1e6
        self._mostra_vol_camera()
        self.volume.set(f"{vol_l:.2f}")


        rinforzi, err_r = self.leggi_rinforzi(p)
        custom, err_c = self.leggi_custom(p)
        err_r += err_c
        # rinforzi che cadrebbero sotto la flangia di un driver: vanno intagliati
        for rf in rinforzi:
            sotto = []
            for numero, d in drivers:
                a_n, iu, iv = ASSI_FACCIA[d["_faccia"]]
                if rf["k"] in (iu, iv):
                    centro = d["_uv"][0] if rf["k"] == iu else d["_uv"][1]
                    if abs(rf["c"] - centro) < d["flangia"] / 2 + rf["sp"] / 2:
                        sotto.append(str(numero))
            if sotto:
                avvisi.append(f"{rf['nome']}: intagliare attorno a driver {', '.join(sotto)}")
        if avvisi and not err_d:
            self.stato.set("  ◆  ".join(avvisi))
        if err_r:
            self.etichetta_stato.config(fg=ROSSO_ERR)
            self.stato.set("  ◆  ".join(err_d + err_r + avvisi))
        for rf in rinforzi:                        # i rinforzi occupano volume interno
            ia, ib = [q for q in range(3) if q != rf["k"]]
            _ia, _ib, _c, semi_f, raggio_f = foro_rinforzo(rf, np.array(dim), t)
            area_foro = 4 * semi_f[0] * semi_f[1] - (4 - np.pi) * raggio_f ** 2 if rf["foro"] > 0 else 0.0
            vol_l -= rf["sp"] * ((dim[ia] - 2 * t) * (dim[ib] - 2 * t) - area_foro) / 1e6
            # anelli attorno alle camere: conta solo la parte che cade nel foro
            for _n, d in drivers:
                a_n, iu, iv = ASSI_FACCIA[d["_faccia"]]
                if not d["camera"] or rf["anello"] <= 0 or rf["foro"] <= 0 or a_n != rf["k"]:
                    continue
                R_est = d["d_camera"] / 2 + d["sp_camera"]
                rr, aa = np.meshgrid(np.linspace(R_est, R_est + rf["anello"], 6), np.linspace(0, 2 * np.pi, 72))
                pu, pv = d["_uv"][0] + rr * np.cos(aa), d["_uv"][1] + rr * np.sin(aa)
                cu, cv = (_c if iu == _ia else _c[::-1])
                dentro = sdf_rettangolo(np.stack([pu - cu, pv - cv], -1), semi_f if iu == _ia else semi_f[::-1],
                                        raggio_f) < 0
                vol_l -= dentro.mean() * np.pi * ((R_est + rf["anello"]) ** 2 - R_est ** 2) * rf["sp"] / 1e6
        self.volume.set(f"{vol_l:.2f}")
        self._ultimo_disegno = self._geometria(p, drivers, rinforzi, custom)

        if self.sezione and self.sezione[1] > self._ultimo_disegno["dim"][self.sezione[0]]:
            self.sezione = None                    # la cassa è diventata più piccola del taglio
        # firma di tutto ciò che entra nel calcolo dei modi (non vista, colori, ecc.)
        firma = repr((sorted(p.items()), [(n, sorted(d.items())) for n, d in drivers], rinforzi, custom,
                      sorted((f, sorted(c.items())) for f, c in self.fori_pannelli.items())))
        if not modi and self._ultimi_modi is not None:
            # numeri vecchi: il tasto RICALCOLA si accende finché non lo premi
            self._modi_vecchi.set("si" if firma != getattr(self, "_firma_modi", None) else "")
            if self.pannello_scelto:               # la sezione del pannello si aggiorna subito
                self.after_idle(self._disegna_pannello)
            self._ridisegna_3d()
            return
        self._firma_modi = firma
        self._modi_vecchi.set("")
        # modi naturali: pannelli (sandwich, divisi dai rinforzi), aria interna, porta
        self._ultimi_modi = calcola_modi(p, rinforzi, vol_l, [d for _n, d in drivers], custom,
                                         self.fori_pannelli, n_modi=int(self.n_modi.get()))
        self.modi = {g: [f for f, _d in lista] for g, lista in self._ultimi_modi.items()}
        for gruppo, lista in self._ultimi_modi.items():
            # primi 5 modi distinti (stesse frequenze di facce o campi uguali contate una volta)
            distinti = []
            for f, _d in lista:
                if not distinti or round(f) != distinti[-1]:
                    distinti.append(round(f))
                if len(distinti) == int(self.n_modi.get()):
                    break
            self._distinti[gruppo] = distinti
        self._mostra_modi()
        self.avvisi_crossover.set("\n".join(modi_vicini_ai_crossover(self._ultimi_modi, [p["fc1"], p["fc2"]])))
        if self.pannello_scelto:
            self.after_idle(self._disegna_pannello)
        if self.sezione and self.sezione[1] > self._ultimo_disegno["dim"][self.sezione[0]]:
            self.sezione = None                    # la cassa è diventata più piccola del taglio
        self._ridisegna_3d()
        self._crossover = (p["fc1"], p["fc2"])
        self._ridisegna_spettro()

    def _geometria(self, p, drivers, rinforzi=None, custom=None):
        """Tutto ciò che serve per disegnare e sezionare la cassa."""
        lista = []
        for numero, d in drivers:
            d = dict(d, numero=numero)
            lista.append(d)
        geo = {
            "dim": np.array([p["X"], p["Y"], p["Z"]], dtype=float),
            "t": p["spessore"], "r": p["raccordo"], "guscio": p["guscio"],
            "infill": p["infill"], "tipo_infill": p["tipo_infill"], "linea": p["linea"],
            "cella": p["cella"],
            "stampabile": MATERIALI[p["materiale"]]["stampabile"],
            "triangoli": p["triangoli"],
            "bracci": p["bracci"],
            "drivers": lista,
            "rinforzi": rinforzi or [],
            "pannelli": custom or {},
            "fori_pannelli": {f: dict(cfg) for f, cfg in self.fori_pannelli.items()},
            "colore": self.colore.get(),
            "colore_cassa": self.colore_cassa.get(),
            "vista_cassa": self.vista_cassa.get(),
            "bordi": self.bordi_cassa.get() == "si",
        }
        # chiave per riusare le facce di taglio già calcolate se la geometria non cambia
        geo["chiave"] = (tuple(geo["dim"]), geo["t"], geo["r"], geo["triangoli"], geo["bracci"], geo["guscio"], geo["infill"], geo["linea"], geo["cella"],
                         geo["tipo_infill"], geo["stampabile"],
                         tuple((d["_faccia"], *d["_uv"], d["foro"], d.get("camera"),
                                d.get("d_camera"), d.get("sp_camera")) for d in lista),
                         tuple(tuple(sorted((k, v) for k, v in rf.items() if k != "nome"))
                               for rf in geo["rinforzi"]),
                         tuple(sorted((f, tuple(sorted(prm.items()))) for f, prm in geo["pannelli"].items())),
                         tuple(sorted((f, tuple(sorted(cfg.items()))) for f, cfg in geo["fori_pannelli"].items())))
        return geo

    def _esporta_modi(self):
        """Salva tutti i modi in un CSV leggibile da Excel (separatore ';', virgola decimale)."""
        if not self._ultimi_modi:
            Dialogo(self, "Esporta modi", "Nessun risultato da esportare: controlla i parametri.")
            return
        from tkinter import filedialog
        percorso = filedialog.asksaveasfilename(
            parent=self, defaultextension=".csv", filetypes=[("CSV", "*.csv")],
            initialfile=f"modi_{self.nome_config or 'cassa'}.csv")
        if not percorso:
            return
        import csv
        p, _err = self.leggi_parametri()
        righe = sorted(((f, g, d) for g, lista in self._ultimi_modi.items() for f, d in lista))
        with open(percorso, "w", newline="", encoding="utf-8-sig") as fh:
            w = csv.writer(fh, delimiter=";")
            w.writerow(["Configurazione", self.nome_config or "senza nome"])
            w.writerow(["Materiale", p["materiale"], "E [GPa]", str(p["E"]).replace(".", ","),
                        "rho [kg/m3]", str(p["rho"]).replace(".", ","), "nu", str(p["nu"]).replace(".", ",")])
            w.writerow(["Bordi", p["vincolo"], "Infill", p["tipo_infill"], "Spessore [mm]",
                        str(p["spessore"]).replace(".", ","), "Guscio [mm]", str(p["guscio"]).replace(".", ",")])
            w.writerow([])
            w.writerow(["Gruppo", "Modo", "Frequenza [Hz]"])
            for f, g, d in righe:
                w.writerow([g, d, f"{f:.1f}".replace(".", ",")])

    def _menu_metodo(self):
        menu = tk.Menu(self, tearoff=0, bg=NERO, fg=ORO, activebackground=ORO_FONDO,
                       activeforeground=ORO_CHIARO, selectcolor=ORO_CHIARO,
                       font=self.f_etichetta, bd=0, relief="flat")
        for nome in METODI:
            menu.add_radiobutton(label=nome, value=nome, variable=self.metodo)
        menu.tk_popup(self.p_metodo.winfo_rootx(), self.p_metodo.winfo_rooty() + self.p_metodo.winfo_height())

    def _ridisegna_spettro(self):
        if getattr(self, "_crossover", None):
            disegna_spettro(self.axf, *self._crossover, self.modi)
            self.canvasf.draw_idle()

    # PUNTO DI AGGANCIO 2: export STL (fase successiva, collegato al bottone "ESPORTA STL")


# ----------------------------------------------------------------------------
# ROBOGIOGGIO - assistente in pixel art (come quelli di Windows XP)
#  - sta in una finestrella senza bordi sopra l'app (su Windows lo sfondo è
#    trasparente) e segue la finestra principale quando la sposti
#  - gli occhi e la testa seguono il cursore
#  - si prende con il tasto sinistro e si lascia dove vuoi: quando lo lasci
#    scende di qualche pixel e piega un po' le gambe; la posizione si ricorda
#  - tasto destro su di lui: vignetta dorata "In cosa posso aiutarti?" con un
#    menu a tendina degli argomenti (Meccanica / Elettrica); scelto un argomento
#    compare un riquadro dorato con la spiegazione. ESC chiude tutto.
# ----------------------------------------------------------------------------
RG_CHIAVE = "#ff00fe"          # colore reso trasparente su Windows
RG_SW, RG_SH, RG_HX, RG_HY = 60, 64, 30, 48     # sprite in pixel "grandi" e anca
RG_C = dict(
    cop=(196, 98, 40), copD=(128, 56, 24), copL=(238, 152, 84),
    ste=(168, 174, 186), steD=(100, 106, 120), steL=(222, 226, 234),
    yel=(244, 204, 44), blk=(34, 34, 42), blkL=(76, 76, 90), sole=(18, 18, 22),
    sock=(30, 34, 52), eye=(52, 160, 255), eyeL=(160, 228, 255), wht=(255, 255, 255),
    hnd=(84, 176, 154), hndD=(44, 112, 104), red=(210, 52, 52), out=(26, 20, 32))
RG_ORO1, RG_ORO2, RG_ORO3 = (251, 224, 138), (233, 179, 52), (201, 138, 20)
RG_BORDO, RG_INCHIOSTRO, RG_CREMA = "#3b2507", "#2b1a04", "#fff6d2"

# Argomenti: titolo, cosa fa, cosa metterci, cosa cambia, formula (LaTeX, facoltativa)
RG_ARGOMENTI = {
    "Meccanica": [
        ("Dimensioni",
         "Larghezza X, profondità Y e altezza Z esterne della cassa.",
         "Le misure esterne in mm, con margine attorno alle flange dei driver sul fronte.",
         "Volume interno (quindi Qtc, fc, Fb), luce dei pannelli (pannello più grande = primo modo più basso) e modi dell'aria interna.",
         r"$f_{aria}=\frac{c}{2}\sqrt{\left(\frac{n_x}{L_x}\right)^2+\left(\frac{n_y}{L_y}\right)^2+\left(\frac{n_z}{L_z}\right)^2}$"),
        ("Spessore muri e guscio",
         "Spessore h di ogni parete e spessore g dei perimetri pieni: in mezzo c'è l'infill (parete a sandwich).",
         "h e g in mm; g ≈ numero di perimetri × larghezza di linea.",
         "Rigidezza D e massa m'' delle pareti, quindi tutti i modi dei pannelli; un muro più spesso toglie anche volume.",
         r"$D=\frac{E\,(h^3-h_c^3)+E_c\,h_c^3}{12\,(1-\nu^2)},\quad h_c=h-2g$"),
        ("Infill",
         "Riempie il nucleo della parete e decide quanto collabora alla flessione.",
         "Grid o Gyroid con la % dello slicer; Celle con larghezza di linea (spessore costole) e passo della cella.",
         "Modulo del nucleo: Grid ≈ Eφ/4, Gyroid ≈ Eφ², Celle = E·w/s. Più infill = modi più alti, ma più massa e tempo di stampa.",
         r"$E_c^{grid}\approx\frac{E\,\varphi}{4}\qquad E_c^{gyroid}\approx E\,\varphi^2$"),
        ("Raccordo bordi",
         "Raggio degli spigoli esterni della cassa.",
         "Un raggio in mm (pochi mm per l'estetica, 15–20 mm se vuoi ridurre la diffrazione).",
         "Meno diffrazione sugli spigoli (la usa anche la scheda Elettrica), un po' di volume in meno; la cassa si arrotonda in vista 3D e nell'STL.",
         None),
        ("Rinforzi angoli",
         "Triangoli pieni lungo gli spigoli interni che legano le pareti tra loro.",
         "lato = cateto del triangolo (0 = niente); braccio = quanto si allunga dall'angolo lungo lo spigolo (0 = tutto lo spigolo).",
         "I bordi dei pannelli diventano più vicini all'incastro, quindi modi più alti; poco volume in meno.",
         None),
        ("Guide",
         "Guide d'incollaggio: maschio sui pannelli centrali, scanalatura femmina su sopra e sotto, per allineare i pezzi stampati.",
         "Altezza e larghezza della guida, distanza dal bordo e gioco per lato (es. 0,2 mm).",
         "Solo la stampa: pezzi in STAMPA 3D e STL. I modi non cambiano. La guida deve stare dentro il muro, se no compare un avviso.",
         None),
        ("Rinforzi",
         "Pareti interne parallele a un piano (XY, YZ, ZX) che dividono i pannelli in campi più piccoli.",
         "Piano, posizione, spessore/guscio, foro centrale (% della sezione interna) e infill. 'Sopprimere' lo esclude come una feature nel CAD.",
         "Dove tocca un pannello crea un appoggio: luce più corta e modi più alti. Toglie volume. Se attraversa un driver va intagliato (avviso in basso).",
         r"$f_{11}\propto\frac{h}{a^2}\sqrt{\frac{E}{\rho\,(1-\nu^2)}}$"),
        ("Driver",
         "Posizione e ingombro di ogni altoparlante sul pannello.",
         "Centro x, y, z; Ø foro e Ø flangia dal datasheet; spessore flangia, massa e baricentro. Camera chiusa: Ø e spessore se il driver ha una camera sua (es. il medio).",
         "Il foro indebolisce il pannello e la massa lo appesantisce: cambiano i modi del frontale. La camera chiusa toglie volume al woofer.",
         None),
        ("Materiale",
         "Proprietà del materiale pieno usate per calcolare D e m''.",
         "Scegli dal menu (PETG, PA6-CF, PC, Betulla) o scrivi E [GPa], ν e ρ [kg/m³] dal datasheet.",
         "Tutti i modi scalano con √(E/ρ). La Betulla è un pannello pieno: l'infill si disattiva.",
         r"$f\propto\sqrt{\frac{E}{\rho}}$"),
        ("Crossover",
         "Le due frequenze di taglio: 1 woofer–medio, 2 medio–tweeter.",
         "I tagli del tuo filtro (ora 400 Hz e 3000 Hz).",
         "Bande del grafico e avvisi: un modo vicino a un taglio viene segnalato, perché lì suonano due driver insieme.",
         None),
        ("Cassa",
         "Come lavora il woofer nel volume netto: Qtc e fc se chiusa, Fb se reflex.",
         "Porta Ø / L (Ø = 0 è cassa chiusa); Qa e Ql perdite; Qtc ob. il Q che vuoi (0,707).",
         "Vb ob. è il volume che serve per il Qtc obiettivo: con meno volume il basso diventa più gonfio.",
         r"$V_b=\frac{V_{as}}{(Q_{tc}/Q_{ts})^2-1}\qquad f_b=\frac{c}{2\pi}\sqrt{\frac{S_p}{V_b\,L_{eff}}}$"),
        ("Bordi e metodo",
         "Come sono vincolati i bordi dei pannelli e con che metodo si calcolano i modi.",
         "Pareti reali (incastro elastico dato dalla parete accanto), Incastrati o Appoggiati; Rayleigh (veloce) o Differenze finite (fori, rinforzi, masse).",
         "Appoggiati dà i modi più bassi, incastrati i più alti, pareti reali sta in mezzo (verificato con Ansys). Premi RICALCOLA.",
         r"$k_\theta=\frac{4\,D_{adiacente}}{L}$"),
        ("Modi naturali",
         "Prime frequenze proprie dei pannelli, dell'aria interna e della porta.",
         "Niente da scrivere: scegli quanti modi vedere (5, 10, 20); ESPORTA MODI li salva.",
         "Controlli che nessun modo cada vicino ai tagli o nella banda del woofer; è la base del confronto con Ansys.",
         None),
        ("Stampa 3D ed export",
         "Divide la cassa nei pannelli da stampare, con le guide, e prepara l'STL.",
         "Solido unico o Pannelli; controlla gli avvisi sulle guide.",
         "Il calcolo non cambia: cambia solo cosa esporti per lo slicer.",
         None),
    ],
    "Elettrica": [
        ("Risposta in frequenza",
         "La risposta di ogni via e del totale, con il crossover applicato.",
         "Le misure .frd dei driver; spunte Totale, Singoli e Solo FRD per scegliere cosa vedere.",
         "È il controllo finale: buchi o gobbe ai tagli vogliono dire fase o livelli da sistemare.",
         None),
        ("Driver",
         "I dati di ogni driver: risposta (.frd), impedenza (.zma), parametri T/S e STL per la vista.",
         "I file Dayton o le tue misure in REW; T/S dal datasheet (Re, Le, Fs, Qes, Qms, Vas, Sd).",
         "Ogni simulazione elettrica parte da qui: dati sbagliati = crossover sbagliato.",
         r"$Q_{ts}=\frac{Q_{es}\,Q_{ms}}{Q_{es}+Q_{ms}}$"),
        ("Crossover",
         "Disegni il circuito del filtro collegando componenti e driver.",
         "L, C e R dalla barra; R ruota il pezzo, doppio clic per il valore; collega ai morsetti dei driver.",
         "Ogni modifica ricalcola la risposta e l'impedenza vista dall'amplificatore.",
         r"$f_c=\frac{1}{2\pi\sqrt{L\,C}}$"),
        ("Componenti filtri",
         "Elenco dei componenti con valori e DCR delle induttanze.",
         "Valori commerciali vicini a quelli simulati e la DCR delle bobine dal datasheet.",
         "La DCR in serie al woofer ne abbassa il livello e alza il Qtc; i valori commerciali spostano un po' i tagli.",
         None),
        ("Perdite della cassa",
         "Qa (assorbimento del materiale interno) e Ql (fughe d'aria) nel modello della cassa.",
         "Qa ≈ 100 senza lana, 5–10 con molta lana; Ql ≈ 7 tipico; Qtc ob. il Q voluto.",
         "Più perdite = Qtc più basso e risonanza più smorzata.",
         r"$\frac{1}{Q_{tc}}=\frac{1}{k\,Q_{es}}+\frac{1}{k\,Q_{ms}}+\frac{1}{Q_a}$"),
        ("Analisi potenza",
         "Potenza attiva su ogni driver e totale erogata dall'amplificatore.",
         "Spunte Totale, Singoli e per via.",
         "Se un driver (soprattutto il tweeter) prende troppa potenza sotto il taglio, alza il taglio o la pendenza.",
         r"$P=|V|^2\,\mathrm{Re}\!\left(\frac{1}{Z}\right)$"),
    ],
}


def _rg_disegna(P):
    """Disegna Robogioggio (Pillow) a bassa risoluzione e restituisce l'immagine RGBA
    con il contorno scuro. P: pose (anca, braccia, piedi, occhi, sguardo...)."""
    C = RG_C
    L = Image.new("RGBA", (RG_SW, RG_SH), (0, 0, 0, 0))
    d = ImageDraw.Draw(L)
    hx, hy = P["hx"], P["hy"]
    Y = lambda o: hy - o
    X = lambda o: hx + o

    def bez(p0, p1, p2, col, n=24):
        for i in range(n + 1):
            t = i / n
            u = 1 - t
            d.point((round(u * u * p0[0] + 2 * u * t * p1[0] + t * t * p2[0]),
                     round(u * u * p0[1] + 2 * u * t * p1[1] + t * t * p2[1])), fill=col)

    def dado(cx, cy, w, h, fase):
        x0, x1, y0, y1 = cx - w // 2, cx + w // 2 - 1, cy - h // 2, cy + h // 2
        d.rounded_rectangle([x0, y0, x1, y1], radius=2, fill=C["cop"])
        d.line([(x0 + 2, y0), (x1 - 2, y0)], fill=C["copL"])
        d.line([(x0 + 2, y1), (x1 - 2, y1)], fill=C["copD"])
        for g in range(x0 + 1 + fase % 3, x1, 3):
            d.line([(g, y0 + 1), (g, y1 - 1)], fill=C["copD"])
        d.point((x0 + 2, y0 + 1), fill=C["copL"])
        d.point((x0 + 3, y0 + 1), fill=C["copL"])

    def occhio(x, y, stato, lx, ly):
        d.ellipse([x - 3, y - 3, x + 3, y + 3], fill=C["sock"])
        if stato in ("open", "wide"):
            r = 2 if stato == "open" else 3
            d.ellipse([x - r, y - r, x + r, y + r], fill=C["eye"])
            d.rectangle([x - 1 + lx, y - 1 + ly, x + lx, y + ly], fill=C["eyeL"])
            d.point((x - 1 + lx, y - 1 + ly), fill=C["wht"])
        elif stato == "happy":
            for a, b in ((-2, 1), (-1, 0), (0, -1), (1, 0), (2, 1)):
                d.point((x + a, y + b), fill=C["eyeL"])
        else:
            d.line([(x - 2, y), (x + 2, y)], fill=C["eye"])

    def mano(ex, ey, u):
        d.rectangle([ex - 1, ey - 1, ex + 1, ey + 1], fill=C["hnd"])
        d.point((ex, ey), fill=C["red"])
        pu = (-u[1], u[0])
        for k in (-1, 0, 1):
            for s in (1, 2):
                d.point((round(ex + u[0] * (1 + s) + pu[0] * k * 1.2), round(ey + u[1] * (1 + s) + pu[1] * k * 1.2)),
                        fill=C["hndD"] if s == 2 else C["hnd"])

    # gambe e scarponi
    for s in (-1, 1):
        anca = (X(2 * s), Y(-1))
        fx, fy = P["piedi"][s]
        bez(anca, ((anca[0] + fx) / 2 + s * P["arco"], (anca[1] + fy) / 2), (fx, fy), C["yel"])
        x0, x1 = fx - 3 - (1 if s < 0 else 0), fx + 3 + (1 if s > 0 else 0)
        d.rectangle([x0, fy, x1, fy + 3], fill=C["blk"])
        d.line([(x0 + 1, fy), (x1 - 1, fy)], fill=C["blkL"])
        d.line([(x0, fy + 3), (x1, fy + 3)], fill=C["sole"])
    # vite (corpo)
    for yy in range(Y(25), Y(-2) + 1):
        d.line([(X(-3), yy), (X(2), yy)], fill=C["steD"] if yy % 2 else C["ste"])
        d.point((X(-2), yy), fill=C["steL"])
    d.line([(X(-2), Y(-3)), (X(1), Y(-3))], fill=C["steD"])
    dado(X(0), Y(6), 18, 7, 0)
    dado(X(0), Y(16), 18, 7, 1)
    # collo (dado esagonale)
    d.rectangle([X(-5), Y(27), X(4), Y(22)], fill=C["ste"])
    for xx, col in ((X(-5), "steL"), (X(4), "steD"), (X(-2), "steL"), (X(1), "steD")):
        d.line([(xx, Y(27)), (xx, Y(22))], fill=C[col])
    # testa (bobina di rame) con gli occhi
    hcx, hcy = X(0) + P["testa"], Y(33)
    d.rectangle([hcx - 2, hcy - 7, hcx + 1, hcy - 6], fill=C["ste"])
    d.point((hcx - 2, hcy - 7), fill=C["steL"])
    d.rounded_rectangle([hcx - 9, hcy - 5, hcx + 8, hcy + 5], radius=3, fill=C["cop"])
    for g in range(hcx - 8, hcx + 8, 2):
        d.line([(g, hcy - 4), (g, hcy + 4)], fill=C["copD"])
    d.line([(hcx - 6, hcy - 5), (hcx + 5, hcy - 5)], fill=C["copL"])
    d.line([(hcx - 6, hcy + 5), (hcx + 5, hcy + 5)], fill=C["copD"])
    lx, ly = P["sguardo"]
    occhio(hcx - 4, hcy, P["occhi"], lx, ly)
    occhio(hcx + 4, hcy, P["occhi"], lx, ly)
    # braccia (fili) con le mani
    for s in (-1, 1):
        a = np.radians(P["braccia"][s])
        sp = (X(9 * s), Y(17))
        u = (s * np.sin(a), np.cos(a))
        e = (sp[0] + u[0] * 11, sp[1] + u[1] * 11)
        bez(sp, ((sp[0] + e[0]) / 2 + s * 1.5, (sp[1] + e[1]) / 2 + 2), e, C["yel"])
        mano(round(e[0]), round(e[1]), u)
    # contorno scuro di 1 pixel
    A = np.array(L)
    m = A[..., 3] > 0
    dil = m.copy()
    dil[1:] |= m[:-1]
    dil[:-1] |= m[1:]
    dil[:, 1:] |= m[:, :-1]
    dil[:, :-1] |= m[:, 1:]
    A[dil & ~m] = (*C["out"], 255)
    return Image.fromarray(A)


def _rg_sfondo_dorato(w, h, coda, coda_x, sotto, sfondo):
    """Riquadro dorato w×h con la codina (alta 'coda') verso il robot, in pixel netti
    (senza sfumature sul bordo, così su Windows la trasparenza resta pulita)."""
    H = h + coda
    y0 = coda if sotto else 0
    M = Image.new("L", (w, H), 0)
    dm = ImageDraw.Draw(M)
    dm.rounded_rectangle([0, y0, w - 1, y0 + h - 1], radius=px(6), fill=255)
    b = px(11)
    cx = min(max(coda_x, b + px(8)), w - b - px(8))
    if sotto:
        dm.polygon([(cx - b, y0 + 2), (cx + b, y0 + 2), (coda_x, 0)], fill=255)
    else:
        dm.polygon([(cx - b, h - 3), (cx + b, h - 3), (coda_x, H - 1)], fill=255)
    m = np.array(M) > 0

    def erodi(k):
        e = m.copy()
        for _ in range(k):
            n = e.copy()
            n[1:] &= e[:-1]
            n[:-1] &= e[1:]
            n[:, 1:] &= e[:, :-1]
            n[:, :-1] &= e[:, 1:]
            e = n
        return e
    spessore = max(2, px(3))
    dentro = erodi(spessore)
    luce = dentro & ~erodi(spessore + max(1, px(2)))
    t = np.linspace(0, 1, H)[:, None]
    oro = np.zeros((H, w, 3))
    for i in range(3):
        alto, medio, basso = RG_ORO1[i], RG_ORO2[i], RG_ORO3[i]
        oro[..., i] = np.where(t < 0.7, alto + (medio - alto) * t / 0.7, medio + (basso - medio) * (t - 0.7) / 0.3)
    fondo = tuple(int(sfondo[k:k + 2], 16) for k in (1, 3, 5))
    out = np.empty((H, w, 3), np.uint8)
    out[:] = fondo
    out[m] = (59, 37, 7)
    out[dentro] = oro[dentro].astype(np.uint8)
    out[luce] = (np.array(oro[luce]) * 0.45 + 255 * 0.55).astype(np.uint8)
    return Image.fromarray(out)


def _rg_formula(tex, pt):
    """Formula LaTeX (mathtext di matplotlib, font Computer Modern) come immagine RGBA."""
    import io
    from matplotlib.mathtext import math_to_image
    from matplotlib.font_manager import FontProperties
    buf = io.BytesIO()
    try:
        prop = FontProperties(size=pt, math_fontfamily="cm")
        math_to_image(tex, buf, prop=prop, dpi=int(96 * SCALA), format="png", color=RG_INCHIOSTRO)
    except TypeError:                          # matplotlib vecchio: senza colore e font
        buf = io.BytesIO()
        math_to_image(tex, buf, prop=FontProperties(size=pt), dpi=int(96 * SCALA), format="png")
    buf.seek(0)
    return Image.open(buf).convert("RGBA")


def rg_scrivi_errore(quando):
    """Scrive l'errore in Documenti\\StudioMonitor FDM\\robogioggio_errori.txt
    (l'.exe è --windowed e non ha console)."""
    import traceback
    import datetime
    try:
        f = cartella_configurazioni().parent / "robogioggio_errori.txt"
        with open(f, "a", encoding="utf-8") as out:
            out.write(f"--- {datetime.datetime.now():%Y-%m-%d %H:%M:%S} {quando} ---\n")
            out.write(traceback.format_exc() + "\n")
    except OSError:
        pass


class Robogioggio:
    PASSO_MS = 33

    def __init__(self, app):
        self.app = app
        self.sc = max(2, int(round(2 * SCALA)))          # lato di un pixel "grande"
        self.W, self.H = RG_SW * self.sc, RG_SH * self.sc
        self.trasparente = sys.platform == "win32"
        self.sfondo = RG_CHIAVE if self.trasparente else NERO
        self.discesa = 4 * self.sc                       # di quanto scende quando lo lasci

        self.win = self._finestra()
        self.tela = tk.Canvas(self.win, width=self.W, height=self.H, bg=self.sfondo,
                              highlightthickness=0, bd=0, cursor="hand2")
        self.tela.pack()
        self._img = None
        self._id_img = self.tela.create_image(0, 0, anchor="nw")
        self._alfa = np.zeros((RG_SH, RG_SW), bool)
        self._ultima_posa = None

        # stato: posizione relativa all'angolo della finestra principale
        self.modo = "fermo"            # fermo | preso | scende | atterra
        self.vy = self.vx = 0.0
        self.oscilla = self.oscilla_v = 0.0
        self.piega = self.piega_v = 0.0
        self.presa = None
        self.prossimo_battito, self.fine_battito, self.felice_fino = 0.0, 0.0, 0.0
        salvata = leggi_impostazioni().get("robogioggio")
        app.update_idletasks()
        if salvata and len(salvata) == 2:
            self.ox, self.oy = float(salvata[0]), float(salvata[1])
        else:
            self.ox = app.winfo_width() - self.W - px(40)
            self.oy = app.winfo_height() - self.H - px(80)
        self._limita()
        self.base_y = self.oy
        self._radice = None

        self.vignetta = self.riquadro = None
        self.menu = None

        self.tela.bind("<ButtonPress-1>", self._premi)
        self.tela.bind("<B1-Motion>", self._trascina)
        self.tela.bind("<ButtonRelease-1>", self._rilascia)
        self.tela.bind("<Button-3>", self._tasto_destro)
        if sys.platform == "darwin":
            self.tela.bind("<Button-2>", self._tasto_destro)
        app.bind_all("<Escape>", self._esc, add="+")
        app.bind_all("<F1>", self.chiama, add="+")
        app.bind_all("<Button-1>", self._clic_altrove, add="+")
        self._passo()

    # ---------------------------------------------------------- finestre
    def _finestra(self):
        w = tk.Toplevel(self.app)
        w.withdraw()
        w.overrideredirect(True)
        w.configure(bg=self.sfondo)
        if self.trasparente:
            try:
                w.attributes("-transparentcolor", RG_CHIAVE)
            except tk.TclError:
                pass
        w.deiconify()
        w.lift()
        return w

    def _limita(self):
        """Tiene il robot dentro la finestra principale."""
        aw, ah = max(self.app.winfo_width(), self.W), max(self.app.winfo_height(), self.H)
        self.ox = min(max(self.ox, -self.sc * 10), aw - self.W + self.sc * 10)
        self.oy = min(max(self.oy, -self.sc * 6), ah - self.H + self.sc * 2)

    def _posiziona(self):
        rx, ry = self.app.winfo_rootx(), self.app.winfo_rooty()
        self.win.geometry(f"+{int(rx + self.ox)}+{int(ry + self.oy)}")

    def _testa_schermo(self):
        """Punto della testa (coordinate schermo) e bordi del robot."""
        rx, ry = self.app.winfo_rootx(), self.app.winfo_rooty()
        x = rx + self.ox + RG_HX * self.sc
        return x, ry + self.oy + (RG_HY - 41) * self.sc, ry + self.oy + (RG_HY + 13) * self.sc

    # ---------------------------------------------------------- mouse
    def _colpito(self, e):
        x, y = e.x // self.sc, e.y // self.sc
        y0, y1, x0, x1 = max(0, y - 2), min(RG_SH, y + 3), max(0, x - 2), min(RG_SW, x + 3)
        return bool(self._alfa[y0:y1, x0:x1].any())

    def _premi(self, e):
        if not self._colpito(e):
            return
        self._chiudi_vignetta()
        self.oy -= self.discesa                       # lo sollevi un poco
        self.presa = (e.x_root - self.ox, e.y_root - self.oy)
        self.modo, self.vx, self.vy = "preso", 0.0, 0.0
        self.tela.configure(cursor="fleur")

    def _trascina(self, e):
        if not self.presa:
            return
        nx, ny = e.x_root - self.presa[0], e.y_root - self.presa[1]
        vecchio = (self.ox, self.oy)
        self.ox, self.oy = nx, ny
        self._limita()
        self.vx = self.vx * 0.5 + (self.ox - vecchio[0]) * 0.5
        self._posiziona()

    def _rilascia(self, _e):
        if not self.presa:
            return
        self.presa = None
        self.tela.configure(cursor="hand2")
        self.base_y = self.oy + self.discesa          # resta lì: scende solo di qualche pixel
        self.modo, self.vy = "scende", 0.0
        scrivi_impostazioni(robogioggio=[round(self.ox), round(self.base_y)])

    def _tasto_destro(self, e):
        if self._colpito(e) and not self.presa:
            self._apri_vignetta()

    def _esc(self, _e=None):
        self._chiudi_vignetta()
        self._chiudi_riquadro()

    def _clic_altrove(self, e):
        if self.vignetta is None:
            return
        try:
            if e.widget.winfo_toplevel() is self.vignetta:
                return
        except (AttributeError, KeyError, tk.TclError):
            pass
        self._chiudi_vignetta()

    # ---------------------------------------------------------- vignetta e menu
    def _font(self):
        ft = primo_font_disponibile(self.app, FONT_TITOLI)
        fs = primo_font_disponibile(self.app, FONT_SANS)
        return ft, fs

    def _metti_vicino(self, win, w, h_tot, coda):
        """Sopra la testa del robot se c'è spazio, altrimenti sotto i piedi.
        Restituisce (x, y, sotto, coda_x)."""
        x_testa, y_testa, y_piedi = self._testa_schermo()
        rx, ry = self.app.winfo_rootx(), self.app.winfo_rooty()
        aw, ah = self.app.winfo_width(), self.app.winfo_height()
        x = int(min(max(x_testa - w + px(46), rx + px(6)), rx + aw - w - px(6)))
        sotto = y_testa - h_tot - px(4) < ry
        y = int(y_piedi + px(4)) if sotto else int(y_testa - h_tot - px(4))
        return x, y, sotto, int(x_testa - x)

    def _apri_vignetta(self):
        self._chiudi_vignetta()
        self._chiudi_riquadro()
        ft, fs = self._font()
        w, h, coda = px(250), px(92), px(16)
        v = self._finestra()
        self.vignetta = v
        x, y, sotto, cx = self._metti_vicino(v, w, h + coda, coda)
        t = tk.Canvas(v, width=w, height=h + coda, bg=self.sfondo, highlightthickness=0, bd=0)
        t.pack()
        v._img = ImageTk.PhotoImage(_rg_sfondo_dorato(w, h, coda, cx, sotto, self.sfondo))
        t.create_image(0, 0, image=v._img, anchor="nw")
        y0 = coda if sotto else 0
        t.create_text(px(16), y0 + px(16), text="In cosa posso aiutarti?", anchor="nw",
                      fill=RG_INCHIOSTRO, font=(ft, 11, "bold"))
        bx0, by0, bx1, by1 = px(14), y0 + px(46), w - px(14), y0 + px(76)
        t.create_rectangle(bx0, by0, bx1, by1, fill=RG_CREMA, outline=RG_BORDO, width=2, tags="tendina")
        t.create_text(bx0 + px(10), (by0 + by1) / 2, text="Scegli un argomento", anchor="w",
                      fill=RG_INCHIOSTRO, font=(fs, 10), tags="tendina")
        t.create_text(bx1 - px(10), (by0 + by1) / 2, text="▾", anchor="e",
                      fill=RG_INCHIOSTRO, font=(fs, 11, "bold"), tags="tendina")
        t.tag_bind("tendina", "<Button-1>", lambda _e: self._apri_menu(t, bx0, by1))
        t.configure(cursor="hand2")
        v.geometry(f"{w}x{h + coda}+{x}+{y}")
        self.felice_fino = self._ora() + 0.7

    def _apri_menu(self, tela, x, y):
        ft, fs = self._font()
        m = tk.Menu(self.app, tearoff=0, bg="#e9b334", fg=RG_INCHIOSTRO, activebackground="#c98a14",
                    activeforeground=RG_CREMA, disabledforeground="#6a4606", font=(fs, 10),
                    bd=1, relief="solid", activeborderwidth=0)
        prima = getattr(self.app, "scheda", None)
        ordine = ["Meccanica", "Elettrica"]
        if prima is not None and prima.get() == "Elettrica":
            ordine.reverse()                                  # prima la scheda aperta
        for i, gruppo in enumerate(ordine):
            if i:
                m.add_separator()
            m.add_command(label=("⚙  " if gruppo == "Meccanica" else "⚡  ") + gruppo.upper(),
                          state="disabled", font=(ft, 9, "bold"))
            for voce in RG_ARGOMENTI[gruppo]:
                m.add_command(label="   " + voce[0],
                              command=lambda g=gruppo, v=voce: self._apri_riquadro(g, v))
        self.menu = m
        try:
            m.tk_popup(tela.winfo_rootx() + x, tela.winfo_rooty() + y + 2)
        finally:
            m.grab_release()

    def _chiudi_vignetta(self):
        if self.vignetta is not None:
            self.vignetta.destroy()
            self.vignetta = None

    # ---------------------------------------------------------- riquadro dorato
    def _apri_riquadro(self, gruppo, voce):
        self._chiudi_vignetta()
        self._chiudi_riquadro()
        titolo, fa, metti, cambia, formula = voce
        ft, fs = self._font()
        w, coda, m = px(390), px(16), px(16)
        v = self._finestra()
        self.riquadro = v
        t = tk.Canvas(v, width=w, height=px(100), bg=self.sfondo, highlightthickness=0, bd=0)
        t.pack()
        larg = w - 2 * m
        y = m
        t.create_text(m, y, text=("⚙ " if gruppo == "Meccanica" else "⚡ ") + gruppo.upper(), anchor="nw",
                      fill="#6a4606", font=(fs, 8, "bold"), tags="c")
        y = t.bbox(t.find_all()[-1])[3] + px(4)
        t.create_text(m, y, text=titolo, anchor="nw", width=larg, fill=RG_INCHIOSTRO,
                      font=(ft, 13, "bold"), tags="c")
        y = t.bbox(t.find_all()[-1])[3] + px(6)
        for intestazione, testo in (("Cosa fa", fa), ("Cosa metterci", metti), ("Cosa cambia nel progetto", cambia)):
            t.create_text(m, y, text=intestazione.upper(), anchor="nw", fill="#6a4606",
                          font=(fs, 7, "bold"), tags="c")
            y = t.bbox(t.find_all()[-1])[3] + px(1)
            t.create_text(m, y, text=testo, anchor="nw", width=larg, fill=RG_INCHIOSTRO,
                          font=(fs, 10), tags="c")
            y = t.bbox(t.find_all()[-1])[3] + px(7)
        if formula:
            try:
                img = _rg_formula(formula, 15)
                if img.width > larg - px(16):              # formula lunga: la rimpicciolisce
                    k = (larg - px(16)) / img.width
                    img = img.resize((int(img.width * k), int(img.height * k)), Image.LANCZOS)
                v._formula = ImageTk.PhotoImage(img)
                hb = img.height + px(14)
                t.create_rectangle(m, y, m + larg, y + hb, fill=RG_CREMA, outline=RG_BORDO, width=2, tags="c")
                t.create_image(m + px(8), y + hb / 2, image=v._formula, anchor="w", tags="c")
                y += hb + px(6)
            except Exception:                               # senza formula, ma niente errori
                pass
        y += px(10)
        h = int(y + px(4))
        x, ys, sotto, cx = self._metti_vicino(v, w, h + coda, coda)
        if sotto:
            t.move("c", 0, coda)
        v._img = ImageTk.PhotoImage(_rg_sfondo_dorato(w, h, coda, cx, sotto, self.sfondo))
        fondo = t.create_image(0, 0, image=v._img, anchor="nw")
        t.tag_lower(fondo)
        y_esc = (coda if sotto else 0) + h - px(6)
        esc = t.create_text(w - px(9), y_esc, text="ESC per uscire", anchor="se", fill="#5a3a0a",
                            font=("Tahoma", 7))
        t.tag_bind(esc, "<Button-1>", lambda _e: self._chiudi_riquadro())
        t.configure(height=h + coda)
        v.geometry(f"{w}x{h + coda}+{x}+{ys}")
        self.felice_fino = self._ora() + 0.9

    def _chiudi_riquadro(self):
        if self.riquadro is not None:
            self.riquadro.destroy()
            self.riquadro = None

    # ---------------------------------------------------------- animazione
    @staticmethod
    def _ora():
        import time
        return time.monotonic()

    def _passo(self):
        try:
            if not self.app.winfo_exists():
                return
        except tk.TclError:
            return                                      # finestra chiusa
        try:
            self._aggiorna()
        except tk.TclError:
            return
        except Exception:
            if not getattr(self, "_errore_scritto", False):
                self._errore_scritto = True
                rg_scrivi_errore("durante l'animazione")
        try:
            self.app.after(self.PASSO_MS, self._passo)
        except tk.TclError:
            pass

    def chiama(self, _e=None):
        """F1: riporta Robogioggio in basso a destra, ben visibile, e apre la vignetta."""
        self.ox = self.app.winfo_width() - self.W - px(40)
        self.oy = self.app.winfo_height() - self.H - px(80)
        self._limita()
        self.base_y, self.modo = self.oy, "fermo"
        scrivi_impostazioni(robogioggio=[round(self.ox), round(self.oy)])
        self._posiziona()
        self.win.deiconify()
        self.win.lift()
        self._apri_vignetta()

    def _aggiorna(self):
        app = self.app
        if app.state() in ("iconic", "withdrawn"):
            for w in (self.win, self.vignetta, self.riquadro):
                if w is not None and w.state() != "withdrawn":
                    w.withdraw()
            return
        ora = self._ora()
        if self.win.state() == "withdrawn":
            self.win.deiconify()
            self._sollevato = 0.0
        if ora - getattr(self, "_sollevato", 0.0) > 0.4 and app.focus_displayof() is not None:
            self._sollevato = ora                        # l'app è in primo piano: lui sta sopra
            for w in (self.win, self.vignetta, self.riquadro):
                if w is not None:
                    w.lift()
        radice = (app.winfo_rootx(), app.winfo_rooty(), app.winfo_width(), app.winfo_height())
        if radice != self._radice:                       # finestra principale spostata/ridimensionata
            self._radice = radice
            if self.modo == "fermo":
                self._limita()
                self.base_y = self.oy
            self._posiziona()

        P = dict(hx=RG_HX, hy=RG_HY, arco=2, testa=0, sguardo=(0, 0), occhi="open",
                 braccia={-1: 18 + 3 * np.sin(ora * 1.6), 1: 18 + 3 * np.cos(ora * 1.4)},
                 piedi={-1: (RG_HX - 5, RG_HY + 9), 1: (RG_HX + 5, RG_HY + 9)})
        # sguardo verso il cursore
        mx, my = app.winfo_pointerxy()
        x_testa, y_testa, _ = self._testa_schermo()
        y_testa += 8 * self.sc
        dx, dy = mx - x_testa, my - y_testa
        P["sguardo"] = (0 if abs(dx) < 10 else int(np.sign(dx)), 0 if abs(dy) < 14 else int(np.sign(dy)))
        P["testa"] = P["sguardo"][0]

        # gambe a pendolo quando è in aria
        obiettivo = float(np.clip(-self.vx * 0.09, -0.9, 0.9)) if self.modo == "preso" else 0.0
        self.oscilla_v += (obiettivo - self.oscilla) * 0.24 - self.oscilla_v * 0.24
        self.oscilla += self.oscilla_v * 2
        self.vx *= 0.7
        if self.modo in ("preso", "scende"):
            for s in (-1, 1):
                P["piedi"][s] = (round(RG_HX + s * 3 + 10 * np.sin(self.oscilla)),
                                 round(RG_HY + 1 + 10 * np.cos(self.oscilla)))
            P["occhi"] = "wide"
        if self.modo == "preso":
            P["braccia"] = {-1: 120 + 35 * np.sin(ora * 12), 1: 120 + 35 * np.cos(ora * 10.5)}
        elif self.modo == "scende":
            self.vy += 1.2
            self.oy = min(self.base_y, self.oy + self.vy)
            P["braccia"] = {-1: 60, 1: 60}
            self._posiziona()
            if self.oy >= self.base_y:
                self.modo, self.piega, self.piega_v = "atterra", 0.0, 1.1
        elif self.modo == "atterra":                     # ammortizza con le gambe
            self.piega_v += -0.32 * self.piega - 0.4 * self.piega_v
            self.piega = min(4.0, max(0.0, self.piega + self.piega_v * 2))
            c = int(round(self.piega))
            P["hy"], P["arco"] = RG_HY + c, 2 + c * 0.9
            P["braccia"] = {-1: 18 + self.piega * 14, 1: 18 + self.piega * 14}
            P["occhi"] = "happy"
            if self.piega < 0.05 and abs(self.piega_v) < 0.05:
                self.modo = "fermo"
        if self.modo == "fermo":
            aperta = self.vignetta or self.riquadro
            if aperta is not None:
                try:
                    lato = -1 if aperta.winfo_rootx() + aperta.winfo_width() / 2 < x_testa else 1
                    P["braccia"][lato] = (140 + 18 * np.sin(ora * 8)) if self.vignetta else (125 + 6 * np.sin(ora * 3))
                except tk.TclError:
                    pass
            if ora > self.prossimo_battito:
                self.fine_battito = ora + 0.13
                self.prossimo_battito = ora + 2.5 + np.random.rand() * 2.5
            if ora < self.fine_battito:
                P["occhi"] = "closed"
            elif ora < self.felice_fino:
                P["occhi"] = "happy"

        posa = (P["hy"], round(P["arco"], 1), P["testa"], P["sguardo"], P["occhi"],
                tuple(int(P["braccia"][s]) for s in (-1, 1)), tuple(P["piedi"][s] for s in (-1, 1)))
        if posa == self._ultima_posa:
            return
        self._ultima_posa = posa
        sprite = _rg_disegna(P)
        self._alfa = np.array(sprite)[..., 3] > 0
        grande = sprite.resize((self.W, self.H), Image.NEAREST)
        fondo = Image.new("RGBA", grande.size, self.sfondo)
        fondo.alpha_composite(grande)
        self._img = ImageTk.PhotoImage(fondo.convert("RGB"))
        self.tela.itemconfigure(self._id_img, image=self._img)


def main():
    """Apre la finestra. Con --ripristino <file> riparte dallo stato salvato al
    cambio di tema o di monitor (vedi App._esegui_riavvio)."""
    attiva_dpi_per_monitor()
    ripristino = None
    if "--ripristino" in sys.argv[1:-1]:
        percorso = Path(sys.argv[sys.argv.index("--ripristino") + 1])
        try:
            ripristino = json.loads(percorso.read_text(encoding="utf-8"))
            percorso.unlink()
        except (OSError, ValueError):
            ripristino = None
    imposta_tema("Olografico")              # stile unico dell'app
    _installa_scala_spaziature()
    global SCALA
    # scala già trovata per questo schermo nelle volte precedenti (parte subito giusta)
    file_scala = cartella_configurazioni().parent / "scala_schermo.json"
    try:
        memoria = json.loads(file_scala.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        memoria = {}
    pos = (ripristino or {}).get("pos") or (0, 0)
    area = area_di_lavoro(*pos)
    if area:
        larg, alt, dpi = area
        larg -= int(16 * dpi / 96)                     # bordi della finestra
        alt -= int(40 * dpi / 96)                      # barra del titolo
    else:
        prova = tk.Tk()
        larg, alt = prova.winfo_screenwidth(), prova.winfo_screenheight() - 80
        prova.destroy()
    chiave = f"{larg}x{alt}"
    SCALA = float(memoria.get(chiave, 1.0))
    for tentativo in range(3):
        app = App(ripristino)
        w_nat, h_nat = app.misura_naturale()
        # misure del layout alla scala 1, poi la scala che lo fa entrare nello schermo
        ideale = min(larg / (w_nat / SCALA), alt / (h_nat / SCALA)) * 0.985
        ideale = float(min(max(ideale, 0.5), 4.0))
        if abs(ideale / SCALA - 1) <= 0.03 or tentativo == 2:
            memoria[chiave] = SCALA
            try:
                file_scala.write_text(json.dumps(memoria), encoding="utf-8")
            except OSError:
                pass
            break
        SCALA = ideale                             # ricostruisce alla scala giusta
        for attesa in app.tk.splitlist(app.tk.call("after", "info")):
            app.after_cancel(attesa)               # niente callback verso la finestra chiusa
        try:
            app.destroy()
        except tk.TclError:                        # qualche comando già rimosso: chiude lato Tcl
            try:
                app.tk.call("destroy", ".")
            except tk.TclError:
                pass
        try:                                       # timer nati durante la chiusura: via anche loro
            for attesa in app.tk.splitlist(app.tk.call("after", "info")):
                app.tk.call("after", "cancel", attesa)
        except tk.TclError:
            pass
        tk._default_root = None                    # la prossima finestra diventa la principale
    app.mostra()
    app.mainloop()


if __name__ == "__main__":
    main()
