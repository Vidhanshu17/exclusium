import { useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

export default function AuthPage() {
  const [mode, setMode] = useState("login");
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const { login, register } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const redirectTo = location.state?.from || "/";

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      if (mode === "login") {
        await login(email, password);
      } else {
        await register(fullName, email, password);
      }
      navigate(redirectTo, { replace: true });
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="mx-auto flex min-h-[calc(100vh-110px)] max-w-md items-center px-4 py-10">
      <div className="neo-card relative w-full p-7 shadow-neo-lg">
        <span className="absolute -right-4 -top-4 flex h-10 w-10 items-center justify-center rounded-full border-2 border-[#18181B] bg-[#F7C948] text-lg shadow-neo-sm">
          ✦
        </span>

        <span className="neo-pill bg-[#6C5CE7] text-white">
          ⚡ EXCLUSIUM ACCOUNT
        </span>

        <h1 className="mt-4 font-display text-3xl uppercase leading-none text-[#18181B]">
          {mode === "login" ? "SIGN IN TO EXCLUSIUM" : "CREATE YOUR ACCOUNT"}
        </h1>
        <p className="mt-2 text-sm font-medium text-[#18181B]/70">
          {mode === "login"
            ? "Lock live seats, apply promo & gift cards, and manage your passes."
            : "Join Exclusium for real-time movies, concerts, plays, and sports."}
        </p>

        <div className="mt-5 grid grid-cols-2 gap-2 rounded-xl border-2 border-[#18181B] bg-[#FDF6E3] p-1">
          <button
            type="button"
            onClick={() => {
              setMode("login");
              setError("");
            }}
            className={`rounded-lg py-2 text-sm font-bold transition ${
              mode === "login"
                ? "border-2 border-[#18181B] bg-[#FF6B57] text-white shadow-neo-sm"
                : "text-[#18181B]/70"
            }`}
          >
            Sign In
          </button>
          <button
            type="button"
            onClick={() => {
              setMode("register");
              setError("");
            }}
            className={`rounded-lg py-2 text-sm font-bold transition ${
              mode === "register"
                ? "border-2 border-[#18181B] bg-[#189A8E] text-white shadow-neo-sm"
                : "text-[#18181B]/70"
            }`}
          >
            Register
          </button>
        </div>

        {error && (
          <div className="mt-4 rounded-xl border-2 border-[#18181B] bg-[#FF6B57]/20 px-3.5 py-2.5 text-sm font-bold text-[#991B1B]">
            ⚠ {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="mt-5 space-y-4">
          {mode === "register" && (
            <div>
              <label className="block text-xs font-bold uppercase tracking-wide">
                Full Name
              </label>
              <input
                type="text"
                required
                minLength={2}
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder="Rohan Verma"
                className="mt-1.5 w-full rounded-xl border-2 border-[#18181B] bg-white px-3.5 py-2.5 text-sm font-medium outline-none"
              />
            </div>
          )}

          <div>
            <label className="block text-xs font-bold uppercase tracking-wide">
              Email Address
            </label>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="you@example.com"
              className="mt-1.5 w-full rounded-xl border-2 border-[#18181B] bg-white px-3.5 py-2.5 text-sm font-medium outline-none"
            />
          </div>

          <div>
            <label className="block text-xs font-bold uppercase tracking-wide">
              Password
            </label>
            <input
              type="password"
              required
              minLength={6}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••"
              className="mt-1.5 w-full rounded-xl border-2 border-[#18181B] bg-white px-3.5 py-2.5 text-sm font-medium outline-none"
            />
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="neo-btn w-full bg-[#189A8E] py-3 text-sm uppercase tracking-wide text-white hover:bg-[#148278]"
          >
            {submitting
              ? "Please wait..."
              : mode === "login"
              ? "Sign In →"
              : "Create Account →"}
          </button>
        </form>
      </div>
    </div>
  );
}