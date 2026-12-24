import { useEffect, useState } from "react";
import { refresh } from "./api";

export default function Dashboard() {
  const [ready, setReady] = useState(false);

  // Dash reads the access cookie: renew it before loading and before it expires.
  useEffect(() => {
    refresh().then(setReady);
    const timer = setInterval(refresh, 10 * 60 * 1000);
    return () => clearInterval(timer);
  }, []);

  return ready ? <iframe src="/dash/" title="Sales dashboard" /> : <p>Loading charts…</p>;
}
