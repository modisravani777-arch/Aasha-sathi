"""Medical camps, ML camp prediction, and PHC/Sub-Centre network hierarchy APIs."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any

from django.db.models import Count, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from ..models import (
    AnmWorker,
    Asha,
    DangerEscalation,
    DoctorProfile,
    FacilityAshaAssignment,
    FacilityProfile,
    FacilitySchedule,
    FacilityVillage,
    MedicalCamp,
    Member,
)
from ..services.camp_ml import get_model_metadata, predict_camp_needed
from ..services.geo import build_village_coverage_payload, get_neighbour_centres
from .common import _body, _error, _user_facility, api_login_required


def _parse_bp_high(bp_str: str | None) -> bool:
    if not bp_str or "/" not in str(bp_str):
        return False
    try:
        sys_val, dia_val = str(bp_str).split("/", 1)
        return float(sys_val.strip()) >= 140 or float(dia_val.strip()) >= 90
    except (TypeError, ValueError):
        return False


def _parse_float(val: str | None) -> float | None:
    if val is None or str(val).strip() == "":
        return None
    try:
        return float(str(val).strip())
    except (TypeError, ValueError):
        return None


def _load_village_clinical_stats_sql() -> dict[str, dict[str, int]]:
    """Aggregate clinical counts per village directly inside PostgreSQL (returns ~24 rows instead of 17,283)."""
    from django.db import connection

    stats: dict[str, dict[str, int]] = {}
    with connection.cursor() as cur:
        cur.execute(
            """
            SELECT
                LOWER(TRIM(village)) AS v_key,
                COUNT(*) AS population,
                COUNT(DISTINCT household_id) AS households,
                COUNT(*) FILTER (WHERE UPPER(TRIM(COALESCE(pregnant, ''))) IN ('Y', 'YES', 'TRUE')) AS pregnant_women,
                COUNT(*) FILTER (
                    WHERE UPPER(TRIM(COALESCE(pregnant, ''))) IN ('Y', 'YES', 'TRUE')
                    AND (
                        TRIM(COALESCE(anc_visit_dates, '')) = ''
                        OR (last_hb_gdl ~ '^[0-9]+(\\.[0-9]+)?$' AND CAST(last_hb_gdl AS FLOAT) < 9.0)
                        OR (last_anc_bp ~ '^[0-9]+/[0-9]+' AND (
                            CAST(SPLIT_PART(last_anc_bp, '/', 1) AS FLOAT) >= 140
                            OR CAST(SPLIT_PART(last_anc_bp, '/', 2) AS FLOAT) >= 90
                        ))
                    )
                ) AS high_risk_preg,
                COUNT(*) FILTER (
                    WHERE UPPER(TRIM(COALESCE(pregnant, ''))) IN ('Y', 'YES', 'TRUE')
                    AND (last_hb_gdl ~ '^[0-9]+(\\.[0-9]+)?$' AND CAST(last_hb_gdl AS FLOAT) < 7.0)
                ) AS severe_anaemia_anc,
                COUNT(*) FILTER (
                    WHERE TRIM(COALESCE(last_muac_cm, '')) <> ''
                       OR TRIM(COALESCE(child_vaccines, '')) <> ''
                ) AS children_u5,
                COUNT(*) FILTER (
                    WHERE TRIM(COALESCE(last_muac_cm, '')) <> ''
                      AND TRIM(COALESCE(child_vaccines, '')) = ''
                ) AS overdue_imm,
                COUNT(*) FILTER (
                    WHERE (last_muac_cm ~ '^[0-9]+(\\.[0-9]+)?$' AND CAST(last_muac_cm AS FLOAT) < 11.5)
                       OR UPPER(TRIM(COALESCE(bilateral_pitting_oedema, ''))) = 'Y'
                ) AS sam_cases,
                COUNT(*) FILTER (
                    WHERE (last_muac_cm ~ '^[0-9]+(\\.[0-9]+)?$' AND CAST(last_muac_cm AS FLOAT) < 12.5)
                       OR UPPER(TRIM(COALESCE(bilateral_pitting_oedema, ''))) = 'Y'
                ) AS malnutrition,
                COUNT(*) FILTER (WHERE TRIM(COALESCE(ncd_condition, '')) <> '') AS ncd_patients,
                COUNT(*) FILTER (
                    WHERE TRIM(COALESCE(ncd_condition, '')) <> ''
                      AND (
                          (last_rbs_mg_dl ~ '^[0-9]+(\\.[0-9]+)?$' AND CAST(last_rbs_mg_dl AS FLOAT) >= 180)
                          OR (last_bp_reading ~ '^[0-9]+/[0-9]+' AND (
                              CAST(SPLIT_PART(last_bp_reading, '/', 1) AS FLOAT) >= 140
                              OR CAST(SPLIT_PART(last_bp_reading, '/', 2) AS FLOAT) >= 90
                          ))
                      )
                ) AS uncontrolled_ncd
            FROM members
            WHERE village IS NOT NULL AND TRIM(village) <> ''
            GROUP BY LOWER(TRIM(village))
            """
        )
        for row in cur.fetchall():
            stats[row[0]] = {
                "population": int(row[1] or 0),
                "households": int(row[2] or 0),
                "pregnant_women": int(row[3] or 0),
                "high_risk_preg": int(row[4] or 0),
                "severe_anaemia_anc": int(row[5] or 0),
                "children_u5": int(row[6] or 0),
                "overdue_imm": int(row[7] or 0),
                "sam_cases": int(row[8] or 0),
                "malnutrition": int(row[9] or 0),
                "ncd_patients": int(row[10] or 0),
                "uncontrolled_ncd": int(row[11] or 0),
            }
    return stats


def _compute_village_features_from_stats(
    village: FacilityVillage,
    agg: dict[str, int],
    esc_count: int,
    last_camp_date_obj: date | None,
    anms_by_sc: dict[str, list[AnmWorker]],
    all_subcentres: list[FacilityProfile],
    ashas_by_sc: dict[str, list[Asha]],
) -> dict[str, Any]:
    sc = village.facility
    v_name = village.name
    v_cf = v_name.strip().casefold()

    population = agg.get("population") or village.total_population
    households = village.total_households or agg.get("households", 0)
    pregnant_women = agg.get("pregnant_women", 0)
    high_risk_preg = agg.get("high_risk_preg", 0)
    children_u5 = agg.get("children_u5") or village.children_under_5 or max(1, round(population * 0.09))
    overdue_imm = agg.get("overdue_imm", 0)
    malnutrition = agg.get("malnutrition", 0)
    ncd_patients = agg.get("ncd_patients", 0)
    uncontrolled_ncd = agg.get("uncontrolled_ncd", 0)

    overdue_pct = round(
        min(80.0, max(4.0, (overdue_imm / max(1, children_u5)) * 100.0 + max(0.0, 96.0 - float(village.immunization_coverage_pct or 85)) * 0.8)),
        1,
    )
    days_since_camp = max(0, (date.today() - last_camp_date_obj).days) if last_camp_date_obj else 52

    sc_anms = anms_by_sc.get(str(sc.pk), [])
    matched_anms = [a for a in sc_anms if v_cf in (a.villages_covered or "").casefold()] or sc_anms
    available_anms = [a for a in matched_anms if a.availability_status not in {"ON_LEAVE", "UNAVAILABLE"}]
    asha_names = [n.strip() for n in (village.assigned_asha or "").split(",") if n.strip()]
    needs_anm_backup = len(available_anms) == 0
    needs_asha_backup = len(asha_names) == 0
    neighbours = (
        _fast_neighbours(v_name, sc, village.latitude, village.longitude, all_subcentres, anms_by_sc, ashas_by_sc)
        if (needs_anm_backup or needs_asha_backup)
        else []
    )
    coverage = {
        "needs_anm_backup": needs_anm_backup,
        "needs_asha_backup": needs_asha_backup,
        "has_coverage_gap": needs_anm_backup or needs_asha_backup,
        "available_anm_count": len(available_anms),
        "asha_count": len(asha_names),
        "anm_statuses": [
            {"anm_id": a.anm_id, "full_name": a.full_name, "phone": a.phone, "status": a.availability_status}
            for a in matched_anms
        ],
        "neighbour_centres": neighbours,
    }
    anm_available = 1 if coverage["available_anm_count"] > 0 else 0
    asha_count = coverage["asha_count"]
    missed_visits = max(0, round(high_risk_preg * 1.3 + malnutrition * 1.1 + uncontrolled_ncd * 0.35 + esc_count * 0.9))

    features = {
        "population": population,
        "households": households,
        "distance_to_phc_km": float(village.distance_from_centre_km or sc.distance_to_phc_km or 0.0),
        "pregnant_women_count": pregnant_women,
        "high_risk_pregnancy_count": high_risk_preg,
        "severe_anaemia_anc_count": agg.get("severe_anaemia_anc", 0),
        "children_under_5": children_u5,
        "overdue_vaccine_pct": overdue_pct,
        "malnutrition_cases": malnutrition,
        "sam_cases": agg.get("sam_cases", 0),
        "ncd_patients_count": ncd_patients,
        "uncontrolled_ncd_count": uncontrolled_ncd,
        "recent_danger_escalations_30d": esc_count,
        "missed_visits_count": missed_visits,
        "days_since_last_camp": days_since_camp,
        "asha_count": asha_count,
        "anm_available": anm_available,
    }
    return {
        "features": features,
        "coverage": coverage,
        "last_camp_date": last_camp_date_obj.isoformat() if last_camp_date_obj else None,
    }


def _compute_village_features(
    village: FacilityVillage,
    members_rows: list[Member] | None = None,
    escalations_by_village: dict[str, int] | None = None,
    last_camp_by_village: dict[str, date] | None = None,
    anms_by_sc: dict[str, list[AnmWorker]] | None = None,
    all_subcentres: list[FacilityProfile] | None = None,
    ashas_by_sc: dict[str, list[Asha]] | None = None,
) -> dict[str, Any]:
    """Compute live ML features for a village from Neon PostgreSQL tables."""
    sc = village.facility
    v_name = village.name
    v_cf = v_name.strip().casefold()

    if members_rows is None:
        members_rows = list(Member.objects.filter(village__iexact=v_name))

    population = len(members_rows) or village.total_population
    households = village.total_households or len({m.household_id for m in members_rows})

    pregnant_women = 0
    high_risk_preg = 0
    children_u5 = 0
    overdue_imm = 0
    malnutrition = 0
    ncd_patients = 0
    uncontrolled_ncd = 0

    for m in members_rows:
        is_preg = str(m.pregnant or "").strip().upper() in {"Y", "YES", "TRUE"}
        if is_preg:
            pregnant_women += 1
            hb = _parse_float(m.last_hb_gdl)
            if (hb is not None and hb < 9.0) or _parse_bp_high(m.last_anc_bp) or not (m.anc_visit_dates or "").strip():
                high_risk_preg += 1

        muac = _parse_float(m.last_muac_cm)
        if muac is not None:
            children_u5 += 1
            if muac < 12.5 or str(m.bilateral_pitting_oedema or "").strip().upper() == "Y":
                malnutrition += 1
            if not (m.child_vaccines or "").strip():
                overdue_imm += 1
        elif (m.child_vaccines or "").strip():
            children_u5 += 1

        if (m.ncd_condition or "").strip():
            ncd_patients += 1
            rbs = _parse_float(m.last_rbs_mg_dl)
            if _parse_bp_high(m.last_bp_reading) or (rbs is not None and rbs >= 180):
                uncontrolled_ncd += 1

    if children_u5 == 0:
        children_u5 = village.children_under_5 or max(1, round(population * 0.09))
    overdue_pct = round(min(80.0, max(4.0, (overdue_imm / max(1, children_u5)) * 100.0 + max(0.0, 96.0 - float(village.immunization_coverage_pct or 85)) * 0.8)), 1)

    if escalations_by_village is not None:
        esc_count = escalations_by_village.get(v_cf, 0)
    else:
        esc_count = DangerEscalation.objects.filter(village__iexact=v_name).count()

    if last_camp_by_village is not None:
        last_camp_date_obj = last_camp_by_village.get(v_cf)
    else:
        last_camp = (
            MedicalCamp.objects.filter(village_name__iexact=v_name, status="COMPLETED")
            .order_by("-camp_date")
            .first()
        )
        last_camp_date_obj = last_camp.camp_date if last_camp else None

    days_since_camp = max(0, (date.today() - last_camp_date_obj).days) if last_camp_date_obj else 52

    if anms_by_sc is not None and all_subcentres is not None and ashas_by_sc is not None:
        sc_anms = anms_by_sc.get(str(sc.pk), [])
        matched_anms = [a for a in sc_anms if v_cf in (a.villages_covered or "").casefold()] or sc_anms
        available_anms = [a for a in matched_anms if a.availability_status not in {"ON_LEAVE", "UNAVAILABLE"}]
        asha_names = [n.strip() for n in (village.assigned_asha or "").split(",") if n.strip()]
        needs_anm_backup = len(available_anms) == 0
        needs_asha_backup = len(asha_names) == 0
        neighbours = []
        if needs_anm_backup or needs_asha_backup:
            neighbours = _fast_neighbours(v_name, sc, village.latitude, village.longitude, all_subcentres, anms_by_sc, ashas_by_sc)
        coverage = {
            "needs_anm_backup": needs_anm_backup,
            "needs_asha_backup": needs_asha_backup,
            "has_coverage_gap": needs_anm_backup or needs_asha_backup,
            "available_anm_count": len(available_anms),
            "asha_count": len(asha_names),
            "anm_statuses": [
                {"anm_id": a.anm_id, "full_name": a.full_name, "phone": a.phone, "status": a.availability_status}
                for a in matched_anms
            ],
            "neighbour_centres": neighbours,
        }
    else:
        coverage = build_village_coverage_payload(village)

    anm_available = 1 if coverage["available_anm_count"] > 0 else 0
    asha_count = coverage["asha_count"]
    missed_visits = max(0, round(high_risk_preg * 1.3 + malnutrition * 1.1 + uncontrolled_ncd * 0.35 + esc_count * 0.9))

    features = {
        "population": population,
        "households": households,
        "distance_to_phc_km": float(village.distance_from_centre_km or sc.distance_to_phc_km or 0.0),
        "pregnant_women_count": pregnant_women,
        "high_risk_pregnancy_count": high_risk_preg,
        "severe_anaemia_anc_count": agg.get("severe_anaemia_anc", 0),
        "children_under_5": children_u5,
        "overdue_vaccine_pct": overdue_pct,
        "malnutrition_cases": malnutrition,
        "sam_cases": agg.get("sam_cases", 0),
        "ncd_patients_count": ncd_patients,
        "uncontrolled_ncd_count": uncontrolled_ncd,
        "recent_danger_escalations_30d": esc_count,
        "missed_visits_count": missed_visits,
        "days_since_last_camp": days_since_camp,
        "asha_count": asha_count,
        "anm_available": anm_available,
    }
    return {
        "features": features,
        "coverage": coverage,
        "last_camp_date": last_camp_date_obj.isoformat() if last_camp_date_obj else None,
    }


def _fast_neighbours(
    village_name: str,
    current_facility: FacilityProfile | None,
    latitude: float | None,
    longitude: float | None,
    all_subcentres: list[FacilityProfile],
    anms_by_sc: dict[str, list[AnmWorker]],
    ashas_by_sc: dict[str, list[Asha]],
    limit: int = 3,
) -> list[dict[str, Any]]:
    from ..services.geo import haversine_km

    scored: list[dict[str, Any]] = []
    for sc in all_subcentres:
        if current_facility is not None and sc.pk == current_facility.pk:
            continue
        sc_anms = anms_by_sc.get(str(sc.pk), [])
        avail_anms = [a for a in sc_anms if a.availability_status not in {"ON_LEAVE", "UNAVAILABLE"}]
        sc_ashas = ashas_by_sc.get(str(sc.pk), [])
        if not avail_anms and not sc_ashas:
            continue
        if latitude is not None and longitude is not None and sc.latitude is not None and sc.longitude is not None:
            dist = haversine_km(latitude, longitude, sc.latitude, sc.longitude)
        else:
            dist = None
        scored.append(
            {
                "sc_id": sc.facility_code,
                "sc_name": sc.name,
                "phc_name": sc.parent_phc.name if sc.parent_phc else "",
                "phc_code": sc.parent_phc.facility_code if sc.parent_phc else "",
                "host_village": sc.host_village or sc.location,
                "distance_km": dist,
                "available_anms": [
                    {
                        "anm_id": a.anm_id,
                        "full_name": a.full_name,
                        "phone": a.phone,
                        "availability_status": a.availability_status,
                        "qualification": a.qualification,
                    }
                    for a in avail_anms
                ],
                "ashas": [
                    {"asha_id": a.asha_id, "full_name": a.asha_name, "phone": a.phone or "", "villages": a.villages}
                    for a in sc_ashas[:5]
                ],
                "contact_phone": sc.contact_phone or (avail_anms[0].phone if avail_anms else ""),
                "contact_email": sc.contact_email,
                "for_village": village_name,
            }
        )
    scored.sort(key=lambda item: (item["distance_km"] is None, item["distance_km"] if item["distance_km"] is not None else 9999.0))
    return scored[:limit]


def _camp_json(camp: MedicalCamp) -> dict[str, Any]:
    return {
        "id": str(camp.id),
        "camp_code": camp.camp_code,
        "title": camp.title,
        "camp_type": camp.camp_type,
        "camp_type_label": camp.get_camp_type_display(),
        "phc_id": camp.phc.facility_code,
        "phc_name": camp.phc.name,
        "subcentre_id": camp.subcentre.facility_code if camp.subcentre else "",
        "subcentre_name": camp.subcentre.name if camp.subcentre else "",
        "village_name": camp.village_name,
        "camp_date": camp.camp_date.isoformat(),
        "start_time": camp.start_time.strftime("%H:%M") if camp.start_time else "",
        "end_time": camp.end_time.strftime("%H:%M") if camp.end_time else "",
        "status": camp.status,
        "lead_doctor_name": camp.lead_doctor.full_name if camp.lead_doctor else camp.phc.assigned_doctor,
        "lead_doctor_code": camp.lead_doctor.doctor_code if camp.lead_doctor else "",
        "assigned_anm_name": camp.assigned_anm.full_name if camp.assigned_anm else "",
        "assigned_anm_id": camp.assigned_anm.anm_id if camp.assigned_anm else "",
        "assigned_asha_ids": [a for a in (camp.assigned_asha_ids or "").split(";") if a],
        "expected_beneficiaries": camp.expected_beneficiaries,
        "patients_screened": camp.patients_screened,
        "high_risk_identified": camp.high_risk_identified,
        "referrals_made": camp.referrals_made,
        "ml_predicted_needed": camp.ml_predicted_needed,
        "ml_confidence": camp.ml_confidence,
        "outcomes_summary": camp.outcomes_summary,
    }


@api_login_required
@require_http_methods(["GET", "POST"])
def camps_collection(request):
    if request.method == "GET":
        qs = MedicalCamp.objects.select_related("phc", "subcentre", "lead_doctor", "assigned_anm")
        sc_filter = request.GET.get("subcentre_id", "").strip()
        phc_filter = request.GET.get("phc_id", "").strip()
        status_filter = request.GET.get("status", "").strip().upper()
        if sc_filter:
            qs = qs.filter(subcentre__facility_code__iexact=sc_filter)
        if phc_filter:
            qs = qs.filter(phc__facility_code__iexact=phc_filter)
        if status_filter and status_filter != "ALL":
            qs = qs.filter(status=status_filter)
        return JsonResponse({"results": [_camp_json(c) for c in qs]})

    data = _body(request)
    if not data:
        return _error("Invalid JSON payload")

    title = str(data.get("title", "")).strip()
    village_name = str(data.get("village_name", "")).strip()
    if not title or not village_name:
        return _error("title and village_name are required")

    try:
        camp_date = date.fromisoformat(str(data.get("camp_date", "")))
    except ValueError:
        return _error("Choose a valid camp_date (YYYY-MM-DD)")

    user_fac = _user_facility(request)
    subcentre = None
    sc_code = str(data.get("subcentre_id", "")).strip()
    if sc_code:
        subcentre = FacilityProfile.objects.filter(facility_code__iexact=sc_code, facility_type="SUBCENTRE").first()
    elif user_fac and user_fac.facility_type == "SUBCENTRE":
        subcentre = user_fac

    phc = None
    phc_code = str(data.get("phc_id", "")).strip()
    if phc_code:
        phc = FacilityProfile.objects.filter(facility_code__iexact=phc_code, facility_type="PHC").first()
    if not phc and subcentre and subcentre.parent_phc:
        phc = subcentre.parent_phc
    if not phc and user_fac and user_fac.facility_type == "PHC":
        phc = user_fac
    if not phc:
        phc = FacilityProfile.objects.filter(facility_type="PHC", is_active=True).first()
    if not phc:
        return _error("No active PHC profile found", 409)

    doctor = DoctorProfile.objects.filter(facility=phc, is_active=True).first()
    anm_id = str(data.get("assigned_anm_id", "")).strip()
    anm = AnmWorker.objects.filter(anm_id=anm_id).first() if anm_id else (
        AnmWorker.objects.filter(facility=subcentre, is_active=True).first() if subcentre else None
    )

    start_time = None
    end_time = None
    for key, assign in (("start_time", "start"), ("end_time", "end")):
        val = str(data.get(key, "")).strip()
        if val:
            try:
                parsed = datetime.strptime(val, "%H:%M").time()
                if assign == "start":
                    start_time = parsed
                else:
                    end_time = parsed
            except ValueError:
                return _error("Enter camp times in HH:MM format")

    camp_type = str(data.get("camp_type", "GENERAL_MULTI")).upper()
    allowed_types = {c[0] for c in MedicalCamp.CAMP_TYPES}
    if camp_type not in allowed_types:
        camp_type = "GENERAL_MULTI"

    status = str(data.get("status", "PLANNED")).upper()
    if status not in {c[0] for c in MedicalCamp.STATUS_CHOICES}:
        status = "PLANNED"

    camp_code = f"CMP-{camp_date.year}-{uuid.uuid4().hex[:5].upper()}"
    camp = MedicalCamp.objects.create(
        camp_code=camp_code,
        title=title,
        camp_type=camp_type,
        phc=phc,
        subcentre=subcentre,
        village_name=village_name,
        camp_date=camp_date,
        start_time=start_time,
        end_time=end_time,
        status=status,
        lead_doctor=doctor,
        assigned_anm=anm,
        assigned_asha_ids=";".join(data.get("assigned_asha_ids", []))
        if isinstance(data.get("assigned_asha_ids"), list)
        else str(data.get("assigned_asha_ids", "")),
        expected_beneficiaries=int(data.get("expected_beneficiaries") or 50),
        patients_screened=int(data.get("patients_screened") or 0),
        high_risk_identified=int(data.get("high_risk_identified") or 0),
        referrals_made=int(data.get("referrals_made") or 0),
        ml_predicted_needed=data.get("ml_predicted_needed"),
        ml_confidence=data.get("ml_confidence"),
        outcomes_summary=str(data.get("outcomes_summary", "")).strip(),
    )

    # Mirror onto unified calendar
    FacilitySchedule.objects.create(
        facility=subcentre or phc,
        created_by=request.user,
        title=camp.title,
        schedule_type="MEDICAL_CAMP",
        worker_role="CAMP",
        assigned_worker_id=doctor.doctor_code if doctor else "",
        assigned_worker_name=doctor.full_name if doctor else "",
        village_name=camp.village_name,
        medical_camp=camp,
        scheduled_date=camp.camp_date,
        start_time=camp.start_time,
        end_time=camp.end_time,
        location=f"{camp.village_name} ({subcentre.name if subcentre else phc.name})",
        notes=camp.outcomes_summary,
    )
    return JsonResponse({"camp": _camp_json(camp)}, status=201)


@api_login_required
@require_http_methods(["PUT", "DELETE"])
def camp_detail(request, camp_id):
    camp = get_object_or_404(MedicalCamp, id=camp_id)
    if request.method == "DELETE":
        FacilitySchedule.objects.filter(medical_camp=camp).delete()
        camp.delete()
        return JsonResponse({"deleted": True})

    data = _body(request)
    if data is None:
        return _error("Invalid JSON payload")
    for field in ("status", "outcomes_summary", "title", "village_name"):
        if field in data:
            setattr(camp, field, str(data[field]).strip())
    for int_field in ("expected_beneficiaries", "patients_screened", "high_risk_identified", "referrals_made"):
        if int_field in data:
            try:
                setattr(camp, int_field, max(0, int(data[int_field])))
            except (TypeError, ValueError):
                return _error(f"{int_field} must be a non-negative integer")
    camp.save()
    return JsonResponse({"camp": _camp_json(camp)})


@api_login_required
@require_http_methods(["GET", "POST"])
def camp_predict(request):
    """Run the trained .pkl ML model on custom features OR all live sub-centres/villages."""
    if request.method == "POST":
        data = _body(request)
        if not data:
            return _error("Invalid JSON payload")
        try:
            prediction = predict_camp_needed(data)
        except FileNotFoundError as exc:
            return _error(str(exc), 503)
        return JsonResponse({"prediction": prediction})

    # GET: Compute live predictions across all active FacilityVillage records
    villages = list(
        FacilityVillage.objects.select_related("facility", "facility__parent_phc").order_by("facility__facility_code", "name")
    )
    if not villages:
        return JsonResponse({"results": [], "model_metadata": get_model_metadata()})

    # Bulk preload members & escalations once for speed
    members_by_village: dict[str, list[Member]] = {}
    for m in Member.objects.all().only(
        "member_id",
        "household_id",
        "village",
        "pregnant",
        "last_hb_gdl",
        "last_anc_bp",
        "anc_visit_dates",
        "last_muac_cm",
        "bilateral_pitting_oedema",
        "child_vaccines",
        "ncd_condition",
        "last_rbs_mg_dl",
        "last_bp_reading",
    ):
        if m.village:
            members_by_village.setdefault(m.village.strip().casefold(), []).append(m)

    esc_by_village: dict[str, int] = {}
    for row in DangerEscalation.objects.values("village").annotate(c=Count("escalation_id")):
        if row["village"]:
            esc_by_village[row["village"].strip().casefold()] = row["c"]

    results = []
    for v in villages:
        computed = _compute_village_features(
            v,
            members_rows=members_by_village.get(v.name.strip().casefold(), []),
            escalations_by_village=esc_by_village,
        )
        pred = predict_camp_needed(computed["features"])
        results.append(
            {
                "village_id": v.village_code or f"VIL-{v.pk}",
                "village_name": v.name,
                "mandal": v.mandal,
                "subcentre_id": v.facility.facility_code,
                "subcentre_name": v.facility.name,
                "phc_id": v.facility.parent_phc.facility_code if v.facility.parent_phc else "",
                "phc_name": v.facility.parent_phc.name if v.facility.parent_phc else "",
                "last_camp_date": computed["last_camp_date"],
                "coverage": computed["coverage"],
                "prediction": pred,
            }
        )

    return JsonResponse(
        {
            "results": results,
            "summary": {
                "total_villages": len(results),
                "camp_needed_yes": sum(1 for r in results if r["prediction"]["camp_needed"] == "YES"),
                "camp_needed_no": sum(1 for r in results if r["prediction"]["camp_needed"] == "NO"),
                "coverage_gaps": sum(1 for r in results if r["coverage"]["has_coverage_gap"]),
            },
            "model_metadata": get_model_metadata(),
        }
    )


@api_login_required
@require_http_methods(["GET"])
def camp_model_metrics(request):
    return JsonResponse({"metadata": get_model_metadata()})


@api_login_required
@require_http_methods(["GET"])
def network_hierarchy(request):
    """Complete PHC -> Doctors -> Sub-Centres -> ANMs/ASHAs -> Villages + ML camp prediction + neighbour fallback."""
    phcs = list(
        FacilityProfile.objects.filter(facility_type="PHC", is_active=True)
        .prefetch_related("doctors")
        .order_by("facility_code")
    )
    subcentres = list(
        FacilityProfile.objects.filter(facility_type="SUBCENTRE", is_active=True)
        .select_related("parent_phc")
        .prefetch_related("villages")
        .order_by("facility_code")
    )
    assignments = FacilityAshaAssignment.objects.select_related("asha").filter(
        facility__in=subcentres
    )
    ashas_by_sc: dict[str, list[Asha]] = {}
    for a in assignments:
        ashas_by_sc.setdefault(str(a.facility_id), []).append(a.asha)

    # Aggregate clinical stats per village directly in PostgreSQL (~24 rows instead of 17,283)
    village_sql_stats = _load_village_clinical_stats_sql()

    esc_by_village: dict[str, int] = {}
    for row in DangerEscalation.objects.values("village").annotate(c=Count("escalation_id")):
        if row["village"]:
            esc_by_village[row["village"].strip().casefold()] = row["c"]

    anms_by_sc: dict[str, list[AnmWorker]] = {}
    for a in AnmWorker.objects.filter(is_active=True, facility__isnull=False).order_by("anm_id"):
        anms_by_sc.setdefault(str(a.facility_id), []).append(a)

    last_camp_by_village: dict[str, date] = {}
    camps_by_sc: dict[str, list[dict[str, Any]]] = {}
    for c in MedicalCamp.objects.select_related("phc", "subcentre", "lead_doctor", "assigned_anm").order_by("-camp_date"):
        if c.subcentre_id:
            camps_by_sc.setdefault(str(c.subcentre_id), []).append(_camp_json(c))
        if c.status == "COMPLETED" and c.village_name:
            v_key = c.village_name.strip().casefold()
            if v_key not in last_camp_by_village:
                last_camp_by_village[v_key] = c.camp_date

    sc_payloads_by_phc: dict[str, list[dict[str, Any]]] = {}
    all_subcentres_payload: list[dict[str, Any]] = []

    for sc in subcentres:
        anms = anms_by_sc.get(str(sc.pk), [])
        ashas = ashas_by_sc.get(str(sc.pk), [])
        villages_out = []
        yes_count = 0
        gap_count = 0
        total_pop = 0
        total_hh = 0

        for v in sorted(sc.villages.all(), key=lambda x: x.name):
            total_pop += v.total_population
            total_hh += v.total_households
            v_key = v.name.strip().casefold()
            computed = _compute_village_features_from_stats(
                v,
                agg=village_sql_stats.get(v_key, {}),
                esc_count=esc_by_village.get(v_key, 0),
                last_camp_date_obj=last_camp_by_village.get(v_key),
                anms_by_sc=anms_by_sc,
                all_subcentres=subcentres,
                ashas_by_sc=ashas_by_sc,
            )
            pred = predict_camp_needed(computed["features"])
            if pred["camp_needed"] == "YES":
                yes_count += 1
            if computed["coverage"]["has_coverage_gap"]:
                gap_count += 1

            villages_out.append(
                {
                    "id": v.village_code or f"VIL-{v.pk}",
                    "name": v.name,
                    "mandal": v.mandal,
                    "lgd_code": v.lgd_code,
                    "latitude": v.latitude,
                    "longitude": v.longitude,
                    "distance_to_phc_km": float(v.distance_from_centre_km or 0),
                    "total_population": computed["features"]["population"],
                    "total_households": computed["features"]["households"],
                    "pregnant_women": computed["features"]["pregnant_women_count"],
                    "high_risk_pregnancies": computed["features"]["high_risk_pregnancy_count"],
                    "children_under_5": computed["features"]["children_under_5"],
                    "malnutrition_cases": computed["features"]["malnutrition_cases"],
                    "ncd_patients": computed["features"]["ncd_patients_count"],
                    "uncontrolled_ncd": computed["features"]["uncontrolled_ncd_count"],
                    "danger_escalations": computed["features"]["recent_danger_escalations_30d"],
                    "immunization_coverage_pct": float(v.immunization_coverage_pct or 0),
                    "assigned_asha": v.assigned_asha,
                    "assigned_anm": v.assigned_anm,
                    "last_camp_date": computed["last_camp_date"],
                    "coverage": computed["coverage"],
                    "camp_prediction": pred,
                }
            )

        avail_anms = [a for a in anms if a.availability_status not in {"ON_LEAVE", "UNAVAILABLE"}]
        neighbours = _fast_neighbours(
            village_name=sc.host_village or sc.name,
            current_facility=sc,
            latitude=sc.latitude,
            longitude=sc.longitude,
            all_subcentres=subcentres,
            anms_by_sc=anms_by_sc,
            ashas_by_sc=ashas_by_sc,
            limit=3,
        )

        sc_data = {
            "id": str(sc.id),
            "sc_code": sc.facility_code,
            "name": sc.name,
            "phc_code": sc.parent_phc.facility_code if sc.parent_phc else "",
            "phc_name": sc.parent_phc.name if sc.parent_phc else "",
            "host_village": sc.host_village or sc.location,
            "mandal": sc.mandal or sc.block,
            "district": sc.district,
            "state": sc.state,
            "latitude": sc.latitude,
            "longitude": sc.longitude,
            "distance_to_phc_km": sc.distance_to_phc_km,
            "contact_email": sc.contact_email,
            "contact_phone": sc.contact_phone,
            "population": total_pop,
            "households": total_hh,
            "village_count": len(villages_out),
            "anm_count": len(anms),
            "available_anm_count": len(avail_anms),
            "asha_count": len(ashas),
            "camp_needed_villages": yes_count,
            "camp_recommended": yes_count > 0,
            "coverage_gaps": gap_count,
            "anms": [
                {
                    "anm_id": a.anm_id,
                    "full_name": a.full_name,
                    "phone": a.phone,
                    "qualification": a.qualification,
                    "employment_type": a.employment_type,
                    "joined_year": a.joined_year,
                    "villages_covered": a.villages_covered,
                    "asha_ids_supervised": a.asha_ids_supervised,
                    "households_covered": a.households_covered,
                    "population_covered": a.population_covered,
                    "availability_status": a.availability_status,
                }
                for a in anms
            ],
            "ashas": [
                {
                    "asha_id": a.asha_id,
                    "full_name": a.asha_name,
                    "phone": a.phone or "",
                    "villages": a.villages,
                }
                for a in ashas
            ],
            "villages": villages_out,
            "camps": camps_by_sc.get(str(sc.pk), []),
            "neighbour_centres": neighbours,
        }
        all_subcentres_payload.append(sc_data)
        if sc.parent_phc_id:
            sc_payloads_by_phc.setdefault(str(sc.parent_phc_id), []).append(sc_data)

    phcs_out = []
    for p in phcs:
        child_scs = sc_payloads_by_phc.get(str(p.pk), [])
        phcs_out.append(
            {
                "id": str(p.id),
                "phc_code": p.facility_code,
                "name": p.name,
                "mandal": p.mandal or p.block,
                "district": p.district,
                "state": p.state,
                "referral_chc": p.referral_chc,
                "latitude": p.latitude,
                "longitude": p.longitude,
                "contact_phone": p.contact_phone,
                "contact_email": p.contact_email,
                "assigned_doctor": p.assigned_doctor,
                "sub_centre_count": len(child_scs),
                "village_count": sum(s["village_count"] for s in child_scs),
                "anm_count": sum(s["anm_count"] for s in child_scs),
                "asha_count": sum(s["asha_count"] for s in child_scs),
                "population": sum(s["population"] for s in child_scs),
                "households": sum(s["households"] for s in child_scs),
                "camp_needed_villages": sum(s["camp_needed_villages"] for s in child_scs),
                "coverage_gaps": sum(s["coverage_gaps"] for s in child_scs),
                "doctors": [
                    {
                        "id": str(d.id),
                        "doctor_code": d.doctor_code,
                        "full_name": d.full_name,
                        "qualification": d.qualification,
                        "specialization": d.specialization,
                        "phone": d.phone,
                        "email": d.email,
                        "availability_status": d.availability_status,
                    }
                    for d in p.doctors.all() if d.is_active
                ],
                "sub_centres": child_scs,
            }
        )

    total_anms = sum(len(v) for v in anms_by_sc.values())
    total_ashas = len({a.asha_id for lst in ashas_by_sc.values() for a in lst})
    total_doctors = sum(len(p["doctors"]) for p in phcs_out)
    total_camps = sum(len(c) for c in camps_by_sc.values())

    return JsonResponse(
        {
            "phcs": phcs_out,
            "sub_centres": all_subcentres_payload,
            "summary": {
                "total_phcs": len(phcs_out),
                "total_sub_centres": len(all_subcentres_payload),
                "total_villages": sum(s["village_count"] for s in all_subcentres_payload),
                "total_anms": total_anms,
                "total_ashas": total_ashas,
                "total_doctors": total_doctors,
                "total_camps": total_camps,
                "camp_needed_villages": sum(s["camp_needed_villages"] for s in all_subcentres_payload),
                "coverage_gap_villages": sum(s["coverage_gaps"] for s in all_subcentres_payload),
            },
            "model_metadata": get_model_metadata(),
            "generated_at": timezone.now().isoformat(),
        }
    )
