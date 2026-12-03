from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.test import TestCase
from django.utils import timezone

from AccountApp.models import Doctor, Patient
from .models import Appointment


class AppointmentTests(TestCase):
    def setUp(self):
        self.doctor = Doctor.objects.create(username="doc", license_number="123456", phone="12345678")
        self.patient = Patient.objects.create(
            username="pat", national_id="12345678", phone="87654321",
            birth_date=timezone.localdate() - timedelta(days=10000),
        )

    def test_past_date_refused_on_create(self):
        a = Appointment(doctor=self.doctor, patient=self.patient, reason="x",
                        appointment_date=timezone.now() - timedelta(hours=1))
        with self.assertRaises(ValidationError):
            a.full_clean()

    def test_past_appointment_still_editable(self):
        a = Appointment.objects.create(doctor=self.doctor, patient=self.patient, reason="x",
                                       appointment_date=timezone.now() - timedelta(days=1))
        a.status = Appointment.Status.CONFIRMED
        a.full_clean()  # ne doit pas lever d'erreur

    def test_unique_doctor_date(self):
        d = timezone.now() + timedelta(days=1)
        Appointment.objects.create(doctor=self.doctor, patient=self.patient, reason="x", appointment_date=d)
        with self.assertRaises(IntegrityError):
            Appointment.objects.create(doctor=self.doctor, patient=self.patient, reason="y", appointment_date=d)

    def test_patient_validators(self):
        p = Patient(username="p2", national_id="12AB", phone="123",
                    birth_date=timezone.localdate() + timedelta(days=1))
        with self.assertRaises(ValidationError) as cm:
            p.full_clean()
        for f in ("national_id", "phone", "birth_date"):
            self.assertIn(f, cm.exception.message_dict)

    def test_pk_is_user_pk(self):
        self.assertEqual(self.patient.pk, self.patient.user_ptr_id)


class AdminTests(TestCase):
    def setUp(self):
        from django.contrib.auth import get_user_model
        self.admin = get_user_model().objects.create_superuser("admin", "a@a.tn", "pass")
        self.client.force_login(self.admin)
        self.doctor = Doctor.objects.create(username="doc", last_name="Ben", license_number="123456", phone="12345678")
        self.patient = Patient.objects.create(
            username="pat", last_name="Ali", national_id="12345678", phone="87654321",
            birth_date=timezone.localdate() - timedelta(days=10000),
        )
        self.appt = Appointment.objects.create(
            doctor=self.doctor, patient=self.patient, reason="x",
            appointment_date=timezone.now() + timedelta(days=1),
        )

    def test_admin_pages(self):
        urls = [
            "/admin/AccountApp/specialty/", "/admin/AccountApp/specialty/add/",
            "/admin/AccountApp/doctor/", "/admin/AccountApp/doctor/add/",
            f"/admin/AccountApp/doctor/{self.doctor.pk}/change/",
            "/admin/AccountApp/patient/", "/admin/AccountApp/patient/add/",
            f"/admin/AccountApp/patient/{self.patient.pk}/change/",
            "/admin/AccountApp/user/add/",
            "/admin/AppointmentApp/appointment/",
            "/admin/AppointmentApp/appointment/add/",
            f"/admin/AppointmentApp/appointment/{self.appt.pk}/change/",
            "/admin/AppointmentApp/appointment/?periode=today",
            "/admin/AppointmentApp/appointment/?periode=week",
            "/admin/AppointmentApp/appointment/?periode=upcoming",
            "/admin/AppointmentApp/appointment/?q=12345678",
        ]
        for url in urls:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_bulk_actions(self):
        url = "/admin/AppointmentApp/appointment/"
        self.client.post(url, {"action": "confirm_appointments", "_selected_action": [self.appt.pk]})
        self.appt.refresh_from_db()
        self.assertEqual(self.appt.status, Appointment.Status.CONFIRMED)
        self.client.post(url, {"action": "cancel_appointments", "_selected_action": [self.appt.pk]})
        self.appt.refresh_from_db()
        self.assertEqual(self.appt.status, Appointment.Status.CANCELLED)

    def test_readonly_identifiers(self):
        r = self.client.get(f"/admin/AccountApp/patient/{self.patient.pk}/change/")
        self.assertNotContains(r, 'name="national_id"')
        r = self.client.get(f"/admin/AccountApp/doctor/{self.doctor.pk}/change/")
        self.assertNotContains(r, 'name="license_number"')


class SeedAndPermissionsTests(TestCase):
    def test_seed_and_secretaire_permissions(self):
        from django.contrib.auth import get_user_model
        from django.core.management import call_command
        from AccountApp.models import Specialty

        call_command("seed", stdout=open("nul" if __import__("os").name == "nt" else "/dev/null", "w"))
        call_command("seed", stdout=open("nul" if __import__("os").name == "nt" else "/dev/null", "w"))  # pas de doublons
        self.assertEqual(Specialty.objects.count(), 5)
        self.assertEqual(Doctor.objects.count(), 5)
        self.assertEqual(Patient.objects.count(), 5)
        self.assertEqual(Appointment.objects.count(), 10)

        sec = get_user_model().objects.get(username="secretaire1")
        self.assertTrue(sec.is_staff)
        self.assertFalse(sec.is_superuser)
        self.assertTrue(sec.has_perm("AppointmentApp.change_appointment"))
        self.assertTrue(sec.has_perm("AccountApp.view_patient"))
        self.assertFalse(sec.has_perm("AppointmentApp.delete_appointment"))
        self.assertFalse(sec.has_perm("AccountApp.change_patient"))

        self.client.force_login(sec)
        self.assertEqual(self.client.get("/admin/AppointmentApp/appointment/add/").status_code, 200)
        self.assertEqual(self.client.get("/admin/AccountApp/patient/add/").status_code, 403)
        appt = Appointment.objects.first()
        self.assertEqual(self.client.get(f"/admin/AppointmentApp/appointment/{appt.pk}/delete/").status_code, 403)
