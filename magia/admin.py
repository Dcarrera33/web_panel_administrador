"""Panel de administración (http://tudominio/gestion/).

Desde aquí el dueño cambia TODO el contenido de la web sin tocar código: los textos y la foto de
inicio, los cursos (con sus apartados), las velas (de todo el año y de promoción), el carrusel de «Saber más», los pasos y las preguntas
frecuentes, y lee los mensajes que llegan por el formulario de contacto.
"""
from django import forms
from django.contrib import admin, messages
from django.db import models
from django.http import HttpResponseRedirect
from django.urls import reverse
from django.utils.html import format_html

from .models import Candle, CandlePhoto, Course, CourseBlock, Faq, GalleryImage, Message, SiteContent, Step

admin.site.site_header = "Magia en el bosque · Panel de gestión"
admin.site.site_title = "Panel de gestión"
admin.site.index_title = "Gestión de la web"


def _thumb(image):
    if not image:
        return "—"
    return format_html('<img class="thumb" src="{}" alt="">', image.url)


# ==========================================================================
# TEXTOS Y DATOS DE LA WEB (una sola ficha)
# ==========================================================================
class ColorInput(forms.TextInput):
    input_type = "color"


class SiteContentForm(forms.ModelForm):
    class Meta:
        model = SiteContent
        fields = "__all__"
        widgets = {f: ColorInput(attrs={"class": "color-pick"})
                   for f in ("color_dark", "color_primary", "color_accent", "color_magic")}


@admin.register(SiteContent)
class SiteContentAdmin(admin.ModelAdmin):
    form = SiteContentForm
    readonly_fields = ("logo_preview",)
    fieldsets = (
        ("Logo e icono de la pestaña del navegador", {"fields": ("logo", "show_name_with_logo", "logo_preview")}),
        ("Inicio: foto a la izquierda, texto a la derecha", {
            "fields": ("home_photo", "home_kicker", "home_title", "home_text", "home_signature", "home_button_text")}),
        ("Cabecera y pie de página", {"fields": ("site_name", "tagline", "footer_text")}),
        ("Saber más", {"fields": ("about_title", "about_intro")}),
        ("Velas", {"fields": ("candles_enabled", "candles_title", "candles_intro", "candles_promo_title", "candles_promo_intro",
                              "candles_always_title", "candles_always_intro", "candles_on_home", "candles_how_to_buy")}),
        ("Contacto e Instagram", {"fields": ("contact_intro", "contact_email", "instagram_handle", "instagram_url")}),
        ("Colores (opcional)", {"classes": ("collapse",),
                                "fields": ("color_dark", "color_primary", "color_accent", "color_magic")}),
        ("Datos legales (aviso legal, privacidad y cookies)", {"classes": ("collapse",), "fields": (
            "legal_owner", "legal_cif", "legal_address", "legal_phone", "legal_email", "legal_hosting",
            "legal_retention", "legal_updated")}),
    )

    def has_add_permission(self, request):
        return False  # solo existe una ficha

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.display(description="Cómo se ve")
    def logo_preview(self, obj):
        from django.templatetags.static import static
        logo = obj.logo.url if obj and obj.logo else static("magia/img/moon.svg")
        icon = obj.favicon.url if obj and obj.favicon else static("magia/img/favicon.svg")
        name = format_html('<span class="logo-preview__name">{}</span>', obj.site_name) if obj.show_name_with_logo or not obj.logo else ""
        return format_html(
            '<div class="logo-preview">'
            '<div class="logo-preview__header"><img src="{}" alt="">{}</div>'
            '<div class="logo-preview__tab"><img src="{}" alt=""><span>{}</span></div>'
            '<p class="logo-preview__note">{}</p></div>',
            logo, name, icon, obj.site_name,
            "Arriba, la cabecera de la web; abajo, la pestaña del navegador. "
            + ("Ahora se usa la luna: sube tu logo y guarda." if not obj.logo else "Para volver a la luna, marca «Limpiar» y guarda."))

    def changelist_view(self, request, extra_context=None):
        # No hay lista: se entra directamente a editar la única ficha
        SiteContent.load()
        return HttpResponseRedirect(reverse("admin:magia_sitecontent_change", args=[1]))

    def response_change(self, request, obj):
        if "_save" in request.POST:
            self.message_user(request, "Cambios guardados. Ya se ven en la web.", messages.SUCCESS)
            return HttpResponseRedirect(reverse("admin:index"))
        return super().response_change(request, obj)


# ==========================================================================
# CURSOS
# ==========================================================================
class CourseBlockInline(admin.StackedInline):
    model = CourseBlock
    extra = 1
    fields = ("title", "text", "order")
    classes = ("block-inline",)


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ("photo", "title", "level", "price_text", "active", "order")
    list_display_links = ("photo", "title")
    list_editable = ("price_text", "active", "order")
    list_filter = ("active", "level")
    search_fields = ("title", "summary")
    inlines = [CourseBlockInline]
    actions = ["hide", "show"]
    fieldsets = (
        ("Lo que se ve en la lista de cursos", {"fields": ("title", "summary", "image")}),
        ("Al entrar en el curso", {"fields": ("description", "level", "duration", "modality", "price_text"),
                                   "description": "Debajo puedes añadir apartados: qué aprenderás, temario, requisitos..."}),
        ("Visibilidad", {"fields": ("active", "order")}),
    )

    @admin.display(description="Foto")
    def photo(self, obj):
        return _thumb(obj.image)

    @admin.action(description="Ocultar de la web")
    def hide(self, request, queryset):
        n = queryset.update(active=False)
        self.message_user(request, f"{n} curso(s) ocultados de la web.", messages.SUCCESS)

    @admin.action(description="Volver a mostrar en la web")
    def show(self, request, queryset):
        n = queryset.update(active=True)
        self.message_user(request, f"{n} curso(s) visibles de nuevo.", messages.SUCCESS)


# ==========================================================================
# VELAS
# ==========================================================================
class CandlePhotoInline(admin.TabularInline):
    model = CandlePhoto
    extra = 1
    fields = ("preview", "image", "order")
    readonly_fields = ("preview",)

    @admin.display(description="")
    def preview(self, obj):
        return _thumb(obj.image) if obj.pk else ""


class CandleStatusFilter(admin.SimpleListFilter):
    title = "situación"
    parameter_name = "situacion"

    def lookups(self, request, model_admin):
        return [("web", "Se ven ahora en la web"), ("fuera", "No se ven ahora"), ("oferta", "Con precio rebajado"),
                ("agotada", "Agotadas")]

    def queryset(self, request, queryset):
        if self.value() == "web":
            return queryset.filter(pk__in=Candle.objects.visible())
        if self.value() == "fuera":
            return queryset.exclude(pk__in=Candle.objects.visible())
        if self.value() == "oferta":
            return queryset.filter(sale_price__isnull=False)
        if self.value() == "agotada":
            return queryset.filter(in_stock=False)
        return queryset


@admin.register(Candle)
class CandleAdmin(admin.ModelAdmin):
    list_display = ("photo", "name", "kind", "price", "sale_price", "in_stock", "web_status", "active", "order")
    list_display_links = ("photo", "name")
    list_editable = ("kind", "price", "sale_price", "in_stock", "active", "order")
    list_filter = (CandleStatusFilter, "kind", "active", "in_stock")
    search_fields = ("name", "summary", "scent", "promo_label")
    inlines = [CandlePhotoInline]
    # Los precios se escriben con coma, como en España (12,50)
    formfield_overrides = {models.DecimalField: {"localize": True}}
    actions = ["to_promo", "to_always", "remove_sale", "sold_out", "back_in_stock", "hide", "show"]
    fieldsets = (
        ("Lo que se ve en la lista de velas", {"fields": ("name", "kind", "summary", "image")}),
        ("Precio", {"fields": ("price", "sale_price")}),
        ("Promoción", {"fields": ("promo_label", "promo_start", "promo_end"),
                       "description": "Solo para las velas de tipo «Promoción». Fuera de estas fechas la vela no se ve en la web "
                                      "(no se borra: puedes cambiar las fechas y reutilizarla el año que viene)."}),
        ("Al entrar en la vela", {"fields": ("description", "scent", "size", "burn_time"),
                                  "description": "Debajo puedes añadir más fotos."}),
        ("Disponibilidad y visibilidad", {"fields": ("in_stock", "active", "order")}),
    )

    @admin.display(description="Foto")
    def photo(self, obj):
        return _thumb(obj.image)

    @admin.display(description="En la web")
    def web_status(self, obj):
        text = obj.status()
        css = "status-ok" if text == "En la web" else "status-off"
        return format_html('<span class="{}">{}</span>', css, text)

    def _done(self, request, n, text):
        self.message_user(request, f"{n} vela(s) {text}.", messages.SUCCESS)

    @admin.action(description="Pasar a «Promoción»")
    def to_promo(self, request, queryset):
        self._done(request, queryset.update(kind=Candle.Kind.PROMO), "pasadas a promoción")

    @admin.action(description="Pasar a «Todo el año»")
    def to_always(self, request, queryset):
        self._done(request, queryset.update(kind=Candle.Kind.ALWAYS), "pasadas a todo el año")

    @admin.action(description="Quitar el precio rebajado")
    def remove_sale(self, request, queryset):
        self._done(request, queryset.update(sale_price=None), "sin rebaja")

    @admin.action(description="Marcar como agotadas")
    def sold_out(self, request, queryset):
        self._done(request, queryset.update(in_stock=False), "marcadas como agotadas")

    @admin.action(description="Marcar como disponibles")
    def back_in_stock(self, request, queryset):
        self._done(request, queryset.update(in_stock=True), "disponibles de nuevo")

    @admin.action(description="Ocultar de la web")
    def hide(self, request, queryset):
        self._done(request, queryset.update(active=False), "ocultadas de la web")

    @admin.action(description="Volver a mostrar en la web")
    def show(self, request, queryset):
        self._done(request, queryset.update(active=True), "visibles de nuevo")


# ==========================================================================
# SABER MÁS
# ==========================================================================
@admin.register(GalleryImage)
class GalleryImageAdmin(admin.ModelAdmin):
    list_display = ("photo", "caption", "active", "order")
    list_display_links = ("photo", "caption")
    list_editable = ("active", "order")

    @admin.display(description="Foto")
    def photo(self, obj):
        return _thumb(obj.image)


@admin.register(Step)
class StepAdmin(admin.ModelAdmin):
    list_display = ("title", "short_text", "active", "order")
    list_editable = ("active", "order")

    @admin.display(description="Explicación")
    def short_text(self, obj):
        return (obj.text[:70] + "…") if len(obj.text) > 70 else obj.text


@admin.register(Faq)
class FaqAdmin(admin.ModelAdmin):
    list_display = ("question", "active", "order")
    list_editable = ("active", "order")


# ==========================================================================
# MENSAJES DEL FORMULARIO DE CONTACTO
# ==========================================================================
@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ("state", "name", "email", "course", "short_message", "created_at")
    list_display_links = ("name",)
    list_filter = ("is_read",)
    search_fields = ("name", "email", "message", "course")
    actions = ["mark_read", "mark_unread"]
    fields = ("name", "email", "course", "message", "created_at", "is_read")
    readonly_fields = ("name", "email", "course", "message", "created_at")

    def has_add_permission(self, request):
        return False  # los mensajes solo llegan por la web

    @admin.display(description="")
    def state(self, obj):
        if obj.is_read:
            return ""
        return format_html('<span class="new-badge">NUEVO</span>')

    @admin.display(description="Mensaje")
    def short_message(self, obj):
        return (obj.message[:60] + "…") if len(obj.message) > 60 else obj.message

    def change_view(self, request, object_id, form_url="", extra_context=None):
        # Al abrir un mensaje por primera vez se marca como leído
        if request.method == "GET":
            Message.objects.filter(pk=object_id, is_read=False).update(is_read=True)
        return super().change_view(request, object_id, form_url, extra_context)

    @admin.action(description="Marcar como leídos")
    def mark_read(self, request, queryset):
        queryset.update(is_read=True)

    @admin.action(description="Marcar como no leídos")
    def mark_unread(self, request, queryset):
        queryset.update(is_read=False)
