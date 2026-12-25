export type FacilityType = 'SUBCENTRE' | 'PHC';
export type FacilityRole = FacilityType;

export interface Facility {
  id: string;
  code: string;
  name: string;
  facility_type: FacilityType;
  district: string;
  state: string;
  block: string;
  address: string;
  location: string;
  phone: string;
  email: string;
  phc_code: string;
  phc_name: string;
  is_active: boolean;
}

export interface AuthSession {
  authenticated: boolean;
  username: string;
  role: FacilityRole | null;
  facility: Facility | null;
}

export interface FacilityInsights {
  summary: {
    asha_workers: number;
    families: number;
    members: number;
    pregnancies: number;
    immunization_records: number;
    ncd_records: number;
    villages: number;
  };
  by_asha: Array<{
    id: string;
    name: string;
    families: number;
    members: number;
    pregnancies: number;
    immunization_records: number;
    ncd_records: number;
  }>;
  by_village: Array<{
    name: string;
    families: number;
    members: number;
    pregnancies: number;
  }>;
}

export type ScheduleType = 'MEDICAL_CAMP' | 'APPOINTMENT' | 'MEETING' | 'OTHER';
export type ScheduleWorkerRole = 'ALL' | 'DOCTOR' | 'ANM' | 'ASHA' | 'CAMP';

export interface FacilitySchedule {
  id: string;
  title: string;
  schedule_type: ScheduleType;
  worker_role?: ScheduleWorkerRole;
  assigned_worker_id?: string;
  assigned_worker_name?: string;
  village_name?: string;
  date: string;
  start_time: string;
  end_time: string;
  location: string;
  notes: string;
  facility_name: string;
  facility_code: string;
}

export interface SchedulePayload {
  title: string;
  schedule_type: ScheduleType;
  worker_role?: ScheduleWorkerRole;
  assigned_worker_id?: string;
  assigned_worker_name?: string;
  village_name?: string;
  date: string;
  start_time?: string;
  end_time?: string;
  location?: string;
  notes?: string;
}

export type StaffRole = 'ASHA' | 'ANM' | 'SUPERVISOR' | 'DOCTOR' | 'ADMIN' | 'OTHER';

export interface StaffMember {
  id: string;
  full_name: string;
  role: StaffRole;
  phone: string;
  employee_code: string;
  villages?: string;
  assigned_villages?: string[];
}

export type ReportStatus = 'DRAFT' | 'SUBMITTED' | 'APPROVED';

export interface Report {
  id: string;
  title: string;
  period_start: string;
  period_end: string;
  status: ReportStatus;
  facility_name?: string;
  facility_code?: string;
  created_at?: string;
}

export type AffiliationStatus = 'PENDING' | 'APPROVED' | 'REJECTED';

export interface Affiliation {
  id: string;
  subcentre: string;
  phc: string;
  status: AffiliationStatus;
  permissions: string[];
  decision_reason: string;
}

export interface CommunicationFacility {
  id: string;
  name: string;
  facility_type: FacilityType;
  code: string;
}

export type CommunicationTagType = 'STAFF' | 'PATIENT';

export interface CommunicationTagOption {
  id: string;
  label: string;
  type: CommunicationTagType;
  village?: string;
}

export interface FacilityMessage {
  id: string;
  sender_facility_id: string;
  sender_facility_name: string;
  recipient_facility_id: string;
  recipient_facility_name: string;
  sender_name: string;
  body: string;
  tag_type: CommunicationTagType | '';
  tag_id: string;
  tag_label: string;
  created_at: string;
  is_read: boolean;
  is_mine: boolean;
}

export interface FacilityCommunications {
  facilities: CommunicationFacility[];
  messages: FacilityMessage[];
  active_facility_id: string | null;
  unread_count: number;
  unread_by_facility: Record<string, number>;
}

export interface NotificationItem {
  id: number;
  title: string;
  message: string;
  read: boolean;
}

export interface CreateFacilityPayload {
  name: string;
  facility_type: FacilityType;
  district: string;
  state: string;
  code?: string;
}

export interface CreateStaffPayload {
  full_name: string;
  role: StaffRole;
  phone: string;
  employee_code: string;
}

export interface CreateReportPayload {
  title: string;
  period_start: string;
  period_end: string;
  payload?: Record<string, unknown>;
}

export interface CreateAffiliationPayload {
  phc_id: string;
  permissions?: string[];
}

export interface ApiError {
  error: string;
}

export interface UserSession {
  username: string;
  isAuthenticated: boolean;
  facility: Facility | null;
}

export interface ClinicalRegisterEntry {
  id: string;
  member_id?: string;
  patient_name: string;
  age: number;
  gender: 'F' | 'M' | 'Other';
  village: string;
  service_type: 'ANC' | 'PNC' | 'IMMUNIZATION' | 'NCD_SCREENING' | 'GENERAL_OPD' | 'REFERRAL';
  date: string;
  vitals?: {
    bp?: string;
    pulse?: number;
    weight_kg?: number;
    blood_sugar?: number;
    hemoglobin?: number;
  };
  details: string;
  assigned_worker: string;
  status: 'COMPLETED' | 'FOLLOW_UP_REQUIRED' | 'REFERRED';
}

export interface InventoryItem {
  id: string;
  item_code: string;
  name: string;
  category: 'MEDICINE' | 'VACCINE' | 'CONSUMABLE' | 'EQUIPMENT' | 'DIAGNOSTIC_KIT';
  batch_number: string;
  current_stock: number;
  unit: string;
  min_reorder_level: number;
  expiry_date: string;
  storage_location: string;
  status: 'IN_STOCK' | 'LOW_STOCK' | 'CRITICAL' | 'EXPIRED';
}

export interface VillageCatchment {
  id: string;
  name: string;
  gram_panchayat: string;
  total_population: number;
  total_households: number;
  eligible_couples: number;
  target_anc: number;
  children_under_5: number;
  assigned_asha: string;
  assigned_anm: string;
  immunization_coverage_pct: number;
  distance_from_centre_km: number;
}

export interface DashboardStats {
  facility: Facility | null;
  kpis: {
    total_staff: number;
    asha_count: number;
    anm_count: number;
    supervisor_count: number;
    total_reports: number;
    approved_reports: number;
    submitted_reports: number;
    draft_reports: number;
    total_affiliations: number;
    pending_affiliations: number;
    total_clinical_records: number;
    anc_records: number;
    immunization_records: number;
    ncd_records: number;
    referrals: number;
    total_inventory_items: number;
    low_stock_items: number;
    total_villages: number;
    catchment_population: number;
    catchment_households: number;
  };
  recent_activities: Array<{
    id: string;
    action: string;
    entity_type: string;
    timestamp: string;
    actor: string;
  }>;
}

export type AvailabilityStatus = 'AVAILABLE' | 'ON_DUTY' | 'FIELD_VISIT' | 'CAMP_DUTY' | 'ON_LEAVE' | 'UNAVAILABLE';

export interface DoctorProfileInfo {
  id: string;
  doctor_code: string;
  full_name: string;
  qualification: string;
  specialization: string;
  phone: string;
  email: string;
  facility_code?: string;
  facility_name?: string;
  referral_chc?: string;
  availability_status: AvailabilityStatus;
}

export interface AnmWorkerInfo {
  anm_id: string;
  full_name: string;
  phone: string;
  qualification: string;
  joined_year?: number | null;
  employment_type: string;
  subcentre_code?: string;
  subcentre_name?: string;
  phc_code?: string;
  phc_name?: string;
  villages_covered: string;
  asha_ids_supervised: string;
  households_covered: number;
  population_covered: number;
  availability_status: AvailabilityStatus;
}

export interface AshaWorkerInfo {
  asha_id: string;
  full_name: string;
  phone: string;
  villages: string;
  subcentre_code?: string;
  subcentre_name?: string;
  phc_name?: string;
  availability_status?: AvailabilityStatus;
}

export interface NeighbourCentreInfo {
  sc_id: string;
  sc_name: string;
  phc_name: string;
  phc_code: string;
  host_village: string;
  distance_km: number | null;
  available_anms: Array<{
    anm_id: string;
    full_name: string;
    phone: string;
    availability_status: string;
    qualification: string;
  }>;
  ashas: Array<{
    asha_id: string;
    full_name: string;
    phone: string;
    villages: string;
  }>;
  contact_phone: string;
  contact_email: string;
  for_village: string;
}

export interface CampPredictionResult {
  camp_needed: 'YES' | 'NO';
  prediction: boolean;
  probability: number;
  confidence_pct: number;
  risk_score_pct: number;
  recommended_camp_type: string;
  recommended_camp_label?: string;
  priority: 'HIGH' | 'MEDIUM' | 'LOW';
  status_label?: string;
  reasons: string[];
  model_name: string;
  model_version: string;
  features_used: Record<string, number>;
}

export interface VillageCoverageInfo {
  needs_anm_backup: boolean;
  needs_asha_backup: boolean;
  has_coverage_gap: boolean;
  available_anm_count: number;
  asha_count: number;
  anm_statuses: Array<{
    anm_id: string;
    full_name: string;
    phone: string;
    status: string;
  }>;
  neighbour_centres: NeighbourCentreInfo[];
}

export interface NetworkVillageInfo {
  id: string;
  name: string;
  mandal: string;
  lgd_code: string;
  latitude: number | null;
  longitude: number | null;
  distance_to_phc_km: number;
  total_population: number;
  total_households: number;
  pregnant_women: number;
  high_risk_pregnancies: number;
  children_under_5: number;
  malnutrition_cases: number;
  ncd_patients: number;
  uncontrolled_ncd: number;
  danger_escalations: number;
  immunization_coverage_pct: number;
  assigned_asha: string;
  assigned_anm: string;
  last_camp_date: string | null;
  coverage: VillageCoverageInfo;
  camp_prediction: CampPredictionResult;
}

export interface MedicalCampInfo {
  id: string;
  camp_code: string;
  title: string;
  camp_type: string;
  camp_type_label: string;
  phc_id: string;
  phc_name: string;
  subcentre_id: string;
  subcentre_name: string;
  village_name: string;
  camp_date: string;
  start_time: string;
  end_time: string;
  status: 'PLANNED' | 'ONGOING' | 'COMPLETED' | 'CANCELLED';
  lead_doctor_name: string;
  lead_doctor_code: string;
  assigned_anm_name: string;
  assigned_anm_id: string;
  assigned_asha_ids: string[];
  expected_beneficiaries: number;
  patients_screened: number;
  high_risk_identified: number;
  referrals_made: number;
  ml_predicted_needed: boolean | null;
  ml_confidence: number | null;
  outcomes_summary: string;
}

export interface NetworkSubCentreInfo {
  id: string;
  sc_code: string;
  name: string;
  phc_code: string;
  phc_name: string;
  host_village: string;
  mandal: string;
  district: string;
  state: string;
  latitude: number | null;
  longitude: number | null;
  distance_to_phc_km: number;
  contact_email: string;
  contact_phone: string;
  population: number;
  households: number;
  village_count: number;
  anm_count: number;
  available_anm_count: number;
  asha_count: number;
  camp_needed_villages: number;
  camp_recommended: boolean;
  coverage_gaps: number;
  anms: AnmWorkerInfo[];
  ashas: AshaWorkerInfo[];
  villages: NetworkVillageInfo[];
  camps: MedicalCampInfo[];
  neighbour_centres: NeighbourCentreInfo[];
}

export interface NetworkPhcInfo {
  id: string;
  phc_code: string;
  name: string;
  mandal: string;
  district: string;
  state: string;
  referral_chc: string;
  latitude: number | null;
  longitude: number | null;
  contact_phone: string;
  contact_email: string;
  assigned_doctor: string;
  sub_centre_count: number;
  village_count: number;
  anm_count: number;
  asha_count: number;
  population: number;
  households: number;
  camp_needed_villages: number;
  coverage_gaps: number;
  doctors: DoctorProfileInfo[];
  sub_centres: NetworkSubCentreInfo[];
}

export interface CampModelMetadata {
  selected_model: string;
  dataset_rows: number;
  train_rows: number;
  test_rows: number;
  positive_rate: number;
  selected_metrics: {
    cv_roc_auc_mean: number;
    cv_roc_auc_std: number;
    cv_f1_mean: number;
    test_accuracy: number;
    test_precision: number;
    test_recall: number;
    test_f1: number;
    test_roc_auc: number;
    confusion_matrix: { tn: number; fp: number; fn: number; tp: number };
  };
  model_comparison: Record<string, {
    cv_roc_auc_mean: number;
    test_accuracy: number;
    test_precision: number;
    test_recall: number;
    test_f1: number;
    test_roc_auc: number;
  }>;
  feature_importances: Array<{ feature: string; importance: number }>;
  feature_selection_mi?: Array<{ feature: string; mutual_info: number }>;
  evidence_sources?: Array<{ guideline: string; features: string; rationale: string }>;
  neon_preprocessing_audit?: {
    source_database: string;
    raw_members_extracted: number;
    duplicate_members_removed: number;
    households_extracted: number;
    villages_preprocessed: number;
    anms_extracted: number;
    escalations_extracted: number;
    camps_extracted: number;
    invalid_hb_values_cleaned: number;
    invalid_muac_values_cleaned: number;
    invalid_rbs_values_cleaned: number;
    extracted_at: string;
  };
  live_village_summary?: {
    total_villages: number;
    camp_needed_yes: number;
    camp_needed_no: number;
  };
  trained_at: string;
}

export interface NetworkHierarchyResponse {
  phcs: NetworkPhcInfo[];
  sub_centres: NetworkSubCentreInfo[];
  summary: {
    total_phcs: number;
    total_sub_centres: number;
    total_villages: number;
    total_anms: number;
    total_ashas: number;
    total_doctors: number;
    total_camps: number;
    camp_needed_villages: number;
    coverage_gap_villages: number;
  };
  model_metadata: CampModelMetadata;
  generated_at: string;
}
