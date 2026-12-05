import { useEffect, useMemo, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import ShowCard from "../components/ShowCard";
import { useCity } from "../context/CityContext";
import { apiFetch, formatEventDate } from "../lib/api";
import { dedupeShowsBySlug } from "../lib/theme";

const LANGUAGES = ["Hindi", "English", "Tamil", "Telugu", "Kannada", "Punjabi", "Marathi", "Korean"];
const GENRES = ["Action", "Sci-Fi", "Comedy", "Drama", "Concert", "Music Festival", "Theatre", "Sports", "Family", "Thriller"];
const FORMATS = ["IMAX 3D", "IMAX 2D", "IMAX 70mm", "3D", "2D", "4K Stream", "Live", "Day Pass"];

export default function ExplorePage() {
  const { category = "All" } = useParams();
  const [searchParams, setSearchParams] = useSearchParams();
  const { city, setCity, openCityModal } = useCity();

  const initialQ = searchParams.get("q") || "";
  const initialSub = searchParams.get("subcategory") || "";

  const [events, setEvents] = useState([]);
  const [loading, setLoading] = useState(true);
  const [language, setLanguage] = useState("");
  const [genre, setGenre] = useState("");
  const [format, setFormat] = useState("");
  const [browseByVenues, setBrowseByVenues] = useState(false);

  useEffect(() => {
    setLoading(true);
    const params = new URLSearchParams();
    if (city && city !== "All") params.set("city", city);
    if (category && category !== "All") params.set("category", category);
    if (initialSub) params.set("subcategory", initialSub);
    if (language) params.set("language", language);
    if (genre) params.set("genre", genre);
    if (format) params.set("format", format);
    if (initialQ) params.set("q", initialQ);

    apiFetch(`/events?${params.toString()}`)
      .then(setEvents)
      .catch(() => setEvents([]))
      .finally(() => setLoading(false));
  }, [city, category, initialSub, language, genre, format, initialQ]);

  const dedupedShows = useMemo(() => dedupeShowsBySlug(events), [events]);

  const venuesGrouped = useMemo(() => {
    const map = new Map();
    for (const ev of events) {
      const key = `${ev.venue} (${ev.city})`;
      if (!map.has(key)) map.set(key, []);
      map.get(key).push(ev);
    }
    return Array.from(map.entries());
  }, [events]);

  const clearAllFilters = () => {
    setLanguage("");
    setGenre("");
    setFormat("");
    setSearchParams({});
  };

  return (
    <main className="mx-auto max-w-6xl px-4 py-8">
      <div className="grid gap-6 lg:grid-cols-12">
        {/* Left Filter Sidebar */}
        <aside className="space-y-4 lg:col-span-3">
          <div className="flex items-center justify-between">
            <h2 className="font-display text-xl uppercase text-[#18181B]">
              Filters
            </h2>
            {(language || genre || format || initialQ || initialSub) && (
              <button
                type="button"
                onClick={clearAllFilters}
                className="text-xs font-extrabold uppercase text-[#FF6B57] hover:underline"
              >
                Clear All
              </button>
            )}
          </div>

          {/* Languages */}
          <div className="neo-card p-4">
            <div className="flex items-center justify-between">
              <h3 className="text-xs font-extrabold uppercase tracking-wide text-[#18181B]">
                Languages
              </h3>
              {language && (
                <button
                  type="button"
                  onClick={() => setLanguage("")}
                  className="text-[11px] font-bold text-[#FF6B57]"
                >
                  Clear
                </button>
              )}
            </div>
            <div className="mt-3 flex flex-wrap gap-1.5">
              {LANGUAGES.map((l) => (
                <button
                  key={l}
                  type="button"
                  onClick={() => setLanguage((prev) => (prev === l ? "" : l))}
                  className={`rounded-lg border-2 border-[#18181B] px-2.5 py-1 text-xs font-bold transition ${
                    language === l
                      ? "bg-[#FF6B57] text-white shadow-neo-sm"
                      : "bg-white text-[#18181B] hover:bg-[#F7C948]"
                  }`}
                >
                  {l}
                </button>
              ))}
            </div>
          </div>

          {/* Genres */}
          <div className="neo-card p-4">
            <div className="flex items-center justify-between">
              <h3 className="text-xs font-extrabold uppercase tracking-wide text-[#18181B]">
                Genres
              </h3>
              {genre && (
                <button
                  type="button"
                  onClick={() => setGenre("")}
                  className="text-[11px] font-bold text-[#FF6B57]"
                >
                  Clear
                </button>
              )}
            </div>
            <div className="mt-3 flex flex-wrap gap-1.5">
              {GENRES.map((g) => (
                <button
                  key={g}
                  type="button"
                  onClick={() => setGenre((prev) => (prev === g ? "" : g))}
                  className={`rounded-lg border-2 border-[#18181B] px-2.5 py-1 text-xs font-bold transition ${
                    genre === g
                      ? "bg-[#189A8E] text-white shadow-neo-sm"
                      : "bg-white text-[#18181B] hover:bg-[#4ECDC4]"
                  }`}
                >
                  {g}
                </button>
              ))}
            </div>
          </div>

          {/* Format */}
          <div className="neo-card p-4">
            <div className="flex items-center justify-between">
              <h3 className="text-xs font-extrabold uppercase tracking-wide text-[#18181B]">
                Format
              </h3>
              {format && (
                <button
                  type="button"
                  onClick={() => setFormat("")}
                  className="text-[11px] font-bold text-[#FF6B57]"
                >
                  Clear
                </button>
              )}
            </div>
            <div className="mt-3 flex flex-wrap gap-1.5">
              {FORMATS.map((f) => (
                <button
                  key={f}
                  type="button"
                  onClick={() => setFormat((prev) => (prev === f ? "" : f))}
                  className={`rounded-lg border-2 border-[#18181B] px-2.5 py-1 text-xs font-bold transition ${
                    format === f
                      ? "bg-[#6C5CE7] text-white shadow-neo-sm"
                      : "bg-white text-[#18181B] hover:bg-[#F7C948]"
                  }`}
                >
                  {f}
                </button>
              ))}
            </div>
          </div>

          {/* Browse by Venues / Cinemas Toggle */}
          <button
            type="button"
            onClick={() => setBrowseByVenues((v) => !v)}
            className={`neo-btn w-full py-2.5 text-xs uppercase ${
              browseByVenues
                ? "bg-[#18181B] text-[#F7C948]"
                : "bg-white text-[#18181B] hover:bg-[#F7C948]"
            }`}
          >
            {browseByVenues ? "🎬 Show Poster Grid" : "🏟️ Browse by Cinemas / Venues"}
          </button>
        </aside>

        {/* Main Right Results Area */}
        <section className="lg:col-span-9">
          <div className="flex flex-wrap items-end justify-between gap-3">
            <div>
              <h1 className="font-display text-3xl uppercase text-[#18181B]">
                {initialQ
                  ? `Search: "${initialQ}"`
                  : initialSub
                  ? initialSub
                  : category === "All"
                  ? "All Live Shows"
                  : category}{" "}
                {city !== "All" ? `in ${city}` : "Across India"}
              </h1>
              <p className="mt-1 text-xs font-bold text-[#18181B]/65">
                {dedupedShows.length} unique titles · {events.length} live
                bookable showtimes
              </p>
            </div>

            {city !== "All" && (
              <button
                type="button"
                onClick={() => setCity("All")}
                className="neo-pill bg-[#F7C948] text-[#18181B]"
              >
                🇮🇳 Show All Cities Instead
              </button>
            )}
          </div>

          {/* Quick Language Pills */}
          <div className="mt-4 flex flex-wrap gap-2">
            {LANGUAGES.slice(0, 6).map((l) => (
              <button
                key={l}
                type="button"
                onClick={() => setLanguage((prev) => (prev === l ? "" : l))}
                className={`neo-pill ${
                  language === l
                    ? "bg-[#FF6B57] text-white"
                    : "bg-white text-[#18181B] hover:bg-[#FDF6E3]"
                }`}
              >
                {l}
              </button>
            ))}
          </div>

          {/* Spotlight Strip */}
          <div className="neo-card mt-5 flex flex-wrap items-center justify-between gap-3 bg-[#FFFDF7] px-5 py-3.5">
            <div>
              <p className="font-display text-sm uppercase text-[#18181B]">
                Want to host your own show on Exclusium?
              </p>
              <p className="text-xs font-medium text-[#18181B]/65">
                Spin up a live 60-seat interactive venue map in 30 seconds.
              </p>
            </div>
            <Link
              to="/list-your-show"
              className="neo-btn bg-[#6C5CE7] px-4 py-2 text-xs uppercase text-white"
            >
              List Your Show →
            </Link>
          </div>

          {/* Content */}
          {loading ? (
            <div className="mt-6 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
              {[1, 2, 3].map((n) => (
                <div key={n} className="neo-card h-72 animate-pulse bg-[#FFF8E7]" />
              ))}
            </div>
          ) : events.length === 0 ? (
            <div className="neo-card mt-6 p-10 text-center">
              <p className="font-display text-2xl uppercase text-[#18181B]">
                No shows match your filters in {city === "All" ? "India" : city}
              </p>
              <p className="mt-2 text-sm font-medium text-[#18181B]/70">
                Try switching to All India or clearing a filter.
              </p>
              <div className="mt-5 flex flex-wrap justify-center gap-3">
                <button
                  type="button"
                  onClick={() => setCity("All")}
                  className="neo-btn bg-[#FF6B57] px-5 py-2 text-xs uppercase text-white"
                >
                  Switch to All India
                </button>
                <button
                  type="button"
                  onClick={openCityModal}
                  className="neo-btn bg-[#F7C948] px-5 py-2 text-xs uppercase text-[#18181B]"
                >
                  Change City
                </button>
                <button
                  type="button"
                  onClick={clearAllFilters}
                  className="neo-btn bg-white px-5 py-2 text-xs uppercase text-[#18181B]"
                >
                  Reset Filters
                </button>
              </div>
            </div>
          ) : browseByVenues ? (
            <div className="mt-6 space-y-4">
              {venuesGrouped.map(([venueTitle, venueShows]) => (
                <div key={venueTitle} className="neo-card p-5">
                  <h3 className="font-display text-lg uppercase text-[#18181B]">
                    🏟️ {venueTitle}
                  </h3>
                  <div className="mt-3 grid gap-3 sm:grid-cols-2">
                    {venueShows.map((s) => (
                      <Link
                        key={s.id}
                        to={`/events/${s.id}`}
                        className="flex items-center justify-between rounded-xl border-2 border-[#18181B] bg-[#FDF6E3] px-4 py-3 transition hover:bg-[#F7C948]"
                      >
                        <div>
                          <p className="text-sm font-extrabold text-[#18181B]">
                            {s.title}
                          </p>
                          <p className="text-xs font-bold text-[#189A8E]">
                            {s.format} · {formatEventDate(s.start_time)}
                          </p>
                        </div>
                        <span className="rounded-lg border border-[#18181B] bg-white px-2.5 py-1 font-mono text-xs font-bold">
                          {s.available_seats} open →
                        </span>
                      </Link>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <div className="mt-6 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
              {dedupedShows.map((show) => (
                <ShowCard key={show.id} show={show} />
              ))}
            </div>
          )}
        </section>
      </div>
    </main>
  );
}