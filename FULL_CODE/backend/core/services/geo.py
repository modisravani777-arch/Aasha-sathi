"""Coordinate distance helpers and neighbouring Sub-Centre / worker fallback logic."""

from __future__ import annotations

import math
from typing import Any

from ..models import AnmWorker, Asha, FacilityAshaAssignment, FacilityProfile, FacilityVillage


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Return great-circle distance between two lat/lon points in kilometres."""
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return round(2 * r * math.asin(min(1.0, math.sqrt(a))), 2)


def get_neighbour_centres(
    village_name: str,
    current_facility: FacilityProfile | None = None,
    latitude: float | None = None,
    longitude: float | None = None,
    limit: int = 3,
) -> list[dict[str, Any]]:
    """Find nearest Sub-Centres that have active/available ANMs or ASHAs."""
    candidates = list(
        FacilityProfile.objects.filter(
            facility_type="SUBCENTRE",
            is_active=True,
        ).select_related("parent_phc", "identifier")
    )

    if current_facility is not None:
        candidates = [sc for sc in candidates if sc.pk != current_facility.pk]

    # Preload active ANMs and ASHAs per sub-centre to avoid N+1 queries
    anms_by_sc: dict[str, list[AnmWorker]] = {}
    for anm in AnmWorker.objects.filter(is_active=True, facility__isnull=False).order_by("full_name"):
        key = str(anm.facility_id)
        anms_by_sc.setdefault(key, []).append(anm)

    assignments = FacilityAshaAssignment.objects.select_related("asha").filter(
        facility__facility_type="SUBCENTRE",
        facility__is_active=True,
    )
    ashas_by_sc: dict[str, list[Asha]] = {}
    for row in assignments:
        ashas_by_sc.setdefault(str(row.facility_id), []).append(row.asha)

    scored: list[dict[str, Any]] = []
    for sc in candidates:
        sc_anms = anms_by_sc.get(str(sc.pk), [])
        avail_anms = [a for a in sc_anms if a.availability_status != "ON_LEAVE" and a.availability_status != "UNAVAILABLE"]
        sc_ashas = ashas_by_sc.get(str(sc.pk), [])

        if latitude is not None and longitude is not None and sc.latitude is not None and sc.longitude is not None:
            dist = haversine_km(latitude, longitude, sc.latitude, sc.longitude)
        else:
            dist = None

        has_backup_staff = len(avail_anms) > 0 or len(sc_ashas) > 0
        if not has_backup_staff:
            continue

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
                    {
                        "asha_id": a.asha_id,
                        "full_name": a.asha_name,
                        "phone": a.phone or "",
                        "villages": a.villages,
                    }
                    for a in sc_ashas[:5]
                ],
                "contact_phone": sc.contact_phone or (avail_anms[0].phone if avail_anms else ""),
                "contact_email": sc.contact_email,
                "for_village": village_name,
            }
        )

    scored.sort(key=lambda item: (item["distance_km"] is None, item["distance_km"] if item["distance_km"] is not None else 9999.0))
    return scored[:limit]


def build_village_coverage_payload(village: FacilityVillage) -> dict[str, Any]:
    """Check whether a village has active/available ANM and ASHA coverage and attach neighbours if missing."""
    sc = village.facility
    assigned_anms = list(
        AnmWorker.objects.filter(facility=sc, is_active=True)
    )
    village_name_cf = village.name.strip().casefold()
    matched_anms = [
        a for a in assigned_anms if village_name_cf in (a.villages_covered or "").casefold()
    ] or assigned_anms

    available_anms = [
        a for a in matched_anms if a.availability_status not in {"ON_LEAVE", "UNAVAILABLE"}
    ]
    asha_names = [n.strip() for n in (village.assigned_asha or "").split(",") if n.strip()]

    needs_anm_backup = len(available_anms) == 0
    needs_asha_backup = len(asha_names) == 0

    neighbours = []
    if needs_anm_backup or needs_asha_backup:
        neighbours = get_neighbour_centres(
            village_name=village.name,
            current_facility=sc,
            latitude=village.latitude,
            longitude=village.longitude,
            limit=3,
        )

    return {
        "needs_anm_backup": needs_anm_backup,
        "needs_asha_backup": needs_asha_backup,
        "has_coverage_gap": needs_anm_backup or needs_asha_backup,
        "available_anm_count": len(available_anms),
        "asha_count": len(asha_names),
        "anm_statuses": [
            {
                "anm_id": a.anm_id,
                "full_name": a.full_name,
                "phone": a.phone,
                "status": a.availability_status,
            }
            for a in matched_anms
        ],
        "neighbour_centres": neighbours,
    }
