import { useState, type FormEvent } from "react";
import { login } from "./api";

export default function Login({ onSuccess }: { onSuccess: () => Promise<void> }) {
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    setBusy(true);
    setError("");
    try {
      await login(String(data.get("username")), String(data.get("password")));
      await onSuccess();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="login">
      <div className="pitch">
        <p className="brand">Salesboard</p>
        <h2>Every region’s sales, in one place.</h2>
        <p>Upload a CSV, check the numbers and export the report.</p>
      </div>
      <form onSubmit={submit}>
        <h1>Sign in</h1>
        <label>Username <input name="username" required autoComplete="username" /></label>
        <label>Password <input name="password" type="password" required autoComplete="current-password" /></label>
        {error && <p role="alert">{error}</p>}
        <button className="primary" disabled={busy}>{busy ? "Signing in…" : "Sign in"}</button>
      </form>
    </div>
  );
}
