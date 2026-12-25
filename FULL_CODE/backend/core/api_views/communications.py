"""Secure PHC and Sub-Centre facility communications."""

import uuid

from django.db.models import Count, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from ..models import (
    Asha,
    FacilityAffiliation,
    FacilityAshaAssignment,
    FacilityMessage,
    Member,
)
from .common import _body, _error, _facility_code, _user_facility, api_login_required

MESSAGE_LIMIT = 5000


def _approved_partners(facility):
    affiliations = FacilityAffiliation.objects.filter(
        status="APPROVED",
        subcentre__is_active=True,
        phc__is_active=True,
    ).select_related("phc__identifier", "subcentre__identifier")
    if facility.facility_type == "PHC":
        return [
            affiliation.subcentre
            for affiliation in affiliations.filter(phc=facility).order_by("subcentre__name")
        ]
    if facility.facility_type == "SUBCENTRE":
        affiliation = affiliations.filter(subcentre=facility).first()
        return [affiliation.phc] if affiliation else []
    return []


def _shared_asha_ids(sender, recipient):
    return list(
        FacilityAshaAssignment.objects.filter(facility_id__in=[sender.pk, recipient.pk])
        .values("asha_id")
        .annotate(facility_count=Count("facility_id", distinct=True))
        .filter(facility_count=2)
        .values_list("asha_id", flat=True)
    )


def _partner_json(facility):
    return {
        "id": str(facility.pk),
        "name": facility.name,
        "facility_type": facility.facility_type,
        "code": _facility_code(facility),
    }


def _message_json(message, current_facility):
    return {
        "id": str(message.pk),
        "sender_facility_id": str(message.sender_facility_id),
        "sender_facility_name": message.sender_facility.name,
        "recipient_facility_id": str(message.recipient_facility_id),
        "recipient_facility_name": message.recipient_facility.name,
        "sender_name": message.sender_user.get_full_name() or message.sender_user.username
        if message.sender_user
        else message.sender_facility.name,
        "body": message.body,
        "tag_type": message.tag_type,
        "tag_id": message.tag_id,
        "tag_label": message.tag_label,
        "created_at": message.created_at.isoformat(),
        "is_read": message.is_read,
        "is_mine": message.sender_facility_id == current_facility.pk,
    }


def _partner_for_request(request, partners):
    partner_id = request.GET.get("facility_id", "").strip()
    if not partner_id:
        return None
    try:
        partner_uuid = uuid.UUID(partner_id)
    except ValueError:
        return False
    return next((partner for partner in partners if partner.pk == partner_uuid), False)


@api_login_required
@require_http_methods(["GET", "POST"])
def communication_collection(request):
    facility = _user_facility(request)
    if facility is None:
        return _error("Create a facility profile before using communications", 409)

    partners = _approved_partners(facility)
    partners_by_id = {str(partner.pk): partner for partner in partners}

    if request.method == "GET":
        partner = _partner_for_request(request, partners)
        if partner is False:
            return _error("Choose an approved PHC or Sub-Centre partner", 404)
        if partner is None and partners:
            partner = partners[0]

        unread_by_facility = {
            str(item["sender_facility_id"]): item["message_count"]
            for item in FacilityMessage.objects.filter(
                recipient_facility=facility,
                is_read=False,
                sender_facility__in=partners,
            )
            .values("sender_facility_id")
            .annotate(message_count=Count("pk"))
        }
        unread_count = sum(unread_by_facility.values())
        messages = []
        if partner:
            messages = list(
                FacilityMessage.objects.filter(
                    Q(sender_facility=facility, recipient_facility=partner)
                    | Q(sender_facility=partner, recipient_facility=facility)
                )
                .select_related("sender_facility", "recipient_facility", "sender_user")
                .order_by("-created_at")[:250]
            )
            messages.reverse()

        return JsonResponse(
            {
                "facilities": [_partner_json(partner) for partner in partners],
                "messages": [_message_json(message, facility) for message in messages],
                "active_facility_id": str(partner.pk) if partner else None,
                "unread_count": unread_count,
                "unread_by_facility": unread_by_facility,
            }
        )

    data = _body(request)
    if data is None:
        return _error("Invalid JSON payload")

    recipient_id = str(data.get("facility_id", "")).strip()
    recipient = partners_by_id.get(recipient_id)
    if recipient is None:
        return _error("Messages can only be sent to an approved PHC or Sub-Centre", 403)

    body = str(data.get("body", "")).strip()
    if not body:
        return _error("Write a message before sending")
    if len(body) > MESSAGE_LIMIT:
        return _error(f"Messages must be {MESSAGE_LIMIT} characters or fewer")

    tag_type = str(data.get("tag_type", "")).strip().upper()
    tag_id = str(data.get("tag_id", "")).strip()
    tag_label = ""
    if tag_type:
        if tag_type not in {"STAFF", "PATIENT"} or not tag_id:
            return _error("Choose a valid staff member or patient record to tag")
        shared_asha_ids = _shared_asha_ids(facility, recipient)
        if tag_type == "STAFF":
            tagged_staff = Asha.objects.filter(
                asha_id=tag_id,
                asha_id__in=shared_asha_ids,
            ).first()
            if tagged_staff is None:
                return _error("That staff member is not shared with the recipient facility", 400)
            tag_label = tagged_staff.asha_name
        else:
            tagged_member = Member.objects.filter(
                member_id=tag_id,
                asha_id__in=shared_asha_ids,
            ).first()
            if tagged_member is None:
                return _error("That patient record is not shared with the recipient facility", 400)
            tag_label = tagged_member.name
    elif tag_id:
        return _error("Choose a tag type for the selected item")

    message = FacilityMessage.objects.create(
        sender_facility=facility,
        recipient_facility=recipient,
        sender_user=request.user,
        body=body,
        tag_type=tag_type,
        tag_id=tag_id if tag_type else "",
        tag_label=tag_label,
    )
    message = FacilityMessage.objects.select_related(
        "sender_facility", "recipient_facility", "sender_user"
    ).get(pk=message.pk)
    return JsonResponse({"message": _message_json(message, facility)}, status=201)


@api_login_required
@require_http_methods(["GET"])
def communication_tag_options(request):
    facility = _user_facility(request)
    if facility is None:
        return _error("Create a facility profile before using communications", 409)

    partner = _partner_for_request(request, _approved_partners(facility))
    if not partner:
        return _error("Choose an approved PHC or Sub-Centre partner", 404)

    tag_type = request.GET.get("type", "").strip().upper()
    if tag_type not in {"STAFF", "PATIENT"}:
        return _error("Choose STAFF or PATIENT tag options")
    query = request.GET.get("q", "").strip()
    if len(query) < 2:
        return JsonResponse({"results": []})

    shared_asha_ids = _shared_asha_ids(facility, partner)
    if tag_type == "STAFF":
        results = [
            {"id": asha.asha_id, "label": asha.asha_name, "type": "STAFF"}
            for asha in Asha.objects.filter(asha_id__in=shared_asha_ids)
            .filter(Q(asha_name__icontains=query) | Q(asha_id__icontains=query))
            .order_by("asha_name")[:50]
        ]
    else:
        results = [
            {
                "id": member.member_id,
                "label": member.name,
                "type": "PATIENT",
                "village": member.village or "",
            }
            for member in Member.objects.filter(asha_id__in=shared_asha_ids)
            .filter(
                Q(pregnant__in=["Y", "yes", "Yes", "True", "true"])
                | (Q(child_vaccines__isnull=False) & ~Q(child_vaccines=""))
                | (Q(ncd_condition__isnull=False) & ~Q(ncd_condition=""))
                | Q(clinical_visits__isnull=False)
            )
            .distinct()
            .filter(Q(name__icontains=query) | Q(member_id__icontains=query))
            .order_by("name")[:50]
        ]
    return JsonResponse({"results": results})


@api_login_required
@require_http_methods(["POST"])
def mark_communication_read(request, message_id):
    facility = _user_facility(request)
    if facility is None:
        return _error("Create a facility profile before using communications", 409)

    partner_ids = [partner.pk for partner in _approved_partners(facility)]
    message = get_object_or_404(
        FacilityMessage,
        pk=message_id,
        recipient_facility=facility,
        sender_facility_id__in=partner_ids,
    )
    if not message.is_read:
        message.is_read = True
        message.read_at = timezone.now()
        message.save(update_fields=["is_read", "read_at"])
    return JsonResponse({"id": str(message.pk), "read": True})
