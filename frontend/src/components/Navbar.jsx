import { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { useCity } from "../context/CityContext";

const PRIMARY_TABS = [
  { label: "Movies", to: "/explore/Movies" },
  { label: "Stream", to: "/explore/Stream" },
  { label: "Events", to: "/explore/Events" },
  { label: "Plays", to: "/explore/Plays" },
  { label: "Sports", to: "/explore/Sports" },
  { label: "Activities", to: "/explore/Activities" },
];

const UTILITY_TABS = [
  { label: "ListYourShow", to: "/list-your-show" },
  { label: "Offers", to: "/offers" },
  { label: "Gift Cards", to: "/gift-cards" },
];

export default function Navbar() {
  const { user, logout } = useAuth();
  const { city, openCityModal } = useCity();
  const location = useLocation();
  const navigate = useNavigate();
  const [searchTerm, setSearchTerm] = useState("");

  const handleSearchSubmit = (e) => {
    e.preventDefault();
    const q = searchTerm.trim();
    if (!q) {
      navigate("/explore/All");
      return;
    }
    navigate(`/explore/All?q=${encodeURIComponent(q)}`);
  };

  const handleLogout = () => {
    logout();
    navigate("/login");
  };

  const tabClass = (to) =>
    `whitespace-nowrap text-xs font-extrabold uppercase tracking-wide transition ${
      location.pathname === to
        ? "rounded-md border border-[#18181B] bg-[#F7C948] px-2.5 py-1 text-[#18181B]"
        : "text-[#18181B]/80 hover:text-[#FF6B57]"
    }`;

  return (
    <header className="sticky top-0 z-40 border-b-2 border-[#18181B] bg-[#FDF6E3]/95 backdrop-blur">
      {/* Tier 1: Brand + Global Search + City Picker + Auth */}
      <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-4 py-3">
        <Link to="/" className="group flex items-center gap-2">
          <span
            className="font-display text-2xl tracking-tight text-[#FF6B57] transition-transform group-hover:-rotate-1"
            style={{
              WebkitTextStroke: "1.5px #18181B",
              textShadow: "2px 2px 0px #18181B",
            }}
          >
            EXCLUSIUM
          </span>
        </Link>

        {/* Global Search */}
        <form
          onSubmit={handleSearchSubmit}
          className="order-3 flex w-full items-center rounded-xl border-2 border-[#18181B] bg-white px-3 py-1.5 shadow-neo-sm focus-within:shadow-neo md:order-2 md:max-w-md md:flex-1"
        >
          <span className="mr-2 text-sm">🔍</span>
          <input
            type="text"
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            placeholder="Search for Movies, Events, Plays, Sports & Activities..."
            className="w-full bg-transparent text-xs font-medium text-[#18181B] placeholder:text-[#18181B]/45 focus:outline-none sm:text-sm"
          />
          {searchTerm && (
            <button
              type="button"
              onClick={() => setSearchTerm("")}
              className="ml-1 text-xs font-bold text-[#18181B]/60"
            >
              ✕
            </button>
          )}
        </form>

        {/* City Selector + User Auth */}
        <div className="order-2 flex items-center gap-2 md:order-3">
          <button
            type="button"
            onClick={openCityModal}
            className="neo-pill bg-white text-[#18181B] hover:bg-[#F7C948]"
            title="Change City"
          >
            <span>📍</span>
            <span className="max-w-[95px] truncate">
              {city === "All" ? "All India" : city}
            </span>
            <span className="text-[10px]">▾</span>
          </button>

          {user ? (
            <>
              <Link
                to="/bookings"
                className="neo-pill bg-[#4ECDC4] text-[#18181B] hover:bg-[#38bdb4]"
              >
                <span>🎟️</span>
                <span className="hidden max-w-[90px] truncate sm:inline">
                  {user.full_name.split(" ")[0]}
                </span>
              </Link>
              <button
                onClick={handleLogout}
                className="neo-btn bg-white px-3 py-1.5 text-xs text-[#18181B] hover:bg-[#FF6B57] hover:text-white"
              >
                Logout
              </button>
            </>
          ) : (
            <Link
              to="/login"
              className="neo-btn bg-[#FF6B57] px-4 py-1.5 text-xs uppercase text-white hover:bg-[#f25843]"
            >
              Sign In
            </Link>
          )}
        </div>
      </div>

      {/* Tier 2: Category & Utility Sub-Navbar */}
      <div className="border-t-2 border-[#18181B] bg-[#FFFDF7]">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-4 overflow-x-auto px-4 py-2">
          <nav className="flex items-center gap-4">
            {PRIMARY_TABS.map((t) => (
              <Link key={t.to} to={t.to} className={tabClass(t.to)}>
                {t.label}
              </Link>
            ))}
          </nav>

          <nav className="hidden items-center gap-4 lg:flex">
            {UTILITY_TABS.map((t) => (
              <Link key={t.to} to={t.to} className={tabClass(t.to)}>
                {t.label}
              </Link>
            ))}
          </nav>
        </div>
      </div>
    </header>
  );
}