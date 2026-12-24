import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";

function App() {
  const [status, setStatus] = useState("Checking the API…");

  useEffect(() => {
    async function check() {
      try {
        const response = await fetch("/api/health", { cache: "no-store" });
        if (response.ok && (await response.json()).status === "ok") {
          setStatus("API connected.");
          return;
        }
      } catch {
        // A stopped development stack may not return an HTTP response.
      }
      setStatus("API unavailable. Reload to try again.");
    }
    void check();
  }, []);

  return (
    <main>
      <small>Local development</small>
      <h1>PowerAgent</h1>
      <p role="status">{status}</p>
    </main>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
