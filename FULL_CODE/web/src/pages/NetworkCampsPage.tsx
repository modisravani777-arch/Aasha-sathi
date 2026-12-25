import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Activity,
  AlertTriangle,
  BarChart3,
  Brain,
  Building2,
  CalendarPlus,
  CheckCircle2,
  Compass,
  MapPin,
  Phone,
  RefreshCw,
  ShieldAlert,
  Stethoscope,
  Tent,
  UserCheck,
  Users,
} from 'lucide-react';
import { Badge } from '../components/ui/Badge';
import { Button } from '../components/ui/Button';
import { Modal } from '../components/ui/Modal';
import { api, getErrorMessage } from '../lib/api';
import { useToast } from '../components/ui/Toast';
import {
  AvailabilityStatus,
  CampPredictionResult,
  MedicalCampInfo,
  NetworkHierarchyResponse,
  NetworkSubCentreInfo,
  NetworkVillageInfo,
} from '../types';

type TabKey = 'subcentres' | 'phcs' | 'workers' | 'camps' | 'ml';

const STATUS_STYLES: Record<string, 'green' | 'amber' | 'red' | 'blue' | 'slate'> = {
  AVAILABLE: 'green',
  ON_DUTY: 'blue',
  FIELD_VISIT: 'blue',
  CAMP_DUTY: 'amber',
  ON_LEAVE: 'red',
  UNAVAILABLE: 'red',
};

const CAMP_TYPE_OPTIONS = [
  { value: 'GENERAL_MULTI', label: 'Multi-Specialty Outreach Camp' },
  { value: 'ANC_PMSMA', label: 'Maternal ANC / PMSMA Camp' },
  { value: 'IMMUNIZATION_VHSND', label: 'Immunization / VHSND Camp' },
  { value: 'NCD_SCREENING', label: 'NCD Hypertension & Diabetes Camp' },
  { value: 'NUTRITION_SAM', label: 'Nutrition & Child Screening Camp' },
];

const AVAILABILITY_OPTIONS: AvailabilityStatus[] = [
  'AVAILABLE',
  'ON_DUTY',
  'CAMP_DUTY',
  'ON_LEAVE',
  'UNAVAILABLE',
];

export const NetworkCampsPage: React.FC = () => {
  const { success, error: toastError } = useToast();
  const [data, setData] = useState<NetworkHierarchyResponse | null>(null);
  const [allCamps, setAllCamps] = useState<MedicalCampInfo[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [activeTab, setActiveTab] = useState<TabKey>('subcentres');
  const [selectedPhcCode, setSelectedPhcCode] = useState<string>('ALL');
  const [selectedScCode, setSelectedScCode] = useState<string>('');
  const [workerSubTab, setWorkerSubTab] = useState<'ANM' | 'ASHA' | 'DOCTOR'>('ANM');

  // Create Camp Modal
  const [campModalOpen, setCampModalOpen] = useState(false);
  const [isSavingCamp, setIsSavingCamp] = useState(false);
  const [campForm, setCampForm] = useState({
    title: '',
    camp_type: 'GENERAL_MULTI',
    phc_id: '',
    subcentre_id: '',
    village_name: '',
    camp_date: new Date().toISOString().split('T')[0],
    start_time: '09:30',
    end_time: '15:30',
    expected_beneficiaries: 60,
    ml_predicted_needed: null as boolean | null,
    ml_confidence: null as number | null,
    outcomes_summary: '',
  });

  // Interactive ML What-If Predictor
  const [whatIf, setWhatIf] = useState<Record<string, number>>({
    population: 920,
    households: 205,
    distance_to_phc_km: 8.5,
    pregnant_women_count: 28,
    high_risk_pregnancy_count: 4,
    children_under_5: 88,
    overdue_vaccine_pct: 24.0,
    malnutrition_cases: 3,
    ncd_patients_count: 42,
    uncontrolled_ncd_count: 11,
    recent_danger_escalations_30d: 3,
    missed_visits_count: 8,
    days_since_last_camp: 46,
    asha_count: 2,
    anm_available: 1,
  });
  const [whatIfResult, setWhatIfResult] = useState<CampPredictionResult | null>(null);
  const [isPredicting, setIsPredicting] = useState(false);

  const loadData = useCallback(async () => {
    setIsLoading(true);
    try {
      const [network, camps] = await Promise.all([api.getNetworkHierarchy(), api.getCamps()]);
      setData(network);
      setAllCamps(camps);
      if (network.sub_centres.length > 0) {
        setSelectedScCode((prev) => prev || network.sub_centres[0].sc_code);
      }
    } catch (err: unknown) {
      toastError(getErrorMessage(err, 'Unable to load PHC / Sub-Centre network data'));
    } finally {
      setIsLoading(false);
    }
  }, [toastError]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const filteredSubCentres = useMemo(() => {
    if (!data) return [];
    if (selectedPhcCode === 'ALL') return data.sub_centres;
    return data.sub_centres.filter((s) => s.phc_code === selectedPhcCode);
  }, [data, selectedPhcCode]);

  const activeSc: NetworkSubCentreInfo | undefined = useMemo(() => {
    if (!filteredSubCentres.length) return undefined;
    return (
      filteredSubCentres.find((s) => s.sc_code === selectedScCode) || filteredSubCentres[0]
    );
  }, [filteredSubCentres, selectedScCode]);

  const handleAvailabilityChange = async (
    worker_type: 'ASHA' | 'ANM' | 'DOCTOR',
    worker_id: string,
    worker_name: string,
    status: AvailabilityStatus,
  ) => {
    try {
      await api.updateWorkerAvailability({ worker_type, worker_id, worker_name, status });
      success(`${worker_name} marked as ${status.replace('_', ' ')}`);
      await loadData();
    } catch (err: unknown) {
      toastError(getErrorMessage(err, 'Failed to update availability'));
    }
  };

  const openScheduleCampForVillage = (sc: NetworkSubCentreInfo, v: NetworkVillageInfo) => {
    const recType = v.camp_prediction.recommended_camp_type || 'GENERAL_MULTI';
    setCampForm({
      title: `${recType.replace(/_/g, ' ')} Camp — ${v.name}`,
      camp_type: recType,
      phc_id: sc.phc_code,
      subcentre_id: sc.sc_code,
      village_name: v.name,
      camp_date: new Date().toISOString().split('T')[0],
      start_time: '09:30',
      end_time: '15:30',
      expected_beneficiaries: Math.max(30, Math.round(v.total_population * 0.08)),
      ml_predicted_needed: v.camp_prediction.prediction,
      ml_confidence: v.camp_prediction.probability,
      outcomes_summary: `ML prediction: ${v.camp_prediction.camp_needed} (${v.camp_prediction.confidence_pct}% confidence). ${v.camp_prediction.reasons.join('; ')}`,
    });
    setCampModalOpen(true);
  };

  const handleCreateCamp = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsSavingCamp(true);
    try {
      await api.createCamp(campForm);
      success(`Medical camp scheduled for ${campForm.village_name}`);
      setCampModalOpen(false);
      await loadData();
    } catch (err: unknown) {
      toastError(getErrorMessage(err, 'Failed to schedule medical camp'));
    } finally {
      setIsSavingCamp(false);
    }
  };

  const handleMarkCampComplete = async (camp: MedicalCampInfo) => {
    try {
      await api.updateCamp(camp.id, {
        status: 'COMPLETED',
        patients_screened: camp.patients_screened || Math.round(camp.expected_beneficiaries * 0.9),
        high_risk_identified: camp.high_risk_identified || 4,
        referrals_made: camp.referrals_made || 1,
        outcomes_summary:
          camp.outcomes_summary || 'Completed successfully. Follow-up referrals sent to PHC.',
      });
      success(`${camp.camp_code} marked as COMPLETED`);
      await loadData();
    } catch (err: unknown) {
      toastError(getErrorMessage(err, 'Failed to update camp'));
    }
  };

  const runWhatIfPrediction = async () => {
    setIsPredicting(true);
    try {
      const res = await api.predictCampNeeded(whatIf);
      setWhatIfResult(res);
    } catch (err: unknown) {
      toastError(getErrorMessage(err, 'ML prediction failed'));
    } finally {
      setIsPredicting(false);
    }
  };

  if (isLoading && !data) {
    return (
      <div className="flex min-h-[420px] items-center justify-center">
        <div className="flex items-center gap-3 text-sm font-semibold text-slate-500">
          <RefreshCw className="h-5 w-5 animate-spin text-blue-600" />
          Loading PHCs, Sub-Centres, workers, and ML camp predictions...
        </div>
      </div>
    );
  }

  const summary = data?.summary;
  const meta = data?.model_metadata;

  return (
    <div className="mx-auto max-w-7xl space-y-6 pb-12 animate-fade-in">
      {/* Header */}
      <div className="flex flex-col gap-4 border-b border-slate-200/80 pb-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <div className="mb-1 text-[11px] font-extrabold uppercase tracking-widest text-blue-600">
            Integrated Rural Network & ML Outreach
          </div>
          <h1 className="flex items-center gap-2.5 text-2xl font-extrabold tracking-tight text-slate-900 sm:text-3xl">
            <Tent className="h-7 w-7 text-blue-600" />
            Sub-Centres, Workers & Medical Camps
          </h1>
          <p className="mt-1 text-xs text-slate-500 sm:text-sm">
            PHC → Doctors → Sub-Centres → Separate ANMs & ASHAs → Villages with live ML camp prediction (YES/NO) and neighbouring centre backup coverage.
          </p>
        </div>

        <div className="flex items-center gap-2.5">
          <Button variant="outline" size="sm" onClick={() => void loadData()} disabled={isLoading}>
            <RefreshCw className={`h-3.5 w-3.5 ${isLoading ? 'animate-spin' : ''}`} />
            Refresh
          </Button>
          <Button
            size="sm"
            onClick={() => {
              const sc = activeSc;
              const v = sc?.villages[0];
              setCampForm({
                title: v ? `Outreach Medical Camp — ${v.name}` : 'Outreach Medical Camp',
                camp_type: 'GENERAL_MULTI',
                phc_id: sc?.phc_code || '',
                subcentre_id: sc?.sc_code || '',
                village_name: v?.name || '',
                camp_date: new Date().toISOString().split('T')[0],
                start_time: '09:30',
                end_time: '15:30',
                expected_beneficiaries: 60,
                ml_predicted_needed: null,
                ml_confidence: null,
                outcomes_summary: '',
              });
              setCampModalOpen(true);
            }}
            icon={<CalendarPlus className="h-4 w-4" />}
          >
            Schedule Camp
          </Button>
        </div>
      </div>

      {/* Top KPI Row */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
        {[
          { label: 'PHCs / Doctors', value: `${summary?.total_phcs ?? 0} / ${summary?.total_doctors ?? 0}`, icon: Building2, color: 'text-blue-600 bg-blue-50' },
          { label: 'Sub-Centres', value: summary?.total_sub_centres ?? 0, icon: Tent, color: 'text-indigo-600 bg-indigo-50' },
          { label: 'Villages', value: summary?.total_villages ?? 0, icon: MapPin, color: 'text-teal-600 bg-teal-50' },
          { label: 'ANMs / ASHAs', value: `${summary?.total_anms ?? 0} / ${summary?.total_ashas ?? 0}`, icon: Users, color: 'text-emerald-600 bg-emerald-50' },
          { label: 'Camp Needed (YES)', value: summary?.camp_needed_villages ?? 0, icon: Brain, color: 'text-amber-600 bg-amber-50' },
          { label: 'Coverage Gaps', value: summary?.coverage_gap_villages ?? 0, icon: ShieldAlert, color: 'text-rose-600 bg-rose-50' },
        ].map((card) => (
          <div key={card.label} className="rounded-2xl border border-slate-200/80 bg-white p-4 shadow-xs">
            <div className="flex items-center justify-between">
              <span className="text-[10px] font-bold uppercase tracking-wider text-slate-400">
                {card.label}
              </span>
              <span className={`rounded-lg p-1.5 ${card.color}`}>
                <card.icon className="h-3.5 w-3.5" />
              </span>
            </div>
            <div className="mt-2 text-xl font-black text-slate-900">{card.value}</div>
          </div>
        ))}
      </div>

      {/* Main Tabs */}
      <div className="flex flex-wrap gap-1.5 rounded-2xl bg-slate-100/90 p-1.5">
        {(
          [
            { id: 'subcentres', label: 'Sub-Centres & ML Camp Need', icon: Tent },
            { id: 'phcs', label: 'PHCs & Doctors', icon: Stethoscope },
            { id: 'workers', label: 'ANM / ASHA / Doctor Profiles', icon: UserCheck },
            { id: 'camps', label: `Medical Camps (${allCamps.length})`, icon: CalendarPlus },
            { id: 'ml', label: 'ML Model & Analytics', icon: BarChart3 },
          ] as const
        ).map((tab) => (
          <button
            key={tab.id}
            onClick={() => setActiveTab(tab.id)}
            className={`inline-flex items-center gap-2 rounded-xl px-4 py-2 text-xs font-bold transition-all ${
              activeTab === tab.id
                ? 'bg-white text-blue-600 shadow-sm'
                : 'text-slate-600 hover:bg-white/60 hover:text-slate-900'
            }`}
          >
            <tab.icon className="h-3.5 w-3.5" />
            {tab.label}
          </button>
        ))}
      </div>

      {/* TAB 1: SUB-CENTRES, VILLAGES, ML CAMP PREDICTION & NEIGHBOUR FALLBACK */}
      {activeTab === 'subcentres' && data && (
        <div className="space-y-5">
          {/* PHC Filter */}
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-xs font-bold text-slate-500">Filter by PHC:</span>
            <button
              onClick={() => setSelectedPhcCode('ALL')}
              className={`rounded-xl px-3 py-1.5 text-xs font-bold transition ${
                selectedPhcCode === 'ALL'
                  ? 'bg-slate-900 text-white'
                  : 'border border-slate-200 bg-white text-slate-600 hover:bg-slate-50'
              }`}
            >
              All PHCs ({data.sub_centres.length} SCs)
            </button>
            {data.phcs.map((p) => (
              <button
                key={p.phc_code}
                onClick={() => {
                  setSelectedPhcCode(p.phc_code);
                  if (p.sub_centres.length > 0) setSelectedScCode(p.sub_centres[0].sc_code);
                }}
                className={`rounded-xl px-3 py-1.5 text-xs font-bold transition ${
                  selectedPhcCode === p.phc_code
                    ? 'bg-blue-600 text-white'
                    : 'border border-slate-200 bg-white text-slate-600 hover:bg-slate-50'
                }`}
              >
                {p.name} ({p.sub_centre_count})
              </button>
            ))}
          </div>

          <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
            {/* Sub-Centre List */}
            <div className="space-y-2.5 lg:col-span-4">
              {filteredSubCentres.map((sc) => {
                const isSelected = activeSc?.sc_code === sc.sc_code;
                return (
                  <button
                    key={sc.sc_code}
                    onClick={() => setSelectedScCode(sc.sc_code)}
                    className={`w-full rounded-2xl border p-4 text-left transition-all ${
                      isSelected
                        ? 'border-blue-500 bg-blue-50/60 shadow-md shadow-blue-500/10 ring-1 ring-blue-500/30'
                        : 'border-slate-200 bg-white hover:border-slate-300'
                    }`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <span className="font-mono text-[10px] font-bold text-blue-600">
                          {sc.sc_code} · {sc.phc_name}
                        </span>
                        <h3 className="text-sm font-extrabold text-slate-900">{sc.name}</h3>
                        <p className="text-[11px] text-slate-500">
                          {sc.village_count} villages · {sc.population.toLocaleString()} pop · {sc.distance_to_phc_km} km from PHC
                        </p>
                      </div>
                      <Badge variant={sc.camp_recommended ? 'amber' : 'green'} size="sm">
                        {sc.camp_recommended ? `Camp YES (${sc.camp_needed_villages})` : 'Camp NO'}
                      </Badge>
                    </div>
                    <div className="mt-3 flex flex-wrap items-center gap-2 text-[11px] font-semibold">
                      <span className="rounded-md bg-slate-100 px-2 py-0.5 text-slate-700">
                        ANMs: {sc.available_anm_count}/{sc.anm_count} avail
                      </span>
                      <span className="rounded-md bg-slate-100 px-2 py-0.5 text-slate-700">
                        ASHAs: {sc.asha_count}
                      </span>
                      {sc.coverage_gaps > 0 && (
                        <span className="inline-flex items-center gap-1 rounded-md bg-rose-50 px-2 py-0.5 text-rose-700">
                          <AlertTriangle className="h-3 w-3" /> {sc.coverage_gaps} gap
                        </span>
                      )}
                    </div>
                  </button>
                );
              })}
            </div>

            {/* Active Sub-Centre Detail */}
            {activeSc && (
              <div className="space-y-5 lg:col-span-8">
                <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-xs">
                  <div className="flex flex-wrap items-start justify-between gap-4 border-b border-slate-100 pb-4">
                    <div>
                      <div className="text-[11px] font-extrabold uppercase tracking-wider text-blue-600">
                        {activeSc.sc_code} · Linked to {activeSc.phc_name} ({activeSc.phc_code})
                      </div>
                      <h2 className="mt-0.5 text-xl font-black text-slate-900">{activeSc.name}</h2>
                      <p className="mt-1 text-xs text-slate-500">
                        Host village: {activeSc.host_village} · {activeSc.mandal}, {activeSc.district} · {activeSc.distance_to_phc_km} km from PHC
                      </p>
                    </div>
                    <Badge variant={activeSc.camp_recommended ? 'red' : 'green'}>
                      {activeSc.camp_recommended
                        ? `ML Forecast: Camp Needed (${activeSc.camp_needed_villages}/${activeSc.village_count} villages)`
                        : 'ML Forecast: No Urgent Camp Needed'}
                    </Badge>
                  </div>

                  {/* Assigned ANMs & ASHAs summary */}
                  <div className="mt-4 grid grid-cols-1 gap-4 md:grid-cols-2">
                    <div className="rounded-2xl border border-slate-200/80 bg-slate-50/70 p-4">
                      <h4 className="mb-2 text-xs font-extrabold uppercase tracking-wider text-slate-600">
                        Assigned ANMs ({activeSc.anms.length})
                      </h4>
                      <div className="space-y-2">
                        {activeSc.anms.map((anm) => (
                          <div key={anm.anm_id} className="flex items-center justify-between gap-2 rounded-xl bg-white p-2.5 text-xs shadow-xs">
                            <div className="min-w-0">
                              <div className="truncate font-bold text-slate-900">{anm.full_name}</div>
                              <div className="text-[10px] text-slate-500">
                                {anm.anm_id} · {anm.phone} · {anm.villages_covered}
                              </div>
                            </div>
                            <select
                              value={anm.availability_status}
                              onChange={(e) =>
                                void handleAvailabilityChange(
                                  'ANM',
                                  anm.anm_id,
                                  anm.full_name,
                                  e.target.value as AvailabilityStatus,
                                )
                              }
                              className="rounded-lg border border-slate-200 bg-slate-50 px-2 py-1 text-[10px] font-bold text-slate-700"
                            >
                              {AVAILABILITY_OPTIONS.map((opt) => (
                                <option key={opt} value={opt}>
                                  {opt.replace('_', ' ')}
                                </option>
                              ))}
                            </select>
                          </div>
                        ))}
                      </div>
                    </div>

                    <div className="rounded-2xl border border-slate-200/80 bg-slate-50/70 p-4">
                      <h4 className="mb-2 text-xs font-extrabold uppercase tracking-wider text-slate-600">
                        Assigned ASHAs ({activeSc.ashas.length})
                      </h4>
                      <div className="max-h-48 space-y-2 overflow-y-auto pr-1">
                        {activeSc.ashas.map((asha) => (
                          <div key={asha.asha_id} className="flex items-center justify-between rounded-xl bg-white p-2.5 text-xs shadow-xs">
                            <div>
                              <div className="font-bold text-slate-900">{asha.full_name}</div>
                              <div className="text-[10px] text-slate-500">
                                {asha.asha_id} · {asha.villages}
                              </div>
                            </div>
                            <span className="font-mono text-[10px] text-slate-500">
                              {asha.phone || '—'}
                            </span>
                          </div>
                        ))}
                      </div>
                    </div>
                  </div>
                </div>

                {/* Villages under this Sub-Centre with ML Camp Prediction & Neighbour Fallback */}
                <div className="space-y-3">
                  <h3 className="flex items-center gap-2 text-sm font-extrabold text-slate-900">
                    <MapPin className="h-4 w-4 text-teal-600" />
                    Associated Villages & ML Camp Requirement ({activeSc.villages.length})
                  </h3>

                  {activeSc.villages.map((v) => {
                    const pred = v.camp_prediction;
                    const cov = v.coverage;
                    return (
                      <div
                        key={v.id}
                        className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs space-y-3"
                      >
                        <div className="flex flex-wrap items-start justify-between gap-3">
                          <div>
                            <div className="flex items-center gap-2">
                              <h4 className="text-base font-extrabold text-slate-900">{v.name}</h4>
                              <span className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[10px] text-slate-500">
                                {v.id}
                              </span>
                              <Badge variant={pred.camp_needed === 'YES' ? 'red' : 'green'} size="sm">
                                Camp Needed: {pred.camp_needed} ({pred.confidence_pct}%)
                              </Badge>
                            </div>
                            <p className="mt-1 text-xs text-slate-500">
                              Pop {v.total_population.toLocaleString()} · {v.total_households} HH · {v.distance_to_phc_km} km from PHC · Last camp: {v.last_camp_date || 'Overdue (50+ days)'}
                            </p>
                          </div>

                          <Button
                            size="sm"
                            variant={pred.camp_needed === 'YES' ? 'primary' : 'outline'}
                            onClick={() => openScheduleCampForVillage(activeSc, v)}
                            icon={<CalendarPlus className="h-3.5 w-3.5" />}
                          >
                            Schedule Camp
                          </Button>
                        </div>

                        {/* Village Health Metrics */}
                        <div className="grid grid-cols-2 gap-2 text-[11px] sm:grid-cols-5">
                          <div className="rounded-xl bg-pink-50/70 p-2">
                            <span className="text-pink-600 font-semibold block">Pregnant / HR</span>
                            <strong className="text-slate-900">{v.pregnant_women} / {v.high_risk_pregnancies}</strong>
                          </div>
                          <div className="rounded-xl bg-teal-50/70 p-2">
                            <span className="text-teal-600 font-semibold block">Under-5 / Maln.</span>
                            <strong className="text-slate-900">{v.children_under_5} / {v.malnutrition_cases}</strong>
                          </div>
                          <div className="rounded-xl bg-amber-50/70 p-2">
                            <span className="text-amber-600 font-semibold block">NCD / Unctrl.</span>
                            <strong className="text-slate-900">{v.ncd_patients} / {v.uncontrolled_ncd}</strong>
                          </div>
                          <div className="rounded-xl bg-rose-50/70 p-2">
                            <span className="text-rose-600 font-semibold block">Escalations</span>
                            <strong className="text-slate-900">{v.danger_escalations}</strong>
                          </div>
                          <div className="rounded-xl bg-blue-50/70 p-2">
                            <span className="text-blue-600 font-semibold block">ML Risk Score</span>
                            <strong className="text-slate-900">{pred.risk_score_pct}% ({pred.priority})</strong>
                          </div>
                        </div>

                        {/* ML Reasons */}
                        <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
                          <span className="font-bold text-slate-600">
                            Recommended: {pred.recommended_camp_type.replace(/_/g, ' ')} ·
                          </span>
                          {pred.reasons.map((r, i) => (
                            <span key={i} className="rounded-full bg-slate-100 px-2.5 py-0.5 text-slate-600">
                              {r}
                            </span>
                          ))}
                        </div>

                        {/* Neighbouring Sub-Centre Fallback Alert */}
                        {cov.has_coverage_gap && (
                          <div className="rounded-2xl border border-rose-200 bg-rose-50/70 p-4 space-y-2.5">
                            <div className="flex items-center gap-2 text-xs font-extrabold text-rose-800">
                              <AlertTriangle className="h-4 w-4 shrink-0 text-rose-600" />
                              <span>
                                Coverage Gap Detected: {cov.needs_anm_backup ? 'No available ANM' : ''}{' '}
                                {cov.needs_anm_backup && cov.needs_asha_backup ? ' & ' : ''}
                                {cov.needs_asha_backup ? 'No assigned ASHA' : ''} — Nearest Neighbouring Sub-Centre Details:
                              </span>
                            </div>

                            <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-3">
                              {cov.neighbour_centres.map((nc) => (
                                <div key={nc.sc_id} className="rounded-xl border border-rose-200/80 bg-white p-3 text-[11px] shadow-xs">
                                  <div className="flex items-center justify-between">
                                    <span className="font-extrabold text-slate-900">{nc.sc_name}</span>
                                    <span className="inline-flex items-center gap-0.5 rounded bg-blue-50 px-1.5 py-0.5 font-mono text-[10px] font-bold text-blue-700">
                                      <Compass className="h-3 w-3" />
                                      {nc.distance_km !== null ? `${nc.distance_km} km` : 'Nearby'}
                                    </span>
                                  </div>
                                  <div className="text-[10px] text-slate-500 mt-0.5">
                                    {nc.phc_name} · {nc.host_village}
                                  </div>
                                  {nc.available_anms.length > 0 && (
                                    <div className="mt-1.5 border-t border-slate-100 pt-1.5">
                                      <span className="font-bold text-emerald-700">Backup ANM: </span>
                                      {nc.available_anms[0].full_name} ({nc.available_anms[0].phone})
                                    </div>
                                  )}
                                  {nc.ashas.length > 0 && (
                                    <div className="mt-0.5 text-slate-600">
                                      <span className="font-bold">Backup ASHA: </span>
                                      {nc.ashas[0].full_name} {nc.ashas[0].phone ? `(${nc.ashas[0].phone})` : ''}
                                    </div>
                                  )}
                                </div>
                              ))}
                            </div>
                          </div>
                        )}
                      </div>
                    );
                  })}
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      {/* TAB 2: PHCs & DOCTORS */}
      {activeTab === 'phcs' && data && (
        <div className="grid grid-cols-1 gap-5 md:grid-cols-2 lg:grid-cols-3">
          {data.phcs.map((phc) => (
            <div key={phc.phc_code} className="rounded-3xl border border-slate-200 bg-white p-6 shadow-xs space-y-4">
              <div className="flex items-start justify-between">
                <div>
                  <span className="font-mono text-[10px] font-bold text-blue-600">{phc.phc_code}</span>
                  <h3 className="text-lg font-black text-slate-900">{phc.name}</h3>
                  <p className="text-xs text-slate-500">
                    {phc.mandal}, {phc.district}, {phc.state}
                  </p>
                </div>
                <Badge variant="blue" size="sm">PHC</Badge>
              </div>

              <div className="grid grid-cols-3 gap-2 rounded-2xl bg-slate-50 p-3 text-center text-xs">
                <div>
                  <div className="font-black text-slate-900">{phc.sub_centre_count}</div>
                  <div className="text-[10px] text-slate-500">Sub-Centres</div>
                </div>
                <div>
                  <div className="font-black text-slate-900">{phc.village_count}</div>
                  <div className="text-[10px] text-slate-500">Villages</div>
                </div>
                <div>
                  <div className="font-black text-slate-900">{phc.population.toLocaleString()}</div>
                  <div className="text-[10px] text-slate-500">Population</div>
                </div>
              </div>

              <div className="space-y-2 text-xs">
                <div className="flex justify-between">
                  <span className="text-slate-500">Referral CHC:</span>
                  <strong className="text-slate-800">{phc.referral_chc || '—'}</strong>
                </div>
                <div className="flex justify-between">
                  <span className="text-slate-500">ANMs / ASHAs:</span>
                  <strong className="text-slate-800">{phc.anm_count} / {phc.asha_count}</strong>
                </div>
                <div className="flex justify-between">
                  <span className="text-slate-500">Camp Needed Villages:</span>
                  <Badge variant={phc.camp_needed_villages > 0 ? 'amber' : 'green'} size="sm">
                    {phc.camp_needed_villages}
                  </Badge>
                </div>
              </div>

              <div className="border-t border-slate-100 pt-3">
                <h4 className="mb-2 text-[11px] font-extrabold uppercase tracking-wider text-slate-500">
                  Medical Officers / Doctors
                </h4>
                {phc.doctors.map((d) => (
                  <div key={d.doctor_code} className="rounded-xl border border-slate-200 bg-slate-50/70 p-3 text-xs space-y-1">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-bold text-slate-900">{d.full_name}</span>
                      <Badge variant={STATUS_STYLES[d.availability_status] || 'slate'} size="sm">
                        {d.availability_status.replace('_', ' ')}
                      </Badge>
                    </div>
                    <div className="flex items-center gap-2 text-[11px] text-slate-500">
                      <Phone className="h-3 w-3" /> {d.phone || '—'} · {d.qualification}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          ))}
        </div>
      )}

      {/* TAB 3: SEPARATE ANM / ASHA / DOCTOR PROFILES & AVAILABILITY */}
      {activeTab === 'workers' && data && (
        <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-xs space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex gap-1.5 rounded-2xl bg-slate-100 p-1">
              {(['ANM', 'ASHA', 'DOCTOR'] as const).map((t) => (
                <button
                  key={t}
                  onClick={() => setWorkerSubTab(t)}
                  className={`rounded-xl px-4 py-1.5 text-xs font-extrabold transition ${
                    workerSubTab === t ? 'bg-white text-blue-600 shadow-xs' : 'text-slate-600'
                  }`}
                >
                  {t === 'ANM'
                    ? `ANM Workers (${summary?.total_anms ?? 0})`
                    : t === 'ASHA'
                      ? `ASHA Workers (${summary?.total_ashas ?? 0})`
                      : `PHC Doctors (${summary?.total_doctors ?? 0})`}
                </button>
              ))}
            </div>
            <p className="text-xs text-slate-500">
              Changing an ANM to <strong>On Leave</strong> automatically activates neighbouring Sub-Centre backup coverage.
            </p>
          </div>

          <div className="overflow-x-auto rounded-2xl border border-slate-200">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 text-[10px] font-extrabold uppercase tracking-wider text-slate-500">
                <tr>
                  <th className="px-4 py-3">ID & Name</th>
                  <th className="px-4 py-3">Facility</th>
                  <th className="px-4 py-3">Phone</th>
                  <th className="px-4 py-3">Coverage / Role</th>
                  <th className="px-4 py-3">Availability</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {workerSubTab === 'ANM' &&
                  data.sub_centres.flatMap((sc) =>
                    sc.anms.map((anm) => (
                      <tr key={anm.anm_id} className="hover:bg-slate-50/70">
                        <td className="px-4 py-3">
                          <div className="font-bold text-slate-900">{anm.full_name}</div>
                          <div className="font-mono text-[10px] text-slate-400">{anm.anm_id} · {anm.qualification}</div>
                        </td>
                        <td className="px-4 py-3 text-slate-600">{sc.name} ({sc.phc_name})</td>
                        <td className="px-4 py-3 font-mono text-slate-600">{anm.phone}</td>
                        <td className="px-4 py-3 text-slate-600">{anm.villages_covered}</td>
                        <td className="px-4 py-3">
                          <select
                            value={anm.availability_status}
                            onChange={(e) =>
                              void handleAvailabilityChange('ANM', anm.anm_id, anm.full_name, e.target.value as AvailabilityStatus)
                            }
                            className="rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-bold"
                          >
                            {AVAILABILITY_OPTIONS.map((opt) => (
                              <option key={opt} value={opt}>{opt.replace('_', ' ')}</option>
                            ))}
                          </select>
                        </td>
                      </tr>
                    )),
                  )}

                {workerSubTab === 'ASHA' &&
                  data.sub_centres.flatMap((sc) =>
                    sc.ashas.map((asha) => (
                      <tr key={asha.asha_id} className="hover:bg-slate-50/70">
                        <td className="px-4 py-3">
                          <div className="font-bold text-slate-900">{asha.full_name}</div>
                          <div className="font-mono text-[10px] text-slate-400">{asha.asha_id}</div>
                        </td>
                        <td className="px-4 py-3 text-slate-600">{sc.name} ({sc.phc_name})</td>
                        <td className="px-4 py-3 font-mono text-slate-600">{asha.phone || '—'}</td>
                        <td className="px-4 py-3 text-slate-600">{asha.villages}</td>
                        <td className="px-4 py-3">
                          <Badge variant="green" size="sm">Active</Badge>
                        </td>
                      </tr>
                    )),
                  )}

                {workerSubTab === 'DOCTOR' &&
                  data.phcs.flatMap((phc) =>
                    phc.doctors.map((doc) => (
                      <tr key={doc.doctor_code} className="hover:bg-slate-50/70">
                        <td className="px-4 py-3">
                          <div className="font-bold text-slate-900">{doc.full_name}</div>
                          <div className="font-mono text-[10px] text-slate-400">{doc.doctor_code} · {doc.qualification}</div>
                        </td>
                        <td className="px-4 py-3 text-slate-600">{phc.name}</td>
                        <td className="px-4 py-3 font-mono text-slate-600">{doc.phone}</td>
                        <td className="px-4 py-3 text-slate-600">{doc.specialization}</td>
                        <td className="px-4 py-3">
                          <select
                            value={doc.availability_status}
                            onChange={(e) =>
                              void handleAvailabilityChange('DOCTOR', doc.doctor_code, doc.full_name, e.target.value as AvailabilityStatus)
                            }
                            className="rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-bold"
                          >
                            {['AVAILABLE', 'ON_DUTY', 'CAMP_DUTY', 'ON_LEAVE'].map((opt) => (
                              <option key={opt} value={opt}>{opt.replace('_', ' ')}</option>
                            ))}
                          </select>
                        </td>
                      </tr>
                    )),
                  )}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* TAB 4: MEDICAL CAMPS & HISTORY */}
      {activeTab === 'camps' && (
        <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-xs space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-base font-extrabold text-slate-900">
              Medical Camp Management & Historical Log
            </h3>
            <span className="text-xs text-slate-500">
              All scheduled camps automatically appear on the Schedule Calendar.
            </span>
          </div>

          <div className="overflow-x-auto rounded-2xl border border-slate-200">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 text-[10px] font-extrabold uppercase tracking-wider text-slate-500">
                <tr>
                  <th className="px-4 py-3">Camp</th>
                  <th className="px-4 py-3">Village / Sub-Centre</th>
                  <th className="px-4 py-3">Date & Doctor</th>
                  <th className="px-4 py-3">Screened / HR / Ref</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {allCamps.map((c) => (
                  <tr key={c.id} className="hover:bg-slate-50/70">
                    <td className="px-4 py-3">
                      <div className="font-bold text-slate-900">{c.title}</div>
                      <div className="font-mono text-[10px] text-slate-400">
                        {c.camp_code} · {c.camp_type_label}
                      </div>
                    </td>
                    <td className="px-4 py-3">
                      <div className="font-semibold text-slate-800">{c.village_name}</div>
                      <div className="text-[10px] text-slate-500">{c.subcentre_name || c.phc_name}</div>
                    </td>
                    <td className="px-4 py-3">
                      <div className="font-semibold text-slate-800">{c.camp_date}</div>
                      <div className="text-[10px] text-slate-500">{c.lead_doctor_name}</div>
                    </td>
                    <td className="px-4 py-3 font-mono text-slate-700">
                      {c.patients_screened} / {c.high_risk_identified} / {c.referrals_made}
                    </td>
                    <td className="px-4 py-3">
                      <Badge
                        variant={
                          c.status === 'COMPLETED' ? 'green' : c.status === 'PLANNED' ? 'blue' : 'slate'
                        }
                        size="sm"
                      >
                        {c.status}
                      </Badge>
                    </td>
                    <td className="px-4 py-3 text-right">
                      {c.status === 'PLANNED' ? (
                        <Button size="sm" variant="outline" onClick={() => void handleMarkCampComplete(c)}>
                          <CheckCircle2 className="h-3.5 w-3.5" /> Complete
                        </Button>
                      ) : (
                        <span className="text-[11px] text-slate-400">Logged</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* TAB 5: EASY CAMP CHECKER & MODEL DETAILS */}
      {activeTab === 'ml' && meta && (
        <div className="space-y-5">
          {/* Plain-Language Neon Data Summary */}
          {meta.neon_preprocessing_audit && (
            <div className="rounded-3xl border border-blue-200 bg-blue-50/60 p-5">
              <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                <h3 className="text-base font-black text-slate-900">
                  Smart Health Check — Trained on Your Neon Database
                </h3>
                <Badge variant="green" size="sm">
                  {(meta.selected_metrics.test_accuracy * 100).toFixed(1)}% Accurate · camp_predictor.pkl
                </Badge>
              </div>
              <div className="grid grid-cols-2 gap-3 text-xs sm:grid-cols-4">
                <div className="rounded-2xl bg-white p-3.5 shadow-xs">
                  <div className="text-xl font-black text-blue-700">
                    {meta.neon_preprocessing_audit.raw_members_extracted.toLocaleString()}
                  </div>
                  <div className="font-bold text-slate-600">People Checked</div>
                </div>
                <div className="rounded-2xl bg-white p-3.5 shadow-xs">
                  <div className="text-xl font-black text-teal-700">
                    {meta.neon_preprocessing_audit.households_extracted.toLocaleString()}
                  </div>
                  <div className="font-bold text-slate-600">Families Checked</div>
                </div>
                <div className="rounded-2xl bg-white p-3.5 shadow-xs">
                  <div className="text-xl font-black text-indigo-700">
                    {meta.neon_preprocessing_audit.villages_preprocessed}
                  </div>
                  <div className="font-bold text-slate-600">Villages Analyzed</div>
                </div>
                <div className="rounded-2xl bg-white p-3.5 shadow-xs">
                  <div className="text-xl font-black text-rose-700">
                    {meta.neon_preprocessing_audit.escalations_extracted}
                  </div>
                  <div className="font-bold text-slate-600">Emergency Alerts</div>
                </div>
              </div>
            </div>
          )}

          {/* Easy Camp Checker (Main Friendly Card) */}
          <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-xs space-y-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h3 className="flex items-center gap-2 text-xl font-black text-slate-900">
                  <Activity className="h-5 w-5 text-blue-600" />
                  Easy Camp Checker (YES / NO)
                </h3>
                <p className="mt-0.5 text-sm text-slate-500">
                  Enter village numbers below to quickly see if a doctor camp is needed.
                </p>
              </div>
              <Button size="md" onClick={() => void runWhatIfPrediction()} isLoading={isPredicting}>
                Check If Camp Is Needed
              </Button>
            </div>

            <div className="grid grid-cols-1 gap-4 text-sm sm:grid-cols-3">
              {[
                { key: 'high_risk_pregnancy_count', label: 'Mothers needing extra care' },
                { key: 'malnutrition_cases', label: 'Weak / underweight children' },
                { key: 'overdue_vaccine_pct', label: 'Children missed vaccine (%)' },
                { key: 'uncontrolled_ncd_count', label: 'High BP or Sugar adults' },
                { key: 'recent_danger_escalations_30d', label: 'Emergency alerts (last month)' },
                { key: 'days_since_last_camp', label: 'Days since last camp' },
                { key: 'distance_to_phc_km', label: 'Distance to hospital (km)' },
                { key: 'asha_count', label: 'ASHA workers here' },
                { key: 'anm_available', label: 'Nurse available? (1=Yes, 0=No)' },
              ].map((field) => (
                <label key={field.key} className="block rounded-2xl border border-slate-200 bg-slate-50/70 p-3">
                  <span className="mb-1.5 block text-xs font-extrabold text-slate-700">
                    {field.label}
                  </span>
                  <input
                    type="number"
                    step="any"
                    value={whatIf[field.key]}
                    onChange={(e) =>
                      setWhatIf((prev) => ({ ...prev, [field.key]: Number(e.target.value) }))
                    }
                    className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 font-mono text-sm font-black text-slate-900"
                  />
                </label>
              ))}
            </div>

            {whatIfResult && (
              <div
                className={`rounded-3xl border-2 p-5 space-y-3 ${
                  whatIfResult.camp_needed === 'YES'
                    ? 'border-rose-300 bg-rose-50'
                    : 'border-emerald-300 bg-emerald-50'
                }`}
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <div className="text-xs font-extrabold uppercase tracking-wider text-slate-500">
                      Result
                    </div>
                    <div className="text-2xl font-black text-slate-900">
                      {whatIfResult.camp_needed === 'YES'
                        ? 'YES — Arrange a Health Camp'
                        : 'NO — Village Looks Safe'}
                    </div>
                  </div>
                  <Badge variant={whatIfResult.camp_needed === 'YES' ? 'red' : 'green'}>
                    {whatIfResult.status_label || `${whatIfResult.confidence_pct}% sure`}
                  </Badge>
                </div>
                <div className="text-sm font-bold text-slate-700">
                  Best Camp Type: {whatIfResult.recommended_camp_label || whatIfResult.recommended_camp_type.replace(/_/g, ' ')} ({whatIfResult.confidence_pct}% confidence)
                </div>
                <ul className="space-y-1 text-sm text-slate-700">
                  {whatIfResult.reasons.map((r, i) => (
                    <li key={i} className="flex items-center gap-2">
                      <CheckCircle2 className="h-4 w-4 shrink-0 text-blue-600" />
                      {r}
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>

          {/* Collapsible Technical Details for Reviewers / Engineers */}
          <details className="rounded-3xl border border-slate-200 bg-white p-6 shadow-xs">
            <summary className="cursor-pointer text-sm font-extrabold text-slate-800 hover:text-blue-600">
              Show Technical Model Details (Accuracy, Feature Selection &amp; Official Sources)
            </summary>

            <div className="mt-5 grid grid-cols-1 gap-5 lg:grid-cols-2">
              <div className="space-y-4">
                <div className="grid grid-cols-2 gap-3 text-xs sm:grid-cols-4">
                  <div className="rounded-xl bg-slate-50 p-3">
                    <div className="text-[10px] font-bold uppercase text-slate-400">ROC-AUC</div>
                    <div className="text-lg font-black text-blue-600">{meta.selected_metrics.test_roc_auc}</div>
                  </div>
                  <div className="rounded-xl bg-slate-50 p-3">
                    <div className="text-[10px] font-bold uppercase text-slate-400">F1-Score</div>
                    <div className="text-lg font-black text-emerald-600">{meta.selected_metrics.test_f1}</div>
                  </div>
                  <div className="rounded-xl bg-slate-50 p-3">
                    <div className="text-[10px] font-bold uppercase text-slate-400">Precision</div>
                    <div className="text-lg font-black text-slate-900">{meta.selected_metrics.test_precision}</div>
                  </div>
                  <div className="rounded-xl bg-slate-50 p-3">
                    <div className="text-[10px] font-bold uppercase text-slate-400">Recall</div>
                    <div className="text-lg font-black text-slate-900">{meta.selected_metrics.test_recall}</div>
                  </div>
                </div>

                <div className="overflow-x-auto rounded-xl border border-slate-200">
                  <table className="w-full text-left text-xs">
                    <thead className="bg-slate-50 text-[10px] font-bold uppercase text-slate-500">
                      <tr>
                        <th className="px-3 py-2">Model</th>
                        <th className="px-3 py-2">CV AUC</th>
                        <th className="px-3 py-2">Test Acc</th>
                        <th className="px-3 py-2">Test F1</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {Object.entries(meta.model_comparison).map(([name, m]) => (
                        <tr key={name} className={name === meta.selected_model ? 'bg-blue-50/60 font-bold' : ''}>
                          <td className="px-3 py-2">{name}</td>
                          <td className="px-3 py-2 font-mono">{m.cv_roc_auc_mean}</td>
                          <td className="px-3 py-2 font-mono">{(m.test_accuracy * 100).toFixed(1)}%</td>
                          <td className="px-3 py-2 font-mono">{m.test_f1}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>

                <div className="space-y-1.5">
                  <div className="text-[11px] font-extrabold uppercase tracking-wider text-slate-500">
                    Top Selected Features
                  </div>
                  {meta.feature_importances.slice(0, 8).map((f) => (
                    <div key={f.feature} className="flex items-center gap-3 text-xs">
                      <span className="w-48 truncate font-mono text-[11px] text-slate-600">{f.feature}</span>
                      <div className="h-2 flex-1 overflow-hidden rounded-full bg-slate-100">
                        <div
                          className="h-full rounded-full bg-blue-600"
                          style={{ width: `${Math.min(100, f.importance * 360)}%` }}
                        />
                      </div>
                      <span className="w-12 text-right font-mono text-[11px] font-bold">
                        {(f.importance * 100).toFixed(1)}%
                      </span>
                    </div>
                  ))}
                </div>
              </div>

              {meta.evidence_sources && (
                <div className="space-y-3">
                  <div className="text-[11px] font-extrabold uppercase tracking-wider text-slate-500">
                    Feature Engineering Sources (MoHFW / NHM / IPHS)
                  </div>
                  {meta.evidence_sources.map((src) => (
                    <div key={src.guideline} className="rounded-2xl border border-slate-200 bg-slate-50/70 p-3.5 text-xs space-y-1">
                      <div className="font-extrabold text-slate-900">{src.guideline}</div>
                      <div className="font-mono text-[10px] text-blue-700">{src.features}</div>
                      <p className="text-slate-600">{src.rationale}</p>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </details>
        </div>
      )}

      {/* Schedule Medical Camp Modal */}
      {campModalOpen && (
        <Modal
          isOpen={campModalOpen}
          onClose={() => setCampModalOpen(false)}
          title="Schedule Outreach Medical Camp"
        >
          <form onSubmit={handleCreateCamp} className="space-y-3.5 text-xs">
            <div>
              <label className="mb-1 block font-bold text-slate-700">Camp Title *</label>
              <input
                type="text"
                required
                value={campForm.title}
                onChange={(e) => setCampForm((p) => ({ ...p, title: e.target.value }))}
                className="w-full rounded-xl border border-slate-200 px-3 py-2"
              />
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="mb-1 block font-bold text-slate-700">Camp Type</label>
                <select
                  value={campForm.camp_type}
                  onChange={(e) => setCampForm((p) => ({ ...p, camp_type: e.target.value }))}
                  className="w-full rounded-xl border border-slate-200 px-3 py-2"
                >
                  {CAMP_TYPE_OPTIONS.map((o) => (
                    <option key={o.value} value={o.value}>{o.label}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="mb-1 block font-bold text-slate-700">Target Village *</label>
                <input
                  type="text"
                  required
                  value={campForm.village_name}
                  onChange={(e) => setCampForm((p) => ({ ...p, village_name: e.target.value }))}
                  className="w-full rounded-xl border border-slate-200 px-3 py-2"
                />
              </div>
            </div>

            <div className="grid grid-cols-3 gap-3">
              <div>
                <label className="mb-1 block font-bold text-slate-700">Date *</label>
                <input
                  type="date"
                  required
                  value={campForm.camp_date}
                  onChange={(e) => setCampForm((p) => ({ ...p, camp_date: e.target.value }))}
                  className="w-full rounded-xl border border-slate-200 px-3 py-2"
                />
              </div>
              <div>
                <label className="mb-1 block font-bold text-slate-700">Start</label>
                <input
                  type="time"
                  value={campForm.start_time}
                  onChange={(e) => setCampForm((p) => ({ ...p, start_time: e.target.value }))}
                  className="w-full rounded-xl border border-slate-200 px-3 py-2"
                />
              </div>
              <div>
                <label className="mb-1 block font-bold text-slate-700">Expected</label>
                <input
                  type="number"
                  value={campForm.expected_beneficiaries}
                  onChange={(e) =>
                    setCampForm((p) => ({ ...p, expected_beneficiaries: Number(e.target.value) }))
                  }
                  className="w-full rounded-xl border border-slate-200 px-3 py-2"
                />
              </div>
            </div>

            <div>
              <label className="mb-1 block font-bold text-slate-700">Notes / ML Context</label>
              <textarea
                rows={3}
                value={campForm.outcomes_summary}
                onChange={(e) => setCampForm((p) => ({ ...p, outcomes_summary: e.target.value }))}
                className="w-full rounded-xl border border-slate-200 px-3 py-2"
              />
            </div>

            <div className="flex justify-end gap-2 pt-2">
              <Button type="button" variant="outline" onClick={() => setCampModalOpen(false)}>
                Cancel
              </Button>
              <Button type="submit" isLoading={isSavingCamp}>
                Save & Add to Calendar
              </Button>
            </div>
          </form>
        </Modal>
      )}
    </div>
  );
};

export default NetworkCampsPage;
