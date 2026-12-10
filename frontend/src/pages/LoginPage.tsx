import { KeyRound, Loader2, ShieldCheck, TrainFront } from "lucide-react";
import { useState, type FormEvent } from "react";
import { Navigate, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../lib/auth";

export default function LoginPage() {
  const { user, login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  if (user) return <Navigate to={user.home} replace />;

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const me = await login(username.trim(), password);
      navigate((location.state as { from?: string } | null)?.from ?? me.home, { replace: true });
    } catch (err) {
      setError((err as Error).message || "Ошибка входа");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="grid min-h-screen lg:grid-cols-2">
      <div className="relative hidden overflow-hidden bg-[#1C1C1F] text-white lg:block">
        <svg className="absolute inset-0 h-full w-full" viewBox="0 0 800 900" preserveAspectRatio="xMidYMid slice" aria-hidden>
          <polygon points="420,0 800,0 800,900 120,900" fill="#232327" />
          <polygon points="560,0 640,0 220,900 140,900" fill="#E21A1A" />
          <polygon points="690,0 720,0 300,900 270,900" fill="#E21A1A" opacity="0.55" />
          <g stroke="#ffffff" strokeOpacity="0.05">
            {Array.from({ length: 14 }).map((_, i) => (
              <line key={i} x1={0} y1={i * 70} x2={800} y2={i * 70} />
            ))}
          </g>
        </svg>
        <div className="relative flex h-full flex-col justify-between p-12">
          <div className="flex items-center gap-3">
            <div className="grid h-10 w-10 place-items-center rounded-lg bg-brand"><TrainFront className="h-5 w-5" /></div>
            <span className="text-sm font-semibold tracking-[0.2em] text-white/80">РЖД</span>
          </div>
          <div className="max-w-md">
            <h1 className="text-5xl font-bold leading-tight tracking-tight">Рейтинг сотрудника</h1>
            <p className="mt-4 text-lg text-white/70">Станции 3–5 классов · ДЦС</p>
            <ul className="mt-10 space-y-3 text-sm text-white/70">
              <li className="flex gap-3"><span className="mt-1.5 h-1.5 w-1.5 rounded-full bg-brand" />21 показатель из 14 корпоративных систем — на одном экране</li>
              <li className="flex gap-3"><span className="mt-1.5 h-1.5 w-1.5 rounded-full bg-brand" />Сравнение с нормой 80% и станциями своего класса</li>
              <li className="flex gap-3"><span className="mt-1.5 h-1.5 w-1.5 rounded-full bg-brand" />Данные обновляются автоматически в течение дня</li>
            </ul>
          </div>
          <div aria-hidden />
        </div>
      </div>

      <div className="flex items-center justify-center bg-white px-6 py-12">
        <form onSubmit={submit} className="w-full max-w-sm">
          <div className="mb-8 lg:hidden">
            <div className="text-sm font-bold text-brand">РЖД</div>
            <div className="text-2xl font-bold">Рейтинг сотрудника</div>
          </div>
          <h2 className="text-2xl font-semibold">Вход в кабинет</h2>

          <label className="mt-8 block text-sm font-medium" htmlFor="username">Логин</label>
          <input id="username" className="input mt-1.5 h-11 w-full" autoComplete="username" value={username}
                 onChange={(e) => setUsername(e.target.value)} placeholder="Введите логин" required />
          <label className="mt-4 block text-sm font-medium" htmlFor="password">Пароль</label>
          <input id="password" type="password" className="input mt-1.5 h-11 w-full" autoComplete="current-password"
                 value={password} onChange={(e) => setPassword(e.target.value)} placeholder="Введите пароль" required />

          {error && <div className="mt-4 rounded-lg bg-low-soft px-3 py-2 text-sm text-low-text">{error}</div>}

          <button type="submit" disabled={busy} className="btn-primary mt-6 h-11 w-full text-[15px]">
            {busy && <Loader2 className="h-4 w-4 animate-spin" />} Войти
          </button>
          <div className="mt-6 text-xs font-medium text-ink-mute">Демо-доступ</div>
          <div className="mt-2 grid grid-cols-2 gap-2">
            {[
              { u: "chief", label: "Начальник станции" },
              { u: "dcs", label: "Руководитель ДЦС" },
            ].map((d) => (
              <button key={d.u} type="button" className={`btn-ghost h-auto flex-col gap-0.5 px-2 py-2 text-xs ${username === d.u ? "border-primary bg-primary-soft" : ""}`}
                      onClick={() => { setUsername(d.u); setPassword("demo123"); }}>
                <KeyRound className="h-3.5 w-3.5 text-ink-mute" />{d.label}
              </button>
            ))}
          </div>

          <div className="mt-6 flex gap-3 rounded-lg border border-line bg-slate-50 p-3 text-xs text-ink-soft">
            <ShieldCheck className="h-4 w-4 shrink-0 text-ink-mute" />
            <span>Демонстрационные данные. Пароль для всех ролей: <b className="num">demo123</b>.</span>
          </div>
        </form>
      </div>
    </div>
  );
}
