#!/usr/bin/env python3
"""
Renderizador de matriz 3x3 de imágenes.

- Lee las imágenes de la carpeta data_imagenes/ (relación 1:1).
- Cada imagen se reescala a 640x640.
- Separación (gap) de 20 px entre celdas.
- Panel para elegir qué imagen va en cada celda (se permiten celdas vacías).
- Exporta la matriz completa como una sola imagen.

Uso:
    python3 matriz_imagenes.py
"""

from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, colorchooser

from PIL import Image, ImageTk

# --- Configuración ---------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent
CARPETA_IMAGENES = BASE_DIR / "data_imagenes"
FILAS, COLUMNAS = 3, 3
TAM_CELDA = 640          # cada imagen se reescala a 640x640
GAP = 20                 # separación entre celdas en px
EXTENSIONES = {".png", ".jpg", ".jpeg", ".bmp", ".gif", ".webp", ".tif", ".tiff"}
VACIA = "(vacía)"
TAM_PREVIEW = 600        # tamaño máximo de la vista previa en pantalla


# --- Lógica de render (independiente de la interfaz) ------------------------
def listar_imagenes(carpeta: Path) -> list[str]:
    if not carpeta.exists():
        return []
    return sorted(
        p.name for p in carpeta.iterdir()
        if p.is_file() and p.suffix.lower() in EXTENSIONES
    )


def cargar_celda(ruta: Path) -> Image.Image:
    """Carga una imagen y la deja en 640x640 RGBA.
    Si por error no fuera 1:1, se recorta al centro antes de reescalar."""
    img = Image.open(ruta).convert("RGBA")
    w, h = img.size
    if w != h:
        lado = min(w, h)
        izq, arr = (w - lado) // 2, (h - lado) // 2
        img = img.crop((izq, arr, izq + lado, arr + lado))
    return img.resize((TAM_CELDA, TAM_CELDA), Image.LANCZOS)


def renderizar_matriz(seleccion, carpeta: Path, fondo=(255, 255, 255, 255),
                      margen=0) -> Image.Image:
    """seleccion: lista 3x3 con nombre de archivo o None (celda vacía).
    fondo: color RGBA del gap y de las celdas vacías.
    margen: borde exterior opcional en px."""
    ancho = COLUMNAS * TAM_CELDA + (COLUMNAS - 1) * GAP + 2 * margen
    alto = FILAS * TAM_CELDA + (FILAS - 1) * GAP + 2 * margen
    lienzo = Image.new("RGBA", (ancho, alto), fondo)
    cache = {}
    for f in range(FILAS):
        for c in range(COLUMNAS):
            nombre = seleccion[f][c]
            if not nombre:
                continue
            if nombre not in cache:
                cache[nombre] = cargar_celda(carpeta / nombre)
            x = margen + c * (TAM_CELDA + GAP)
            y = margen + f * (TAM_CELDA + GAP)
            lienzo.paste(cache[nombre], (x, y), cache[nombre])
    return lienzo


# --- Interfaz ---------------------------------------------------------------
class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Matriz 3x3 de imágenes")
        CARPETA_IMAGENES.mkdir(exist_ok=True)

        self.imagenes = []
        self.combos = [[None] * COLUMNAS for _ in range(FILAS)]
        self.vars = [[tk.StringVar(value=VACIA) for _ in range(COLUMNAS)]
                     for _ in range(FILAS)]
        self.color_fondo = (255, 255, 255)
        self.fondo_transparente = tk.BooleanVar(value=False)
        self.margen = tk.IntVar(value=0)
        self.celda_activa = None
        self._preview_tk = None

        self._construir_ui()
        self.recargar_imagenes()

    # ---------- UI ----------
    def _construir_ui(self):
        panel = ttk.Frame(self, padding=10)
        panel.pack(side="left", fill="y")

        ttk.Label(panel, text="Selección por celda",
                  font=("TkDefaultFont", 11, "bold")).pack(anchor="w")

        grilla = ttk.Frame(panel)
        grilla.pack(pady=8)
        for f in range(FILAS):
            for c in range(COLUMNAS):
                caja = ttk.LabelFrame(grilla, text=f"Fila {f+1} · Col {c+1}",
                                      padding=4)
                caja.grid(row=f, column=c, padx=3, pady=3, sticky="nsew")
                cb = ttk.Combobox(caja, textvariable=self.vars[f][c],
                                  state="readonly", width=18)
                cb.pack()
                cb.bind("<<ComboboxSelected>>", lambda e: self.actualizar_preview())
                self.combos[f][c] = cb

        ttk.Label(panel, text="Imágenes en data_imagenes/ "
                  "(doble clic = asignar a la celda activa)",
                  wraplength=420).pack(anchor="w", pady=(8, 2))
        marco_lista = ttk.Frame(panel)
        marco_lista.pack(fill="both", expand=True)
        self.lista = tk.Listbox(marco_lista, height=10, exportselection=False)
        scroll = ttk.Scrollbar(marco_lista, command=self.lista.yview)
        self.lista.configure(yscrollcommand=scroll.set)
        self.lista.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self.lista.bind("<Double-Button-1>", self._asignar_desde_lista)

        opciones = ttk.LabelFrame(panel, text="Opciones", padding=6)
        opciones.pack(fill="x", pady=8)
        ttk.Button(opciones, text="Color de fondo / gap…",
                   command=self._elegir_color).grid(row=0, column=0, sticky="w")
        self.muestra_color = tk.Label(opciones, width=3, bg="#ffffff",
                                      relief="solid")
        self.muestra_color.grid(row=0, column=1, padx=6)
        ttk.Checkbutton(opciones, text="Fondo transparente (PNG)",
                        variable=self.fondo_transparente,
                        command=self.actualizar_preview).grid(
            row=1, column=0, columnspan=2, sticky="w", pady=2)
        ttk.Label(opciones, text="Margen exterior (px):").grid(row=2, column=0,
                                                              sticky="w")
        ttk.Spinbox(opciones, from_=0, to=200, increment=5, width=6,
                    textvariable=self.margen,
                    command=self.actualizar_preview).grid(row=2, column=1)

        botones = ttk.Frame(panel)
        botones.pack(fill="x")
        ttk.Button(botones, text="Recargar carpeta",
                   command=self.recargar_imagenes).pack(side="left", padx=2)
        ttk.Button(botones, text="Vaciar todo",
                   command=self.vaciar_todo).pack(side="left", padx=2)
        ttk.Button(botones, text="Exportar…",
                   command=self.exportar).pack(side="right", padx=2)

        # Vista previa
        derecha = ttk.Frame(self, padding=10)
        derecha.pack(side="right", fill="both", expand=True)
        ttk.Label(derecha, text="Vista previa (clic en una celda para activarla, "
                  "clic derecho para vaciarla)").pack(anchor="w")
        self.canvas = tk.Canvas(derecha, width=TAM_PREVIEW, height=TAM_PREVIEW,
                                bg="#888888", highlightthickness=0)
        self.canvas.pack(pady=6)
        self.canvas.bind("<Button-1>", self._clic_preview)
        self.canvas.bind("<Button-3>", self._clic_derecho_preview)
        self.estado = ttk.Label(derecha, text="")
        self.estado.pack(anchor="w")

    # ---------- acciones ----------
    def recargar_imagenes(self):
        self.imagenes = listar_imagenes(CARPETA_IMAGENES)
        valores = [VACIA] + self.imagenes
        for f in range(FILAS):
            for c in range(COLUMNAS):
                self.combos[f][c]["values"] = valores
                if self.vars[f][c].get() not in valores:
                    self.vars[f][c].set(VACIA)
        self.lista.delete(0, "end")
        for n in self.imagenes:
            self.lista.insert("end", n)
        self.actualizar_preview()

    def vaciar_todo(self):
        for fila in self.vars:
            for v in fila:
                v.set(VACIA)
        self.actualizar_preview()

    def seleccion_actual(self):
        return [[(None if v.get() == VACIA else v.get()) for v in fila]
                for fila in self.vars]

    def _fondo_rgba(self):
        if self.fondo_transparente.get():
            return (0, 0, 0, 0)
        return (*self.color_fondo, 255)

    def _margen(self):
        try:
            return max(0, int(self.margen.get()))
        except (tk.TclError, ValueError):
            return 0

    def _elegir_color(self):
        color = colorchooser.askcolor(color="#%02x%02x%02x" % self.color_fondo,
                                      title="Color de fondo / gap")
        if color and color[0]:
            self.color_fondo = tuple(int(x) for x in color[0])
            self.muestra_color.configure(bg=color[1])
            self.actualizar_preview()

    def _render(self):
        return renderizar_matriz(self.seleccion_actual(), CARPETA_IMAGENES,
                                 self._fondo_rgba(), self._margen())

    def actualizar_preview(self):
        try:
            img = self._render()
        except Exception as e:  # imagen corrupta, etc.
            self.estado.configure(text=f"Error: {e}")
            return
        self._escala = TAM_PREVIEW / max(img.size)
        prev = img.resize((round(img.width * self._escala),
                           round(img.height * self._escala)), Image.LANCZOS)
        # Fondo de cuadros para ver transparencia
        if self.fondo_transparente.get():
            tablero = Image.new("RGBA", prev.size, (200, 200, 200, 255))
            t = 12
            for y in range(0, prev.height, t):
                for x in range(0, prev.width, t):
                    if (x // t + y // t) % 2:
                        tablero.paste((240, 240, 240, 255), (x, y, x + t, y + t))
            prev = Image.alpha_composite(tablero, prev)
        self._preview_tk = ImageTk.PhotoImage(prev)
        self.canvas.delete("all")
        self.canvas.configure(width=prev.width, height=prev.height)
        self.canvas.create_image(0, 0, anchor="nw", image=self._preview_tk)
        self._dibujar_activa()
        llenas = sum(1 for fila in self.seleccion_actual() for n in fila if n)
        self.estado.configure(
            text=f"Salida: {img.width}x{img.height} px · {llenas}/9 celdas con imagen"
                 f" · {len(self.imagenes)} imágenes disponibles")

    def _celda_en(self, x, y):
        m = self._margen()
        x, y = x / self._escala - m, y / self._escala - m
        paso = TAM_CELDA + GAP
        c, f = int(x // paso), int(y // paso)
        if 0 <= f < FILAS and 0 <= c < COLUMNAS and x % paso < TAM_CELDA \
                and y % paso < TAM_CELDA and x >= 0 and y >= 0:
            return f, c
        return None

    def _dibujar_activa(self):
        if not self.celda_activa:
            return
        f, c = self.celda_activa
        m, s = self._margen(), self._escala
        x0 = (m + c * (TAM_CELDA + GAP)) * s
        y0 = (m + f * (TAM_CELDA + GAP)) * s
        self.canvas.create_rectangle(x0, y0, x0 + TAM_CELDA * s,
                                     y0 + TAM_CELDA * s,
                                     outline="#ff3b30", width=3)

    def _clic_preview(self, e):
        celda = self._celda_en(e.x, e.y)
        if celda:
            self.celda_activa = celda
            self.combos[celda[0]][celda[1]].focus_set()
            self.actualizar_preview()

    def _clic_derecho_preview(self, e):
        celda = self._celda_en(e.x, e.y)
        if celda:
            self.vars[celda[0]][celda[1]].set(VACIA)
            self.actualizar_preview()

    def _asignar_desde_lista(self, _e):
        sel = self.lista.curselection()
        if not sel:
            return
        if not self.celda_activa:
            # Sin celda activa: usa la primera vacía
            for f in range(FILAS):
                for c in range(COLUMNAS):
                    if self.vars[f][c].get() == VACIA:
                        self.celda_activa = (f, c)
                        break
                if self.celda_activa:
                    break
        if not self.celda_activa:
            return
        f, c = self.celda_activa
        self.vars[f][c].set(self.imagenes[sel[0]])
        self.actualizar_preview()

    def exportar(self):
        ruta = filedialog.asksaveasfilename(
            title="Exportar matriz", initialdir=BASE_DIR,
            initialfile="matriz_3x3.png", defaultextension=".png",
            filetypes=[("PNG", "*.png"), ("JPEG", "*.jpg *.jpeg")])
        if not ruta:
            return
        try:
            img = self._render()
            if Path(ruta).suffix.lower() in (".jpg", ".jpeg"):
                # JPEG no admite transparencia: se aplana sobre el color de fondo
                plano = Image.new("RGB", img.size, self.color_fondo)
                plano.paste(img, mask=img.split()[3])
                plano.save(ruta, quality=95)
            else:
                img.save(ruta)
        except Exception as e:
            messagebox.showerror("Error al exportar", str(e))
            return
        messagebox.showinfo("Exportado",
                            f"Imagen guardada ({img.width}x{img.height} px):\n{ruta}")


if __name__ == "__main__":
    App().mainloop()
