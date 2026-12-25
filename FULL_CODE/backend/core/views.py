"""Compatibility exports for the domain-organized API views."""

from .api_views.affiliations import affiliation_collection, approve_affiliation, reject_affiliation
from .api_views.analytics import insights_overview, stats_overview
from .api_views.camps import (
    camp_detail,
    camp_model_metrics,
    camp_predict,
    camps_collection,
    network_hierarchy,
)
from .api_views.workers import (
    anms_collection,
    ashas_collection,
    doctors_collection,
    worker_availability_collection,
)
from .api_views.auth import (
    auth_session,
    csrf_token,
    email_password_login,
    request_phone_otp,
    role_logout,
    verify_phone_otp,
)
from .api_views.clinical import inventory_collection, registers_collection
from .api_views.common import api_login_required
from .api_views.communications import (
    communication_collection,
    communication_tag_options,
    mark_communication_read,
)
from .api_views.facilities import facility_collection, facility_me
from .api_views.notifications import mark_notification_read, notification_collection
from .api_views.other import companion_answer, companion_visit_list, dashboard, seed_dynamic_data
from .api_views.reports import download_report, report_collection
from .api_views.schedules import schedule_collection, schedule_detail
from .api_views.staff import staff_collection, staff_detail
from .api_views.villages import village_collection

__all__ = [
    "affiliation_collection",
    "anms_collection",
    "api_login_required",
    "approve_affiliation",
    "ashas_collection",
    "auth_session",
    "camp_detail",
    "camp_model_metrics",
    "camp_predict",
    "camps_collection",
    "companion_answer",
    "companion_visit_list",
    "communication_collection",
    "communication_tag_options",
    "csrf_token",
    "dashboard",
    "doctors_collection",
    "download_report",
    "email_password_login",
    "facility_collection",
    "facility_me",
    "insights_overview",
    "inventory_collection",
    "mark_notification_read",
    "mark_communication_read",
    "network_hierarchy",
    "notification_collection",
    "registers_collection",
    "reject_affiliation",
    "report_collection",
    "request_phone_otp",
    "role_logout",
    "schedule_collection",
    "schedule_detail",
    "seed_dynamic_data",
    "staff_collection",
    "staff_detail",
    "stats_overview",
    "verify_phone_otp",
    "village_collection",
    "worker_availability_collection",
]
