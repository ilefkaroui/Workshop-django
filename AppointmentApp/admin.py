from django.contrib import admin

from .models import Appointment


@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    list_display = ("id", "appointment_date", "doctor", "patient", "status", "duration_minutes")
    list_filter = ("status", "doctor")
    search_fields = ("reason", "doctor__last_name", "patient__last_name")
    date_hierarchy = "appointment_date"
    readonly_fields = ("created_at", "updated_at")
