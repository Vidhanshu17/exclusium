import { Navigate, Route, Routes } from "react-router-dom";
import CityModal from "./components/CityModal";
import Navbar from "./components/Navbar";
import AuthPage from "./pages/AuthPage";
import BookingsPage from "./pages/BookingsPage";
import ExplorePage from "./pages/ExplorePage";
import GiftCardsPage from "./pages/GiftCardsPage";
import HomePage from "./pages/HomePage";
import ListYourShowPage from "./pages/ListYourShowPage";
import OffersPage from "./pages/OffersPage";
import SeatMapPage from "./pages/SeatMapPage";
import ShowDetailPage from "./pages/ShowDetailPage";

export default function App() {
  return (
    <div className="min-h-screen bg-[#FDF6E3] text-[#18181B]">
      <Navbar />
      <CityModal />
      <Routes>
        <Route path="/" element={<HomePage />} />
        <Route path="/explore" element={<ExplorePage />} />
        <Route path="/explore/:category" element={<ExplorePage />} />
        <Route path="/show/:slug" element={<ShowDetailPage />} />
        <Route path="/events/:eventId" element={<SeatMapPage />} />
        <Route path="/gift-cards" element={<GiftCardsPage />} />
        <Route path="/offers" element={<OffersPage />} />
        <Route path="/list-your-show" element={<ListYourShowPage />} />
        <Route path="/bookings" element={<BookingsPage />} />
        <Route path="/login" element={<AuthPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </div>
  );
}