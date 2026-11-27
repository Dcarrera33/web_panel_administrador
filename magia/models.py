"""Tablas de la base de datos (MySQL).

Cada clase = una tabla. Cada campo (models.XxxField) = una columna.
Después de cambiar algo aquí: python manage.py makemigrations && python manage.py migrate
"""
import io
import os

from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.core.validators import RegexValidator
from django.db import models
from django.utils.text import slugify

HEX_COLOR = RegexValidator(r"^#[0-9a-fA-F]{6}$", "Escribe un color como #1a3a2c.")
MAX_IMAGE_MB = 8


def validate_image_size(f):
    try:
        size = f.size if f else 0
    except OSError:  # la foto guardada ya no está en disco: no impedir guardar el resto
        return
    if size > MAX_IMAGE_MB * 1024 * 1024:
        raise ValidationError(f"La foto pesa demasiado (máximo {MAX_IMAGE_MB} MB).")


def optimize_image(field_file, max_side=1600):
    """Si se acaba de subir una foto: la gira bien, la reduce y la guarda como JPG ligero
    (así las fotos del móvil no ralentizan la web)."""
    from PIL import Image, ImageOps

    if not field_file or getattr(field_file, "_committed", True):
        return
    img = ImageOps.exif_transpose(Image.open(field_file))
    if img.mode in ("RGBA", "LA", "P"):
        img = img.convert("RGBA")
        background = Image.new("RGB", img.size, (255, 255, 255))
        background.paste(img, mask=img.split()[-1])
        img = background
    else:
        img = img.convert("RGB")
    img.thumbnail((max_side, max_side))
    buffer = io.BytesIO()
    img.save(buffer, "JPEG", quality=85, optimize=True)
    base = os.path.splitext(os.path.basename(field_file.name))[0]
    field_file.save(f"{base}.jpg", ContentFile(buffer.getvalue()), save=False)


def process_logo(logo_file, favicon_file):
    """Logo recién subido: lo guarda como PNG (respetando la transparencia) de 512 px como máximo
    y crea a partir de él el icono cuadrado de 180 px para la pestaña del navegador y el móvil."""
    from PIL import Image, ImageOps

    img = ImageOps.exif_transpose(Image.open(logo_file)).convert("RGBA")
    bbox = img.getbbox()  # recorta el margen transparente sobrante
    if bbox:
        img = img.crop(bbox)
    img.thumbnail((512, 512))
    base = os.path.splitext(os.path.basename(logo_file.name))[0] or "logo"
    buffer = io.BytesIO()
    img.save(buffer, "PNG", optimize=True)
    logo_file.save(f"{base}.png", ContentFile(buffer.getvalue()), save=False)

    side = max(img.size)
    square = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    square.paste(img, ((side - img.width) // 2, (side - img.height) // 2))
    square = square.resize((180, 180), Image.LANCZOS)
    buffer = io.BytesIO()
    square.save(buffer, "PNG", optimize=True)
    favicon_file.save(f"{base}-icono.png", ContentFile(buffer.getvalue()), save=False)


# ============================================================================
# TEXTOS Y DATOS DE TODA LA WEB (una sola ficha, se edita desde el panel)
# ============================================================================
class SiteContent(models.Model):
    # --- Logo e icono de la pestaña del navegador ---
    logo = models.ImageField("Logo", upload_to="logo/", blank=True, validators=[validate_image_size],
                             help_text="Sale en la cabecera, a la izquierda del nombre, y también como icono en la pestaña "
                                       "del navegador. Mejor PNG con fondo transparente y más o menos cuadrado. "
                                       "Si lo quitas, vuelve la luna.")
    show_name_with_logo = models.BooleanField("Mostrar el nombre junto al logo", default=True,
                                              help_text="Desmárcalo si tu logo ya lleva el nombre escrito.")
    favicon = models.ImageField(upload_to="logo/", blank=True, editable=False)  # se crea solo a partir del logo

    # --- Cabecera y pie ---
    site_name =models.CharField("Nombre de la web (cabecera)", max_length=80, default="Magia en el bosque")
    tagline = models.CharField("Frase corta (descripción para Google)", max_length=160,
                               default="Cursos de magia con una mirada distinta: cartomagia, magia de cerca y mentalismo.")
    footer_text = models.CharField("Texto del pie de página", max_length=200, blank=True,
                                   default="Cursos de magia · Aprende, practica y sorprende.")

    # --- Inicio (foto a la izquierda, texto a la derecha) ---
    home_photo = models.ImageField("Foto de inicio", upload_to="inicio/", blank=True,
                                   validators=[validate_image_size],
                                   help_text="Se muestra a la izquierda. Mejor vertical o cuadrada (unos 900×1100 px).")
    home_kicker = models.CharField("Frase pequeña de arriba", max_length=60, blank=True, default="Bienvenido al bosque")
    home_title = models.CharField("Título", max_length=120, default="Aprende magia de verdad")
    home_text = models.TextField("Texto de presentación", blank=True,
                                 default="Soy [tu nombre], mago y profesor. Llevo años actuando y enseñando, y creo que la magia "
                                         "se aprende mejor sin prisa, con buenas manos y una buena historia.\n\n"
                                         "Aquí encontrarás mis cursos: desde los primeros trucos hasta rutinas completas para "
                                         "actuar delante de la gente. Cuéntame qué te gustaría aprender y te ayudo a elegir.",
                                 help_text="Línea en blanco = párrafo nuevo. Líneas que empiezan por «- » = lista.")
    home_signature = models.CharField("Firma", max_length=60, blank=True, default="[Tu nombre]")
    home_button_text = models.CharField("Texto del botón", max_length=40, default="Ver los cursos")

    # --- Saber más ---
    about_title = models.CharField("Título de «Saber más»", max_length=100, default="Cómo funcionan los cursos")
    about_intro = models.TextField("Texto de introducción", blank=True,
                                   default="Cada curso está pensado para que aprendas a tu ritmo, con explicaciones claras, "
                                           "práctica guiada y la posibilidad de preguntar todas tus dudas.")

    # --- Velas ---
    candles_enabled = models.BooleanField("Mostrar la sección de velas", default=True,
                                          help_text="Desmárcalo para ocultar «Velas» del menú y de la web sin borrar nada.")
    candles_title = models.CharField("Título de la página de velas", max_length=100, default="Velas hechas a mano")
    candles_intro = models.TextField("Texto de introducción", blank=True,
                                     default="Velas artesanas para acompañar tus rituales, tus lecturas o tu rincón favorito. "
                                             "Escríbeme y te la preparo.")
    candles_promo_title = models.CharField("Título del bloque de promoción", max_length=80, default="En promoción")
    candles_promo_intro = models.CharField("Frase del bloque de promoción", max_length=200, blank=True,
                                           default="Ediciones especiales y ofertas por tiempo limitado.")
    candles_always_title = models.CharField("Título del bloque de todo el año", max_length=80, default="Todo el año")
    candles_always_intro = models.CharField("Frase del bloque de todo el año", max_length=200, blank=True,
                                            default="Nuestras velas de siempre, disponibles en cualquier momento.")
    candles_on_home = models.BooleanField("Mostrar las velas en promoción en Inicio", default=True)
    candles_how_to_buy = models.TextField("Cómo comprar (se ve en cada vela)", blank=True,
                                          default="Escríbeme con la vela que quieres y te confirmo disponibilidad, "
                                                  "forma de pago y envío o recogida.")

    # --- Contacto ---
    contact_intro = models.TextField("Texto de la página de contacto", blank=True,
                                     default="¿Tienes dudas sobre algún curso o quieres saber cuál te conviene? Escríbeme y "
                                             "te respondo lo antes posible.")
    contact_email = models.EmailField("Correo que se muestra en la web", blank=True)
    instagram_handle = models.CharField("Usuario de Instagram (sin @)", max_length=60, blank=True, default="magiaenelbosque")
    instagram_url = models.URLField("Enlace de Instagram", blank=True, default="https://instagram.com/")

    # --- Colores (opcional) ---
    color_dark = models.CharField("Color oscuro (cabecera superior y pie)", max_length=7, default="#08140f", validators=[HEX_COLOR])
    color_primary = models.CharField("Color principal (fondo)", max_length=7, default="#0f2a20", validators=[HEX_COLOR])
    color_accent = models.CharField("Color de detalles (dorado)", max_length=7, default="#e3bd6a", validators=[HEX_COLOR])
    color_magic = models.CharField("Color mágico (violeta)", max_length=7, default="#9b7fe0", validators=[HEX_COLOR])

    # --- Datos legales (se rellenan solos en Aviso legal, Privacidad y Cookies) ---
    legal_owner = models.CharField("Titular (nombre o razón social)", max_length=120, blank=True)
    legal_cif = models.CharField("NIF / CIF", max_length=20, blank=True)
    legal_address = models.CharField("Dirección", max_length=200, blank=True)
    legal_phone = models.CharField("Teléfono", max_length=30, blank=True)
    legal_email = models.EmailField("Correo de contacto para protección de datos", blank=True)
    legal_hosting = models.CharField("Proveedor de hosting", max_length=120, blank=True,
                                     help_text="Ej.: Hetzner Online GmbH (Alemania)")
    legal_retention = models.CharField("Plazo de conservación de los mensajes", max_length=60, default="12 meses")
    legal_updated = models.CharField("Fecha de última actualización de los textos legales", max_length=40, blank=True)

    class Meta:
        verbose_name = "textos y datos de la web"
        verbose_name_plural = "textos y datos de la web"

    def __str__(self):
        return "Textos y datos de la web"

    def save(self, *args, **kwargs):
        self.pk = 1  # solo existe una ficha
        optimize_image(self.home_photo, 1400)
        if not self.logo:
            self.favicon = ""
        elif not getattr(self.logo, "_committed", True):  # logo recién subido
            process_logo(self.logo, self.favicon)
        super().save(*args, **kwargs)

    @classmethod
    def load(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj

    @property
    def instagram_label(self):
        return "@" + self.instagram_handle.lstrip("@") if self.instagram_handle else "Instagram"


# ============================================================================
# CURSOS
# ============================================================================
class Course(models.Model):
    class Level(models.TextChoices):
        ALL = "todos", "Todos los niveles"
        BEGINNER = "principiante", "Principiante"
        MEDIUM = "intermedio", "Intermedio"
        ADVANCED = "avanzado", "Avanzado"

    title = models.CharField("Nombre del curso", max_length=120)
    slug = models.SlugField(max_length=140, unique=True, editable=False)
    summary = models.CharField("Descripción breve", max_length=220,
                               help_text="Se ve en la lista de cursos, antes de entrar en él.")
    description = models.TextField("Descripción completa", blank=True,
                                   help_text="Se ve al entrar en el curso. Línea en blanco = párrafo nuevo. Líneas que empiezan por «- » = lista.")
    level = models.CharField("Nivel", max_length=20, choices=Level.choices, default=Level.ALL)
    duration = models.CharField("Duración", max_length=80, blank=True, help_text="Ej.: 6 sesiones de 90 min")
    modality = models.CharField("Modalidad", max_length=80, blank=True, help_text="Ej.: Online, Presencial en Madrid")
    price_text = models.CharField("Precio", max_length=60, blank=True,
                                  help_text="Ej.: 120 € · Déjalo vacío para mostrar «Consultar precio».")
    image = models.ImageField("Foto del curso", upload_to="cursos/", blank=True, validators=[validate_image_size])
    order = models.PositiveSmallIntegerField("Orden", default=0, help_text="Los más pequeños salen primero.")
    active = models.BooleanField("Visible en la web", default=True)

    class Meta:
        verbose_name = "curso"
        verbose_name_plural = "cursos"
        ordering = ["order", "id"]

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.title)[:100] or "curso"
            slug, n = base, 2
            while Course.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug, n = f"{base}-{n}", n + 1
            self.slug = slug
        optimize_image(self.image, 1400)
        super().save(*args, **kwargs)



class CourseBlock(models.Model):
    """Apartados de un curso (qué aprenderás, temario, requisitos, material...). Tantos como quieras."""

    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="blocks")
    title = models.CharField("Título del apartado", max_length=100, help_text="Ej.: Qué aprenderás")
    text = models.TextField("Texto", help_text="Línea en blanco = párrafo nuevo. Líneas que empiezan por «- » = lista. Puedes mezclar texto y listas.")
    order = models.PositiveSmallIntegerField("Orden", default=0)

    class Meta:
        verbose_name = "apartado del curso"
        verbose_name_plural = "apartados del curso"
        ordering = ["order", "id"]

    def __str__(self):
        return self.title


# ============================================================================
# VELAS (tienda por encargo: el cliente pide la vela por el formulario de contacto)
# ============================================================================
class CandleQuerySet(models.QuerySet):
    def visible(self, today=None):
        """Velas que se ven ahora en la web: las visibles de todo el año y las de promoción
        cuyas fechas incluyen hoy (sin fecha = sin límite)."""
        from django.utils import timezone

        today = today or timezone.localdate()
        in_dates = (models.Q(promo_start__isnull=True) | models.Q(promo_start__lte=today)) & \
                   (models.Q(promo_end__isnull=True) | models.Q(promo_end__gte=today))
        return self.filter(active=True).filter(models.Q(kind=Candle.Kind.ALWAYS) | (models.Q(kind=Candle.Kind.PROMO) & in_dates))


class Candle(models.Model):
    class Kind(models.TextChoices):
        ALWAYS = "siempre", "Todo el año"
        PROMO = "promo", "Promoción"

    name = models.CharField("Nombre de la vela", max_length=120)
    slug = models.SlugField(max_length=140, unique=True, editable=False)
    kind = models.CharField("Tipo", max_length=10, choices=Kind.choices, default=Kind.ALWAYS,
                            help_text="«Todo el año» se ve siempre. «Promoción» sale en su propio bloque, "
                                      "solo entre las fechas que pongas.")
    summary = models.CharField("Descripción breve", max_length=200, help_text="Se ve en la tarjeta de la lista.")
    description = models.TextField("Descripción completa", blank=True,
                                   help_text="Se ve al entrar en la vela. Línea en blanco = párrafo nuevo. Líneas que empiezan por «- » = lista.")
    image = models.ImageField("Foto principal", upload_to="velas/", blank=True, validators=[validate_image_size],
                              help_text="Mejor cuadrada o vertical.")
    scent = models.CharField("Aroma", max_length=80, blank=True, help_text="Ej.: Lavanda y salvia")
    size = models.CharField("Tamaño / peso", max_length=80, blank=True, help_text="Ej.: 180 g · 8 cm")
    burn_time = models.CharField("Duración", max_length=80, blank=True, help_text="Ej.: 40 horas")
    price = models.DecimalField("Precio (€)", max_digits=7, decimal_places=2, null=True, blank=True,
                                help_text="Déjalo vacío para mostrar «Consultar precio».")
    sale_price = models.DecimalField("Precio rebajado (€)", max_digits=7, decimal_places=2, null=True, blank=True,
                                     help_text="Opcional. Si lo pones, el precio normal sale tachado.")
    promo_label = models.CharField("Etiqueta de la promoción", max_length=40, blank=True,
                                   help_text="Ej.: Especial Navidad, Edición limitada, -20 %")
    promo_start = models.DateField("Promoción desde", null=True, blank=True, help_text="Vacío = desde ya.")
    promo_end = models.DateField("Promoción hasta", null=True, blank=True, help_text="Vacío = sin fecha de fin.")
    in_stock = models.BooleanField("Disponible", default=True, help_text="Desmárcalo para mostrarla como «Agotada».")
    order = models.PositiveSmallIntegerField("Orden", default=0, help_text="Las más pequeñas salen primero.")
    active = models.BooleanField("Visible en la web", default=True)

    objects = CandleQuerySet.as_manager()

    class Meta:
        verbose_name = "vela"
        verbose_name_plural = "velas"
        ordering = ["order", "id"]

    def __str__(self):
        return self.name

    def clean(self):
        errors = {}
        if self.sale_price is not None and self.price is None:
            errors["price"] = "Pon el precio normal para poder mostrar la rebaja."
        elif self.sale_price is not None and self.sale_price >= self.price:
            errors["sale_price"] = "El precio rebajado tiene que ser menor que el precio normal."
        if self.promo_start and self.promo_end and self.promo_end < self.promo_start:
            errors["promo_end"] = "La fecha de fin no puede ser anterior a la de inicio."
        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.name)[:100] or "vela"
            slug, n = base, 2
            while Candle.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug, n = f"{base}-{n}", n + 1
            self.slug = slug
        optimize_image(self.image, 1400)
        super().save(*args, **kwargs)

    @property
    def is_promo(self):
        return self.kind == self.Kind.PROMO

    @property
    def final_price(self):
        return self.sale_price if self.sale_price is not None else self.price

    @property
    def discount_percent(self):
        if self.sale_price is None or not self.price:
            return None
        return round((1 - self.sale_price / self.price) * 100)

    def status(self, today=None):
        """Texto para el panel: si la vela se está viendo ahora en la web y por qué no."""
        from django.utils import timezone

        today = today or timezone.localdate()
        if not self.active:
            return "Oculta"
        if self.is_promo:
            if self.promo_start and self.promo_start > today:
                return f"Empieza el {self.promo_start:%d/%m}"
            if self.promo_end and self.promo_end < today:
                return "Promoción terminada"
        return "En la web"


class CandlePhoto(models.Model):
    """Fotos extra de una vela (se ven al entrar en ella)."""

    candle = models.ForeignKey(Candle, on_delete=models.CASCADE, related_name="photos")
    image = models.ImageField("Foto", upload_to="velas/", validators=[validate_image_size])
    order = models.PositiveSmallIntegerField("Orden", default=0)

    class Meta:
        verbose_name = "foto extra"
        verbose_name_plural = "fotos extra"
        ordering = ["order", "id"]

    def __str__(self):
        return f"Foto de {self.candle}"

    def save(self, *args, **kwargs):
        optimize_image(self.image, 1400)
        super().save(*args, **kwargs)


# ============================================================================
# SABER MÁS: carrusel, pasos y preguntas frecuentes
# ============================================================================
class GalleryImage(models.Model):
    image = models.ImageField("Foto", upload_to="carrusel/", validators=[validate_image_size],
                              help_text="Horizontal, mejor 1600×900 px o más grande.")
    caption = models.CharField("Pie de foto (opcional)", max_length=140, blank=True)
    order = models.PositiveSmallIntegerField("Orden", default=0)
    active = models.BooleanField("Visible", default=True)

    class Meta:
        verbose_name = "foto del carrusel"
        verbose_name_plural = "fotos del carrusel"
        ordering = ["order", "id"]

    def __str__(self):
        return self.caption or f"Foto {self.pk}"

    def save(self, *args, **kwargs):
        optimize_image(self.image, 1920)
        super().save(*args, **kwargs)


class Step(models.Model):
    title = models.CharField("Título", max_length=100)
    text = models.TextField("Explicación")
    order = models.PositiveSmallIntegerField("Orden", default=0)
    active = models.BooleanField("Visible", default=True)

    class Meta:
        verbose_name = "paso (cómo funcionan los cursos)"
        verbose_name_plural = "pasos (cómo funcionan los cursos)"
        ordering = ["order", "id"]

    def __str__(self):
        return self.title


class Faq(models.Model):
    question = models.CharField("Pregunta", max_length=200)
    answer = models.TextField("Respuesta")
    order = models.PositiveSmallIntegerField("Orden", default=0)
    active = models.BooleanField("Visible", default=True)

    class Meta:
        verbose_name = "pregunta frecuente"
        verbose_name_plural = "preguntas frecuentes"
        ordering = ["order", "id"]

    def __str__(self):
        return self.question


# ============================================================================
# MENSAJES RECIBIDOS POR EL FORMULARIO DE CONTACTO
# ============================================================================
class Message(models.Model):
    name = models.CharField("Nombre", max_length=100)
    email = models.EmailField("Email")
    course = models.CharField("Pregunta por", max_length=140, blank=True, help_text="Curso o vela elegido en el formulario.")
    message = models.TextField("Mensaje")
    created_at = models.DateTimeField("Recibido", auto_now_add=True)
    is_read = models.BooleanField("Leído", default=False)

    class Meta:
        verbose_name = "mensaje recibido"
        verbose_name_plural = "mensajes recibidos"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.name} · {self.created_at:%d/%m/%Y %H:%M}"
