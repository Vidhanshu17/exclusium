import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { apiFetch, formatINR } from "../lib/api";
import { getBadgeColor } from "../lib/theme";

export default function OffersPage() {
  const [offers, setOffers] = useState([]);
  const [copied, setCopied] = useState("");

  useEffect(() => {
    apiFetch("/offers")
      .then(setOffers)
      .catch(() => setOffers([]));
  }, []);

  const copyCode = (code) => {
    navigator.clipboard?.writeText(code);
    setCopied(code);
    setTimeout(() => setCopied(""), 2000);
  };

  return (
    <main className="mx-auto max-w-6xl space-y-8 px-4 py-8">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <span className="neo-pill bg-[#FF6B57] text-white">
            🏷️ LIVE CHECKOUT SAVINGS
          </span>
          <h1 className="mt-3 font-display text-3xl uppercase text-[#18181B] sm:text-5xl">
            EXCLUSIUM OFFERS
          </h1>
          <p className="mt-1 text-sm font-medium text-[#18181B]/70">
            Copy any active promo code and apply it inside the Checkout Receipt
            on any live seat map.
          </p>
        </div>
        <Link
          to="/gift-cards"
          className="neo-btn bg-[#F7C948] px-5 py-2.5 text-xs uppercase text-[#18181B]"
        >
          🎁 Explore Gift Cards →
        </Link>
      </div>

      <div className="grid gap-5 md:grid-cols-2">
        {offers.map((offer) => (
          <div
            key={offer.id}
            className="neo-card flex flex-col justify-between bg-[#FFFDF7] p-6"
          >
            <div>
              <div className="flex items-center justify-between gap-2">
                <span
                  className={`rounded-full border-2 border-[#18181B] px-3 py-0.5 text-xs font-extrabold uppercase ${getBadgeColor(
                    offer.badge_color
                  )}`}
                >
                  {offer.category_tag}
                </span>
                <span className="font-mono text-xs font-bold text-[#18181B]/65">
                  Min Order {formatINR(offer.min_amount)}
                </span>
              </div>
              <h2 className="mt-3 font-display text-xl uppercase text-[#18181B]">
                {offer.title}
              </h2>
              <p className="mt-1.5 text-sm font-medium text-[#18181B]/75">
                {offer.description}
              </p>
            </div>

            <div className="mt-5 flex items-center justify-between rounded-xl border-2 border-dashed border-[#18181B] bg-[#FDF6E3] px-4 py-2.5">
              <span className="font-mono text-base font-extrabold tracking-wider text-[#18181B]">
                {offer.code}
              </span>
              <button
                type="button"
                onClick={() => copyCode(offer.code)}
                className="neo-btn bg-[#189A8E] px-4 py-1.5 text-xs uppercase text-white"
              >
                {copied === offer.code ? "Copied ✓" : "Copy Code"}
              </button>
            </div>
          </div>
        ))}
      </div>
    </main>
  );
}