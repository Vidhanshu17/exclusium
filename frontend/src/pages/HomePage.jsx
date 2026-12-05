import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import ShowCard from "../components/ShowCard";
import { useCity } from "../context/CityContext";
import { apiFetch, formatEventDate, resolveMediaUrl } from "../lib/api";
import { dedupeShowsBySlug, getBannerGradient, getCategoryEmoji } from "../lib/theme";

const LIVE_TILES = [
  {
    title: "COMEDY SHOWS",
    sub: "Laughter Therapy",
    category: "Events",
    emoji: "🎤",
    bg: "bg-[#6C5CE7] text-white",
  },
  {
    title: "AMUSEMENT PARK",
    sub: "Amusement Park",
    category: "Activities",
    emoji: "🎢",
    bg: "bg-[#4ECDC4] text-[#18181B]",
  },
  {
    title: "THEATRE SHOWS",
    sub: "Theatre Shows",
    category: "Plays",
    emoji: "🎭",
    bg: "bg-[#FF6B57] text-white",
  },
  {
    title: "KIDS & SCIENCE",
    sub: "Kids",
    category: "Activities",
    emoji: "🪐",
    bg: "bg-[#F7C948] text-[#18181B]",
  },
  {
    title: "MUSIC STUDIO",
    sub: "Music Studio",
    category: "Events",
    emoji: "🎸",
    bg: "bg-[#189A8E] text-white",
  },
];

export default function HomePage() {
  const { city, openCityModal } = useCity();
  const [allEvents, setAllEvents] = useState([]);
  const [loading, setLoading] = useState(true);
  const [slideIdx, setSlideIdx] = useState(0);

  useEffect(() => {
    setLoading(true);
    const params = city && city !== "All" ? `?city=${encodeURIComponent(city)}` : "";
    apiFetch(`/events${params}`)
      .then((data) => {
        if (data.length < 4 && city !== "All") {
          return apiFetch("/events");
        }
        return data;
      })
      .then(setAllEvents)
      .catch(() => setAllEvents([]))
      .finally(() => setLoading(false));
  }, [city]);

  const deduped = useMemo(() => dedupeShowsBySlug(allEvents), [allEvents]);

  const heroSlides = useMemo(() => {
    const promoted = deduped.filter((e) => e.is_promoted);
    return (promoted.length ? promoted : deduped).slice(0, 4);
  }, [deduped]);

  useEffect(() => {
    if (heroSlides.length <= 1) return;
    const t = setInterval(
      () => setSlideIdx((prev) => (prev + 1) % heroSlides.length),
      5500
    );
    return () => clearInterval(t);
  }, [heroSlides.length]);

  const movies = useMemo(
    () => deduped.filter((e) => e.category === "Movies").slice(0, 4),
    [deduped]
  );
  const premieres = useMemo(
    () => deduped.filter((e) => e.is_premiere || e.category === "Stream").slice(0, 4),
    [deduped]
  );
  const musicStudio = useMemo(
    () =>
      deduped
        .filter((e) => e.subcategory.toLowerCase().includes("music"))
        .slice(0, 4),
    [deduped]
  );
  const comedyShows = useMemo(
    () =>
      deduped
        .filter(
          (e) =>
            e.subcategory.toLowerCase().includes("laughter") ||
            e.genre.toLowerCase().includes("comedy")
        )
        .slice(0, 4),
    [deduped]
  );
  const playsShows = useMemo(
    () => deduped.filter((e) => e.category === "Plays").slice(0, 4),
    [deduped]
  );
  const sportsAndOutdoor = useMemo(
    () =>
      deduped
        .filter((e) => e.category === "Sports" || e.category === "Activities")
        .slice(0, 4),
    [deduped]
  );

  const activeHero = heroSlides[slideIdx % Math.max(1, heroSlides.length)];
  const activeHeroPoster = resolveMediaUrl(activeHero?.poster_url);

  return (
    <main className="mx-auto max-w-6xl space-y-12 px-4 py-7">
      {/* 1. Neo-Brutalist Hero Promo Carousel with Real Poster */}
      {activeHero && (
        <section className="neo-card relative overflow-hidden p-6 shadow-neo-lg sm:p-8">
          <div
            className={`absolute inset-0 opacity-20 ${getBannerGradient(
              activeHero.banner_theme
            )}`}
          />
          <div className="relative grid items-center gap-6 lg:grid-cols-12">
            <div className="lg:col-span-8">
              <div className="flex flex-wrap items-center gap-2">
                <span className="neo-pill bg-[#F7C948] text-[#18181B]">
                  ⚡ EXCLUSIUM SPOTLIGHT
                </span>
                <button
                  type="button"
                  onClick={openCityModal}
                  className="neo-pill bg-white text-[#18181B] hover:bg-[#4ECDC4]"
                >
                  📍 {city === "All" ? "All India" : city} · Change
                </button>
              </div>

              <h1 className="mt-4 font-display text-3xl uppercase leading-[0.95] text-[#18181B] sm:text-5xl">
                {activeHero.title}
              </h1>
              <p className="mt-2.5 max-w-xl text-sm font-medium text-[#18181B]/80 sm:text-base">
                {activeHero.description}
              </p>

              <div className="mt-4 flex flex-wrap items-center gap-2.5 text-xs font-extrabold">
                <span className="rounded-lg border-2 border-[#18181B] bg-white px-2.5 py-1">
                  📍 {activeHero.venue}, {activeHero.city}
                </span>
                <span className="rounded-lg border-2 border-[#18181B] bg-[#4ECDC4] px-2.5 py-1">
                  🗓️ {formatEventDate(activeHero.start_time)}
                </span>
                <span className="rounded-lg border-2 border-[#18181B] bg-[#18181B] px-2.5 py-1 text-[#F7C948]">
                  ★ {activeHero.rating.toFixed(1)}/10 · {activeHero.votes_label}
                </span>
              </div>

              <div className="mt-6 flex flex-wrap items-center gap-3">
                <Link
                  to={`/show/${activeHero.slug}`}
                  className="neo-btn bg-[#FF6B57] px-6 py-3 text-sm uppercase text-white hover:bg-[#f25843]"
                >
                  Book Showtimes →
                </Link>
                <Link
                  to="/offers"
                  className="neo-btn bg-white px-5 py-3 text-sm uppercase text-[#18181B] hover:bg-[#F7C948]"
                >
                  🏷️ Offers
                </Link>
                <Link
                  to="/gift-cards"
                  className="neo-btn bg-[#F7C948] px-5 py-3 text-sm uppercase text-[#18181B]"
                >
                  🎁 Gift Cards
                </Link>
              </div>

              {/* Carousel Controls */}
              <div className="mt-6 flex items-center gap-4">
                <div className="flex gap-1.5">
                  {heroSlides.map((s, idx) => (
                    <button
                      key={s.id}
                      type="button"
                      onClick={() => setSlideIdx(idx)}
                      className={`h-3 rounded-full border-2 border-[#18181B] transition-all ${
                        idx === slideIdx
                          ? "w-8 bg-[#FF6B57]"
                          : "w-3 bg-white hover:bg-[#F7C948]"
                      }`}
                      aria-label={`Slide ${idx + 1}`}
                    />
                  ))}
                </div>
                <div className="flex gap-2">
                  <button
                    type="button"
                    onClick={() =>
                      setSlideIdx(
                        (prev) => (prev - 1 + heroSlides.length) % heroSlides.length
                      )
                    }
                    className="neo-btn bg-white px-3 py-1 text-xs"
                  >
                    ◀
                  </button>
                  <button
                    type="button"
                    onClick={() =>
                      setSlideIdx((prev) => (prev + 1) % heroSlides.length)
                    }
                    className="neo-btn bg-white px-3 py-1 text-xs"
                  >
                    ▶
                  </button>
                </div>
              </div>
            </div>

            {/* Right Framed Official Poster */}
            <div className="flex justify-center lg:col-span-4 lg:justify-end">
              <Link
                to={`/show/${activeHero.slug}`}
                className="block w-52 overflow-hidden rounded-2xl border-2 border-[#18181B] bg-[#18181B] shadow-neo-lg transition-transform hover:-rotate-1 sm:w-56"
              >
                <div className="aspect-[2/3] w-full overflow-hidden">
                  {activeHeroPoster ? (
                    <img
                      src={activeHeroPoster}
                      alt={activeHero.title}
                      className="h-full w-full object-cover object-top"
                    />
                  ) : (
                    <div
                      className={`flex h-full w-full items-center justify-center text-6xl ${getBannerGradient(
                        activeHero.banner_theme
                      )}`}
                    >
                      {getCategoryEmoji(activeHero.category, activeHero.subcategory)}
                    </div>
                  )}
                </div>
              </Link>
            </div>
          </div>
        </section>
      )}

      {loading && (
        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
          {[1, 2, 3, 4].map((n) => (
            <div key={n} className="neo-card h-96 animate-pulse bg-[#FFF8E7]" />
          ))}
        </div>
      )}

      {/* 2. Recommended Movies */}
      {!loading && movies.length > 0 && (
        <section>
          <div className="mb-4 flex items-end justify-between">
            <div>
              <h2 className="font-display text-2xl uppercase text-[#18181B]">
                Recommended Movies
              </h2>
              <p className="text-xs font-bold text-[#18181B]/65">
                Top-rated IMAX, 3D &amp; 2D screenings{" "}
                {city !== "All" ? `near ${city}` : "across India"}
              </p>
            </div>
            <Link
              to="/explore/Movies"
              className="text-xs font-extrabold uppercase text-[#FF6B57] hover:underline"
            >
              See All Movies →
            </Link>
          </div>
          <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
            {movies.map((m) => (
              <ShowCard key={m.id} show={m} />
            ))}
          </div>
        </section>
      )}

      {/* 3. The Best of Live Events Category Tiles */}
      <section>
        <div className="mb-4">
          <h2 className="font-display text-2xl uppercase text-[#18181B]">
            The Best of Live Events
          </h2>
          <p className="text-xs font-bold text-[#18181B]/65">
            Jump straight into your vibe
          </p>
        </div>
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-5">
          {LIVE_TILES.map((tile) => {
            const count = deduped.filter(
              (e) =>
                e.subcategory.toLowerCase().includes(tile.sub.toLowerCase()) ||
                e.category.toLowerCase() === tile.category.toLowerCase()
            ).length;
            return (
              <Link
                key={tile.title}
                to={`/explore/${tile.category}?subcategory=${encodeURIComponent(
                  tile.sub
                )}`}
                className={`neo-card flex flex-col justify-between p-4 transition-transform hover:-translate-y-1 ${tile.bg}`}
              >
                <span className="flex h-11 w-11 items-center justify-center rounded-xl border-2 border-[#18181B] bg-white text-2xl shadow-neo-sm">
                  {tile.emoji}
                </span>
                <div className="mt-5">
                  <p className="font-display text-base uppercase leading-tight">
                    {tile.title}
                  </p>
                  <p className="mt-1 font-mono text-xs font-bold opacity-85">
                    {count} {count === 1 ? "Event" : "Events"} →
                  </p>
                </div>
              </Link>
            );
          })}
        </div>
      </section>

      {/* 4. Exclusium PREMIERE Dark Band */}
      {!loading && premieres.length > 0 && (
        <section className="rounded-3xl border-2 border-[#18181B] bg-[#18181B] p-6 text-white shadow-neo-lg sm:p-8">
          <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-3">
              <span className="flex h-11 w-11 items-center justify-center rounded-full border-2 border-white bg-[#FF6B57] text-lg font-black text-white">
                ▶
              </span>
              <div>
                <h2 className="font-display text-2xl uppercase tracking-wide text-[#F7C948]">
                  EXCLUSIUM PREMIERES
                </h2>
                <p className="text-xs font-medium text-white/75">
                  Brand-new 4K Stream releases every Friday
                </p>
              </div>
            </div>
            <Link
              to="/explore/Stream"
              className="neo-btn border-white bg-[#FF6B57] px-4 py-2 text-xs uppercase text-white"
            >
              Browse Stream →
            </Link>
          </div>
          <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
            {premieres.map((p) => (
              <ShowCard key={p.id} show={p} />
            ))}
          </div>
        </section>
      )}

      {/* 5. Your Music Studio */}
      {!loading && musicStudio.length > 0 && (
        <section>
          <div className="mb-4 flex items-end justify-between">
            <h2 className="font-display text-2xl uppercase text-[#18181B]">
              🎸 Your Music Studio
            </h2>
            <Link
              to="/explore/Events?subcategory=Music%20Studio"
              className="text-xs font-extrabold uppercase text-[#FF6B57] hover:underline"
            >
              See All Concerts →
            </Link>
          </div>
          <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
            {musicStudio.map((item) => (
              <ShowCard key={item.id} show={item} />
            ))}
          </div>
        </section>
      )}

      {/* 6. Laughter Therapy */}
      {!loading && comedyShows.length > 0 && (
        <section>
          <div className="mb-4 flex items-end justify-between">
            <h2 className="font-display text-2xl uppercase text-[#18181B]">
              🎤 Laughter Therapy
            </h2>
            <Link
              to="/explore/Events?subcategory=Laughter%20Therapy"
              className="text-xs font-extrabold uppercase text-[#FF6B57] hover:underline"
            >
              See All Comedy →
            </Link>
          </div>
          <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
            {comedyShows.map((item) => (
              <ShowCard key={item.id} show={item} />
            ))}
          </div>
        </section>
      )}

      {/* 7. Stage & Theatre */}
      {!loading && playsShows.length > 0 && (
        <section>
          <div className="mb-4 flex items-end justify-between">
            <h2 className="font-display text-2xl uppercase text-[#18181B]">
              🎭 Stage &amp; Theatre
            </h2>
            <Link
              to="/explore/Plays"
              className="text-xs font-extrabold uppercase text-[#FF6B57] hover:underline"
            >
              See All Plays →
            </Link>
          </div>
          <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
            {playsShows.map((item) => (
              <ShowCard key={item.id} show={item} />
            ))}
          </div>
        </section>
      )}

      {/* 8. Sports & Outdoor Experiences */}
      {!loading && sportsAndOutdoor.length > 0 && (
        <section>
          <div className="mb-4 flex items-end justify-between">
            <h2 className="font-display text-2xl uppercase text-[#18181B]">
              🏏 Sports &amp; Outdoor Experiences
            </h2>
            <Link
              to="/explore/Sports"
              className="text-xs font-extrabold uppercase text-[#FF6B57] hover:underline"
            >
              Explore Sports →
            </Link>
          </div>
          <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
            {sportsAndOutdoor.map((item) => (
              <ShowCard key={item.id} show={item} />
            ))}
          </div>
        </section>
      )}
    </main>
  );
}