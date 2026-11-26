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
