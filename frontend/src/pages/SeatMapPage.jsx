import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link, useLocation, useNavigate, useParams } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { useEventWebSocket } from "../hooks/useEventWebSocket";
import {
  apiFetch,
  formatEventDate,
  formatINR,
  generateUuid,
  resolveMediaUrl,
} from "../lib/api";
import { getBannerGradient, getCategoryEmoji, getRowTier } from "../lib/theme";

function formatCountdown(expiresAtIso, nowMs) {
  if (!expiresAtIso) return "00:00";
  const remainingSec = Math.max(
    0,
    Math.floor((new Date(expiresAtIso).getTime() - nowMs) / 1000)
  );
  const mins = String(Math.floor(remainingSec / 60)).padStart(2, "0");
  const secs = String(remainingSec % 60).padStart(2, "0");
  return `${mins}:${secs}`;
}

export default function SeatMapPage() {
  const { eventId } = useParams();
  const { token, user } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();

  const [event, setEvent] = useState(null);
  const [seats, setSeats] = useState([]);
  const [offers, setOffers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [busySeatId, setBusySeatId] = useState(null);
  const [errorMsg, setErrorMsg] = useState("");
  const [confirmedTicket, setConfirmedTicket] = useState(null);
  const [liveFeed, setLiveFeed] = useState([]);
  const [nowMs, setNowMs] = useState(Date.now());

  // Promo / Gift Card state
  const [promoInput, setPromoInput] = useState("");
  const [appliedPromo, setAppliedPromo] = useState(null);
  const [promoFeedback, setPromoFeedback] = useState("");

  const idemKeysRef = useRef({});

  useEffect(() => {
    apiFetch("/offers")
      .then(setOffers)
      .catch(() => setOffers([]));
  }, []);

  useEffect(() => {
    const timer = setInterval(() => {
      const current = Date.now();
      setNowMs(current);
      setSeats((prev) =>
        prev.map((seat) => {
          if (
            seat.status === "HELD" &&
            seat.expires_at &&
            new Date(seat.expires_at).getTime() <= current
          ) {
            delete idemKeysRef.current[seat.id];
            return {
              ...seat,
              status: "AVAILABLE",
              held_by_me: false,
              expires_at: null,
            };
          }
          return seat;
        })
      );
    }, 1000);
    return () => clearInterval(timer);
  }, []);

  const loadSeatMap = useCallback(async () => {
    try {
      const data = await apiFetch(`/events/${eventId}/seats`, { token });
      setEvent(data.event);
      setSeats(data.seats);
      data.seats.forEach((s) => {
        if (s.status === "HELD" && s.held_by_me && !idemKeysRef.current[s.id]) {
          idemKeysRef.current[s.id] = generateUuid();
        }
      });
    } catch (err) {
      setErrorMsg(err.message);
    } finally {
      setLoading(false);
    }
  }, [eventId, token]);

  useEffect(() => {
    loadSeatMap();
  }, [loadSeatMap]);

  const handleSeatUpdate = useCallback((msg) => {
    setSeats((prev) => {
      const target = prev.find((s) => s.id === msg.seat_id);
      if (target) {
        const timestamp = new Date().toLocaleTimeString();
        setLiveFeed((feed) => [
          {
            id: `${Date.now()}-${Math.random()}`,
            text: `Seat ${target.label} → ${msg.status}${
              msg.held_by_me ? " (You)" : ""
            }`,
            instance: msg.server_instance || "backend",
            time: timestamp,
          },
          ...feed.slice(0, 5),
        ]);
      }

      return prev.map((seat) => {
        if (seat.id !== msg.seat_id) return seat;
        if (msg.status !== "HELD") {
          delete idemKeysRef.current[seat.id];
        }
        return {
          ...seat,
          status: msg.status,
          held_by_me: Boolean(msg.held_by_me),
          expires_at: msg.expires_at || null,
        };
      });
    });
  }, []);

  const { status: wsStatus, serverInstance } = useEventWebSocket(
    eventId,
    token,
    handleSeatUpdate
  );

  const rows = useMemo(() => {
    const map = new Map();
    for (const seat of seats) {
      if (!map.has(seat.row_label)) map.set(seat.row_label, []);
      map.get(seat.row_label).push(seat);
    }
    return Array.from(map.entries());
  }, [seats]);

  const myHeldSeats = useMemo(
    () => seats.filter((s) => s.status === "HELD" && s.held_by_me),
    [seats]
  );

  const availableCount = useMemo(
    () => seats.filter((s) => s.status === "AVAILABLE").length,
    [seats]
  );

  const earliestExpiry = useMemo(() => {
    if (myHeldSeats.length === 0) return null;
    return myHeldSeats.reduce(
      (min, s) =>
        !min || new Date(s.expires_at) < new Date(min) ? s.expires_at : min,
      null
    );
  }, [myHeldSeats]);

  const totalHeldAmount = useMemo(
    () => myHeldSeats.reduce((sum, s) => sum + s.price, 0),
    [myHeldSeats]
  );

  const handleApplyPromo = async (codeOverride) => {
    const code = (codeOverride ?? promoInput).trim().toUpperCase();
    if (!code) return;
    if (myHeldSeats.length === 0) {
      setPromoFeedback("Hold a seat first to test a promo or gift card code.");
      return;
    }
    setPromoInput(code);
    try {
      const res = await apiFetch("/offers/validate", {
        method: "POST",
        body: { code, amount: myHeldSeats[0].price },
      });
      if (res.valid) {
        setAppliedPromo(res);
        setPromoFeedback(res.message);
      } else {
        setAppliedPromo(null);
        setPromoFeedback(res.message);
      }
    } catch (err) {
      setAppliedPromo(null);
      setPromoFeedback(err.message);
    }
  };

  const handleSeatClick = async (seat) => {
    if (seat.status === "BOOKED") return;
    if (seat.status === "HELD" && !seat.held_by_me) return;

    if (!user || !token) {
      navigate("/login", { state: { from: location.pathname } });
      return;
    }

    if (seat.status === "HELD" && seat.held_by_me) {
      await handleReleaseSeat(seat);
      return;
    }

    setErrorMsg("");
    setBusySeatId(seat.id);
    try {
      const hold = await apiFetch(
        `/events/${eventId}/seats/${seat.id}/hold`,
        { method: "POST", token }
      );
      idemKeysRef.current[seat.id] = generateUuid();
      setSeats((prev) =>
        prev.map((s) =>
          s.id === seat.id
            ? {
                ...s,
                status: "HELD",
                held_by_me: true,
                expires_at: hold.expires_at,
              }
            : s
        )
      );
    } catch (err) {
      setErrorMsg(err.message);
      loadSeatMap();
    } finally {
      setBusySeatId(null);
    }
  };

  const handleReleaseSeat = async (seat) => {
    setErrorMsg("");
    setBusySeatId(seat.id);
    try {
      await apiFetch(`/events/${eventId}/seats/${seat.id}/hold`, {
        method: "DELETE",
        token,
      });
      delete idemKeysRef.current[seat.id];
      setSeats((prev) =>
        prev.map((s) =>
          s.id === seat.id
            ? { ...s, status: "AVAILABLE", held_by_me: false, expires_at: null }
            : s
        )
      );
    } catch (err) {
      setErrorMsg(err.message);
    } finally {
      setBusySeatId(null);
    }
  };

  const handleConfirmBooking = async (seat) => {
    setErrorMsg("");
    setBusySeatId(seat.id);
    if (!idemKeysRef.current[seat.id]) {
      idemKeysRef.current[seat.id] = generateUuid();
    }
    const idempotencyKey = idemKeysRef.current[seat.id];

    try {
      const booking = await apiFetch("/bookings/confirm", {
        method: "POST",
        token,
        headers: { "Idempotency-Key": idempotencyKey },
        body: {
          event_id: Number(eventId),
          seat_id: seat.id,
          promo_code: appliedPromo?.code || null,
        },
      });
      delete idemKeysRef.current[seat.id];
      setSeats((prev) =>
        prev.map((s) =>
          s.id === seat.id
            ? { ...s, status: "BOOKED", held_by_me: false, expires_at: null }
            : s
        )
      );
      setConfirmedTicket(booking);
      if (appliedPromo?.code_type === "GIFT_CARD") {
        setAppliedPromo(null);
        setPromoInput("");
        setPromoFeedback("");
      }
    } catch (err) {
      setErrorMsg(err.message);
      loadSeatMap();
    } finally {
      setBusySeatId(null);
    }
  };

  const getSeatButtonStyle = (seat) => {
    const tier = getRowTier(seat.row_label);
    if (seat.status === "BOOKED") {
      return "bg-[#18181B] text-[#FF6B57] cursor-not-allowed opacity-75";
    }
    if (seat.status === "HELD" && seat.held_by_me) {
      return "bg-[#6C5CE7] text-white ring-2 ring-[#18181B] ring-offset-1 ring-offset-[#FFFDF7] -translate-y-0.5 shadow-neo-sm";
    }
    if (seat.status === "HELD") {
      return "seat-held-other text-[#18181B] cursor-not-allowed";
    }
    return tier.seatIdle;
  };

  if (loading) {
    return (
      <main className="mx-auto max-w-6xl px-4 py-10">
        <div className="neo-card h-96 animate-pulse bg-[#FFF8E7]" />
      </main>
    );
  }

  const emoji = getCategoryEmoji(event?.category, event?.subcategory);

  return (
    <main className="mx-auto max-w-6xl px-4 py-8">
      {/* Confirmed Booking E-Ticket */}
      {confirmedTicket && (
        <div className="neo-card mb-8 bg-[#FFFDF7] p-6 shadow-neo-lg">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="font-display text-3xl uppercase text-[#18181B]">
              ✅ BOOKING CONFIRMED!
            </h2>
            <button
              type="button"
              onClick={() => setConfirmedTicket(null)}
              className="neo-btn bg-white px-3 py-1 text-xs text-[#18181B]"
            >
              Close ✕
            </button>
          </div>

          <div className="mt-4 grid overflow-hidden rounded-2xl border-2 border-[#18181B] shadow-neo sm:grid-cols-12">
            <div className="bg-[#FF6B57] p-5 text-[#18181B] sm:col-span-9 sm:border-r-2 sm:border-dashed sm:border-[#18181B]">
              <span className="text-[11px] font-extrabold uppercase tracking-widest text-[#18181B]/75">
                EXCLUSIUM E-TICKET · ACID COMMITTED
              </span>
              <h3 className="mt-1 font-display text-2xl uppercase leading-tight text-[#18181B]">
                {confirmedTicket.event_title}
              </h3>
              <p className="mt-1 text-xs font-bold text-[#18181B]/80">
                📍 {confirmedTicket.venue} ·{" "}
                {formatEventDate(confirmedTicket.start_time)}
              </p>

              <div className="mt-4 flex flex-wrap gap-3">
                <div className="rounded-xl border-2 border-[#18181B] bg-[#FFFDF7] px-3 py-1.5">
                  <p className="text-[10px] font-bold uppercase text-[#18181B]/60">
                    SEAT
                  </p>
                  <p className="font-display text-lg text-[#18181B]">
                    {confirmedTicket.seat_label}
                  </p>
                </div>
                <div className="rounded-xl border-2 border-[#18181B] bg-[#F7C948] px-3 py-1.5">
                  <p className="text-[10px] font-bold uppercase text-[#18181B]/70">
                    FINAL PAID
                  </p>
                  <p className="font-display text-lg text-[#18181B]">
                    {formatINR(confirmedTicket.amount)}
                  </p>
                </div>
                <div className="rounded-xl border-2 border-[#18181B] bg-white px-3 py-1.5">
                  <p className="text-[10px] font-bold uppercase text-[#18181B]/60">
                    BOOKING ID
                  </p>
                  <p className="font-mono text-xs font-bold text-[#18181B]">
                    {confirmedTicket.id.slice(0, 13).toUpperCase()}
                  </p>
                </div>
              </div>
            </div>

            <div className="flex flex-col items-center justify-center gap-3 bg-white p-5 sm:col-span-3">
              <div className="ticket-barcode h-14 w-full max-w-[140px]" />
              <Link
                to="/bookings"
                className="neo-btn w-full bg-[#189A8E] py-2 text-xs text-white hover:bg-[#148278]"
              >
                Open My Passes →
              </Link>
            </div>
          </div>
        </div>
      )}

      {/* Event Header */}
      <div className="mb-6 flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex items-center gap-4">
          <div
            className={`hidden h-20 w-14 shrink-0 items-center justify-center overflow-hidden rounded-xl border-2 border-[#18181B] text-2xl shadow-neo-sm sm:flex ${getBannerGradient(
              event?.banner_theme
            )}`}
          >
            {resolveMediaUrl(event?.poster_url) ? (
              <img
                src={resolveMediaUrl(event?.poster_url)}
                alt={event?.title}
                className="h-full w-full object-cover object-top"
              />
            ) : (
              emoji
            )}
          </div>
          <div>
            <Link
              to={event?.slug ? `/show/${event.slug}` : "/"}
              className="text-xs font-extrabold uppercase tracking-wide text-[#189A8E] hover:underline"
            >
              ← Back to Showtimes
            </Link>
            <h1 className="mt-0.5 font-display text-2xl uppercase leading-tight text-[#18181B] sm:text-3xl">
              {event?.title}
            </h1>
            <p className="text-sm font-medium text-[#18181B]/75">
              📍 {event?.venue} ({event?.city}) ·{" "}
              {event ? formatEventDate(event.start_time) : ""} ·{" "}
              <span className="font-bold text-[#189A8E]">
                {availableCount} open
              </span>
            </p>
          </div>
        </div>

        <div className="neo-pill self-start bg-white text-[#18181B]">
          <span
            className={`h-2.5 w-2.5 rounded-full border border-[#18181B] ${
              wsStatus === "connected"
                ? "bg-[#189A8E]"
                : wsStatus === "connecting"
                ? "animate-pulse bg-[#F7C948]"
                : "bg-[#FF6B57]"
            }`}
          />
          <span>
            {wsStatus === "connected"
              ? `WebSocket Live · ${serverInstance || "backend"}`
              : wsStatus === "connecting"
              ? "Connecting..."
              : "Reconnecting..."}
          </span>
        </div>
      </div>

      {errorMsg && (
        <div className="neo-card mb-6 bg-[#FF6B57]/20 px-4 py-3 text-sm font-bold text-[#991B1B]">
          ⚠ {errorMsg}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-12">
        {/* Left 8 Cols: Live Venue Seat Map */}
        <section className="neo-card p-5 sm:p-6 lg:col-span-8">
          <div className="mb-6 flex flex-wrap items-center justify-between gap-2 border-b-2 border-dashed border-[#18181B]/25 pb-4">
            <span className="font-display text-sm uppercase tracking-wide text-[#18181B]">
              Live Venue Seat Map ({event?.format || "Live"})
            </span>
            <div className="flex flex-wrap gap-2 text-xs font-bold">
              <span className="rounded-lg border-2 border-[#18181B] bg-[#FF8A7A] px-2.5 py-0.5">
                VIP (A–B)
              </span>
              <span className="rounded-lg border-2 border-[#18181B] bg-[#4ECDC4] px-2.5 py-0.5">
                GA (C–D)
              </span>
              <span className="rounded-lg border-2 border-[#18181B] bg-[#FFE066] px-2.5 py-0.5">
                Balcony (E–F)
              </span>
            </div>
          </div>

          <div className="mb-7 flex justify-center">
            <div className="w-3/4 rounded-b-3xl rounded-t-lg border-2 border-[#18181B] bg-[#334155] py-2.5 text-center font-display text-sm uppercase tracking-[0.25em] text-white shadow-neo-sm">
              STAGE / SCREEN
            </div>
          </div>

          <div className="space-y-3 overflow-x-auto pb-2">
            {rows.map(([rowLabel, rowSeats]) => {
              const tier = getRowTier(rowLabel);
              return (
                <div
                  key={rowLabel}
                  className="flex min-w-[490px] items-center justify-between gap-2.5"
                >
                  <div className="flex w-20 shrink-0 items-center gap-1.5">
                    <span
                      className={`rounded-md border border-[#18181B] px-1.5 py-0.5 text-[10px] font-extrabold ${tier.chipBg}`}
                    >
                      {tier.name}
                    </span>
                    <span className="text-xs font-extrabold text-[#18181B]">
                      {rowLabel}
                    </span>
                  </div>

                  <div className="grid flex-1 grid-cols-10 gap-2">
                    {rowSeats.map((seat) => {
                      const isOtherHold =
                        seat.status === "HELD" && !seat.held_by_me;
                      const isBooked = seat.status === "BOOKED";

                      return (
                        <button
                          key={seat.id}
                          type="button"
                          disabled={
                            busySeatId === seat.id || isBooked || isOtherHold
                          }
                          onClick={() => handleSeatClick(seat)}
                          title={`${seat.label} · ${tier.name} · ${formatINR(
                            seat.price
                          )} · ${seat.status}`}
                          className={`flex h-10 items-center justify-center rounded-xl border-2 border-[#18181B] text-xs font-extrabold transition-all ${getSeatButtonStyle(
                            seat
                          )} ${busySeatId === seat.id ? "opacity-50" : ""}`}
                        >
                          {isBooked ? "✕" : isOtherHold ? "🔒" : seat.label}
                        </button>
                      );
                    })}
                  </div>

                  <span className="w-16 shrink-0 text-right font-mono text-xs font-bold text-[#18181B]/70">
                    {formatINR(rowSeats[0]?.price || 0)}
                  </span>
                </div>
              );
            })}
          </div>

          <div className="mt-7 flex flex-wrap items-center justify-center gap-4 border-t-2 border-dashed border-[#18181B]/25 pt-4 text-xs font-bold text-[#18181B]">
            <span className="flex items-center gap-1.5">
              <span className="h-4 w-4 rounded-md border-2 border-[#18181B] bg-[#4ECDC4]" />
              Available
            </span>
            <span className="flex items-center gap-1.5">
              <span className="h-4 w-4 rounded-md border-2 border-[#18181B] bg-[#6C5CE7]" />
              Held by You
            </span>
            <span className="flex items-center gap-1.5">
              <span className="seat-held-other h-4 w-4 rounded-md border-2 border-[#18181B]" />
              Held by Another User (🔒)
            </span>
            <span className="flex items-center gap-1.5">
              <span className="flex h-4 w-4 items-center justify-center rounded-md border-2 border-[#18181B] bg-[#18181B] text-[9px] text-[#FF6B57]">
                ✕
              </span>
              Booked
            </span>
          </div>
        </section>

        {/* Right 4 Cols: Hold & Checkout + Promo/Gift Card + Real-Time Sync */}
        <aside className="space-y-5 lg:col-span-4">
          <div className="neo-card bg-[#FFFDF7] p-5">
            <div className="flex items-center justify-between gap-2">
              <h2 className="font-display text-xl uppercase text-[#18181B]">
                HOLD &amp; CHECKOUT
              </h2>
              {earliestExpiry && (
                <span className="rounded-xl border-2 border-[#18181B] bg-[#FF6B57] px-2.5 py-1 font-mono text-xs font-bold text-white shadow-neo-sm">
                  ⏱ {formatCountdown(earliestExpiry, nowMs)}
                </span>
              )}
            </div>

            {!user && (
              <div className="mt-4 rounded-xl border-2 border-[#18181B] bg-[#FDF6E3] p-4 text-center">
                <p className="text-sm font-bold text-[#18181B]">
                  Sign in to lock seats and confirm bookings
                </p>
                <Link
                  to="/login"
                  state={{ from: location.pathname }}
                  className="neo-btn mt-3 w-full bg-[#FF6B57] py-2.5 text-xs uppercase text-white"
                >
                  Sign In to Book →
                </Link>
              </div>
            )}

            {user && myHeldSeats.length === 0 && (
              <div className="mt-4 rounded-xl border-2 border-dashed border-[#18181B]/40 bg-[#FDF6E3] p-5 text-center text-sm font-medium text-[#18181B]/75">
                Click any available seat to lock it in Redis for{" "}
                <strong className="text-[#18181B]">10 minutes</strong>.
              </div>
            )}

            {user && myHeldSeats.length > 0 && (
              <div className="mt-4 rounded-xl border-2 border-[#18181B] bg-white p-4">
                <p className="border-b-2 border-dashed border-[#18181B]/30 pb-2 text-center font-mono text-xs font-bold uppercase tracking-widest text-[#18181B]">
                  CHECKOUT RECEIPT
                </p>

                {/* Promo / Gift Card Input */}
                <div className="mt-3 rounded-xl border-2 border-[#18181B] bg-[#FDF6E3] p-2.5">
                  <p className="text-[10px] font-extrabold uppercase tracking-wide text-[#18181B]/70">
                    🏷️ Apply Promo Code or Gift Card
                  </p>
                  <div className="mt-1.5 flex gap-1.5">
                    <input
                      type="text"
                      value={promoInput}
                      onChange={(e) => setPromoInput(e.target.value.toUpperCase())}
                      placeholder="EXCLUSIUM150 or EXCL-..."
                      className="w-full rounded-lg border-2 border-[#18181B] bg-white px-2.5 py-1.5 font-mono text-xs font-bold uppercase outline-none"
                    />
                    <button
                      type="button"
                      onClick={() => handleApplyPromo()}
                      className="neo-btn bg-[#F7C948] px-3 py-1 text-xs text-[#18181B]"
                    >
                      Apply
                    </button>
                  </div>
                  {offers.length > 0 && (
                    <div className="mt-2 flex flex-wrap gap-1">
                      {offers.slice(0, 3).map((o) => (
                        <button
                          key={o.code}
                          type="button"
                          onClick={() => handleApplyPromo(o.code)}
                          className="rounded border border-[#18181B] bg-white px-1.5 py-0.5 font-mono text-[10px] font-bold hover:bg-[#4ECDC4]"
                        >
                          {o.code}
                        </button>
                      ))}
                    </div>
                  )}
                  {promoFeedback && (
                    <p
                      className={`mt-1.5 text-[11px] font-bold ${
                        appliedPromo ? "text-[#189A8E]" : "text-[#991B1B]"
                      }`}
                    >
                      {promoFeedback}
                    </p>
                  )}
                </div>

                {/* Held Seats List */}
                <div className="mt-3 space-y-3">
                  {myHeldSeats.map((seat) => {
                    const tier = getRowTier(seat.row_label);
                    return (
                      <div
                        key={seat.id}
                        className="rounded-xl border-2 border-[#18181B] bg-[#FDF6E3] p-3"
                      >
                        <div className="flex items-center justify-between">
                          <div>
                            <span className="font-display text-base text-[#18181B]">
                              Seat {seat.label}
                            </span>
                            <span
                              className={`ml-2 rounded border border-[#18181B] px-1.5 py-0.5 text-[10px] font-bold ${tier.chipBg}`}
                            >
                              {tier.name}
                            </span>
                            <p className="mt-0.5 font-mono text-xs font-bold text-[#18181B]/70">
                              TTL: {formatCountdown(seat.expires_at, nowMs)}
                            </p>
                          </div>
                          <span className="font-mono text-sm font-extrabold text-[#18181B]">
                            {formatINR(seat.price)}
                          </span>
                        </div>

                        <div className="mt-3 grid grid-cols-5 gap-2">
                          <button
                            type="button"
                            disabled={busySeatId === seat.id}
                            onClick={() => handleReleaseSeat(seat)}
                            className="neo-btn col-span-2 bg-white py-2 text-xs text-[#18181B] hover:bg-[#F7C948]"
                          >
                            Release
                          </button>
                          <button
                            type="button"
                            disabled={busySeatId === seat.id}
                            onClick={() => handleConfirmBooking(seat)}
                            className="neo-btn col-span-3 bg-[#189A8E] py-2 text-xs uppercase text-white hover:bg-[#148278]"
                          >
                            {busySeatId === seat.id
                              ? "Confirming..."
                              : "Confirm & Pay"}
                          </button>
                        </div>
                      </div>
                    );
                  })}
                </div>

                <div className="mt-4 space-y-1 border-t-2 border-dashed border-[#18181B]/30 pt-3">
                  <div className="flex items-center justify-between text-xs font-bold text-[#18181B]/75">
                    <span>Seat Subtotal ({myHeldSeats.length})</span>
                    <span>{formatINR(totalHeldAmount)}</span>
                  </div>
                  {appliedPromo && (
                    <div className="flex items-center justify-between text-xs font-bold text-[#189A8E]">
                      <span>Code {appliedPromo.code}</span>
                      <span>−{formatINR(appliedPromo.discount_amount)}</span>
                    </div>
                  )}
                  <div className="flex items-center justify-between pt-1">
                    <span className="text-xs font-extrabold uppercase text-[#18181B]">
                      Payable Estimate
                    </span>
                    <span className="font-display text-lg text-[#18181B]">
                      {formatINR(
                        Math.max(
                          0,
                          totalHeldAmount - (appliedPromo?.discount_amount || 0)
                        )
                      )}
                    </span>
                  </div>
                </div>
                <p className="mt-2 text-center font-mono text-[10px] font-bold text-[#18181B]/55">
                  Idempotency-Key + PostgreSQL Row Lock Active
                </p>
              </div>
            )}
          </div>

          <div className="neo-card bg-[#FFFDF7] p-4">
            <div className="flex items-center justify-between">
              <h3 className="font-display text-xs uppercase tracking-wider text-[#18181B]">
                ⚡ Real-Time Sync Log
              </h3>
              <span className="font-mono text-[10px] font-bold text-[#189A8E]">
                REDIS PUB/SUB
              </span>
            </div>
            {liveFeed.length === 0 ? (
              <p className="mt-2.5 text-xs font-medium text-[#18181B]/55">
                Open a second window and click seats to watch instant broadcasts
                stream here.
              </p>
            ) : (
              <ul className="mt-3 space-y-2">
                {liveFeed.map((item) => (
                  <li
                    key={item.id}
                    className="flex items-center justify-between rounded-lg border border-[#18181B] bg-[#FDF6E3] px-2.5 py-1.5 text-xs font-bold"
                  >
                    <span className="text-[#18181B]">{item.text}</span>
                    <span className="font-mono text-[10px] text-[#18181B]/60">
                      {item.instance}
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </aside>
      </div>
    </main>
  );
}