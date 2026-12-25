"""Separate API endpoints for PHC Doctors, ANM Workers, ASHA Workers, and Availability."""

from __future__ import annotations

from datetime import date

from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_http_methods

from ..models import (
    AnmWorker,
    Asha,
    DoctorProfile,
    FacilityAshaAssignment,
    FacilityProfile,
    WorkerAvailability,
)
from .common import _body, _error, api_login_required


@api_login_required
@require_http_methods(["GET"])
def doctors_collection(request):
    qs = DoctorProfile.objects.filter(is_active=True).select_related("facility")
    return JsonResponse(
        {
            "results": [
                {
                    "id": str(d.id),
                    "doctor_code": d.doctor_code,
                    "full_name": d.full_name,
                    "qualification": d.qualification,
                    "specialization": d.specialization,
                    "phone": d.phone,
                    "email": d.email,
                    "facility_code": d.facility.facility_code,
                    "facility_name": d.facility.name,
                    "referral_chc": d.facility.referral_chc,
                    "availability_status": d.availability_status,
                }
                for d in qs
            ]
        }
    )


@api_login_required
@require_http_methods(["GET"])
def anms_collection(request):
    qs = AnmWorker.objects.filter(is_active=True).select_related("facility", "phc")
    sc_filter = request.GET.get("subcentre_id", "").strip()
    if sc_filter:
        qs = qs.filter(facility__facility_code__iexact=sc_filter)
    return JsonResponse(
        {
            "results": [
                {
                    "anm_id": a.anm_id,
                    "full_name": a.full_name,
                    "phone": a.phone,
                    "qualification": a.qualification,
                    "joined_year": a.joined_year,
                    "employment_type": a.employment_type,
                    "subcentre_code": a.facility.facility_code if a.facility else "",
                    "subcentre_name": a.facility.name if a.facility else "",
                    "phc_code": a.phc.facility_code if a.phc else "",
                    "phc_name": a.phc.name if a.phc else "",
                    "villages_covered": a.villages_covered,
                    "asha_ids_supervised": a.asha_ids_supervised,
                    "households_covered": a.households_covered,
                    "population_covered": a.population_covered,
                    "availability_status": a.availability_status,
                }
                for a in qs
            ]
        }
    )


@api_login_required
@require_http_methods(["GET"])
def ashas_collection(request):
    assignments = {
        row.asha_id: row.facility
        for row in FacilityAshaAssignment.objects.select_related("facility", "facility__parent_phc")
    }
    avail_map = {
        row.worker_id: row.status
        for row in WorkerAvailability.objects.filter(worker_type="ASHA", shift_date__isnull=True)
    }
    ashas = Asha.objects.all().order_by("asha_id")
    sc_filter = request.GET.get("subcentre_id", "").strip().upper()
    results = []
    for a in ashas:
        fac = assignments.get(a.asha_id)
        sc_code = a.sub_centre_id or (fac.facility_code if fac else "")
        if sc_filter and sc_code.upper() != sc_filter:
            continue
        results.append(
            {
                "asha_id": a.asha_id,
                "full_name": a.asha_name,
                "phone": a.phone or "",
                "villages": a.villages,
                "subcentre_code": sc_code,
                "subcentre_name": a.sub_centre or (fac.name if fac else ""),
                "phc_name": fac.parent_phc.name if fac and fac.parent_phc else "",
                "availability_status": avail_map.get(a.asha_id, "AVAILABLE"),
            }
        )
    return JsonResponse({"results": results})


@api_login_required
@require_http_methods(["GET", "POST"])
def worker_availability_collection(request):
    if request.method == "GET":
        wtype = request.GET.get("worker_type", "").strip().upper()
        qs = WorkerAvailability.objects.select_related("facility")
        if wtype in {"ASHA", "ANM", "DOCTOR"}:
            qs = qs.filter(worker_type=wtype)
        return JsonResponse(
            {
                "results": [
                    {
                        "id": str(r.id),
                        "worker_type": r.worker_type,
                        "worker_id": r.worker_id,
                        "worker_name": r.worker_name,
                        "facility_code": r.facility.facility_code if r.facility else "",
                        "facility_name": r.facility.name if r.facility else "",
                        "village_name": r.village_name,
                        "status": r.status,
                        "shift_date": r.shift_date.isoformat() if r.shift_date else None,
                        "notes": r.notes,
                    }
                    for r in qs
                ]
            }
        )

    data = _body(request)
    if not data:
        return _error("Invalid JSON payload")

    worker_type = str(data.get("worker_type", "")).strip().upper()
    worker_id = str(data.get("worker_id", "")).strip()
    status = str(data.get("status", "AVAILABLE")).strip().upper()
    if worker_type not in {"ASHA", "ANM", "DOCTOR"} or not worker_id:
        return _error("worker_type (ASHA/ANM/DOCTOR) and worker_id are required")
    if status not in {s[0] for s in WorkerAvailability.STATUS_CHOICES}:
        return _error("Invalid availability status")

    shift_date = None
    if data.get("shift_date"):
        try:
            shift_date = date.fromisoformat(str(data["shift_date"]))
        except ValueError:
            return _error("shift_date must be YYYY-MM-DD")

    worker_name = str(data.get("worker_name", "")).strip()
    facility = None
    if worker_type == "ANM":
        anm = get_object_or_404(AnmWorker, anm_id=worker_id)
        anm.availability_status = status
        anm.save(update_fields=["availability_status", "updated_at"])
        worker_name = worker_name or anm.full_name
        facility = anm.facility
    elif worker_type == "DOCTOR":
        doc = get_object_or_404(DoctorProfile, doctor_code=worker_id)
        doc_status = status if status in {s[0] for s in DoctorProfile.AVAILABILITY_CHOICES} else "AVAILABLE"
        doc.availability_status = doc_status
        doc.save(update_fields=["availability_status", "updated_at"])
        worker_name = worker_name or doc.full_name
        facility = doc.facility
    elif worker_type == "ASHA":
        asha = get_object_or_404(Asha, asha_id=worker_id)
        worker_name = worker_name or asha.asha_name
        assignment = FacilityAshaAssignment.objects.filter(asha=asha).select_related("facility").first()
        facility = assignment.facility if assignment else FacilityProfile.objects.filter(facility_code=asha.sub_centre_id).first()

    rec, _ = WorkerAvailability.objects.update_or_create(
        worker_type=worker_type,
        worker_id=worker_id,
        shift_date=shift_date,
        defaults={
            "worker_name": worker_name,
            "facility": facility,
            "village_name": str(data.get("village_name", "")).strip(),
            "status": status,
            "notes": str(data.get("notes", "")).strip(),
        },
    )
    return JsonResponse(
        {
            "availability": {
                "id": str(rec.id),
                "worker_type": rec.worker_type,
                "worker_id": rec.worker_id,
                "worker_name": rec.worker_name,
                "status": rec.status,
                "shift_date": rec.shift_date.isoformat() if rec.shift_date else None,
            }
        }
    )
