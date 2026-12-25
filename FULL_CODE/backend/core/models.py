import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone

# =========================================================================
# 1. Exact Pre-Existing Neon PostgreSQL Tables (Live Synchronized)
# =========================================================================

class Asha(models.Model):
    asha_id = models.CharField(max_length=64, primary_key=True)
    asha_name = models.CharField(max_length=200)
    villages = models.TextField()
    phone = models.CharField(max_length=32, blank=True, null=True)
    sub_centre = models.CharField(max_length=255, blank=True, null=True)
    sub_centre_id = models.CharField(max_length=64, blank=True, null=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = 'ashas'
        managed = False
        ordering = ['asha_name']

    def __str__(self):
        return f"{self.asha_name} ({self.asha_id})"


class Household(models.Model):
    household_id = models.CharField(max_length=64, primary_key=True)
    village = models.CharField(max_length=200)
    asha = models.ForeignKey(Asha, on_delete=models.CASCADE, db_column='asha_id', related_name='households')
    house_no = models.CharField(max_length=64, blank=True, null=True)
    head_member_id = models.CharField(max_length=64, blank=True, null=True)
    head_name = models.CharField(max_length=200, blank=True, null=True)
    members_count = models.IntegerField(default=1)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = 'households'
        managed = False
        ordering = ['village', 'house_no']

    def __str__(self):
        return f"{self.household_id} - {self.head_name} ({self.village})"


class Member(models.Model):
    member_id = models.CharField(max_length=64, primary_key=True)
    household = models.ForeignKey(Household, on_delete=models.CASCADE, db_column='household_id', related_name='members')
    village = models.CharField(max_length=200, blank=True, null=True)
    asha = models.ForeignKey(Asha, on_delete=models.CASCADE, db_column='asha_id', related_name='members')
    name = models.CharField(max_length=200)
    relation = models.CharField(max_length=64, blank=True, null=True)
    sex = models.CharField(max_length=10, blank=True, null=True)
    dob = models.CharField(max_length=30, blank=True, null=True)

    # Maternal / Antenatal Care (ANC) Fields
    pregnant = models.CharField(max_length=20, blank=True, null=True)
    lmp_date = models.CharField(max_length=30, blank=True, null=True)
    edd = models.CharField(max_length=30, blank=True, null=True)
    anc_visit_dates = models.TextField(blank=True, null=True)
    last_anc_bp = models.CharField(max_length=30, blank=True, null=True)
    last_hb_gdl = models.CharField(max_length=30, blank=True, null=True)
    td_booster_eligible = models.CharField(max_length=20, blank=True, null=True)
    td_doses = models.CharField(max_length=30, blank=True, null=True)
    place_of_delivery = models.CharField(max_length=100, blank=True, null=True)
    birth_weight_kg = models.CharField(max_length=20, blank=True, null=True)
    hbnc_visits_done = models.CharField(max_length=20, blank=True, null=True)

    # Child Immunization & Nutrition
    child_vaccines = models.TextField(blank=True, null=True)
    last_muac_cm = models.CharField(max_length=20, blank=True, null=True)
    last_muac_date = models.CharField(max_length=30, blank=True, null=True)
    bilateral_pitting_oedema = models.CharField(max_length=20, blank=True, null=True)

    # Non-Communicable Disease (NCD)
    ncd_condition = models.CharField(max_length=100, blank=True, null=True)
    last_bp_check_date = models.CharField(max_length=30, blank=True, null=True)
    last_bp_reading = models.CharField(max_length=30, blank=True, null=True)
    last_sugar_check_date = models.CharField(max_length=30, blank=True, null=True)
    last_rbs_mg_dl = models.CharField(max_length=30, blank=True, null=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = 'members'
        managed = False
        ordering = ['name']

    def __str__(self):
        return f"{self.name} ({self.member_id})"


class Protocol(models.Model):
    section_id = models.CharField(max_length=64, primary_key=True)
    category = models.CharField(max_length=64)
    title = models.TextField()
    text = models.TextField()
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = 'protocols'
        managed = False
        ordering = ['section_id']

    def __str__(self):
        return f"{self.section_id} - {self.title}"


class NeonUser(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4)
    email = models.CharField(max_length=255, unique=True)
    full_name = models.CharField(max_length=255)
    role = models.CharField(max_length=64)
    assigned_asha = models.ForeignKey(Asha, null=True, blank=True, on_delete=models.SET_NULL, db_column='assigned_asha_id')
    assigned_facility = models.CharField(max_length=255, default='Chandrapuri CHC')
    phone = models.CharField(max_length=32, blank=True, null=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = 'users'
        managed = False
        ordering = ['full_name']

    def __str__(self):
        return f"{self.full_name} ({self.role})"


class DangerEscalation(models.Model):
    escalation_id = models.UUIDField(primary_key=True, default=uuid.uuid4)
    asha = models.ForeignKey(Asha, on_delete=models.CASCADE, db_column='asha_id', related_name='escalations')
    member_id = models.CharField(max_length=64, blank=True, null=True)
    patient_name = models.CharField(max_length=255, blank=True, null=True)
    village = models.CharField(max_length=200, blank=True, null=True)
    query_text = models.TextField()
    danger_signs = models.TextField()
    cited_section = models.CharField(max_length=64, blank=True, null=True)
    urgency_level = models.CharField(max_length=64, default='CRITICAL_108')
    status = models.CharField(max_length=64, default='PENDING_TRIAGE')
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = 'danger_escalations'
        managed = False
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.patient_name} - {self.danger_signs}"


class VisitOutcome(models.Model):
    outcome_id = models.CharField(max_length=64, primary_key=True)
    household = models.ForeignKey(Household, null=True, blank=True, on_delete=models.SET_NULL, db_column='household_id')
    member = models.ForeignKey(Member, null=True, blank=True, on_delete=models.SET_NULL, db_column='member_id')
    member_name = models.CharField(max_length=200, blank=True, null=True)
    asha = models.ForeignKey(Asha, null=True, blank=True, on_delete=models.SET_NULL, db_column='asha_id')
    due_item = models.CharField(max_length=100)
    status = models.CharField(max_length=64)
    notes = models.TextField(blank=True, null=True)
    recorded_at_epoch = models.BigIntegerField()
    synced_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = 'visit_outcomes'
        managed = False


# =========================================================================
# 2. Synchronized Relational Application Models
# =========================================================================

class FacilityProfile(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    facility_code = models.CharField(max_length=50, unique=True)
    name = models.CharField(max_length=200)
    facility_type = models.CharField(max_length=20, choices=[('PHC', 'PHC'), ('SUBCENTRE', 'Sub-Centre'), ('CHC', 'CHC')], default='PHC')
    block = models.CharField(max_length=100, default='Chandrapuri')
    mandal = models.CharField(max_length=100, blank=True, default='')
    district = models.CharField(max_length=100, default='Varanasi')
    state = models.CharField(max_length=100, default='Uttar Pradesh')
    assigned_doctor = models.CharField(max_length=200, default='Dr. Anand Sharma (Medical Officer)')
    referral_chc = models.CharField(max_length=200, blank=True, default='')
    host_village = models.CharField(max_length=150, blank=True, default='')
    latitude = models.FloatField(null=True, blank=True)
    longitude = models.FloatField(null=True, blank=True)
    distance_to_phc_km = models.FloatField(default=0.0)
    address = models.TextField(blank=True)
    location = models.CharField(max_length=200, blank=True)
    contact_phone = models.CharField(max_length=32, blank=True)
    contact_email = models.EmailField(blank=True)
    account = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='facility_profile',
    )
    parent_phc = models.ForeignKey(
        'self',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='sub_centres',
        limit_choices_to={'facility_type': 'PHC'},
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'clinic_facility_profiles'
        ordering = ['name']

    def __str__(self):
        return f"{self.name} ({self.facility_code})"


class FacilityLoginIdentity(models.Model):
    neon_user = models.OneToOneField(
        NeonUser,
        on_delete=models.DO_NOTHING,
        db_constraint=False,
        related_name='facility_login_identity',
    )
    account = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name='facility_login_identity',
    )
    facility = models.ForeignKey(
        FacilityProfile,
        on_delete=models.CASCADE,
        related_name='login_identities',
        limit_choices_to={'facility_type__in': ['PHC', 'SUBCENTRE']},
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'clinic_facility_login_identities'
        ordering = ['facility__name', 'neon_user__full_name']

    def __str__(self):
        return f"{self.neon_user.full_name} - {self.facility.name}"


class PhoneLoginChallenge(models.Model):
    neon_user = models.ForeignKey(
        NeonUser,
        on_delete=models.DO_NOTHING,
        db_constraint=False,
        db_index=False,
        related_name='phone_login_challenges',
    )
    role = models.CharField(max_length=20, choices=[('PHC', 'PHC'), ('SUBCENTRE', 'Sub-Centre')])
    otp_hash = models.CharField(max_length=128)
    phone_hash = models.CharField(max_length=128)
    expires_at = models.DateTimeField()
    failed_attempts = models.PositiveSmallIntegerField(default=0)
    consumed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'clinic_phone_login_challenges'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['neon_user', 'created_at'], name='phone_login_user_created_idx'),
        ]


class FacilityIdentifier(models.Model):
    facility = models.OneToOneField(
        FacilityProfile,
        on_delete=models.CASCADE,
        related_name='identifier',
    )
    identification_number = models.CharField(max_length=32, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'clinic_facility_identifiers'
        ordering = ['identification_number']


class FacilityAshaAssignment(models.Model):
    facility = models.ForeignKey(
        FacilityProfile,
        on_delete=models.CASCADE,
        related_name='asha_assignments',
    )
    asha = models.ForeignKey(
        Asha,
        on_delete=models.CASCADE,
        related_name='facility_assignments',
    )
    assigned_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'clinic_facility_asha_assignments'
        constraints = [
            models.UniqueConstraint(fields=['facility', 'asha'], name='unique_facility_asha_assignment'),
        ]


class FacilityAffiliation(models.Model):
    STATUS_CHOICES = [
        ('PENDING', 'Pending'),
        ('APPROVED', 'Approved'),
        ('REJECTED', 'Rejected'),
    ]

    subcentre = models.OneToOneField(
        FacilityProfile,
        on_delete=models.CASCADE,
        related_name='affiliation_request',
        limit_choices_to={'facility_type': 'SUBCENTRE'},
    )
    phc = models.ForeignKey(
        FacilityProfile,
        on_delete=models.CASCADE,
        related_name='affiliation_requests',
        limit_choices_to={'facility_type': 'PHC'},
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='PENDING')
    decision_reason = models.TextField(blank=True)
    requested_at = models.DateTimeField(auto_now_add=True)
    decided_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'clinic_facility_affiliations'
        ordering = ['-requested_at']


class FacilityNotification(models.Model):
    facility = models.ForeignKey(
        FacilityProfile,
        on_delete=models.CASCADE,
        related_name='notifications',
    )
    source_escalation_id = models.UUIDField()
    title = models.CharField(max_length=255)
    message = models.TextField()
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'clinic_facility_notifications'
        ordering = ['-created_at']
        constraints = [
            models.UniqueConstraint(
                fields=['facility', 'source_escalation_id'],
                name='unique_facility_escalation_notification',
            ),
        ]


class FacilityMessage(models.Model):
    TAG_TYPES = [
        ("STAFF", "Staff member"),
        ("PATIENT", "Patient record"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    sender_facility = models.ForeignKey(
        FacilityProfile,
        on_delete=models.CASCADE,
        related_name="sent_facility_messages",
    )
    recipient_facility = models.ForeignKey(
        FacilityProfile,
        on_delete=models.CASCADE,
        related_name="received_facility_messages",
    )
    sender_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="facility_messages",
    )
    body = models.TextField()
    tag_type = models.CharField(max_length=16, choices=TAG_TYPES, blank=True)
    tag_id = models.CharField(max_length=64, blank=True)
    tag_label = models.CharField(max_length=255, blank=True)
    is_read = models.BooleanField(default=False)
    read_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "clinic_facility_messages"
        ordering = ["created_at"]
        indexes = [
            models.Index(
                fields=["recipient_facility", "is_read", "created_at"],
                name="facility_msg_recipient_idx",
            ),
            models.Index(
                fields=["sender_facility", "recipient_facility", "created_at"],
                name="facility_msg_thread_idx",
            ),
        ]


class FacilityReport(models.Model):
    STATUS_CHOICES = [
        ('DRAFT', 'Draft'),
        ('SUBMITTED', 'Submitted'),
        ('APPROVED', 'Approved'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    facility = models.ForeignKey(FacilityProfile, on_delete=models.CASCADE, related_name='reports')
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='facility_reports',
    )
    title = models.CharField(max_length=200)
    period_start = models.DateField()
    period_end = models.DateField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='SUBMITTED')
    payload = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'clinic_facility_reports'
        ordering = ['-created_at']


class FacilitySchedule(models.Model):
    SCHEDULE_TYPES = [
        ('MEDICAL_CAMP', 'Medical camp'),
        ('APPOINTMENT', 'Appointment'),
        ('MEETING', 'Meeting'),
        ('OTHER', 'Other'),
    ]
    WORKER_ROLES = [
        ('ALL', 'All Staff'),
        ('DOCTOR', 'PHC Doctor'),
        ('ANM', 'ANM'),
        ('ASHA', 'ASHA'),
        ('CAMP', 'Medical Camp'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    facility = models.ForeignKey(FacilityProfile, on_delete=models.CASCADE, related_name='schedules')
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
    )
    title = models.CharField(max_length=200)
    schedule_type = models.CharField(max_length=20, choices=SCHEDULE_TYPES, default='OTHER')
    worker_role = models.CharField(max_length=20, choices=WORKER_ROLES, default='ALL')
    assigned_worker_id = models.CharField(max_length=64, blank=True, default='')
    assigned_worker_name = models.CharField(max_length=200, blank=True, default='')
    village_name = models.CharField(max_length=200, blank=True, default='')
    medical_camp = models.ForeignKey(
        'MedicalCamp',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='schedules',
    )
    scheduled_date = models.DateField()
    start_time = models.TimeField(null=True, blank=True)
    end_time = models.TimeField(null=True, blank=True)
    location = models.CharField(max_length=200, blank=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'clinic_facility_schedules'
        ordering = ['scheduled_date', 'start_time', 'title']
        indexes = [
            models.Index(fields=['facility', 'scheduled_date'], name='schedule_facility_date_idx'),
        ]


class FacilityVillage(models.Model):
    facility = models.ForeignKey(FacilityProfile, on_delete=models.CASCADE, related_name='villages')
    village_code = models.CharField(max_length=64, blank=True, default='')
    lgd_code = models.CharField(max_length=64, blank=True, default='')
    census_code = models.CharField(max_length=64, blank=True, default='')
    mandal = models.CharField(max_length=100, blank=True, default='')
    name = models.CharField(max_length=200)
    gram_panchayat = models.CharField(max_length=200, blank=True)
    latitude = models.FloatField(null=True, blank=True)
    longitude = models.FloatField(null=True, blank=True)
    total_population = models.PositiveIntegerField(default=0)
    total_households = models.PositiveIntegerField(default=0)
    eligible_couples = models.PositiveIntegerField(default=0)
    target_anc = models.PositiveIntegerField(default=0)
    children_under_5 = models.PositiveIntegerField(default=0)
    assigned_asha = models.CharField(max_length=200, blank=True)
    assigned_anm = models.CharField(max_length=200, blank=True)
    immunization_coverage_pct = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    distance_from_centre_km = models.DecimalField(max_digits=6, decimal_places=2, default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'clinic_facility_villages'
        ordering = ['name']
        constraints = [
            models.UniqueConstraint(fields=['facility', 'name'], name='unique_facility_village_name'),
        ]


class DoctorProfile(models.Model):
    AVAILABILITY_CHOICES = [
        ('AVAILABLE', 'Available'),
        ('ON_DUTY', 'OPD Duty'),
        ('CAMP_DUTY', 'Camp Duty'),
        ('ON_LEAVE', 'On Leave'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    doctor_code = models.CharField(max_length=64, unique=True)
    full_name = models.CharField(max_length=200)
    qualification = models.CharField(max_length=120, default='MBBS')
    specialization = models.CharField(max_length=120, default='Medical Officer')
    phone = models.CharField(max_length=32, blank=True, default='')
    email = models.EmailField(blank=True, default='')
    facility = models.ForeignKey(
        FacilityProfile,
        on_delete=models.CASCADE,
        related_name='doctors',
    )
    availability_status = models.CharField(
        max_length=20,
        choices=AVAILABILITY_CHOICES,
        default='AVAILABLE',
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'clinic_doctor_profiles'
        ordering = ['full_name']

    def __str__(self):
        return f"{self.full_name} ({self.facility.name})"


class AnmWorker(models.Model):
    AVAILABILITY_CHOICES = [
        ('AVAILABLE', 'Available'),
        ('FIELD_VISIT', 'Field Visit'),
        ('CAMP_DUTY', 'Camp Duty'),
        ('ON_LEAVE', 'On Leave'),
        ('UNAVAILABLE', 'Unavailable'),
    ]

    anm_id = models.CharField(max_length=64, primary_key=True)
    full_name = models.CharField(max_length=200)
    phone = models.CharField(max_length=32, blank=True, default='')
    qualification = models.CharField(max_length=100, default='GNM')
    joined_year = models.PositiveIntegerField(null=True, blank=True)
    employment_type = models.CharField(max_length=64, default='State-regular')
    facility = models.ForeignKey(
        FacilityProfile,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='anm_workers',
    )
    phc = models.ForeignKey(
        FacilityProfile,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='phc_anm_workers',
    )
    villages_covered = models.TextField(blank=True, default='')
    village_ids_covered = models.TextField(blank=True, default='')
    asha_ids_supervised = models.TextField(blank=True, default='')
    households_covered = models.PositiveIntegerField(default=0)
    population_covered = models.PositiveIntegerField(default=0)
    availability_status = models.CharField(
        max_length=20,
        choices=AVAILABILITY_CHOICES,
        default='AVAILABLE',
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'clinic_anm_workers'
        ordering = ['anm_id']

    def __str__(self):
        return f"{self.full_name} ({self.anm_id})"


class WorkerAvailability(models.Model):
    WORKER_TYPES = [
        ('ASHA', 'ASHA Worker'),
        ('ANM', 'ANM Worker'),
        ('DOCTOR', 'PHC Doctor'),
    ]
    STATUS_CHOICES = [
        ('AVAILABLE', 'Available'),
        ('ON_DUTY', 'On Duty'),
        ('CAMP_DUTY', 'Camp Duty'),
        ('ON_LEAVE', 'On Leave'),
        ('UNAVAILABLE', 'Unavailable'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    worker_type = models.CharField(max_length=16, choices=WORKER_TYPES)
    worker_id = models.CharField(max_length=64)
    worker_name = models.CharField(max_length=200)
    facility = models.ForeignKey(
        FacilityProfile,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name='worker_availabilities',
    )
    village_name = models.CharField(max_length=200, blank=True, default='')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='AVAILABLE')
    shift_date = models.DateField(null=True, blank=True)
    notes = models.TextField(blank=True, default='')
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'clinic_worker_availability'
        ordering = ['worker_type', 'worker_name']
        indexes = [
            models.Index(fields=['worker_type', 'worker_id'], name='worker_avail_lookup_idx'),
        ]


class MedicalCamp(models.Model):
    CAMP_TYPES = [
        ('ANC_PMSMA', 'Maternal ANC / PMSMA Camp'),
        ('IMMUNIZATION_VHSND', 'Immunization / VHSND Camp'),
        ('NCD_SCREENING', 'NCD Hypertension & Diabetes Camp'),
        ('NUTRITION_SAM', 'Nutrition & Child Screening Camp'),
        ('GENERAL_MULTI', 'Multi-Specialty Outreach Camp'),
    ]
    STATUS_CHOICES = [
        ('PLANNED', 'Planned'),
        ('ONGOING', 'Ongoing'),
        ('COMPLETED', 'Completed'),
        ('CANCELLED', 'Cancelled'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    camp_code = models.CharField(max_length=64, unique=True)
    title = models.CharField(max_length=220)
    camp_type = models.CharField(max_length=32, choices=CAMP_TYPES, default='GENERAL_MULTI')
    phc = models.ForeignKey(
        FacilityProfile,
        on_delete=models.CASCADE,
        related_name='phc_camps',
    )
    subcentre = models.ForeignKey(
        FacilityProfile,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='subcentre_camps',
    )
    village_name = models.CharField(max_length=200)
    camp_date = models.DateField()
    start_time = models.TimeField(null=True, blank=True)
    end_time = models.TimeField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='PLANNED')
    lead_doctor = models.ForeignKey(
        DoctorProfile,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='camps',
    )
    assigned_anm = models.ForeignKey(
        AnmWorker,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='camps',
    )
    assigned_asha_ids = models.TextField(blank=True, default='')
    expected_beneficiaries = models.PositiveIntegerField(default=0)
    patients_screened = models.PositiveIntegerField(default=0)
    high_risk_identified = models.PositiveIntegerField(default=0)
    referrals_made = models.PositiveIntegerField(default=0)
    ml_predicted_needed = models.BooleanField(null=True, blank=True)
    ml_confidence = models.FloatField(null=True, blank=True)
    outcomes_summary = models.TextField(blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'clinic_medical_camps'
        ordering = ['-camp_date', '-created_at']


class ClinicalVisit(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    visit_code = models.CharField(max_length=64, unique=True)
    member = models.ForeignKey(Member, on_delete=models.CASCADE, related_name='clinical_visits')
    asha = models.ForeignKey(Asha, on_delete=models.CASCADE, related_name='clinical_visits')
    household = models.ForeignKey(Household, null=True, blank=True, on_delete=models.SET_NULL, related_name='clinical_visits')
    facility = models.ForeignKey(FacilityProfile, null=True, blank=True, on_delete=models.SET_NULL, related_name='clinical_visits')
    service_type = models.CharField(
        max_length=30,
        choices=[
            ('ANC', 'Antenatal Care'),
            ('PNC', 'Postnatal Care'),
            ('IMMUNIZATION', 'Universal Immunization'),
            ('NCD_SCREENING', 'NCD Screening'),
            ('GENERAL_OPD', 'General OPD'),
            ('EMERGENCY_TRIAGE', 'Emergency Triage'),
        ],
        default='ANC'
    )
    visit_date = models.DateField(default=timezone.now)
    vitals = models.JSONField(default=dict, blank=True)
    clinical_notes = models.TextField(blank=True)
    prescribed_medicines = models.TextField(blank=True)
    status = models.CharField(max_length=30, default='COMPLETED')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'clinic_clinical_visits'
        ordering = ['-visit_date', '-created_at']

    def __str__(self):
        return f"{self.visit_code} - {self.member.name} ({self.service_type})"


class MedicalInventory(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    item_code = models.CharField(max_length=50, unique=True)
    name = models.CharField(max_length=200)
    category = models.CharField(max_length=50, choices=[
        ('MEDICINE', 'Essential Medicine'),
        ('VACCINE', 'Cold-Chain Vaccine'),
        ('DIAGNOSTIC_KIT', 'Diagnostic Kit'),
        ('CONSUMABLE', 'Medical Consumable'),
        ('EQUIPMENT', 'Clinical Equipment'),
    ], default='MEDICINE')
    batch_number = models.CharField(max_length=50)
    quantity = models.PositiveIntegerField(default=0)
    unit = models.CharField(max_length=50, default='Tablets')
    reorder_level = models.PositiveIntegerField(default=50)
    expiry_date = models.DateField(null=True, blank=True)
    storage_location = models.CharField(max_length=100, default='General Dispensary')
    facility = models.ForeignKey(FacilityProfile, null=True, blank=True, on_delete=models.SET_NULL, related_name='inventory_items')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'clinic_medical_inventory'
        ordering = ['name']

    def __str__(self):
        return f"{self.name} ({self.quantity} {self.unit})"
