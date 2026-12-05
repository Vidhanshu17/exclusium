import { createContext, useContext, useEffect, useState } from "react";
import { apiFetch } from "../lib/api";

const CityContext = createContext(null);
const CITY_KEY = "exclusium_city";

export function CityProvider({ children }) {
  const [city, setCityState] = useState(
    () => localStorage.getItem(CITY_KEY) || "All"
  );
  const [cities, setCities] = useState([]);
  const [modalOpen, setModalOpen] = useState(
    () => !localStorage.getItem(CITY_KEY)
  );

  useEffect(() => {
    apiFetch("/events/cities")
      .then(setCities)
      .catch(() => setCities([]));
  }, []);

  const setCity = (nextCity) => {
    const clean = nextCity || "All";
    localStorage.setItem(CITY_KEY, clean);
    setCityState(clean);
    setModalOpen(false);
  };

  return (
    <CityContext.Provider
      value={{
        city,
        setCity,
        cities,
        modalOpen,
        openCityModal: () => setModalOpen(true),
        closeCityModal: () => setModalOpen(false),
      }}
    >
      {children}
    </CityContext.Provider>
  );
}

export function useCity() {
  const ctx = useContext(CityContext);
  if (!ctx) throw new Error("useCity must be used inside CityProvider");
  return ctx;
}