import { useEffect, useMemo, useState } from "react";
import { Link, Navigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { apiFetch, formatEventDate, formatINR, resolveMediaUrl } from "../lib/api";
import { getBannerGradient, getDateStamp } from "../lib/theme";

export default function BookingsPage() {
  const { token, user, loading: authLoading } = useAuth();
  const [bookings, setBookings] = useState([]);
  const [giftCards, setGiftCards] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!token) {
      setLoading(false);
      return;
    }
    Promise.all([
      apiFetch("/bookings/me", { token }),
      apiFetch("/gift-cards/me", { token }).catch(() => []),
    ])
      .then(([bList, gcList]) => {
        setBookings(bList);
        setGiftCards(gcList);
      })
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, [token]);

  const totalSpent = useMemo(
    () => bookings.reduce((sum, b) => sum + Number(b.amount || 0), 0),
    [bookings]
  );

  if (!authLoading && !user) {
    return <Navigate to="/login" state={{ from: "/bookings" }} replace />;
  }

  const firstName = user?.full_name?.split(" ")[0] || "USER";

  return (
    <main className="mx-auto max-w-6xl px-4 py-8 sm:py-10">
      <div className="grid gap-6 lg:grid-cols-12">
        <aside className="lg:col-span-4">
          <div className="neo-card bg-[#FFFDF7] p-6">
            <div className="flex items-center gap-4">
              <div className="flex h-16 w-16 items-center justify-center rounded-full border-2 border-[#18181B] bg-[#FF6B57] font-display text-2xl uppercase text-white shadow-neo-sm">
                {firstName.charAt(0)}
              </div>
              <div>
                <h2 className="font-display text-xl uppercase text-[#18181B]">
                  {user?.full_name}
                </h2>
                <p className="text-xs font-medium text-[#18181B]/65">
                  {user?.email}
                </p>
              </div>
            </div>

            <div className="mt-6 grid grid-cols-2 gap-3 border-t-2 border-dashed border-[#18181B]/25 pt-5">
              <div className="rounded-xl border-2 border-[#18181B] bg-[#F7C948] p-3">
                <p className="text-[10px] font-extrabold uppercase text-[#18181B]/70">
                  Confirmed Seats
                </p>
                <p className="mt-1 font-display text-2xl text-[#18181B]">
                  {bookings.length}
                </p>
              </div>
              <div className="rounded-xl border-2 border-[#18181B] bg-[#4ECDC4] p-3">
                <p className="text-[10px] font-extrabold uppercase text-[#18181B]/75">
                  Total Booked
                </p>
                <p className="mt-1 font-display text-xl text-[#18181B]">
                  {formatINR(totalSpent)}
                </p>
              </div>
            </div>

            <div className="mt-6 space-y-2.5 border-t-2 border-dashed border-[#18181B]/25 pt-5">
              <Link
                to="/"
                className="neo-btn w-full bg-[#189A8E] py-2.5 text-xs uppercase text-white"
              >
                🎟️ Browse Live Shows
              </Link>
              <Link
                to="/gift-cards"
                className="neo-btn w-full bg-[#F7C948] py-2.5 text-xs uppercase text-[#18181B]"
              >
                🎁 Gift Card Store ({giftCards.length})
              </Link>
              <Link
                to="/list-your-show"
                className="neo-btn w-full bg-white py-2.5 text-xs uppercase text-[#18181B]"
              >
                ➕ List Your Show
              </Link>
            </div>
          </div>
        </aside>

        <section className="space-y-8 lg:col-span-8">
          <div>
            <h1 className="font-display text-3xl uppercase leading-none text-[#18181B] sm:text-4xl">
              MY EXCLUSIUM PASSES
            </h1>
            <p className="mt-2 text-sm font-medium text-[#18181B]/70">
              Your confirmed e-tickets and active Exclusium gift cards.
            </p>
          </div>

          {loading && (
            <div className="grid gap-4 sm:grid-cols-2">
              {[1, 2].map((n) => (
                <div key={n} className="neo-card h-52 animate-pulse bg-[#FFF8E7]" />
              ))}
            </div>
          )}

          {error && (
            <div className="neo-card bg-[#FF6B57]/20 p-4 text-sm font-bold text-[#991B1B]">
              {error}
            </div>
          )}

          {!loading && !error && bookings.length === 0 && (
            <div className="neo-card bg-[#FFFDF7] p-10 text-center">
              <p className="font-display text-2xl uppercase text-[#18181B]">
                No passes booked yet
              </p>
              <Link
                to="/"
                className="neo-btn mt-4 bg-[#FF6B57] px-6 py-2.5 text-xs uppercase text-white"
              >
                Discover Shows →
              </Link>
            </div>
          )}

          {!loading && !error && bookings.length > 0 && (
            <div className="grid gap-5 sm:grid-cols-2">
              {bookings.map((b, i) => {
                const stamp = getDateStamp(b.start_time);
                const themes = ["coral", "purple", "teal", "gold"];
                const posterSrc = resolveMediaUrl(b.poster_url);
                return (
                  <article
                    key={b.id}
                    className="neo-card flex flex-col justify-between overflow-hidden"
                  >
                    <div>
                      <div
                        className={`relative flex h-32 items-end justify-between overflow-hidden border-b-2 border-[#18181B] p-3 ${getBannerGradient(
                          themes[i % themes.length]
                        )}`}
                      >
                        {posterSrc && (
                          <img
                            src={posterSrc}
                            alt={b.event_title}
                            className="absolute inset-0 h-full w-full object-cover object-top"
                          />
                        )}
                        <div className="pointer-events-none absolute inset-0 bg-gradient-to-t from-black/75 via-black/20 to-transparent" />
                        <span className="relative rounded-lg border-2 border-[#18181B] bg-[#F7C948] px-2.5 py-0.5 font-display text-sm text-[#18181B] shadow-neo-sm">
                          SEAT {b.seat_label}
                        </span>
                        <div className="relative rounded-xl border-2 border-[#18181B] bg-white px-2.5 py-1 text-center shadow-neo-sm">
                          <p className="text-[9px] font-extrabold text-[#FF6B57]">
                            {stamp.month}
                          </p>
                          <p className="font-display text-sm leading-none text-[#18181B]">
                            {stamp.day}
                          </p>
                        </div>
                      </div>

                      <div className="p-4">
                        <h3 className="font-display text-lg uppercase leading-snug text-[#18181B]">
                          {b.event_title}
                        </h3>
                        <p className="mt-1 text-xs font-bold text-[#189A8E]">
                          📍 {b.venue}
                        </p>
                        <p className="mt-1 text-xs font-medium text-[#18181B]/70">
                          {formatEventDate(b.start_time)}
                        </p>
                      </div>
                    </div>

                    <div className="border-t-2 border-dashed border-[#18181B]/30 bg-[#FDF6E3] px-4 py-3">
                      <div className="flex items-center justify-between">
                        <span className="font-mono text-[11px] font-bold text-[#18181B]/65">
                          ID: {b.id.slice(0, 8).toUpperCase()}
                        </span>
                        <span className="font-display text-base text-[#18181B]">
                          {formatINR(b.amount)}
                        </span>
                      </div>
                      <Link
                        to={`/events/${b.event_id}`}
                        className="mt-2 inline-block text-xs font-extrabold text-[#FF6B57] hover:underline"
                      >
                        Open Live Seat Map →
                      </Link>
                    </div>
                  </article>
                );
              })}
            </div>
          )}

          {giftCards.length > 0 && (
            <div>
              <h2 className="mb-3 font-display text-xl uppercase text-[#18181B]">
                🎁 My Gift Cards
              </h2>
              <div className="grid gap-3 sm:grid-cols-2">
                {giftCards.map((gc) => (
                  <div
                    key={gc.id}
                    className="flex items-center justify-between rounded-xl border-2 border-[#18181B] bg-white p-4 shadow-neo-sm"
                  >
                    <div>
                      <p className="font-mono text-sm font-extrabold text-[#18181B]">
                        {gc.code}
                      </p>
                      <p className="text-xs font-medium text-[#18181B]/65">
                        {gc.template_title} · For {gc.recipient_name}
                      </p>
                    </div>
                    <span className="rounded-lg border border-[#18181B] bg-[#F7C948] px-2.5 py-1 font-mono text-xs font-extrabold">
                      {formatINR(gc.remaining_balance)}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </section>
      </div>
    </main>
  );
}