import React, { useState } from "react";
import { Link } from "react-router-dom";
import { requestPasswordReset } from "../services/api";

export default function ForgotPassword() {
  const [email, setEmail] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");
    setMessage("");
    setBusy(true);
    try {
      const response = await requestPasswordReset(email);
      setMessage(response.data.message);
    } catch (requestError) {
      setError(
        requestError.response?.data?.detail ||
          "Unable to request a password reset.",
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="auth-page">
      <form className="auth-card" onSubmit={handleSubmit}>
        <h1>Reset password</h1>
        <p className="muted">
          Enter your account email and we will send a reset link.
        </p>
        {message && <div className="success-box">{message}</div>}
        {error && <div className="error-box">{error}</div>}
        <label>Email</label>
        <input
          type="email"
          value={email}
          onChange={(event) => setEmail(event.target.value)}
          required
        />
        <button className="btn btn-primary" type="submit" disabled={busy}>
          {busy ? "Sending…" : "Send reset link"}
        </button>
        <p className="muted auth-footer">
          <Link to="/login">Back to sign in</Link>
        </p>
      </form>
    </div>
  );
}
