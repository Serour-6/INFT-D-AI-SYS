import { motion, useReducedMotion } from "motion/react";
import { useState, type FormEvent } from "react";
import { Navigate, useLocation, useNavigate } from "react-router-dom";
import { OrbRing } from "../components/Orb";
import { Wordmark } from "../components/Shell";
import { Button, ErrorNote, Field } from "../components/ui";
import { useSession } from "../lib/session";

export default function SignIn() {
  const { user, signIn } = useSession();
  const navigate = useNavigate();
  const location = useLocation();
  const reduce = useReducedMotion();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const from = (location.state as { from?: string } | null)?.from ?? "/";

  if (user) return <Navigate to={from} replace />;

  async function submit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      await signIn(email.trim(), password);
      navigate(from, { replace: true });
    } catch (err) {
      setError((err as Error).message);
      setBusy(false);
    }
  }

  return (
    <div className="min-h-[100svh] bg-background">
      <a href="#signin" className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-50 focus:rounded-full focus:bg-black focus:px-4 focus:py-2 focus:text-white">
        Skip to sign in
      </a>
      <div className="relative mx-auto flex min-h-[100svh] max-w-[1100px] flex-col items-center justify-center overflow-hidden px-5 py-16">
        {/* Orbit: large around the form on wide screens, smaller around the wordmark on phones */}
        <div className="relative hidden h-[840px] w-full md:block">
          <OrbRing radius={350} orbSize={120} count={9} />
          <div className="absolute top-1/2 left-1/2 w-[320px] -translate-x-1/2 -translate-y-1/2">
            <Intro reduce={!!reduce} />
            <Form {...{ email, setEmail, password, setPassword, error, busy, submit }} />
            <DemoAccounts onPick={(e, p) => { setEmail(e); setPassword(p); setError(null); }} />
          </div>
        </div>
        <div className="w-full md:hidden">
          <div className="relative mx-auto h-[300px] w-full">
            <OrbRing radius={128} orbSize={60} count={8} />
            <div className="absolute top-1/2 left-1/2 w-[200px] -translate-x-1/2 -translate-y-1/2 text-center"><Wordmark className="text-[44px]" /></div>
          </div>
          <div className="mx-auto mt-6 max-w-content">
            <p className="mb-8 text-center text-muted text-balance">Default risk estimates for credit officers. A person makes every credit decision.</p>
            <Form {...{ email, setEmail, password, setPassword, error, busy, submit }} />
            <DemoAccounts onPick={(e, p) => { setEmail(e); setPassword(p); setError(null); }} />
          </div>
        </div>
      </div>
    </div>
  );
}

function Intro({ reduce }: { reduce: boolean }) {
  return (
    <motion.div
      initial={reduce ? false : { opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.6, delay: 0.1 }}
      className="mb-6 text-center"
    >
      <Wordmark className="text-[52px]" />
      <p className="mt-3 text-[15px] leading-6 text-muted text-balance">Default risk estimates for credit officers. A person makes every credit decision.</p>
    </motion.div>
  );
}

function Form({ email, setEmail, password, setPassword, error, busy, submit }: {
  email: string; setEmail: (v: string) => void; password: string; setPassword: (v: string) => void;
  error: string | null; busy: boolean; submit: (e: FormEvent) => void;
}) {
  return (
    <form id="signin" onSubmit={submit} className="grid gap-4" noValidate>
      <Field label="Work email">
        {(id) => <input id={id} className="input" type="email" autoComplete="username" required value={email} onChange={(e) => setEmail(e.target.value)} />}
      </Field>
      <Field label="Password">
        {(id) => <input id={id} className="input" type="password" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} />}
      </Field>
      {error && <ErrorNote>{error}</ErrorNote>}
      <Button type="submit" busy={busy} disabled={!email || !password} className="mt-1 w-full">Sign in</Button>
    </form>
  );
}

function DemoAccounts({ onPick }: { onPick: (email: string, password: string) => void }) {
  const { config } = useSession();
  if (!config?.demo_mode || config.demo_accounts.length === 0) return null;
  return (
    <div className="mt-5 text-center text-[13px] text-muted">
      <p>Demo accounts, synthetic data only</p>
      <div className="mt-2 flex flex-wrap justify-center gap-2">
        {config.demo_accounts.map((a) => (
          <button key={a.email} type="button" onClick={() => onPick(a.email, a.password)}
            className="rounded-full bg-[#f1f0ec] px-3 py-1 font-medium text-heading hover:bg-[#e8e7e2]">
            Use {a.role === "admin" ? "administrator" : "officer"}
          </button>
        ))}
      </div>
    </div>
  );
}
