import { useEffect, useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { useCity } from "../context/CityContext";
import { apiFetch, formatEventDate, formatINR, resolveMediaUrl } from "../lib/api";
import { getBannerGradient, getCategoryEmoji } from "../lib/theme";

export default function ShowDetailPage() {
  const { slug } = useParams();
  const { city } = useCity();
  const [show, setShow] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [selectedCityTab, setSelectedCityTab] = useState("ALL");
  const [imgFailed, setImgFailed] = useState(false);

  useEffect(() => {
    setLoading(true);
    setImgFailed(false);
    apiFetch(`/events/shows/${encodeURIComponent(slug)}`)
      .then((data) => {
        setShow(data);
        if (
          city !== "All" &&
          data.cities.some((c) => c.toLowerCase() === city.toLowerCase())
        ) {
          const matched = data.cities.find(
            (c) => c.toLowerCase() === city.toLowerCase()
          );
          setSelectedCityTab(matched || "ALL");
        } else {
          setSelectedCityTab("ALL");
        }
      })
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, [slug, city]);

  const venuesGrouped = useMemo(() => {
    if (!show) return [];
    const filtered =
      selectedCityTab === "ALL"
        ? show.showtimes
        : show.showtimes.filter((s) => s.city === selectedCityTab);

    const map = new Map();
    for (const st of filtered) {
      const key = `${st.venue} · ${st.city}`;
      if (!map.has(key)) map.set(key, []);
      map.get(key).push(st);
    }
    return Array.from(map.entries());
  }, [show, selectedCityTab]);

  if (loading) {
    return (
      <main className="mx-auto max-w-6xl px-4 py-10">
        <div className="neo-card h-80 animate-pulse bg-[#FFF8E7]" />
      </main>
    );
  }

  if (error || !show) {
    return (
      <main className="mx-auto max-w-4xl px-4 py-12 text-center">
        <div className="neo-card p-10">
          <h1 className="font-display text-2xl uppercase">Show Not Found</h1>
          <p className="mt-2 text-sm text-[#18181B]/70">{error}</p>
          <Link
            to="/"
            className="neo-btn mt-5 bg-[#FF6B57] px-5 py-2.5 text-xs uppercase text-white"
          >
            Back to Home
          </Link>
        </div>
      </main>
    );
  }

  const emoji = getCategoryEmoji(show.category, show.subcategory);
  const posterSrc = !imgFailed ? resolveMediaUrl(show.poster_url) : null;

  return (
    <main className="mx-auto max-w-6xl space-y-8 px-4 py-8">
      <section className="neo-card overflow-hidden shadow-neo-lg">
        <div
          className={`grid items-center gap-6 p-6 text-white sm:p-8 lg:grid-cols-12 ${getBannerGradient(
            show.banner_theme
          )}`}
        >
          {/* Real Vertical Movie/Event Poster */}
          <div className="mx-auto w-48 overflow-hidden rounded-2xl border-2 border-[#18181B] bg-[#18181B] shadow-neo sm:w-52 lg:col-span-3 lg:w-full">
            <div className="aspect-[2/3] w-full">
              {posterSrc ? (
                <img
                  src={posterSrc}
                  alt={show.title}
                  onError={() => setImgFailed(true)}
                  className="h-full w-full object-cover object-top"
                />
              ) : (
                <div className="flex h-full w-full items-center justify-center bg-[#FFFDF7] text-7xl">
                  {emoji}
                </div>
              )}
            </div>
          </div>

          <div className="lg:col-span-9">
            <div className="flex flex-wrap items-center gap-2">
              <span className="rounded-full border-2 border-[#18181B] bg-[#18181B] px-3 py-0.5 text-xs font-extrabold uppercase text-[#F7C948]">
                {show.category} · {show.subcategory}
              </span>
              <span className="rounded-full border-2 border-[#18181B] bg-white px-3 py-0.5 text-xs font-extrabold text-[#18181B]">
                ★ {show.rating.toFixed(1)}/10 ({show.votes_label})
              </span>
              {show.offer_tag && (
                <span className="rounded-full border-2 border-[#18181B] bg-[#F7C948] px-3 py-0.5 text-xs font-extrabold text-[#18181B]">
                  🏷️ {show.offer_tag}
                </span>
              )}
            </div>

            <h1 className="mt-3 font-display text-3xl uppercase leading-none drop-shadow-[2px_2px_0px_#18181B] sm:text-5xl">
              {show.title}
            </h1>

            <p className="mt-3 max-w-2xl text-sm font-medium text-white/95 sm:text-base">
              {show.description}
            </p>

            <div className="mt-4 flex flex-wrap gap-2 text-xs font-extrabold text-[#18181B]">
              <span className="rounded-lg border-2 border-[#18181B] bg-white px-3 py-1">
                🎞️ {show.format}
              </span>
              <span className="rounded-lg border-2 border-[#18181B] bg-white px-3 py-1">
                🗣️ {show.language}
              </span>
              <span className="rounded-lg border-2 border-[#18181B] bg-white px-3 py-1">
                ⏱️ {show.duration}
              </span>
              <span className="rounded-lg border-2 border-[#18181B] bg-[#F7C948] px-3 py-1">
                {show.certification}
              </span>
            </div>

            {show.cast_info && (
              <p className="mt-3 text-xs font-bold text-white/90">
                Featuring: {show.cast_info}
              </p>
            )}
          </div>
        </div>
      </section>

      <section>
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="font-display text-2xl uppercase text-[#18181B]">
              Select Venue &amp; Showtime
            </h2>
            <p className="text-xs font-bold text-[#18181B]/65">
              Pick any showtime to jump straight into the live real-time seat map
            </p>
          </div>

          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={() => setSelectedCityTab("ALL")}
              className={`neo-pill ${
                selectedCityTab === "ALL"
                  ? "bg-[#18181B] text-[#F7C948]"
                  : "bg-white text-[#18181B]"
              }`}
            >
              All Cities ({show.showtimes.length})
            </button>
            {show.cities.map((c) => (
              <button
                key={c}
                type="button"
                onClick={() => setSelectedCityTab(c)}
                className={`neo-pill ${
                  selectedCityTab === c
                    ? "bg-[#FF6B57] text-white"
                    : "bg-white text-[#18181B]"
                }`}
              >
                📍 {c}
              </button>
            ))}
          </div>
        </div>

        <div className="space-y-4">
          {venuesGrouped.map(([venueLabel, times]) => (
            <div key={venueLabel} className="neo-card p-5">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b-2 border-dashed border-[#18181B]/25 pb-3">
                <h3 className="font-display text-lg uppercase text-[#18181B]">
                  🏟️ {venueLabel}
                </h3>
                <span className="text-xs font-bold text-[#189A8E]">
                  ⚡ Instant E-Ticket · 10-Min Seat Hold
                </span>
              </div>

              <div className="mt-4 flex flex-wrap gap-3">
                {times.map((st) => (
                  <Link
                    key={st.event_id}
                    to={`/events/${st.event_id}`}
                    className="group rounded-2xl border-2 border-[#18181B] bg-[#FDF6E3] px-4 py-3 shadow-neo-sm transition hover:-translate-y-0.5 hover:bg-[#189A8E] hover:text-white"
                  >
                    <p className="font-mono text-sm font-extrabold">
                      {formatEventDate(st.start_time)}
                    </p>
                    <div className="mt-1.5 flex items-center gap-2 text-[11px] font-bold">
                      <span className="rounded border border-[#18181B] bg-[#F7C948] px-1.5 py-0.5 text-[#18181B]">
                        {st.format}
                      </span>
                      <span>
                        {formatINR(st.min_price)}–{formatINR(st.max_price)}
                      </span>
                      <span className="font-mono">
                        ({st.available_seats} left)
                      </span>
                    </div>
                  </Link>
                ))}
              </div>
            </div>
          ))}
        </div>
      </section>
    </main>
  );
}