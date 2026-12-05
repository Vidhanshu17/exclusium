import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { apiFetch } from "../lib/api";

export default function ListYourShowPage() {
  const { token, user } = useAuth();
  const navigate = useNavigate();

  const [form, setForm] = useState({
    title: "",
    description: "",
    venue: "",
    city: "Ghaziabad",
    category: "Events",
    subcategory: "Music Studio",
    language: "Hindi, English",
    genre: "Live Show",
    format: "Live",
    certification: "U",
    duration: "2h 30m",
    start_time: new Date(Date.now() + 72 * 3600 * 1000)
      .toISOString()
      .slice(0, 16),
    vip_price: 2000,
    ga_price: 1200,
    balcony_price: 650,
    banner_theme: "coral",
    cast_info: "",
    offer_tag: "Early Bird Live",
    poster_url: "",
  });

  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  const update = (k, v) => setForm((prev) => ({ ...prev, [k]: v }));

  const handlePublish = async (e) => {
    e.preventDefault();
    if (!user || !token) {
      navigate("/login", { state: { from: "/list-your-show" } });
      return;
    }
    setSubmitting(true);
    setError("");
    try {
      const created = await apiFetch("/events", {
        method: "POST",
        token,
        body: {
          ...form,
          start_time: new Date(form.start_time).toISOString(),
          vip_price: Number(form.vip_price),
          ga_price: Number(form.ga_price),
          balcony_price: Number(form.balcony_price),
        },
      });
      navigate(`/events/${created.id}`);
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <main className="mx-auto max-w-4xl px-4 py-8">
      <div className="neo-card bg-[#FFFDF7] p-6 shadow-neo-lg sm:p-8">
        <span className="neo-pill bg-[#6C5CE7] text-white">
          🎤 CREATOR &amp; ORGANIZER STUDIO
        </span>
        <h1 className="mt-3 font-display text-3xl uppercase text-[#18181B]">
          LIST YOUR SHOW ON EXCLUSIUM
        </h1>
        <p className="mt-1 text-sm font-medium text-[#18181B]/70">
          Publish a real event with an instant 60-seat live WebSocket venue map
          (Rows A–F) backed by Redis locks &amp; PostgreSQL transactions.
        </p>

        {!user && (
          <div className="mt-5 rounded-xl border-2 border-[#18181B] bg-[#F7C948] p-4 text-sm font-bold text-[#18181B]">
            Please{" "}
            <Link to="/login" state={{ from: "/list-your-show" }} className="underline">
              sign in
            </Link>{" "}
            to publish a live event.
          </div>
        )}

        {error && (
          <div className="mt-4 rounded-xl border-2 border-[#18181B] bg-[#FF6B57]/20 p-3 text-sm font-bold text-[#991B1B]">
            ⚠ {error}
          </div>
        )}

        <form onSubmit={handlePublish} className="mt-6 grid gap-4 sm:grid-cols-2">
          <div className="sm:col-span-2">
            <label className="block text-xs font-extrabold uppercase">
              Show / Event Title
            </label>
            <input
              type="text"
              required
              minLength={3}
              value={form.title}
              onChange={(e) => update("title", e.target.value)}
              placeholder="Indie Rock Unplugged Night"
              className="mt-1 w-full rounded-xl border-2 border-[#18181B] bg-white px-3.5 py-2.5 text-sm font-medium outline-none"
            />
          </div>

          <div className="sm:col-span-2">
            <label className="block text-xs font-extrabold uppercase">
              Description
            </label>
            <textarea
              rows={2}
              value={form.description}
              onChange={(e) => update("description", e.target.value)}
              placeholder="Tell fans what makes this event unforgettable..."
              className="mt-1 w-full rounded-xl border-2 border-[#18181B] bg-white px-3.5 py-2.5 text-sm font-medium outline-none"
            />
          </div>

          <div>
            <label className="block text-xs font-extrabold uppercase">Venue</label>
            <input
              type="text"
              required
              value={form.venue}
              onChange={(e) => update("venue", e.target.value)}
              placeholder="Pacific Arena Auditorium"
              className="mt-1 w-full rounded-xl border-2 border-[#18181B] bg-white px-3.5 py-2.5 text-sm font-medium outline-none"
            />
          </div>

          <div>
            <label className="block text-xs font-extrabold uppercase">City</label>
            <select
              value={form.city}
              onChange={(e) => update("city", e.target.value)}
              className="mt-1 w-full rounded-xl border-2 border-[#18181B] bg-white px-3.5 py-2.5 text-sm font-bold outline-none"
            >
              {[
                "Ghaziabad",
                "Delhi-NCR",
                "Mumbai",
                "Bengaluru",
                "Hyderabad",
                "Pune",
                "Chennai",
                "Kolkata",
                "Chandigarh",
                "Ahmedabad",
                "Kochi",
              ].map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-extrabold uppercase">Category</label>
            <select
              value={form.category}
              onChange={(e) => update("category", e.target.value)}
              className="mt-1 w-full rounded-xl border-2 border-[#18181B] bg-white px-3.5 py-2.5 text-sm font-bold outline-none"
            >
              {["Movies", "Events", "Plays", "Sports", "Activities", "Stream"].map(
                (c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                )
              )}
            </select>
          </div>

          <div>
            <label className="block text-xs font-extrabold uppercase">
              Date &amp; Start Time
            </label>
            <input
              type="datetime-local"
              required
              value={form.start_time}
              onChange={(e) => update("start_time", e.target.value)}
              className="mt-1 w-full rounded-xl border-2 border-[#18181B] bg-white px-3.5 py-2.5 text-sm font-bold outline-none"
            />
          </div>

          <div>
            <label className="block text-xs font-extrabold uppercase">Language</label>
            <input
              type="text"
              value={form.language}
              onChange={(e) => update("language", e.target.value)}
              className="mt-1 w-full rounded-xl border-2 border-[#18181B] bg-white px-3.5 py-2.5 text-sm font-medium outline-none"
            />
          </div>

          <div>
            <label className="block text-xs font-extrabold uppercase">
              Poster Theme Color
            </label>
            <select
              value={form.banner_theme}
              onChange={(e) => update("banner_theme", e.target.value)}
              className="mt-1 w-full rounded-xl border-2 border-[#18181B] bg-white px-3.5 py-2.5 text-sm font-bold outline-none"
            >
              <option value="coral">Coral Pop</option>
              <option value="purple">Electric Purple</option>
              <option value="teal">Teal Wave</option>
              <option value="gold">Sunshine Gold</option>
              <option value="emerald">Stadium Emerald</option>
              <option value="midnight">Midnight IMAX</option>
            </select>
          </div>

          <div className="grid grid-cols-3 gap-3 sm:col-span-2">
            <div>
              <label className="block text-xs font-extrabold uppercase">
                VIP Price (₹)
              </label>
              <input
                type="number"
                min={100}
                value={form.vip_price}
                onChange={(e) => update("vip_price", e.target.value)}
                className="mt-1 w-full rounded-xl border-2 border-[#18181B] bg-white px-3 py-2 font-mono text-sm font-bold outline-none"
              />
            </div>
            <div>
              <label className="block text-xs font-extrabold uppercase">
                GA Price (₹)
              </label>
              <input
                type="number"
                min={100}
                value={form.ga_price}
                onChange={(e) => update("ga_price", e.target.value)}
                className="mt-1 w-full rounded-xl border-2 border-[#18181B] bg-white px-3 py-2 font-mono text-sm font-bold outline-none"
              />
            </div>
            <div>
              <label className="block text-xs font-extrabold uppercase">
                Balcony (₹)
              </label>
              <input
                type="number"
                min={100}
                value={form.balcony_price}
                onChange={(e) => update("balcony_price", e.target.value)}
                className="mt-1 w-full rounded-xl border-2 border-[#18181B] bg-white px-3 py-2 font-mono text-sm font-bold outline-none"
              />
            </div>
          </div>

          <div className="sm:col-span-2">
            <label className="block text-xs font-extrabold uppercase">
              Poster Image URL (Optional)
            </label>
            <input
              type="url"
              value={form.poster_url}
              onChange={(e) => update("poster_url", e.target.value)}
              placeholder="https://example.com/your-show-poster.jpg"
              className="mt-1 w-full rounded-xl border-2 border-[#18181B] bg-white px-3.5 py-2.5 text-sm font-medium outline-none"
            />
          </div>

          <div className="sm:col-span-2 pt-2">
            <button
              type="submit"
              disabled={submitting || !user}
              className="neo-btn w-full bg-[#FF6B57] py-3 text-sm uppercase text-white hover:bg-[#f25843]"
            >
              {submitting
                ? "Creating 60 Live Seats..."
                : "🚀 Publish Show & Open Live Seat Map"}
            </button>
          </div>
        </form>
      </div>
    </main>
  );
}