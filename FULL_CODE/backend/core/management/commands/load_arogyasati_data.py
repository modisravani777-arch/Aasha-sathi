import csv
import uuid
from datetime import date, time
from pathlib import Path

from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import make_password
from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models import Count, Q

from core.models import (
    AnmWorker,
    Asha,
    DangerEscalation,
    DoctorProfile,
    FacilityAffiliation,
    FacilityAshaAssignment,
    FacilityIdentifier,
    FacilityProfile,
    FacilitySchedule,
    FacilityVillage,
    MedicalCamp,
    Member,
    WorkerAvailability,
)


class Command(BaseCommand):
    help = "Idempotently load Arogyasati PHC, Sub-Centre, Village, ANM, ASHA, Escalation, and Camp data into Neon."

    def add_arguments(self, parser):
        parser.add_argument(
            "--dataset-dir",
            default="/Users/sravani/Arogyasati/Arogyasathi/dataset",
            help="Path to the Arogyasati CSV dataset directory.",
        )

    def _read_csv(self, path: Path) -> list[dict[str, str]]:
        if not path.exists():
            return []
        with path.open("r", encoding="utf-8", newline="") as handle:
            return list(csv.DictReader(handle))

    @transaction.atomic
    def handle(self, *args, **options):
        dataset_dir = Path(options["dataset_dir"])
        if not dataset_dir.is_dir():
            self.stderr.write(self.style.ERROR(f"Dataset directory not found: {dataset_dir}"))
            return

        phc_rows = self._read_csv(dataset_dir / "01_phcs.csv")
        sc_rows = self._read_csv(dataset_dir / "02_sub_centres.csv")
        village_rows = self._read_csv(dataset_dir / "03_villages.csv")
        anm_rows = self._read_csv(dataset_dir / "04_anms.csv")
        asha_rows = self._read_csv(dataset_dir / "ashas.csv")
        escalation_rows = self._read_csv(dataset_dir / "09_danger_escalations.csv")

        user_model = get_user_model()
        hashed_pw = make_password("Arogya@123")
        existing_users = {u.username: u for u in user_model.objects.all()}

        def ensure_user(email: str):
            if email in existing_users:
                return existing_users[email]
            u = user_model.objects.create(username=email, email=email, password=hashed_pw, is_active=True)
            existing_users[email] = u
            return u

        self.stdout.write("1/6 Loading PHCs & Doctors...")
        phc_map: dict[str, FacilityProfile] = {}
        doctor_map: dict[str, DoctorProfile] = {}
        existing_facs = {f.facility_code: f for f in FacilityProfile.objects.all()}
        used_account_ids = {f.account_id for f in existing_facs.values() if f.account_id}

        for row in phc_rows:
            phc_id = row["phc_id"].strip()
            slug = row["phc_name"].lower().replace("phc ", "").replace(" ", "")
            account = ensure_user(f"phc.{slug}@arogyasathi.test")
            defaults = {
                "name": row["phc_name"].strip(),
                "facility_type": "PHC",
                "mandal": row.get("mandal", "").strip(),
                "block": row.get("mandal", "").strip(),
                "district": row.get("district", "Visakhapatnam").strip(),
                "state": row.get("state", "Andhra Pradesh").strip(),
                "latitude": float(row["latitude"]) if row.get("latitude") else None,
                "longitude": float(row["longitude"]) if row.get("longitude") else None,
                "referral_chc": row.get("referral_chc", "").strip(),
                "assigned_doctor": row.get("medical_officer", "").strip(),
                "contact_phone": row.get("mo_phone", "").strip(),
                "contact_email": account.email,
                "location": f"{row.get('mandal', '').strip()}, {row.get('district', '').strip()}",
                "is_active": True,
            }
            if phc_id in existing_facs:
                phc = existing_facs[phc_id]
                for k, v in defaults.items():
                    setattr(phc, k, v)
                if phc.account_id is None and account.id not in used_account_ids:
                    phc.account = account
                    used_account_ids.add(account.id)
                phc.save()
            else:
                if account.id not in used_account_ids:
                    defaults["account"] = account
                    used_account_ids.add(account.id)
                phc = FacilityProfile.objects.create(facility_code=phc_id, **defaults)
                existing_facs[phc_id] = phc

            FacilityIdentifier.objects.get_or_create(facility=phc, defaults={"identification_number": phc_id})
            doc, _ = DoctorProfile.objects.update_or_create(
                doctor_code=f"DOC-{phc_id}",
                defaults={
                    "full_name": row.get("medical_officer", "").strip(),
                    "qualification": "MBBS",
                    "specialization": "Medical Officer",
                    "phone": row.get("mo_phone", "").strip(),
                    "email": account.email,
                    "facility": phc,
                    "availability_status": "AVAILABLE",
                    "is_active": True,
                },
            )
            phc_map[phc_id] = phc
            doctor_map[phc_id] = doc

        self.stdout.write("2/6 Loading Sub-Centres & Affiliations...")
        sc_map: dict[str, FacilityProfile] = {}
        for row in sc_rows:
            sc_id = row["sc_id"].strip()
            parent_phc = phc_map.get(row["phc_id"].strip())
            sc_email = f"{sc_id.lower().replace('-', '')}@arogyasathi.test"
            account = ensure_user(sc_email)
            defaults = {
                "name": row["sc_name"].strip(),
                "facility_type": "SUBCENTRE",
                "parent_phc": parent_phc,
                "host_village": row.get("host_village", "").strip(),
                "mandal": parent_phc.mandal if parent_phc else "",
                "block": parent_phc.block if parent_phc else "",
                "district": parent_phc.district if parent_phc else "Visakhapatnam",
                "state": parent_phc.state if parent_phc else "Andhra Pradesh",
                "latitude": float(row["latitude"]) if row.get("latitude") else None,
                "longitude": float(row["longitude"]) if row.get("longitude") else None,
                "distance_to_phc_km": float(row.get("distance_to_phc_km") or 0),
                "assigned_doctor": parent_phc.assigned_doctor if parent_phc else "",
                "contact_email": sc_email,
                "location": row.get("host_village", "").strip(),
                "is_active": True,
            }
            if sc_id in existing_facs:
                sc = existing_facs[sc_id]
                for k, v in defaults.items():
                    setattr(sc, k, v)
                if sc.account_id is None and account.id not in used_account_ids:
                    sc.account = account
                    used_account_ids.add(account.id)
                sc.save()
            else:
                if account.id not in used_account_ids:
                    defaults["account"] = account
                    used_account_ids.add(account.id)
                sc = FacilityProfile.objects.create(facility_code=sc_id, **defaults)
                existing_facs[sc_id] = sc

            FacilityIdentifier.objects.get_or_create(facility=sc, defaults={"identification_number": sc_id})
            if parent_phc:
                FacilityAffiliation.objects.update_or_create(
                    subcentre=sc,
                    defaults={"phc": parent_phc, "status": "APPROVED"},
                )
            sc_map[sc_id] = sc

        self.stdout.write("3/6 Loading ANM Workers...")
        anm_map: dict[str, AnmWorker] = {}
        existing_anms = set(AnmWorker.objects.values_list("anm_id", flat=True))
        to_create_anms = []
        for row in anm_rows:
            anm_id = row["anm_id"].strip()
            sc = sc_map.get(row["sc_id"].strip())
            phc = phc_map.get(row["phc_id"].strip())
            if anm_id not in existing_anms:
                to_create_anms.append(
                    AnmWorker(
                        anm_id=anm_id,
                        full_name=row["anm_name"].strip(),
                        phone=row.get("phone", "").strip(),
                        qualification=row.get("qualification", "GNM").strip(),
                        joined_year=int(row["joined_year"]) if row.get("joined_year") else None,
                        employment_type=row.get("employment", "State-regular").strip(),
                        facility=sc,
                        phc=phc,
                        villages_covered=row.get("villages_covered", "").strip(),
                        village_ids_covered=row.get("village_ids_covered", "").strip(),
                        asha_ids_supervised=row.get("asha_ids_supervised", "").strip(),
                        households_covered=int(row.get("households_covered") or 0),
                        population_covered=int(row.get("population_covered") or 0),
                        availability_status="ON_LEAVE" if anm_id == "ANM-012" else "AVAILABLE",
                        is_active=True,
                    )
                )
        if to_create_anms:
            AnmWorker.objects.bulk_create(to_create_anms, ignore_conflicts=True)
        for a in AnmWorker.objects.all():
            anm_map[a.anm_id] = a

        self.stdout.write("4/6 Syncing ASHA Assignments & Villages...")
        asha_name_map = {a.asha_id: a.asha_name for a in Asha.objects.all()}
        existing_assigns = set(
            FacilityAshaAssignment.objects.values_list("facility_id", "asha_id")
        )
        new_assigns = []
        for row in asha_rows:
            asha_id = row["asha_id"].strip()
            sc = sc_map.get(row["sc_id"].strip())
            if sc and asha_id in asha_name_map and (sc.pk, asha_id) not in existing_assigns:
                new_assigns.append(FacilityAshaAssignment(facility=sc, asha_id=asha_id))
        if new_assigns:
            FacilityAshaAssignment.objects.bulk_create(new_assigns, ignore_conflicts=True)

        # Link baseline worker availability records in one bulk insert
        existing_avail = set(
            WorkerAvailability.objects.filter(shift_date__isnull=True).values_list("worker_type", "worker_id")
        )
        new_avail = []
        for pid, doc in doctor_map.items():
            if ("DOCTOR", doc.doctor_code) not in existing_avail:
                new_avail.append(
                    WorkerAvailability(
                        worker_type="DOCTOR",
                        worker_id=doc.doctor_code,
                        worker_name=doc.full_name,
                        facility=phc_map[pid],
                        village_name=phc_map[pid].mandal,
                        status="AVAILABLE",
                    )
                )
        for a in anm_map.values():
            if ("ANM", a.anm_id) not in existing_avail:
                new_avail.append(
                    WorkerAvailability(
                        worker_type="ANM",
                        worker_id=a.anm_id,
                        worker_name=a.full_name,
                        facility=a.facility,
                        village_name=a.villages_covered,
                        status=a.availability_status,
                    )
                )
        for row in asha_rows:
            aid = row["asha_id"].strip()
            if ("ASHA", aid) not in existing_avail and aid in asha_name_map:
                new_avail.append(
                    WorkerAvailability(
                        worker_type="ASHA",
                        worker_id=aid,
                        worker_name=asha_name_map[aid],
                        facility=sc_map.get(row["sc_id"].strip()),
                        village_name=row.get("villages", "").strip(),
                        status="AVAILABLE",
                    )
                )
        if new_avail:
            WorkerAvailability.objects.bulk_create(new_avail, ignore_conflicts=True)

        # Bulk create Villages
        live_village_stats = {
            r["village"]: r
            for r in Member.objects.values("village").annotate(
                pop=Count("member_id"),
                anc=Count("member_id", filter=Q(pregnant__in=["Y", "yes", "Yes", "True", "true"])),
                immunized=Count("member_id", filter=~Q(child_vaccines__in=["", None])),
                muac_checked=Count("member_id", filter=~Q(last_muac_cm__in=["", None])),
            )
        }
        existing_villages = set(FacilityVillage.objects.values_list("facility_id", "name"))
        new_villages = []
        for row in village_rows:
            sc = sc_map.get(row["sc_id"].strip())
            if not sc:
                continue
            v_name = row["village_name"].strip()
            if (sc.pk, v_name) in existing_villages:
                continue
            asha_ids = [a.strip() for a in row.get("asha_ids", "").split(";") if a.strip()]
            asha_names = ", ".join(asha_name_map.get(aid, aid) for aid in asha_ids)
            anm_obj = anm_map.get(row.get("anm_id", "").strip())
            anm_name = anm_obj.full_name if anm_obj else row.get("anm_id", "").strip()
            stat = live_village_stats.get(v_name, {})
            pop = stat.get("pop") or int(row.get("population") or 0)
            imm_cnt = stat.get("immunized", 0)
            children_u5 = stat.get("muac_checked") or max(1, round(pop * 0.09))
            cov_pct = round(min(100.0, (imm_cnt / max(1, children_u5)) * 60.0 + 35.0), 1) if pop else 0.0
            new_villages.append(
                FacilityVillage(
                    facility=sc,
                    name=v_name,
                    village_code=row["village_id"].strip(),
                    lgd_code=row.get("lgd_village_code", "").strip(),
                    census_code=row.get("census_2011_code", "").strip(),
                    mandal=row.get("mandal", "").strip(),
                    gram_panchayat=f"{v_name} GP",
                    latitude=float(row["latitude"]) if row.get("latitude") else None,
                    longitude=float(row["longitude"]) if row.get("longitude") else None,
                    total_population=pop,
                    total_households=int(row.get("households") or 0),
                    eligible_couples=round(int(row.get("households") or 0) * 0.72),
                    target_anc=stat.get("anc") or max(1, round(pop * 0.032)),
                    children_under_5=children_u5,
                    assigned_asha=asha_names,
                    assigned_anm=anm_name,
                    immunization_coverage_pct=cov_pct,
                    distance_from_centre_km=float(row.get("distance_to_phc_km") or 0),
                )
            )
        if new_villages:
            FacilityVillage.objects.bulk_create(new_villages, ignore_conflicts=True)

        self.stdout.write("5/6 Bulk loading Danger Escalations...")
        if DangerEscalation.objects.count() == 0 and escalation_rows:
            new_escs = []
            for row in escalation_rows:
                asha_id = row.get("asha_id", "").strip()
                if asha_id not in asha_name_map:
                    continue
                try:
                    esc_uuid = uuid.UUID(row["escalation_id"].strip())
                except ValueError:
                    esc_uuid = uuid.uuid4()
                new_escs.append(
                    DangerEscalation(
                        escalation_id=esc_uuid,
                        asha_id=asha_id,
                        member_id=row.get("member_id", "").strip() or None,
                        patient_name=row.get("patient_name", "").strip(),
                        village=row.get("village", "").strip(),
                        query_text=row.get("query_text", "").strip(),
                        danger_signs=row.get("danger_signs", "").strip(),
                        cited_section=row.get("cited_section", "").strip() or None,
                        urgency_level=row.get("urgency_level", "CRITICAL_108").strip(),
                        status=row.get("status", "PENDING_TRIAGE").strip(),
                    )
                )
            if new_escs:
                DangerEscalation.objects.bulk_create(new_escs, ignore_conflicts=True)

        self.stdout.write("6/6 Seeding historical & planned Medical Camps + Calendar...")
        if MedicalCamp.objects.count() == 0 and phc_map and sc_map:
            seed_camps = [
                ("CMP-2026-001", "Maternal PMSMA & High-Risk ANC Camp", "ANC_PMSMA", "PHC-01", "SC-01", "K.Nagarapalem", date(2026, 10, 9), "COMPLETED", 58, 54, 7, 2, True, 0.91, "54 pregnant women screened; 7 high-risk anemia/BP cases managed and 2 referred to CHC."),
                ("CMP-2026-002", "VHSND Child Immunization & MUAC Drive", "IMMUNIZATION_VHSND", "PHC-01", "SC-03", "Vellanki", date(2026, 10, 14), "COMPLETED", 65, 61, 4, 1, True, 0.86, "61 under-5 children vaccinated; 4 MAM/SAM cases enrolled in nutrition support."),
                ("CMP-2026-003", "NCD Hypertension & Diabetes Screening Camp", "NCD_SCREENING", "PHC-02", "SC-05", "Revidi", date(2026, 10, 18), "COMPLETED", 90, 84, 14, 3, True, 0.94, "84 adults screened; 14 uncontrolled HTN/DM started on regular PHC drugs."),
                ("CMP-2026-004", "Integrated Outreach & Malnutrition Camp", "GENERAL_MULTI", "PHC-03", "SC-08", "Tunivalasa", date(2026, 10, 22), "COMPLETED", 72, 68, 9, 2, True, 0.89, "68 residents examined; backup ANM coverage coordinated from Potnuru."),
                ("CMP-2026-005", "High-Risk ANC & Hemoglobin Outreach Camp", "ANC_PMSMA", "PHC-02", "SC-04", "Majjivalasa", date(2026, 12, 26), "PLANNED", 45, 0, 0, 0, True, 0.88, "Scheduled upcoming camp based on ML high-risk maternal demand."),
                ("CMP-2026-006", "NCD & Immunization Mega Health Camp", "GENERAL_MULTI", "PHC-03", "SC-07", "Sirlapalem", date(2026, 12, 29), "PLANNED", 85, 0, 0, 0, True, 0.93, "Upcoming PHC outreach camp coordinated with Sub-Centre ANMs and ASHAs."),
            ]
            new_scheds = []
            for code, title, ctype, pid, sid, vname, cdate, status, exp, scr, hr, ref, pred, conf, summary in seed_camps:
                phc = phc_map.get(pid)
                sc = sc_map.get(sid)
                if not phc:
                    continue
                doc = doctor_map.get(pid)
                anm = AnmWorker.objects.filter(facility=sc).first()
                asha_ids_str = ";".join(
                    FacilityAshaAssignment.objects.filter(facility=sc).values_list("asha_id", flat=True)[:3]
                )
                camp = MedicalCamp.objects.create(
                    camp_code=code,
                    title=title,
                    camp_type=ctype,
                    phc=phc,
                    subcentre=sc,
                    village_name=vname,
                    camp_date=cdate,
                    start_time=time(9, 30),
                    end_time=time(15, 30),
                    status=status,
                    lead_doctor=doc,
                    assigned_anm=anm,
                    assigned_asha_ids=asha_ids_str,
                    expected_beneficiaries=exp,
                    patients_screened=scr,
                    high_risk_identified=hr,
                    referrals_made=ref,
                    ml_predicted_needed=pred,
                    ml_confidence=conf,
                    outcomes_summary=summary,
                )
                new_scheds.append(
                    FacilitySchedule(
                        facility=sc or phc,
                        title=title,
                        schedule_type="MEDICAL_CAMP",
                        worker_role="CAMP",
                        assigned_worker_id=doc.doctor_code if doc else "",
                        assigned_worker_name=doc.full_name if doc else "",
                        village_name=vname,
                        medical_camp=camp,
                        scheduled_date=cdate,
                        start_time=time(9, 30),
                        end_time=time(15, 30),
                        location=f"{vname} ({sc.name if sc else phc.name})",
                        notes=summary,
                    )
                )

            today = date.today()
            for pid, doc in doctor_map.items():
                phc = phc_map[pid]
                new_scheds.append(
                    FacilitySchedule(
                        facility=phc,
                        title=f"PHC OPD & High-Risk ANC Review — {doc.full_name}",
                        schedule_type="APPOINTMENT",
                        worker_role="DOCTOR",
                        assigned_worker_id=doc.doctor_code,
                        assigned_worker_name=doc.full_name,
                        village_name=phc.mandal,
                        scheduled_date=today,
                        start_time=time(9, 0),
                        end_time=time(13, 0),
                        location=phc.name,
                        notes="Daily outpatient clinic and tele-escalation review.",
                    )
                )
            for anm in list(anm_map.values())[:4]:
                new_scheds.append(
                    FacilitySchedule(
                        facility=anm.facility or anm.phc,
                        title=f"VHSND & Immunization Session — {anm.full_name}",
                        schedule_type="APPOINTMENT",
                        worker_role="ANM",
                        assigned_worker_id=anm.anm_id,
                        assigned_worker_name=anm.full_name,
                        village_name=anm.villages_covered.split(";")[0],
                        scheduled_date=today,
                        start_time=time(10, 0),
                        end_time=time(14, 0),
                        location=anm.facility.name if anm.facility else "",
                        notes="Cold-chain immunization & ANC vitals follow-up.",
                    )
                )
            FacilitySchedule.objects.bulk_create(new_scheds)

        self.stdout.write(
            self.style.SUCCESS(
                f"Loaded: PHCs={len(phc_map)}, SubCentres={len(sc_map)}, "
                f"Doctors={DoctorProfile.objects.count()}, ANMs={AnmWorker.objects.count()}, "
                f"ASHAs={Asha.objects.count()}, Villages={FacilityVillage.objects.count()}, "
                f"Assignments={FacilityAshaAssignment.objects.count()}, "
                f"Camps={MedicalCamp.objects.count()}, Escalations={DangerEscalation.objects.count()}"
            )
        )
