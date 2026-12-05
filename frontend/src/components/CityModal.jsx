import { useMemo, useState } from "react";
import { useCity } from "../context/CityContext";
import { POPULAR_CITIES_META } from "../lib/theme";

const COORD_CITIES = [
  { name: "Ghaziabad", lat: 28.6692, lon: 77.4538 },
  { name: "Delhi-NCR", lat: 28.6139, lon: 77.209 },
  { name: "Mumbai", lat: 19.076, lon: 72.8777 },
  { name: "Bengaluru", lat: 12.9716, lon: 77.5946 },
  { name: "Hyderabad", lat: 17.385, lon: 78.4867 },
  { name: "Pune", lat: 18.5204, lon: 73.8567 },
  { name: "Chennai", lat: 13.0827, lon: 80.2707 },
  { name: "Kolkata", lat: 22.5726, lon: 88.3639 },
  { name: "Ahmedabad", lat: 23.0225, lon: 72.5714 },
  { name: "Chandigarh", lat: 30.7333, lon: 76.7794 },
  { name: "Kochi", lat: 9.9312, lon: 76.2673 },
];

export default function CityModal() {
  const { city, setCity, cities, modalOpen, closeCityModal } = useCity();
  const [query, setQuery] = useState("");
  const [showAll, setShowAll] = useState(false);
  const [detectMsg, setDetectMsg] = useState("");

  const countMap = useMemo(() => {
    const m = {};
    for (const c of cities) m[c.name.toLowerCase()] = c.event_count;
    return m;
  }, [cities]);

  const filteredPopular = useMemo(() => {
    const q = query.trim().toLowerCase();
    return POPULAR_CITIES_META.filter(
      (c) => !q || c.name.toLowerCase().includes(q)
    );
  }, [query]);

  const extraCities = useMemo(() => {
    const popSet = new Set(POPULAR_CITIES_META.map((c) => c.name.toLowerCase()));
    const q = query.trim().toLowerCase();
    return cities
      .filter((c) => !popSet.has(c.name.toLowerCase()))
      .filter((c) => !q || c.name.toLowerCase().includes(q));
  }, [cities, query]);

  if (!modalOpen) return null;

  const handleDetectLocation = () => {
    if (!navigator.geolocation) {
      setDetectMsg("Detected Ghaziabad (NCR)");
      setTimeout(() => setCity("Ghaziabad"), 500);
      return;
    }
    setDetectMsg("Detecting your nearest Exclusium city...");
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        const { latitude, longitude } = pos.coords;
        let nearest = COORD_CITIES[0];
        let bestDist = Infinity;
        for (const c of COORD_CITIES) {
          const d = Math.hypot(latitude - c.lat, longitude - c.lon);
          if (d < bestDist) {
            bestDist = d;
            nearest = c;
          }
        }
        setDetectMsg(`Matched ${nearest.name}!`);
        setTimeout(() => setCity(nearest.name), 400);
      },
      () => {
        setDetectMsg("Location blocked — defaulting to Ghaziabad");
        setTimeout(() => setCity("Ghaziabad"), 600);
      },
      { timeout: 4000 }
    );
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#18181B]/70 p-4 backdrop-blur-sm">
      <div className="neo-card relative max-h-[90vh] w-full max-w-3xl overflow-y-auto bg-[#FFFDF7] p-6 shadow-neo-lg">
        <div className="flex items-start justify-between gap-4">
          <div>
            <span className="neo-pill bg-[#F7C948] text-[#18181B]">
              📍 PICK YOUR CITY
            </span>
            <h2 className="mt-2 font-display text-2xl uppercase text-[#18181B]">
              WHERE ARE YOU HEADED TONIGHT?
            </h2>
          </div>
          <button
            type="button"
            onClick={closeCityModal}
            className="neo-btn bg-white px-3 py-1.5 text-xs text-[#18181B]"
          >
            ✕
          </button>
        </div>

        {/* Search & Detect */}
        <div className="mt-4 flex flex-col gap-3 sm:flex-row">
          <div className="flex flex-1 items-center rounded-xl border-2 border-[#18181B] bg-white px-3.5 py-2 shadow-neo-sm">
            <span className="mr-2">🔍</span>
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search for your city (e.g. Ghaziabad, Delhi-NCR, Mumbai)..."
              className="w-full bg-transparent text-sm font-medium text-[#18181B] outline-none"
            />
          </div>
          <button
            type="button"
            onClick={handleDetectLocation}
            className="neo-btn bg-[#FF6B57] px-4 py-2 text-xs uppercase text-white hover:bg-[#f25843]"
          >
            🎯 Detect My Location
          </button>
        </div>

        {detectMsg && (
          <p className="mt-2 text-xs font-bold text-[#189A8E]">{detectMsg}</p>
        )}

        {/* All India quick toggle */}
        <div className="mt-4 flex items-center justify-between border-b-2 border-dashed border-[#18181B]/25 pb-3">
          <p className="text-xs font-extrabold uppercase tracking-wide text-[#18181B]/70">
            Popular Cities
          </p>
          <button
            type="button"
            onClick={() => setCity("All")}
            className={`neo-pill ${
              city === "All"
                ? "bg-[#6C5CE7] text-white"
                : "bg-white text-[#18181B] hover:bg-[#F7C948]"
            }`}
          >
            🇮🇳 All India (Show Everything)
          </button>
        </div>

        {/* Popular Cities Grid */}
        <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-4 md:grid-cols-6">
          {filteredPopular.map((c) => {
            const active = city.toLowerCase() === c.name.toLowerCase();
            const count = countMap[c.name.toLowerCase()] || 0;
            return (
              <button
                key={c.name}
                type="button"
                onClick={() => setCity(c.name)}
                className={`flex flex-col items-center justify-center rounded-2xl border-2 border-[#18181B] p-3 text-center transition-all hover:-translate-y-0.5 ${
                  active
                    ? "bg-[#F7C948] shadow-neo"
                    : "bg-white shadow-neo-sm hover:bg-[#FDF6E3]"
                }`}
              >
                <span className="text-2xl">{c.icon}</span>
                <span className="mt-1.5 text-xs font-extrabold text-[#18181B]">
                  {c.name}
                </span>
                <span className="mt-0.5 font-mono text-[10px] font-bold text-[#189A8E]">
                  {count > 0 ? `${count} live` : c.tag}
                </span>
              </button>
            );
          })}
        </div>

        {/* View All Cities Toggle */}
        <div className="mt-5 text-center">
          <button
            type="button"
            onClick={() => setShowAll((v) => !v)}
            className="text-xs font-extrabold uppercase tracking-wide text-[#FF6B57] hover:underline"
          >
            {showAll ? "Hide Other Cities ▲" : "View All Cities ▼"}
          </button>

          {showAll && (
            <div className="mt-3 flex flex-wrap justify-center gap-2 border-t-2 border-dashed border-[#18181B]/20 pt-3">
              {[
                "Noida",
                "Gurugram",
                "Jaipur",
                "Lucknow",
                "Indore",
                "Surat",
                "Nagpur",
                "Goa",
                ...extraCities.map((e) => e.name),
              ].map((other) => (
                <button
                  key={other}
                  type="button"
                  onClick={() => setCity(other)}
                  className="rounded-lg border border-[#18181B] bg-white px-3 py-1 text-xs font-bold hover:bg-[#F7C948]"
                >
                  {other}
                </button>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}