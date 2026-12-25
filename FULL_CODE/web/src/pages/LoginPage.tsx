import React, { useState } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import {
  ArrowLeft,
  Phone,
  KeyRound,
  Mail,
  LockKeyhole,
  AlertCircle,
  ArrowRight,
  Stethoscope,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../components/ui/Toast';
import { FacilityRole } from '../types';
import { getErrorMessage } from '../lib/api';

export const LoginPage: React.FC = () => {
  const navigate = useNavigate();
  const { loginWithEmail, loginWithOtp, requestOtp } = useAuth();
  const { success, error: toastError } = useToast();

  const [loginMethod, setLoginMethod] = useState<'email' | 'otp'>('email');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [phone, setPhone] = useState('');
  const [otp, setOtp] = useState('');
  const [otpRequested, setOtpRequested] = useState(false);
  const [role, setRole] = useState<FacilityRole>('PHC');
  const [isLoading, setIsLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsLoading(true);
    setErrorMsg(null);
    try {
      if (loginMethod === 'email') {
        await loginWithEmail(email.trim(), password, role);
        success('Signed in successfully');
        navigate('/app/dashboard');
        return;
      }

      if (!otpRequested) {
        if (!phone.trim()) {
          setErrorMsg('Enter your registered 10-digit mobile number');
          return;
        }
        await requestOtp(phone.trim(), role);
        setOtpRequested(true);
        success('Verification code generated.');
        return;
      }

      if (!/^\d{6}$/.test(otp)) {
        setErrorMsg('Enter the six-digit verification code');
        return;
      }
      await loginWithOtp(phone.trim(), otp, role);
      success('Signed in successfully');
      navigate('/app/dashboard');
    } catch (error: unknown) {
      const msg = getErrorMessage(
        error,
        'Unable to sign in. Please verify your credentials and facility role.',
      );
      setErrorMsg(msg);
      toastError(msg);
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="relative flex min-h-screen items-center justify-center bg-[#f8fafc] p-6 font-sans antialiased selection:bg-blue-500/20 sm:p-12">
      <div className="w-full max-w-[460px] animate-fade-in">
        <Link
          to="/"
          className="group mb-6 inline-flex items-center gap-2 text-xs font-extrabold text-slate-500 transition-colors hover:text-blue-600"
        >
          <ArrowLeft className="w-4 h-4 transition-transform group-hover:-translate-x-1" />
          <span>Back to home</span>
        </Link>

        {/* Form Card */}
        <div className="space-y-6 rounded-3xl border border-slate-200/90 bg-white/95 p-7 sm:p-10 shadow-2xl shadow-slate-200/50 backdrop-blur-xl">
          <div className="flex items-center gap-3 border-b border-slate-100 pb-4">
            <img
              src="/app_icon.svg"
              alt="ArogyaSathi logo"
              className="h-10 w-10 rounded-xl shadow-md shadow-teal-500/25"
            />
            <div>
              <div className="text-lg font-black text-slate-900 tracking-tight">ArogyaSathi</div>
              <div className="text-xs text-slate-500">Facility sign in</div>
            </div>
          </div>

          <div>
            <h1 className="text-2xl sm:text-3xl font-black tracking-tight text-slate-900 mt-2.5">
              Facility Sign In
            </h1>
            <p className="mt-1 text-xs text-slate-500 font-medium">
              Sign in to your facility account.
            </p>
          </div>

          {errorMsg && (
            <div
              role="alert"
              className="flex items-center gap-2.5 p-3.5 text-xs font-semibold text-rose-700 bg-rose-50 border border-rose-200 rounded-2xl animate-shake"
            >
              <AlertCircle className="w-4 h-4 shrink-0 text-rose-600" />
              <span>{errorMsg}</span>
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-5">
            {/* Facility Level Classification Switcher */}
            <div>
              <label className="mb-2 block text-xs font-extrabold text-slate-700 uppercase tracking-wider">
                Facility
              </label>
              <div className="grid grid-cols-2 gap-2 rounded-2xl border border-slate-200 bg-slate-100/70 p-1.5">
                {(
                  [
                    ['PHC', 'Primary Health Centre (PHC)'],
                    ['SUBCENTRE', 'Sub-Centre (SC)'],
                  ] as const
                ).map(([value, label]) => {
                  const isSelected = role === value;
                  return (
                    <button
                      key={value}
                      type="button"
                      onClick={() => {
                        setRole(value);
                        setLoginMethod('email');
                        setOtpRequested(false);
                        setOtp('');
                        setErrorMsg(null);
                      }}
                      className={`rounded-xl px-3 py-2.5 text-xs font-extrabold transition-all duration-200 ${
                        isSelected
                          ? 'bg-white text-blue-600 shadow-md shadow-slate-200/80 ring-1 ring-slate-200'
                          : 'text-slate-500 hover:text-slate-900 hover:bg-white/50'
                      }`}
                    >
                      {label}
                    </button>
                  );
                })}
              </div>
            </div>

            {/* Login Method Toggle */}
            <div>
              <label className="mb-2 block text-xs font-extrabold text-slate-700 uppercase tracking-wider">
                Sign-in method
              </label>
              <div className="grid grid-cols-2 gap-2 rounded-2xl border border-slate-200 bg-slate-100/70 p-1.5">
                {(
                  [
                    ['email', 'Email & Password'],
                    ['otp', 'Mobile OTP'],
                  ] as const
                ).map(([value, label]) => {
                  const isSelected = loginMethod === value;
                  return (
                    <button
                      key={value}
                      type="button"
                      onClick={() => {
                        setLoginMethod(value);
                        setOtpRequested(false);
                        setOtp('');
                        setErrorMsg(null);
                      }}
                      className={`rounded-xl px-3 py-2.5 text-xs font-extrabold transition-all duration-200 ${
                        isSelected
                          ? 'bg-white text-blue-600 shadow-md shadow-slate-200/80 ring-1 ring-slate-200'
                          : 'text-slate-500 hover:text-slate-900 hover:bg-white/50'
                      }`}
                    >
                      {label}
                    </button>
                  );
                })}
              </div>
            </div>

            {/* Form Input Fields */}
            {loginMethod === 'email' ? (
              <div className="space-y-4">
                <div>
                  <label className="mb-1.5 block text-xs font-bold text-slate-700">
                    Email address
                  </label>
                  <div className="relative">
                    <Mail className="absolute left-3.5 top-3.5 h-4 w-4 text-slate-400" />
                    <input
                      type="email"
                      required
                      aria-invalid={Boolean(errorMsg)}
                      autoComplete="username"
                      value={email}
                      onChange={(e) => setEmail(e.target.value)}
                      placeholder="name@facility.org"
                      className="w-full rounded-2xl border border-slate-200 bg-slate-50/60 py-3 pl-10 pr-4 text-xs font-semibold text-slate-900 outline-none transition placeholder:text-slate-400 focus:border-blue-600 focus:bg-white focus:ring-4 focus:ring-blue-500/15"
                    />
                  </div>
                </div>

                <div>
                  <label className="mb-1.5 block text-xs font-bold text-slate-700">Password</label>
                  <div className="relative">
                    <LockKeyhole className="absolute left-3.5 top-3.5 h-4 w-4 text-slate-400" />
                    <input
                      type="password"
                      required
                      aria-invalid={Boolean(errorMsg)}
                      autoComplete="current-password"
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      placeholder="••••••••••••"
                      className="w-full rounded-2xl border border-slate-200 bg-slate-50/60 py-3 pl-10 pr-4 text-xs font-semibold text-slate-900 outline-none transition placeholder:text-slate-400 focus:border-blue-600 focus:bg-white focus:ring-4 focus:ring-blue-500/15"
                    />
                  </div>
                </div>
              </div>
            ) : (
              <div className="space-y-4">
                <div>
                  <label className="mb-1.5 block text-xs font-bold text-slate-700">
                    Mobile number
                  </label>
                  <div className="relative">
                    <Phone className="absolute left-3.5 top-3.5 h-4 w-4 text-slate-400" />
                    <input
                      type="tel"
                      required
                      aria-invalid={Boolean(errorMsg)}
                      autoComplete="tel"
                      value={phone}
                      onChange={(e) => setPhone(e.target.value)}
                      placeholder="10-digit mobile number"
                      disabled={otpRequested}
                      className="w-full rounded-2xl border border-slate-200 bg-slate-50/60 py-3 pl-10 pr-4 text-xs font-semibold text-slate-900 outline-none transition placeholder:text-slate-400 focus:border-blue-600 focus:bg-white focus:ring-4 focus:ring-blue-500/15 disabled:opacity-50"
                    />
                  </div>
                </div>

                {otpRequested && (
                  <div className="space-y-2">
                    <label className="block text-xs font-bold text-slate-700">
                      Verification code
                    </label>
                    <div className="relative">
                      <KeyRound className="absolute left-3.5 top-3.5 h-4 w-4 text-slate-400" />
                      <input
                        type="text"
                        required
                        aria-invalid={Boolean(errorMsg)}
                        inputMode="numeric"
                        pattern="[0-9]{6}"
                        maxLength={6}
                        value={otp}
                        onChange={(e) => setOtp(e.target.value.replace(/\D/g, '').slice(0, 6))}
                        placeholder="••••••"
                        className="w-full rounded-2xl border border-slate-200 bg-slate-50/60 py-3 pl-10 pr-4 text-center text-sm font-mono tracking-[0.4em] font-black text-slate-900 outline-none transition focus:border-blue-600 focus:bg-white focus:ring-4 focus:ring-blue-500/15"
                      />
                    </div>
                    <button
                      type="button"
                      onClick={() => {
                        setOtpRequested(false);
                        setOtp('');
                      }}
                      className="text-xs font-bold text-blue-600 hover:text-blue-700"
                    >
                      Change mobile number
                    </button>
                  </div>
                )}
              </div>
            )}

            {/* Submit Button */}
            <button
              type="submit"
              disabled={isLoading}
              className="group relative w-full overflow-hidden rounded-2xl bg-gradient-to-r from-blue-600 via-indigo-600 to-blue-700 py-3.5 text-xs sm:text-sm font-black text-white shadow-xl shadow-blue-600/30 transition-all duration-200 hover:from-blue-500 hover:to-indigo-500 hover:shadow-2xl hover:shadow-blue-600/40 hover:-translate-y-0.5 active:translate-y-0 disabled:opacity-50 disabled:cursor-not-allowed"
            >
              <div className="flex items-center justify-center gap-2">
                {isLoading ? (
                  <div className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin" />
                ) : (
                  <Stethoscope className="w-4 h-4" />
                )}
                <span>
                  {isLoading
                    ? 'Authenticating...'
                    : loginMethod === 'email'
                      ? 'Sign in'
                      : otpRequested
                        ? 'Verify Code & Enter'
                        : 'Send Verification Code'}
                </span>
                {!isLoading && (
                  <ArrowRight className="w-4 h-4 transition-transform group-hover:translate-x-1" />
                )}
              </div>
            </button>
          </form>
        </div>
      </div>
    </div>
  );
};

export default LoginPage;
