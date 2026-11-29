import "@fontsource/noto-sans-devanagari/400.css";
import "@fontsource/noto-sans-devanagari/600.css";
import "@fontsource/noto-sans-devanagari/700.css";
import "./tokens.css";
import "./phone.css";
import "./admin.css";
import { StrictMode, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { Admin } from "./Admin";
import { Phone } from "./Phone";

function App() {
  const [path, setPath] = useState(window.location.pathname);
  useEffect(() => {
    const onPop = () => setPath(window.location.pathname);
    window.addEventListener("popstate", onPop);
    return () => window.removeEventListener("popstate", onPop);
  }, []);
  useEffect(() => {
    document.title = path.startsWith("/admin") ? "Officials' dashboard · Mazdoori Kahan" : "मज़दूरी कहाँ? · Mazdoori Kahan";
  }, [path]);
  return path.startsWith("/admin") ? <Admin path={path} /> : <Phone />;
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
