import { useState } from "react";
import { Link } from "react-router-dom";
import { formatINR, resolveMediaUrl } from "../lib/api";
import {
  getBannerGradient,
  getCategoryEmoji,
  getDateStamp,
} from "../lib/theme";

export default function ShowCard({ show }) {
  const [imgFailed, setImgFailed] = useState(false);
  const stamp = getDateStamp(show.start_time);
  const emoji = getCategoryEmoji(show.category, show.subcategory);
  const targetUrl = show.slug ? `/show/${show.slug}` : `/events/${show.id}`;
  const posterSrc = !imgFailed ? resolveMediaUrl(show.poster_url) : null;
  const isLikes = (show.votes_label || "").toLowerCase().includes("like");

  return (
    <Link
      to={targetUrl}
      className="neo-card group flex flex-col justify-between overflow-hidden bg-[#FFFDF7] transition-transform hover:-translate-y-1"
    >
      <div>
        {/* Full Vertical 2:3 Movie/Event Poster Frame */}
        <div
          className={`relative aspect-[2/3] w-full overflow-hidden border-b-2 border-[#18181B] ${getBannerGradient(
            show.banner_theme
          )}`}
        >
          {posterSrc ? (
            <img
              src={posterSrc}
              alt={show.title}
              loading="lazy"
              onError={() => setImgFailed(true)}
              className="h-full w-full object-cover object-top transition-transform duration-300 group-hover:scale-105"
            />
          ) : (
            <div className="flex h-full w-full flex-col items-center justify-center p-5 text-center">
              <span className="flex h-16 w-16 items-center justify-center rounded-2xl border-2 border-[#18181B] bg-white text-4xl shadow-neo-sm">
                {emoji}
              </span>
              <p className="mt-4 font-display text-xl uppercase leading-tight text-white drop-shadow-[2px_2px_0px_#18181B]">
                {show.title}
              </p>
              <span className="mt-2 rounded-full border-2 border-[#18181B] bg-[#F7C948] px-3 py-0.5 text-[10px] font-extrabold uppercase text-[#18181B]">
                {show.format}
              </span>
            </div>
          )}

          {/* Subtle top vignette for badge legibility */}
          <div className="pointer-events-none absolute inset-x-0 top-0 h-16 bg-gradient-to-b from-black/50 to-transparent" />

          {/* Top Left: Premiere / Format Pill */}
          <div className="absolute left-2.5 top-2.5 flex items-center gap-1.5">
            {show.is_premiere ? (
              <span className="rounded-md border-2 border-[#18181B] bg-[#FF6B57] px-2 py-0.5 text-[10px] font-extrabold uppercase tracking-wider text-white shadow-neo-sm">
                PREMIERE
              </span>
            ) : (
              <span className="rounded-md border-2 border-[#18181B] bg-[#FFFDF7] px-2 py-0.5 text-[10px] font-extrabold uppercase text-[#18181B] shadow-neo-sm">
                {show.format}
              </span>
            )}
          </div>

          {/* Top Right: PROMOTED badge */}
          {show.is_promoted && (
            <span className="absolute right-2.5 top-2.5 rounded-md border-2 border-[#18181B] bg-[#FF6B57] px-2 py-0.5 text-[10px] font-extrabold uppercase tracking-wide text-white shadow-neo-sm">
              PROMOTED
            </span>
          )}

          {/* Bottom Offer Strip + Rating Bar (Anchored to bottom of poster) */}
          <div className="absolute inset-x-0 bottom-0">
            {show.offer_tag && (
              <div className="border-t-2 border-[#18181B] bg-[#FF6B57] px-3 py-1 text-[11px] font-extrabold text-white">
                🎟️ {show.offer_tag}
              </div>
            )}
            <div className="flex items-center justify-between border-t-2 border-[#18181B] bg-[#18181B]/95 px-3 py-1.5 text-[11px] font-bold text-white">
              <span className="flex items-center gap-1">
                {isLikes ? (
                  <span className="text-[#4ECDC4]">👍 {show.votes_label}</span>
                ) : (
                  <>
                    <span className="text-[#FF6B57]">★</span>
                    <span>{Number(show.rating || 9.0).toFixed(1)}/10</span>
                    <span className="text-white/75">{show.votes_label}</span>
                  </>
                )}
              </span>
              <span className="font-mono text-[10px] text-[#F7C948]">
                {stamp.day} {stamp.month}
              </span>
            </div>
          </div>
        </div>

        {/* Clean Metadata Below Poster */}
        <div className="p-3.5">
          <h3 className="line-clamp-1 font-display text-base uppercase text-[#18181B] group-hover:text-[#FF6B57]">
            {show.title}
          </h3>
          <p className="mt-1 line-clamp-1 text-xs font-medium text-[#18181B]/70">
            {show.genre}
          </p>
          <p className="mt-1 line-clamp-1 text-[11px] font-bold text-[#189A8E]">
            📍 {show.venue}
          </p>
        </div>
      </div>

      {/* Footer Price & Availability */}
      <div className="flex items-center justify-between border-t-2 border-dashed border-[#18181B]/25 bg-[#FDF6E3] px-3.5 py-2 text-xs font-extrabold">
        <span className="text-[#18181B]">
          From {formatINR(show.min_price || 350)}
        </span>
        <span className="text-[#FF6B57]">
          {show.showtimeCount > 1
            ? `${show.showtimeCount} Shows →`
            : `${show.available_seats} Left →`}
        </span>
      </div>
    </Link>
  );
}