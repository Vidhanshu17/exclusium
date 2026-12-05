export const POPULAR_CITIES_META = [
  { name: "Mumbai", icon: "🌊", tag: "Gateway" },
  { name: "Delhi-NCR", icon: "🏛️", tag: "Capital" },
  { name: "Ghaziabad", icon: "🏙️", tag: "NCR East" },
  { name: "Bengaluru", icon: "🌿", tag: "Tech Hub" },
  { name: "Hyderabad", icon: "🕌", tag: "Charminar" },
  { name: "Chandigarh", icon: "✋", tag: "City Beautiful" },
  { name: "Ahmedabad", icon: "🪁", tag: "Heritage" },
  { name: "Pune", icon: "🎭", tag: "Culture" },
  { name: "Chennai", icon: "🛕", tag: "Marina" },
  { name: "Kolkata", icon: "🌉", tag: "Howrah" },
  { name: "Kochi", icon: "⛵", tag: "Backwaters" },
];

export function getBannerGradient(theme) {
  switch ((theme || "coral").toLowerCase()) {
    case "teal":
      return "bg-gradient-to-br from-[#189A8E] via-[#2EC4B6] to-[#F7C948]";
    case "purple":
      return "bg-gradient-to-br from-[#6C5CE7] via-[#A855F7] to-[#FF6B57]";
    case "gold":
      return "bg-gradient-to-br from-[#F7C948] via-[#FB923C] to-[#FF6B57]";
    case "emerald":
      return "bg-gradient-to-br from-[#0F766E] via-[#10B981] to-[#F7C948]";
    case "midnight":
      return "bg-gradient-to-br from-[#18181B] via-[#312E81] to-[#6C5CE7]";
    case "coral":
    default:
      return "bg-gradient-to-br from-[#FF6B57] via-[#F97316] to-[#F7C948]";
  }
}

export function getCategoryEmoji(category, subcategory = "") {
  const c = (category || "").toLowerCase();
  const s = (subcategory || "").toLowerCase();
  if (s.includes("laughter") || s.includes("comedy")) return "🎤";
  if (s.includes("music")) return "🎸";
  if (s.includes("amusement")) return "🎢";
  if (s.includes("kids")) return "🪐";
  if (s.includes("outdoor") || s.includes("adventure")) return "🏔️";
  if (c === "movies") return "🎬";
  if (c === "stream") return "📺";
  if (c === "plays") return "🎭";
  if (c === "sports") return "🏏";
  if (c === "activities") return "🎡";
  return "🎉";
}

export function getBadgeColor(theme) {
  switch ((theme || "coral").toLowerCase()) {
    case "teal":
      return "bg-[#189A8E] text-white";
    case "purple":
      return "bg-[#6C5CE7] text-white";
    case "gold":
      return "bg-[#F7C948] text-[#18181B]";
    case "emerald":
      return "bg-[#10B981] text-[#18181B]";
    case "midnight":
      return "bg-[#18181B] text-[#F7C948]";
    default:
      return "bg-[#FF6B57] text-white";
  }
}

export function getDateStamp(isoString) {
  const d = new Date(isoString);
  return {
    month: d.toLocaleString("en-US", { month: "short" }).toUpperCase(),
    day: String(d.getDate()).padStart(2, "0"),
    weekday: d.toLocaleString("en-US", { weekday: "short" }),
  };
}

export function getRowTier(rowLabel) {
  if (rowLabel === "A" || rowLabel === "B") {
    return {
      name: "VIP",
      chipBg: "bg-[#FF6B57] text-white",
      seatIdle:
        "bg-[#FF8A7A] text-[#18181B] hover:bg-[#FF6B57] hover:text-white hover:-translate-y-0.5",
    };
  }
  if (rowLabel === "C" || rowLabel === "D") {
    return {
      name: "GA",
      chipBg: "bg-[#189A8E] text-white",
      seatIdle:
        "bg-[#4ECDC4] text-[#18181B] hover:bg-[#189A8E] hover:text-white hover:-translate-y-0.5",
    };
  }
  return {
    name: "Balcony",
    chipBg: "bg-[#F7C948] text-[#18181B]",
    seatIdle:
      "bg-[#FFE066] text-[#18181B] hover:bg-[#F7C948] hover:-translate-y-0.5",
  };
}

export function dedupeShowsBySlug(events) {
  const seen = new Map();
  for (const ev of events) {
    const key = ev.slug || `event-${ev.id}`;
    if (!seen.has(key)) {
      seen.set(key, { ...ev, showtimeCount: 1 });
    } else {
      const prev = seen.get(key);
      prev.showtimeCount += 1;
      prev.available_seats += ev.available_seats;
      prev.min_price = Math.min(prev.min_price, ev.min_price);
      prev.max_price = Math.max(prev.max_price, ev.max_price);
    }
  }
  return Array.from(seen.values());
}