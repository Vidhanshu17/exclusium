import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { apiFetch, formatEventDate } from "../lib/api";
import { getDateStamp, getEventMeta } from "../lib/theme";

const CATEGORIES = [
  { id: "All", label: "All Events", icon: "✨" },
  { id: "Concerts", label: "Concerts", icon: "🎵" },
  { id: "Sports", label: "Sports", icon: "🏏" },
  { id: "Cinema", label: "Cinema", icon: "🎬" },
];

export default function EventsPage() {
  const [events, setEvents] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [search, setSearch] = useState("");
  const [selectedCategory, setSelectedCategory] = useState("All");

  useEffect(() => {
    apiFetch("/events")
      .then(setEvents)
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, []);

  const filteredEvents = useMemo(() => {
    return events.filter((event) => {
      const meta = getEventMeta(event);
      const matchesCat =
        selectedCategory === "All" || meta.category === selectedCategory;
      const q = search.trim().toLowerCase();
      const matchesQuery =
        !q ||
        event.title.toLowerCase().includes(q) ||
        event.venue.toLowerCase().includes(q);
      return matchesCat && matchesQuery;
    });
  }, [events, search, selectedCategory]);

  const spotlightEvent = events[0] || null;

  return (
    <main className="mx-auto max-w-6xl px-4 py-8 sm:py-10">
      {/* Hero Section */}
      <section className="grid items-center gap-8 lg:grid-cols-12">
        <div className="lg:col-span-7">
          <div className="inline-flex items-center gap-2 rounded-full border-2 border-[#18181B] bg-[#F7C948] px-3.5 py-1 text-xs font-bold shadow-neo-sm">
            <span className="h-2 w-2 rounded-full bg-[#189A8E]" />
            REDIS DISTRIBUTED LOCKS · POSTGRESQL ACID · LIVE WEBSOCKETS
          </div>

          <div className="relative mt-4 inline-block">
            <h1 className="font-display text-4xl uppercase leading-[0.95] tracking-tight text-[#18181B] sm:text-6xl">
              LOCK YOUR SEAT.
              <br />
              LIVE &amp; INSTANT.
            </h1>
            <span className="absolute -right-7 -top-3 text-2xl text-[#FF6B57] sm:text-3xl">
              ✦
            </span>
            <span className="absolute -bottom-2 -right-5 text-xl text-[#F7C948]">
              ★
            </span>
          </div>

          <p className="mt-3 max-w-xl text-base font-medium text-[#18181B]/75">
            High-concurrency event booking engineered to prevent double-bookings.
            Hold any seat for 10 minutes and watch live availability sync across
            every open tab in real time.
          </p>

          {/* Search Bar */}
          <div className="mt-5 flex max-w-xl items-center rounded-full border-2 border-[#18181B] bg-white px-4 py-2 shadow-neo-sm focus-within:shadow-neo">
            <span className="mr-2.5 text-lg">🔍</span>
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search by event name, stadium, or city..."
              className="w-full bg-transparent text-sm font-medium text-[#18181B] placeholder:text-[#18181B]/45 focus:outline-none"
            />
            {search && (
              <button
                type="button"
                onClick={() => setSearch("")}
                className="ml-2 rounded-full bg-[#FDF6E3] px-2 py-0.5 text-xs font-bold text-[#18181B]"
              >
                ✕
              </button>
            )}
          </div>

          {/* Category Filter Pills */}
          <div className="mt-4 flex flex-wrap gap-2.5">
            {CATEGORIES.map((cat) => {
              const active = selectedCategory === cat.id;
              return (
                <button
                  key={cat.id}
                  type="button"
                  onClick={() => setSelectedCategory(cat.id)}
                  className={`neo-pill ${
                    active
                      ? "bg-[#FF6B57] text-white"
                      : "bg-white text-[#18181B] hover:bg-[#F7C948]"
                  }`}
                >
                  <span>{cat.icon}</span>
                  <span>{cat.label}</span>
                </button>
              );
            })}
          </div>
        </div>

        {/* Right Spotlight Event Card */}
        {spotlightEvent && (
          <div className="lg:col-span-5">
            <div className="neo-card relative overflow-hidden bg-[#6C5CE7] p-6 text-white shadow-neo-lg">
              <div className="inline-block -rotate-2 rounded-full border-2 border-[#18181B] bg-[#F7C948] px-3 py-0.5 text-xs font-extrabold uppercase text-[#18181B] shadow-neo-sm">
                ⚡ Next Live Event
              </div>
              <h2 className="mt-4 font-display text-2xl uppercase leading-tight sm:text-3xl">
                {spotlightEvent.title}
              </h2>
              <p className="mt-2 text-sm font-medium text-white/90">
                📍 {spotlightEvent.venue}
              </p>
              <p className="mt-1 text-xs font-bold text-[#F7C948]">
                {formatEventDate(spotlightEvent.start_time)}
              </p>

              <div className="mt-5 flex flex-wrap items-center justify-between gap-3">
                <span className="rounded-xl border-2 border-[#18181B] bg-white px-3 py-1.5 text-xs font-extrabold text-[#18181B] shadow-neo-sm">
                  {spotlightEvent.available_seats} / {spotlightEvent.total_seats}{" "}
                  seats available
                </span>
                <Link
                  to={`/events/${spotlightEvent.id}`}
                  className="neo-btn bg-[#FF6B57] px-5 py-2.5 text-sm text-white hover:bg-[#f25843]"
                >
                  Open Seat Map →
                </Link>
              </div>
            </div>
          </div>
        )}
      </section>

      {/* Live Events Catalog */}
      <section className="mt-12">
        <div className="mb-5 flex items-center justify-between">
          <h2 className="font-display text-2xl uppercase text-[#18181B]">
            Live Events
          </h2>
          <span className="text-xs font-bold uppercase tracking-wide text-[#18181B]/60">
            Showing {filteredEvents.length} of {events.length} events
          </span>
        </div>

        {loading && (
          <div className="grid gap-6 md:grid-cols-3">
            {[1, 2, 3].map((n) => (
              <div
                key={n}
                className="neo-card h-80 animate-pulse bg-[#FFF8E7]"
              />
            ))}
          </div>
        )}

        {error && (
          <div className="neo-card bg-[#FF6B57]/20 p-5 text-sm font-bold text-[#991B1B]">
            Failed to load events: {error}
          </div>
        )}

        {!loading && !error && filteredEvents.length === 0 && (
          <div className="neo-card p-10 text-center">
            <p className="font-display text-xl uppercase text-[#18181B]">
              No matching events found
            </p>
            <button
              type="button"
              onClick={() => {
                setSearch("");
                setSelectedCategory("All");
              }}
              className="neo-btn mt-4 bg-[#F7C948] px-4 py-2 text-xs text-[#18181B]"
            >
              Clear Search &amp; Filters
            </button>
          </div>
        )}

        {!loading && !error && filteredEvents.length > 0 && (
          <div className="grid gap-6 md:grid-cols-3">
            {filteredEvents.map((event) => {
              const meta = getEventMeta(event);
              const stamp = getDateStamp(event.start_time);
              const bookedPct = Math.round(
                ((event.total_seats - event.available_seats) /
                  Math.max(1, event.total_seats)) *
                  100
              );

              return (
                <article
                  key={event.id}
                  className="neo-card flex flex-col justify-between overflow-hidden transition-transform hover:-translate-y-1"
                >
                  <div>
                    <div
                      className={`relative h-40 border-b-2 border-[#18181B] p-4 ${meta.bannerBg}`}
                    >
                      <span
                        className={`inline-block rounded-full border-2 border-[#18181B] px-3 py-0.5 text-xs font-extrabold shadow-neo-sm ${meta.badgeBg}`}
                      >
                        {meta.category}
                      </span>

                      <div className="mt-4 flex items-center justify-between">
                        <span className="font-display text-lg uppercase leading-tight text-white drop-shadow-[2px_2px_0px_#18181B]">
                          {meta.tagline}
                        </span>
                        <span className="flex h-12 w-12 items-center justify-center rounded-2xl border-2 border-[#18181B] bg-white text-2xl shadow-neo-sm">
                          {meta.emoji}
                        </span>
                      </div>

                      <div className="absolute -bottom-5 right-4 flex flex-col items-center rounded-xl border-2 border-[#18181B] bg-white px-2.5 py-1 text-center shadow-neo-sm">
                        <span className="text-[10px] font-extrabold tracking-wider text-[#FF6B57]">
                          {stamp.month}
                        </span>
                        <span className="font-display text-lg leading-none text-[#18181B]">
                          {stamp.day}
                        </span>
                      </div>
                    </div>

                    <div className="p-5 pt-6">
                      <h3 className="font-display text-xl uppercase leading-snug text-[#18181B]">
                        {event.title}
                      </h3>
                      <p className="mt-1.5 text-xs font-bold text-[#189A8E]">
                        📍 {event.venue}
                      </p>
                      {event.description && (
                        <p className="mt-2 line-clamp-2 text-sm text-[#18181B]/70">
                          {event.description}
                        </p>
                      )}
                    </div>
                  </div>

                  <div className="px-5 pb-5">
                    <div className="mb-2 flex items-center justify-between text-xs font-bold">
                      <span className="text-[#18181B]/70">
                        Seats ₹800 – ₹2,500
                      </span>
                      <span className="rounded-md border border-[#18181B] bg-[#F7C948] px-2 py-0.5 text-[#18181B]">
                        {event.available_seats} open
                      </span>
                    </div>

                    <div className="mb-4 h-2.5 w-full overflow-hidden rounded-full border-2 border-[#18181B] bg-[#FDF6E3]">
                      <div
                        className="h-full bg-[#FF6B57] transition-all"
                        style={{ width: `${bookedPct}%` }}
                      />
                    </div>

                    <Link
                      to={`/events/${event.id}`}
                      className="neo-btn w-full bg-[#189A8E] py-2.5 text-sm text-white hover:bg-[#148278]"
                    >
                      Select Seats →
                    </Link>
                  </div>
                </article>
              );
            })}
          </div>
        )}
      </section>
    </main>
  );
}