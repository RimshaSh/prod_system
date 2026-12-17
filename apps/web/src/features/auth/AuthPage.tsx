import { useState, type FormEvent } from "react";
import { Navigate } from "react-router-dom";
import { useAuth } from "../../lib/auth";
import { btn, ErrorText, input } from "../../components/ui";

export default function AuthPage({ mode }: { mode: "login" | "register" }) {
  const { user, login, register } = useAuth();
  const [email, setEmail] = useState("");
  const [name, setName] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);

  if (user) return <Navigate to="/" replace />;

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      if (mode === "login") await login(email, password);
      else await register(email, name, password);
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-100">
      <form onSubmit={submit} className="w-full max-w-sm space-y-3 rounded-lg bg-white p-6 shadow">
        <h1 className="text-xl font-semibold">🚨 {mode === "login" ? "Sign in" : "Create account"}</h1>
        {mode === "register" && (
          <label className="block text-sm">
            Name
            <input className={input} value={name} onChange={(e) => setName(e.target.value)} required />
          </label>
        )}
        <label className="block text-sm">
          Email
          <input className={input} type="email" value={email} onChange={(e) => setEmail(e.target.value)} required />
        </label>
        <label className="block text-sm">
          Password
          <input className={input} type="password" value={password} onChange={(e) => setPassword(e.target.value)} required />
        </label>
        <ErrorText error={error} />
        <button type="submit" className={`${btn} w-full`} disabled={busy}>
          {mode === "login" ? "Sign in" : "Register"}
        </button>
        <p className="text-center text-sm">
          {mode === "login" ? (
            <a className="text-blue-700" href="/register">Need an account? Register</a>
          ) : (
            <a className="text-blue-700" href="/login">Have an account? Sign in</a>
          )}
        </p>
      </form>
    </div>
  );
}
