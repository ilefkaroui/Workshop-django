"""Remplit la base avec des données de test (partie III du prosit).

Usage : uv run python manage.py seed

- 5 spécialités, 5 médecins, 5 patients, 10 rendez-vous
- groupe « Secrétaires » (view/add/change sur Appointment, view sur Doctor/Patient/Specialty)
- compte « secretaire1 » (Statut équipe, membre du groupe Secrétaires)

La commande peut être relancée : elle ne crée pas de doublons.
"""

from datetime import date, datetime, time, timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from AccountApp.models import Doctor, Patient, Specialty
from AppointmentApp.models import Appointment

# Mot de passe de TEST du compte secretaire1 (environnement local uniquement)
SECRETAIRE_PASSWORD = "Secretaire#2026"

SPECIALTIES = ["Cardiologie", "Dermatologie", "Pédiatrie", "Neurologie", "Ophtalmologie"]

DOCTORS = [
    # username, prénom, nom, license_number, phone, spécialités
    ("dr.trabelsi", "Sami", "Trabelsi", "MED001", "71111111", ["Cardiologie"]),
    ("dr.benali", "Amira", "Ben Ali", "MED002", "71222222", ["Dermatologie"]),
    ("dr.gharbi", "Karim", "Gharbi", "MED003", "71333333", ["Pédiatrie", "Neurologie"]),
    ("dr.mansour", "Leila", "Mansour", "MED004", "71444444", ["Neurologie"]),
    ("dr.jaziri", "Hichem", "Jaziri", "MED005", "71555555", ["Ophtalmologie", "Cardiologie"]),
]

PATIENTS = [
    # username, prénom, nom, national_id, phone, birth_date
    ("p.saidi", "Yassine", "Saidi", "09876543", "22111111", date(1990, 4, 12)),
    ("p.hamdi", "Mariem", "Hamdi", "08765432", "22222222", date(1985, 9, 3)),
    ("p.kefi", "Omar", "Kefi", "07654321", "22333333", date(2015, 1, 25)),
    ("p.chaabane", "Ines", "Chaabane", "06543210", "22444444", date(1972, 11, 30)),
    ("p.zouari", "Ahmed", "Zouari", "05432109", "22555555", date(2001, 6, 18)),
]


class Command(BaseCommand):
    help = "Crée les données de test, le groupe Secrétaires et le compte secretaire1."

    @transaction.atomic
    def handle(self, *args, **options):
        specialties = self._specialties()
        doctors = self._doctors(specialties)
        patients = self._patients()
        nb = self._appointments(doctors, patients)
        group = self._group()
        self._secretaire(group)

        self.stdout.write(self.style.SUCCESS(
            f"OK : {Specialty.objects.count()} spécialités, {Doctor.objects.count()} médecins, "
            f"{Patient.objects.count()} patients, {Appointment.objects.count()} rendez-vous "
            f"({nb} créés), groupe « {group.name} », compte « secretaire1 »."
        ))

    def _specialties(self):
        return {name: Specialty.objects.get_or_create(name=name)[0] for name in SPECIALTIES}

    def _doctors(self, specialties):
        doctors = []
        for username, first, last, license_number, phone, specs in DOCTORS:
            doctor = Doctor.objects.filter(username=username).first()
            if doctor is None:
                doctor = Doctor(
                    username=username, first_name=first, last_name=last,
                    email=f"{username}@cabinet.tn",
                    license_number=license_number, phone=phone,
                )
                doctor.set_unusable_password()
                doctor.full_clean()  # exécute les validators du modèle
                doctor.save()
            doctor.specialties.set([specialties[s] for s in specs])
            doctors.append(doctor)
        return doctors

    def _patients(self):
        patients = []
        for username, first, last, national_id, phone, birth_date in PATIENTS:
            patient = Patient.objects.filter(username=username).first()
            if patient is None:
                patient = Patient(
                    username=username, first_name=first, last_name=last,
                    email=f"{username}@mail.tn",
                    national_id=national_id, phone=phone, birth_date=birth_date,
                )
                patient.set_unusable_password()
                patient.full_clean()
                patient.save()
            patients.append(patient)
        return patients

    def _appointments(self, doctors, patients):
        # ne recrée pas les rendez-vous si la commande a déjà été lancée
        if Appointment.objects.filter(doctor__in=doctors).exists():
            return 0
        today = timezone.localdate()
        tz = timezone.get_current_timezone()

        def at(days, hour):
            return timezone.make_aware(datetime.combine(today + timedelta(days=days), time(hour, 0)), tz)

        S = Appointment.Status
        # (médecin, patient, jours par rapport à aujourd'hui, heure, motif, statut)
        data = [
            (0, 0, -10, 9, "Douleurs thoraciques", S.CONFIRMED),   # passé (historique)
            (1, 1, -3, 10, "Eczéma", S.CANCELLED),                 # passé
            (2, 2, 0, 23, "Fièvre persistante", S.PENDING),        # aujourd'hui
            (3, 3, 0, 22, "Migraines", S.CONFIRMED),               # aujourd'hui
            (4, 4, 1, 9, "Contrôle de la vue", S.PENDING),
            (0, 1, 2, 11, "Bilan cardiaque", S.PENDING),
            (1, 2, 3, 14, "Acné", S.CONFIRMED),
            (2, 3, 5, 15, "Vertiges", S.PENDING),
            (3, 4, 10, 10, "Suivi neurologique", S.PENDING),
            (4, 0, 20, 16, "Lunettes", S.PENDING),
        ]
        for d, p, days, hour, reason, status in data:
            appt = Appointment(
                doctor=doctors[d], patient=patients[p], appointment_date=at(days, hour),
                reason=reason, status=status,
            )
            if appt.appointment_date > timezone.now():
                appt.full_clean()  # validation complète pour les rendez-vous futurs
            # les rendez-vous passés représentent l'historique : enregistrés sans clean()
            appt.save()
        return len(data)

    def _group(self):
        group, _ = Group.objects.get_or_create(name="Secrétaires")
        codenames = [
            "view_appointment", "add_appointment", "change_appointment",
            "view_doctor", "view_patient", "view_specialty",
        ]
        perms = Permission.objects.filter(
            content_type__app_label__in=["AccountApp", "AppointmentApp"],
            codename__in=codenames,
        )
        group.permissions.set(perms)
        return group

    def _secretaire(self, group):
        User = get_user_model()
        user, created = User.objects.get_or_create(
            username="secretaire1",
            defaults={"first_name": "Sonia", "last_name": "Secrétaire", "email": "secretaire1@cabinet.tn"},
        )
        user.is_staff = True        # « Statut équipe » : accès à l'admin
        user.is_superuser = False   # pas super-utilisateur
        if created:
            user.set_password(SECRETAIRE_PASSWORD)
        user.save()
        user.groups.add(group)
