import { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { apiFetch, formatINR } from "../lib/api";
import { getBannerGradient } from "../lib/theme";

const AMOUNTS = [500, 1000, 2000, 5000];

export default function GiftCardsPage() {
  const { token, user } = useAuth();
  const navigate = useNavigate();

  const [templates, setTemplates] = useState([]);
  const [myCards, setMyCards] = useState([]);
  const [cardType, setCardType] = useState("E_GIFT");
  const [themeFilter, setThemeFilter] = useState("All");
  const [selectedTpl, setSelectedTpl] = useState(null);

  const [amount, setAmount] = useState(1000);
  const [recipientName, setRecipientName] = useState("");
  const [recipientEmail, setRecipientEmail] = useState("");
  const [message, setMessage] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [createdCard, setCreatedCard] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    apiFetch("/gift-cards/templates")
      .then(setTemplates)
      .catch(() => setTemplates([]));
  }, []);

  useEffect(() => {
    if (!token) return;
    apiFetch("/gift-cards/me", { token })
      .then(setMyCards)
      .catch(() => setMyCards([]));
  }, [token]);

  const filteredTemplates = useMemo(() => {
    return templates.filter((t) => {
      const matchType = t.card_type === cardType;
      const matchTheme = themeFilter === "All" || t.theme === themeFilter;
      return matchType && matchTheme;
    });
  }, [templates, cardType, themeFilter]);

  const handleBuy = async (e) => {
    e.preventDefault();
    if (!user || !token) {
      navigate("/login", { state: { from: "/gift-cards" } });
      return;
    }
    setSubmitting(true);
    setError("");
    try {
      const card = await apiFetch("/gift-cards/purchase", {
        method: "POST",
        token,
        body: {
          template_id: selectedTpl.id,
          card_type: selectedTpl.card_type,
          amount: Number(amount),
          recipient_name: recipientName,
          recipient_email: recipientEmail,
          message,
        },
      });
      setCreatedCard(card);
      setMyCards((prev) => [card, ...prev]);
      setSelectedTpl(null);
      setRecipientName("");
      setRecipientEmail("");
      setMessage("");
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <main className="mx-auto max-w-6xl space-y-8 px-4 py-8">
      <div className="text-center">
        <span className="neo-pill bg-[#F7C948] text-[#18181B]">
          🎁 INSTANT REDEEMABLE CODES
        </span>
        <h1 className="mt-3 font-display text-3xl uppercase text-[#18181B] sm:text-5xl">
          EXCLUSIUM GIFT CARDS
        </h1>
        <p className="mt-2 text-sm font-medium text-[#18181B]/70">
          Pick a Neo-Brutalist card theme and generate a live code usable
          directly at checkout.
        </p>

        {/* E-Gift vs Physical Tabs */}
        <div className="mx-auto mt-6 grid max-w-md grid-cols-2 gap-2 rounded-2xl border-2 border-[#18181B] bg-white p-1.5 shadow-neo-sm">
          <button
            type="button"
            onClick={() => setCardType("E_GIFT")}
            className={`rounded-xl py-2.5 text-xs font-extrabold uppercase transition ${
              cardType === "E_GIFT"
                ? "border-2 border-[#18181B] bg-[#FF6B57] text-white shadow-neo-sm"
                : "text-[#18181B]/70"
            }`}
          >
            E-Gift Cards
          </button>
          <button
            type="button"
            onClick={() => setCardType("PHYSICAL")}
            className={`rounded-xl py-2.5 text-xs font-extrabold uppercase transition ${
              cardType === "PHYSICAL"
                ? "border-2 border-[#18181B] bg-[#189A8E] text-white shadow-neo-sm"
                : "text-[#18181B]/70"
            }`}
          >
            Physical Gift Cards
          </button>
        </div>

        {/* Theme Pills */}
        <div className="mt-4 flex flex-wrap justify-center gap-2">
          {["All", "Made with Love", "Entertaining Gifts", "Celebrations"].map(
            (th) => (
              <button
                key={th}
                type="button"
                onClick={() => setThemeFilter(th)}
                className={`neo-pill ${
                  themeFilter === th
                    ? "bg-[#18181B] text-[#F7C948]"
                    : "bg-white text-[#18181B] hover:bg-[#F7C948]"
                }`}
              >
                {th}
              </button>
            )
          )}
        </div>
      </div>

      {/* Just Purchased Banner */}
      {createdCard && (
        <div className="neo-card bg-[#4ECDC4] p-5 shadow-neo-lg">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <p className="text-xs font-extrabold uppercase text-[#18181B]/80">
                🎉 GIFT CARD ISSUED FOR {createdCard.recipient_name}
              </p>
              <p className="mt-1 font-display text-2xl text-[#18181B]">
                Code: <span className="font-mono">{createdCard.code}</span> ·{" "}
                {formatINR(createdCard.remaining_balance)}
              </p>
              <p className="text-xs font-bold text-[#18181B]/80">
                Paste this code at any Exclusium Seat Map checkout to deduct
                from the balance!
              </p>
            </div>
            <button
              type="button"
              onClick={() => navigator.clipboard?.writeText(createdCard.code)}
              className="neo-btn bg-white px-4 py-2 text-xs uppercase text-[#18181B]"
            >
              📋 Copy Code
            </button>
          </div>
        </div>
      )}

      {/* Template Grid */}
      <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
        {filteredTemplates.map((tpl) => (
          <button
            key={tpl.id}
            type="button"
            onClick={() => {
              setSelectedTpl(tpl);
              setError("");
            }}
            className="neo-card group overflow-hidden text-left transition-transform hover:-translate-y-1"
          >
            <div
              className={`flex h-40 flex-col justify-between border-b-2 border-[#18181B] p-4 text-white ${getBannerGradient(
                tpl.accent
              )}`}
            >
              <div className="flex items-center justify-between">
                <span className="rounded-md border border-[#18181B] bg-[#18181B] px-2 py-0.5 text-[10px] font-extrabold uppercase text-[#F7C948]">
                  EXCLUSIUM GIFT
                </span>
                <span className="flex h-10 w-10 items-center justify-center rounded-xl border-2 border-[#18181B] bg-white text-xl shadow-neo-sm transition group-hover:rotate-6">
                  {tpl.emoji}
                </span>
              </div>
              <h3 className="font-display text-xl uppercase leading-tight drop-shadow-[2px_2px_0px_#18181B]">
                {tpl.title}
              </h3>
            </div>
            <div className="p-4">
              <p className="text-xs font-medium text-[#18181B]/75">
                {tpl.subtitle}
              </p>
              <p className="mt-3 text-xs font-extrabold uppercase text-[#FF6B57]">
                Customize &amp; Buy →
              </p>
            </div>
          </button>
        ))}
      </div>

      {/* Purchased Cards Wallet */}
      {user && myCards.length > 0 && (
        <section className="pt-4">
          <h2 className="mb-4 font-display text-2xl uppercase text-[#18181B]">
            Your Purchased Gift Cards
          </h2>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {myCards.map((c) => (
              <div key={c.id} className="neo-card bg-[#FFFDF7] p-4">
                <div className="flex items-center justify-between">
                  <span className="rounded-md border border-[#18181B] bg-[#F7C948] px-2 py-0.5 font-mono text-xs font-extrabold">
                    {c.code}
                  </span>
                  <span className="font-display text-base text-[#189A8E]">
                    {formatINR(c.remaining_balance)} left
                  </span>
                </div>
                <p className="mt-2 text-sm font-extrabold text-[#18181B]">
                  {c.template_title} → {c.recipient_name}
                </p>
                <p className="text-xs text-[#18181B]/65">
                  Original: {formatINR(c.initial_amount)} · {c.recipient_email}
                </p>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* Purchase Modal */}
      {selectedTpl && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#18181B]/70 p-4 backdrop-blur-sm">
          <div className="neo-card w-full max-w-md bg-[#FFFDF7] p-6 shadow-neo-lg">
            <div className="flex items-center justify-between">
              <h2 className="font-display text-xl uppercase text-[#18181B]">
                {selectedTpl.emoji} {selectedTpl.title}
              </h2>
              <button
                type="button"
                onClick={() => setSelectedTpl(null)}
                className="neo-btn bg-white px-2.5 py-1 text-xs"
              >
                ✕
              </button>
            </div>

            {error && (
              <div className="mt-3 rounded-xl border-2 border-[#18181B] bg-[#FF6B57]/20 p-2.5 text-xs font-bold text-[#991B1B]">
                {error}
              </div>
            )}

            <form onSubmit={handleBuy} className="mt-4 space-y-4">
              <div>
                <label className="block text-xs font-extrabold uppercase">
                  Choose Amount
                </label>
                <div className="mt-2 grid grid-cols-4 gap-2">
                  {AMOUNTS.map((a) => (
                    <button
                      key={a}
                      type="button"
                      onClick={() => setAmount(a)}
                      className={`rounded-xl border-2 border-[#18181B] py-2 font-mono text-xs font-extrabold ${
                        amount === a
                          ? "bg-[#F7C948] shadow-neo-sm"
                          : "bg-white"
                      }`}
                    >
                      ₹{a}
                    </button>
                  ))}
                </div>
              </div>

              <div>
                <label className="block text-xs font-extrabold uppercase">
                  Recipient Name
                </label>
                <input
                  type="text"
                  required
                  value={recipientName}
                  onChange={(e) => setRecipientName(e.target.value)}
                  placeholder="Riya Sharma"
                  className="mt-1 w-full rounded-xl border-2 border-[#18181B] bg-white px-3 py-2 text-sm outline-none"
                />
              </div>

              <div>
                <label className="block text-xs font-extrabold uppercase">
                  Recipient Email
                </label>
                <input
                  type="email"
                  required
                  value={recipientEmail}
                  onChange={(e) => setRecipientEmail(e.target.value)}
                  placeholder="riya@example.com"
                  className="mt-1 w-full rounded-xl border-2 border-[#18181B] bg-white px-3 py-2 text-sm outline-none"
                />
              </div>

              <div>
                <label className="block text-xs font-extrabold uppercase">
                  Personal Note (Optional)
                </label>
                <input
                  type="text"
                  value={message}
                  onChange={(e) => setMessage(e.target.value)}
                  placeholder="Movie night is on me!"
                  className="mt-1 w-full rounded-xl border-2 border-[#18181B] bg-white px-3 py-2 text-sm outline-none"
                />
              </div>

              <button
                type="submit"
                disabled={submitting}
                className="neo-btn w-full bg-[#189A8E] py-3 text-xs uppercase text-white"
              >
                {submitting
                  ? "Issuing Card..."
                  : `Buy Gift Card · ${formatINR(amount)}`}
              </button>
            </form>
          </div>
        </div>
      )}
    </main>
  );
}