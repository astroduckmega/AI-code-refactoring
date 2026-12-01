import React, { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { confirmPasswordReset } from "../services/api";

export default function ResetPassword() {
  const [searchParams] = useSearchParams();
  const token = searchParams.get("token") || "";
  const [password, setPassword] = useState("");
  const [confirmation, setConfirmation] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");
    setMessage("");
    if (password !== confirmation) {
      setError("Passwords do not match.");
      return;
    }
    setBusy(true);
    try {
      const response = await confirmPasswordReset(token, password);
      setMessage(response.data.message);
      setPassword("");
      setConfirmation("");
    } catch (requestError) {
      setError(
        requestError.response?.data?.detail || "Unable to reset password.",
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="auth-page">
      <form className="auth-card" onSubmit={handleSubmit}>
        <h1>Choose a new password</h1>
        {message && <div className="success-box">{message}</div>}
        {error && <div className="error-box">{error}</div>}
        <label>New password</label>
        <input
          type="password"
          value={password}
          onChange={(event) => setPassword(event.target.value)}
          minLength={8}
          required
        />
        <label>Confirm password</label>
        <input
          type="password"
          value={confirmation}
          onChange={(event) => setConfirmation(event.target.value)}
          minLength={8}
          required
        />
        <button
          className="btn btn-primary"
          type="submit"
          disabled={busy || !token}
        >
          {busy ? "Updating…" : "Update password"}
        </button>
        <p className="muted auth-footer">
          <Link to="/login">Back to sign in</Link>
        </p>
      </form>
    </div>
  );
}
