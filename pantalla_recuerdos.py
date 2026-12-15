"""Pestaña «Recuerdos»: carrusel con las fotos de hoy (hasta 10), con aire Minion.

- Las fotos del día se eligen en recuerdos.del_dia (al azar, fijas durante el día; las favoritas
  que cumplen años hoy salen las primeras con «hace N años»).
- Carrusel en anillo: la foto del centro grande y las de los lados más pequeñas, inclinadas y
  más tenues. Se pasa deslizando, con las flechas o tocando una foto de un lado.
- Marcos grises como las gafas de un Minion, sobre amarillo.
"""
import asyncio

import flet as ft

import google_calendar as gc
import recuerdos

MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]
AMARILLO = "#FFD83B"
GAFA = "#C9CED3"          # gris de la montura de las gafas
AZUL = "#1E5AA8"          # peto
RELACION = 1.25           # alto / ancho de cada tarjeta


def _fecha_texto(d):
    return f"{d.day} {MESES[d.month - 1]} {d.year}"


class PantallaRecuerdos:
    def __init__(self, page, color_titulo="white"):
        self.page = page
        self.color = color_titulo
        self.fotos = []
        self.dia = []                 # fotos de hoy
        self.actual = 0
        self.estado = "inicial"       # inicial | cargando | listo | error | sin_config
        self.mensaje = ""
        self._cargando = False
        self._arrastre = 0.0
        self.tarjetas = []            # un contenedor por foto
        self.imagenes = []
        self.control = ft.Container(expand=True, padding=ft.Padding.symmetric(horizontal=12))
        self.pintar()

    # ---------- datos ----------
    async def cargar(self, forzar=False):
        if self._cargando or (self.estado == "listo" and not forzar):
            return
        if not recuerdos.configurado():
            self.estado = "sin_config"
            self.pintar()
            self.page.update()
            return
        self._cargando = True
        self.estado = "cargando"
        self.pintar()
        self.page.update()
        try:
            self.fotos = await recuerdos.listar()
            self.dia = recuerdos.del_dia(self.fotos)
            self.actual = 0
            self.estado = "listo"
        except Exception as e:
            self.estado, self.mensaje = "error", str(e)
        self._cargando = False
        self.pintar()
        self.page.update()
        if self.estado == "listo":
            await self._cargar_imagenes()

    async def _cargar_imagenes(self):
        corte = asyncio.Semaphore(3)

        async def una(i):
            async with corte:
                try:
                    self.imagenes[i].src = await recuerdos.foto(self.dia[i]["id"], "medio")
                    self.imagenes[i].visible = True
                    self.page.update()
                except Exception:
                    pass

        await asyncio.gather(*(una(i) for i in range(len(self.dia))))

    # ---------- dibujo ----------
    def _titulo(self):
        return ft.Row([
            ft.Text("Nuestros recuerdos", size=26, weight=ft.FontWeight.BOLD, color=self.color,
                    expand=True),
            ft.IconButton(ft.Icons.REFRESH, icon_color=self.color, tooltip="Actualizar",
                          on_click=lambda e: self.page.run_task(self.cargar, True)),
        ], vertical_alignment=ft.CrossAxisAlignment.CENTER)

    def _aviso(self, texto, icono=ft.Icons.PHOTO_LIBRARY):
        return ft.Container(
            ft.Column([ft.Icon(icono, size=48, color=self.color),
                       ft.Text(texto, size=15, color=self.color, text_align=ft.TextAlign.CENTER)],
                      horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=10),
            padding=30, alignment=ft.Alignment.CENTER, expand=True)

    def pintar(self):
        if self.estado == "sin_config":
            cuerpo = self._aviso("Falta conectar Google (GOOGLE_SCRIPT_URL y clave) para ver los recuerdos.")
        elif self.estado in ("inicial", "cargando"):
            cuerpo = ft.Container(ft.ProgressRing(), alignment=ft.Alignment.CENTER, expand=True)
        elif self.estado == "error":
            cuerpo = self._aviso(f"No pude cargar los recuerdos.\n{self.mensaje}", ft.Icons.ERROR_OUTLINE)
        elif not self.dia:
            cuerpo = self._aviso("Aún no hay recuerdos. Pronto irán apareciendo. 💛")
        else:
            cuerpo = self._carrusel()
        self.control.content = ft.Column([ft.Container(height=14), self._titulo(), cuerpo],
                                         expand=True, spacing=6)

    # --- carrusel ---
    def _medidas(self):
        ancho = max(280, min((self.page.width or 400) - 24, 700))
        tarj = int(min(ancho * 0.58, ((self.page.height or 760) - 330) / RELACION, 300))
        return ancho, tarj, int(tarj * RELACION)

    def _carrusel(self):
        n = len(self.dia)
        ancho, tw, th = self._medidas()
        self.ancho, self.tw, self.th = ancho, tw, th
        self.tarjetas, self.imagenes = [], []
        for i, foto in enumerate(self.dia):
            img = ft.Image(src=b"", fit=ft.BoxFit.COVER, visible=False, width=tw - 14,
                           height=th - 14, border_radius=18)
            self.imagenes.append(img)
            interior = ft.Container(
                ft.Stack([ft.Container(ft.Icon(ft.Icons.IMAGE, color="#88FFFFFF", size=40),
                                       alignment=ft.Alignment.CENTER, width=tw - 14, height=th - 14),
                          img]),
                width=tw - 14, height=th - 14, border_radius=18, bgcolor=AZUL,
                clip_behavior=ft.ClipBehavior.ANTI_ALIAS)
            adorno = []
            if foto.get("anios"):          # favorita que cumple años hoy
                adorno.append(ft.Container(
                    ft.Row([ft.Icon(ft.Icons.STAR, size=14, color="#7A5A00"),
                            ft.Text(f"Hace {foto['anios']} " + ("año" if foto["anios"] == 1 else "años"),
                                    size=12, weight=ft.FontWeight.BOLD, color="#7A5A00")],
                           spacing=3, tight=True),
                    bgcolor=AMARILLO, border_radius=12, padding=ft.Padding.symmetric(horizontal=6, vertical=3),
                    top=12, left=12))
            marco = ft.Container(
                ft.Stack([interior, *adorno]),
                width=tw, height=th, padding=7, bgcolor=GAFA, border_radius=26,
                border=ft.Border.all(2, "#9AA1A8"),
                shadow=ft.BoxShadow(blur_radius=14, color="#66000000", offset=ft.Offset(0, 6)),
                left=0, top=0,
                animate_position=ft.Animation(420, ft.AnimationCurve.EASE_OUT_CUBIC),
                animate_scale=ft.Animation(420, ft.AnimationCurve.EASE_OUT_CUBIC),
                animate_rotation=ft.Animation(420, ft.AnimationCurve.EASE_OUT_CUBIC),
                animate_opacity=ft.Animation(420, ft.AnimationCurve.EASE_OUT),
                on_click=lambda e, i=i: self._tocar(i),
            )
            self.tarjetas.append(marco)

        self.pila = ft.Stack(width=ancho, height=th + 30)
        self.puntos = ft.Row(alignment=ft.MainAxisAlignment.CENTER, spacing=6)
        self.fecha_txt = ft.Text("", size=13, weight=ft.FontWeight.W_600, color=AMARILLO)
        self.pie_txt = ft.Text("", size=17, color=self.color, text_align=ft.TextAlign.CENTER,
                               max_lines=3, overflow=ft.TextOverflow.ELLIPSIS)
        self._colocar(animar=False)

        detector = ft.GestureDetector(
            self.pila, on_horizontal_drag_update=self._arrastrando,
            on_horizontal_drag_end=self._soltar)
        flechas = ft.Row([
            ft.IconButton(ft.Icons.CHEVRON_LEFT, icon_color=AMARILLO, icon_size=34,
                          on_click=lambda e: self.ir(-1)),
            ft.Container(expand=True),
            ft.IconButton(ft.Icons.CHEVRON_RIGHT, icon_color=AMARILLO, icon_size=34,
                          on_click=lambda e: self.ir(1)),
        ]) if n > 1 else ft.Container(height=0)
        return ft.Container(
            ft.Column([
                ft.Text("Recuerdos de hoy", size=15, color=self.color),
                ft.Container(ft.Stack([detector]), width=ancho, height=th + 30,
                             alignment=ft.Alignment.CENTER),
                self.puntos,
                self.fecha_txt, self.pie_txt,
                flechas,
            ], horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=8,
                scroll=ft.ScrollMode.AUTO),
            expand=True, alignment=ft.Alignment.TOP_CENTER,
            bgcolor="#22FFD83B", border_radius=24, padding=ft.Padding.symmetric(horizontal=10, vertical=8),
            border=ft.Border.all(1, "#55FFD83B"))

    def _desfase(self, i):
        """Posición de la foto i respecto a la del centro (anillo: se da la vuelta)."""
        n = len(self.dia)
        return ((i - self.actual + n // 2) % n) - n // 2 if n > 1 else 0

    def _colocar(self, animar=True):
        n = len(self.dia)
        centro_x = (self.ancho - self.tw) / 2
        orden = []
        for i, t in enumerate(self.tarjetas):
            o = self._desfase(i)
            a = abs(o)
            t.left = centro_x + o * self.tw * 0.5
            t.top = 26 - min(a, 3) * 9 if a else 28
            t.scale = max(0.55, 1 - 0.17 * a)
            t.rotate = ft.Rotate(angle=o * 0.13)
            t.opacity = 1 if a == 0 else (0.88 if a == 1 else (0.6 if a == 2 else 0))
            orden.append((a, t))
        orden.sort(key=lambda x: -x[0])          # los lejanos detrás, el del centro delante
        self.pila.controls = [t for _, t in orden]
        # puntos, fecha y pie de la foto central
        foto = self.dia[self.actual]
        self.puntos.controls = [ft.Container(width=18 if i == self.actual else 7, height=7,
                                             border_radius=4,
                                             bgcolor=AMARILLO if i == self.actual else "#66FFFFFF",
                                             animate=ft.Animation(250, ft.AnimationCurve.EASE_OUT))
                                for i in range(n)] if n > 1 else []
        self.fecha_txt.value = _fecha_texto(foto["fecha"])
        self.pie_txt.value = foto["pie"] or ""
        if animar:
            self.page.update()

    # --- interacción ---
    def ir(self, paso):
        if len(self.dia) > 1:
            self.actual = (self.actual + paso) % len(self.dia)
            self._colocar()

    def _arrastrando(self, e):
        self._arrastre += e.primary_delta or 0

    def _soltar(self, e):
        v = getattr(e, "primary_velocity", 0) or 0
        if self._arrastre < -40 or v < -400:
            self.ir(1)
        elif self._arrastre > 40 or v > 400:
            self.ir(-1)
        self._arrastre = 0.0

    def _tocar(self, i):
        o = self._desfase(i)
        if o == 0:
            self.page.run_task(self.abrir, self.dia[i])
        elif abs(o) <= 2:
            self.actual = i
            self._colocar()

    # ---------- foto grande ----------
    async def abrir(self, foto):
        grande = ft.Image(src=b"", fit=ft.BoxFit.CONTAIN, visible=False, border_radius=12,
                          height=min(340, int((self.page.height or 700) * 0.42)))
        espera = ft.ProgressRing()
        zona = ft.Stack([ft.Container(espera, alignment=ft.Alignment.CENTER), grande])
        pie = ft.Text(foto["pie"] or "", size=15, text_align=ft.TextAlign.CENTER)
        dialogo = ft.AlertDialog(
            title=ft.Text(_fecha_texto(foto["fecha"]), size=16),
            content=ft.Container(ft.Column([ft.Container(zona, height=grande.height), pie],
                                           tight=True, spacing=10,
                                           horizontal_alignment=ft.CrossAxisAlignment.CENTER),
                                 width=420),
            actions=[ft.TextButton("Cerrar", on_click=lambda e: self.page.pop_dialog())],
        )
        self.page.show_dialog(dialogo)
        try:
            grande.src = await recuerdos.foto(foto["id"], "grande")
            grande.visible, espera.visible = True, False
        except gc.ErrorCalendario as e:
            espera.visible = False
            pie.value = f"No pude abrir la foto: {e}"
        self.page.update()
