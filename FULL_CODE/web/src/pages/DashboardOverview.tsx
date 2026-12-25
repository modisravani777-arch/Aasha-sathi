import React, { useState, useEffect, useCallback } from 'react';
import {
  Users,
  ClipboardList,
  Package,
  MapPin,
  Plus,
  HeartPulse,
  Baby,
  Activity,
  AlertTriangle,
  Tent,
  CalendarDays,
  ArrowRight,
  RefreshCw,
  CheckCircle2,
  Phone,
  Stethoscope,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import { Button } from '../components/ui/Button';
import { useAuth } from '../context/AuthContext';
import { api, getErrorMessage } from '../lib/api';
import { useToast } from '../components/ui/Toast';
import { DashboardStats, NetworkHierarchyResponse } from '../types';

export const DashboardOverview: React.FC = () => {
  const { facility, username } = useAuth();
  const { error: toastError } = useToast();

  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [network, setNetwork] = useState<NetworkHierarchyResponse | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  const loadData = useCallback(async () => {
    setIsLoading(true);
    try {
      const [dashStats, netData] = await Promise.all([
        api.getDashboardStats(),
        api.getNetworkHierarchy().catch(() => null),
      ]);
      setStats(dashStats);
      setNetwork(netData);
    } catch (error: unknown) {
      toastError(getErrorMessage(error, 'Could not load health summary'));
    } finally {
      setIsLoading(false);
    }
  }, [toastError]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const hour = new Date().getHours();
  const greeting = hour < 12 ? 'Good morning' : hour < 17 ? 'Good afternoon' : 'Good evening';

  const netSum = network?.summary;
  const kpis = stats?.kpis;

  // Pick urgent villages that need a camp most
  const urgentVillages = (network?.sub_centres || [])
    .flatMap((sc) =>
      sc.villages
        .filter((v) => v.camp_prediction.camp_needed === 'YES')
        .map((v) => ({ scName: sc.name, scCode: sc.sc_code, v })),
    )
    .sort((a, b) => b.v.camp_prediction.risk_score_pct - a.v.camp_prediction.risk_score_pct)
    .slice(0, 3);

  const gapVillages = (network?.sub_centres || []).flatMap((sc) =>
    sc.villages
      .filter((v) => v.coverage.has_coverage_gap)
      .map((v) => ({ scName: sc.name, v })),
  );

  return (
    <div className="mx-auto max-w-6xl space-y-6 pb-12 animate-fade-in">
      {/* Simple, Warm Welcome Header */}
      <div className="flex flex-col gap-4 rounded-3xl bg-gradient-to-r from-blue-600 via-indigo-600 to-teal-500 p-6 text-white shadow-lg sm:flex-row sm:items-center sm:justify-between sm:p-8">
        <div className="space-y-1.5">
          <div className="inline-flex items-center gap-2 rounded-full bg-white/20 px-3 py-1 text-xs font-bold backdrop-blur-sm">
            <span className="h-2 w-2 rounded-full bg-emerald-300" />
            {facility?.name || 'ArogyaSathi Health Centre'}
          </div>
          <h1 className="text-2xl font-black tracking-tight sm:text-3xl">
            {greeting}, {username.split('@')[0] || 'Health Team'}!
          </h1>
          <p className="max-w-xl text-sm font-medium text-blue-50">
            See which villages need a doctor camp, check mothers &amp; children, and find backup nurses — all in one easy place.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <Button
            variant="outline"
            size="sm"
            onClick={() => void loadData()}
            disabled={isLoading}
            className="border-white/40 bg-white/15 text-white hover:bg-white/25 hover:text-white"
          >
            <RefreshCw className={`h-4 w-4 ${isLoading ? 'animate-spin' : ''}`} />
            Refresh
          </Button>
          <Link
            to="/app/network"
            className="inline-flex items-center gap-2 rounded-2xl bg-white px-5 py-2.5 text-sm font-extrabold text-blue-700 shadow-md transition hover:-translate-y-0.5 hover:bg-blue-50"
          >
            <Tent className="h-4 w-4" />
            Check Camps
          </Link>
        </div>
      </div>

      {/* Traffic-Light Status Strip: What Needs Attention Today? */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <Link
          to="/app/network"
          className="group rounded-3xl border-2 border-rose-200 bg-rose-50 p-5 transition hover:-translate-y-0.5 hover:shadow-md"
        >
          <div className="flex items-center justify-between">
            <span className="rounded-full bg-rose-600 px-3 py-1 text-xs font-extrabold text-white">
              Urgent
            </span>
            <Tent className="h-7 w-7 text-rose-600" />
          </div>
          <div className="mt-4 text-3xl font-black text-rose-900">
            {netSum ? `${netSum.camp_needed_villages} Villages` : '—'}
          </div>
          <p className="mt-1 text-sm font-semibold text-rose-800">
            Need a Health Camp Soon (YES)
          </p>
          <div className="mt-3 inline-flex items-center gap-1 text-xs font-extrabold text-rose-700">
            See village list <ArrowRight className="h-3.5 w-3.5 transition group-hover:translate-x-1" />
          </div>
        </Link>

        <Link
          to="/app/network"
          className={`group rounded-3xl border-2 p-5 transition hover:-translate-y-0.5 hover:shadow-md ${
            (netSum?.coverage_gap_villages ?? 0) > 0
              ? 'border-amber-300 bg-amber-50'
              : 'border-emerald-200 bg-emerald-50'
          }`}
        >
          <div className="flex items-center justify-between">
            <span
              className={`rounded-full px-3 py-1 text-xs font-extrabold text-white ${
                (netSum?.coverage_gap_villages ?? 0) > 0 ? 'bg-amber-600' : 'bg-emerald-600'
              }`}
            >
              {(netSum?.coverage_gap_villages ?? 0) > 0 ? 'Needs Nurse' : 'All Covered'}
            </span>
            {(netSum?.coverage_gap_villages ?? 0) > 0 ? (
              <AlertTriangle className="h-7 w-7 text-amber-600" />
            ) : (
              <CheckCircle2 className="h-7 w-7 text-emerald-600" />
            )}
          </div>
          <div className="mt-4 text-3xl font-black text-slate-900">
            {netSum ? `${netSum.coverage_gap_villages} Village` : '—'}
          </div>
          <p className="mt-1 text-sm font-semibold text-slate-700">
            {(netSum?.coverage_gap_villages ?? 0) > 0
              ? 'Missing nurse — backup centre ready'
              : 'Every village has nurse & ASHA'}
          </p>
          <div className="mt-3 inline-flex items-center gap-1 text-xs font-extrabold text-amber-800">
            See backup nurse <ArrowRight className="h-3.5 w-3.5 transition group-hover:translate-x-1" />
          </div>
        </Link>

        <Link
          to="/app/calendar"
          className="group rounded-3xl border-2 border-emerald-200 bg-emerald-50 p-5 transition hover:-translate-y-0.5 hover:shadow-md"
        >
          <div className="flex items-center justify-between">
            <span className="rounded-full bg-emerald-600 px-3 py-1 text-xs font-extrabold text-white">
              Scheduled
            </span>
            <CalendarDays className="h-7 w-7 text-emerald-600" />
          </div>
          <div className="mt-4 text-3xl font-black text-emerald-900">
            {netSum ? `${netSum.total_camps} Camps` : '—'}
          </div>
          <p className="mt-1 text-sm font-semibold text-emerald-800">
            Planned &amp; Completed Health Camps
          </p>
          <div className="mt-3 inline-flex items-center gap-1 text-xs font-extrabold text-emerald-700">
            Open calendar <ArrowRight className="h-3.5 w-3.5 transition group-hover:translate-x-1" />
          </div>
        </Link>
      </div>

      {/* Big Easy-to-Read Quick Action Tiles */}
      <div className="space-y-3">
        <h2 className="text-lg font-black text-slate-900">What do you want to do?</h2>
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          {[
            { label: 'Add Patient Checkup', sub: 'New health record', to: '/app/registers', icon: Plus, color: 'bg-blue-600 text-white' },
            { label: 'Mothers & Babies', sub: 'Check ANC & vaccines', to: '/app/registers', icon: Baby, color: 'bg-pink-500 text-white' },
            { label: 'Check Medicines', sub: 'Stock & vaccines', to: '/app/inventory', icon: Package, color: 'bg-amber-500 text-white' },
            { label: 'Call Staff / Team', sub: 'Doctors, ANMs, ASHAs', to: '/app/network', icon: Phone, color: 'bg-teal-600 text-white' },
          ].map((action) => (
            <Link
              key={action.label}
              to={action.to}
              className="flex flex-col items-start gap-3 rounded-3xl border border-slate-200 bg-white p-5 shadow-xs transition hover:-translate-y-0.5 hover:border-blue-300 hover:shadow-md"
            >
              <div className={`rounded-2xl p-3 ${action.color} shadow-sm`}>
                <action.icon className="h-6 w-6" />
              </div>
              <div>
                <div className="text-sm font-extrabold text-slate-900">{action.label}</div>
                <div className="text-xs text-slate-500">{action.sub}</div>
              </div>
            </Link>
          ))}
        </div>
      </div>

      {/* Simple Numbers Overview */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        {[
          {
            label: 'Total People',
            value: (netSum ? netSum.total_villages : kpis?.total_villages ?? 0) + ' Villages',
            sub: `${(kpis?.catchment_population ?? 0).toLocaleString()} citizens`,
            icon: MapPin,
            tint: 'bg-teal-50 text-teal-700',
          },
          {
            label: 'Pregnant Mothers',
            value: (kpis?.anc_records ?? 0).toLocaleString(),
            sub: 'Active ANC care',
            icon: HeartPulse,
            tint: 'bg-pink-50 text-pink-700',
          },
          {
            label: 'BP & Sugar Patients',
            value: (kpis?.ncd_records ?? 0).toLocaleString(),
            sub: 'Need regular checkup',
            icon: Activity,
            tint: 'bg-amber-50 text-amber-700',
          },
          {
            label: 'Health Workers',
            value: `${netSum?.total_doctors ?? 3} Doc · ${netSum?.total_anms ?? 13} ANM · ${netSum?.total_ashas ?? 38} ASHA`,
            sub: 'Across all centres',
            icon: Stethoscope,
            tint: 'bg-blue-50 text-blue-700',
          },
        ].map((item) => (
          <div key={item.label} className="rounded-3xl border border-slate-200/80 bg-white p-5 shadow-xs">
            <div className={`inline-flex rounded-xl p-2 ${item.tint}`}>
              <item.icon className="h-5 w-5" />
            </div>
            <div className="mt-3 text-lg font-black text-slate-900 sm:text-xl">{item.value}</div>
            <div className="text-xs font-bold text-slate-600">{item.label}</div>
            <div className="text-[11px] text-slate-400">{item.sub}</div>
          </div>
        ))}
      </div>

      {/* Top Villages Needing Attention Right Now */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-xs">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h2 className="text-lg font-black text-slate-900">Top Villages Needing a Camp</h2>
              <p className="text-xs text-slate-500">Smart computer check from live health records</p>
            </div>
            <Link to="/app/network" className="text-xs font-extrabold text-blue-600 hover:underline">
              View all →
            </Link>
          </div>

          <div className="space-y-3">
            {urgentVillages.length === 0 ? (
              <div className="rounded-2xl bg-emerald-50 p-4 text-sm font-semibold text-emerald-800">
                All villages look safe right now! No urgent camp needed.
              </div>
            ) : (
              urgentVillages.map(({ scName, v }) => (
                <div
                  key={v.id}
                  className="flex flex-col gap-2 rounded-2xl border border-rose-200 bg-rose-50/60 p-4 sm:flex-row sm:items-center sm:justify-between"
                >
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="text-base font-black text-slate-900">{v.name}</span>
                      <span className="rounded-full bg-rose-600 px-2.5 py-0.5 text-[11px] font-extrabold text-white">
                        YES — Camp Needed
                      </span>
                    </div>
                    <p className="mt-1 text-xs font-medium text-slate-600">
                      {scName} · {v.camp_prediction.reasons.slice(0, 2).join(' · ')}
                    </p>
                  </div>
                  <Link
                    to="/app/network"
                    className="shrink-0 rounded-xl bg-white px-3.5 py-2 text-xs font-extrabold text-rose-700 shadow-xs ring-1 ring-rose-200 hover:bg-rose-100"
                  >
                    Plan Camp
                  </Link>
                </div>
              ))
            )}
          </div>
        </div>

        <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-xs">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h2 className="text-lg font-black text-slate-900">Backup Nurse Help</h2>
              <p className="text-xs text-slate-500">When a village nurse is on leave, call the nearest centre</p>
            </div>
            <Link to="/app/network" className="text-xs font-extrabold text-blue-600 hover:underline">
              Open centres →
            </Link>
          </div>

          {gapVillages.length === 0 ? (
            <div className="flex items-center gap-3 rounded-2xl bg-emerald-50 p-4 text-sm font-semibold text-emerald-800">
              <CheckCircle2 className="h-5 w-5 shrink-0 text-emerald-600" />
              Every village currently has an available nurse (ANM) and ASHA worker.
            </div>
          ) : (
            <div className="space-y-3">
              {gapVillages.slice(0, 2).map(({ scName, v }) => {
                const nearest = v.coverage.neighbour_centres[0];
                return (
                  <div key={v.id} className="rounded-2xl border border-amber-200 bg-amber-50/70 p-4 space-y-2">
                    <div className="flex items-center gap-2 text-sm font-black text-amber-900">
                      <AlertTriangle className="h-4 w-4 text-amber-600" />
                      {v.name} ({scName}) — Nurse on Leave
                    </div>
                    {nearest && (
                      <div className="rounded-xl bg-white p-3 text-xs text-slate-700 shadow-xs">
                        <div className="font-extrabold text-slate-900">
                          Nearest Help: {nearest.sc_name} ({nearest.distance_km} km away)
                        </div>
                        {nearest.available_anms[0] && (
                          <div className="mt-1 flex items-center gap-1.5 font-semibold text-emerald-700">
                            <Phone className="h-3.5 w-3.5" />
                            {nearest.available_anms[0].full_name}: {nearest.available_anms[0].phone}
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          )}

          {/* Extra helpful navigation pills */}
          <div className="mt-4 flex flex-wrap gap-2 border-t border-slate-100 pt-4">
            <Link to="/app/registers" className="inline-flex items-center gap-1.5 rounded-xl bg-slate-100 px-3 py-1.5 text-xs font-bold text-slate-700 hover:bg-slate-200">
              <ClipboardList className="h-3.5 w-3.5" /> Health Records
            </Link>
            <Link to="/app/staff" className="inline-flex items-center gap-1.5 rounded-xl bg-slate-100 px-3 py-1.5 text-xs font-bold text-slate-700 hover:bg-slate-200">
              <Users className="h-3.5 w-3.5" /> All Staff
            </Link>
            <Link to="/app/reports" className="inline-flex items-center gap-1.5 rounded-xl bg-slate-100 px-3 py-1.5 text-xs font-bold text-slate-700 hover:bg-slate-200">
              Reports
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
};

export default DashboardOverview;
