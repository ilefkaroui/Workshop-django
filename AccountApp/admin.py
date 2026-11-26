from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import Doctor, Patient, Specialty, User


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    pass


@admin.register(Specialty)
class SpecialtyAdmin(admin.ModelAdmin):
    list_display = ("id", "name")
    search_fields = ("name",)


@admin.register(Doctor)
class DoctorAdmin(admin.ModelAdmin):
    list_display = ("username", "first_name", "last_name", "license_number", "phone")
    search_fields = ("username", "first_name", "last_name", "license_number")
    list_filter = ("specialties",)
    filter_horizontal = ("specialties",)
    fields = (
        "username", "password", "first_name", "last_name", "email",
        "license_number", "phone", "specialties",
    )

    def get_readonly_fields(self, request, obj=None):
        # license_number est un identifiant métier : non modifiable après création
        if obj is not None:
            return ("license_number",)
        return ()

    def save_model(self, request, obj, form, change):
        # hacher le mot de passe s'il est saisi en clair
        if "password" in form.changed_data:
            obj.set_password(form.cleaned_data["password"])
        super().save_model(request, obj, form, change)


@admin.register(Patient)
class PatientAdmin(admin.ModelAdmin):
    list_display = ("username", "first_name", "last_name", "national_id", "phone", "birth_date")
    search_fields = ("username", "first_name", "last_name", "national_id")
    fields = (
        "username", "password", "first_name", "last_name", "email",
        "national_id", "phone", "birth_date",
    )

    def get_readonly_fields(self, request, obj=None):
        # national_id est un identifiant métier : non modifiable après création
        if obj is not None:
            return ("national_id",)
        return ()

    def save_model(self, request, obj, form, change):
        if "password" in form.changed_data:
            obj.set_password(form.cleaned_data["password"])
        super().save_model(request, obj, form, change)
