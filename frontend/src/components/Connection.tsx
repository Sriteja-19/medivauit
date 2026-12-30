"use client";

import { useEffect, useState } from "react";
import { checkHealth } from "@/services/health";

const labels = {
  checking: "Checking connection…",
  connected: "Backend connected",
  offline: "Backend unavailable",
};

export default function Connection() {
  const [state, setState] = useState<keyof typeof labels>("checking");
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let current: AbortController;
    function refresh() {
      current?.abort();
      const controller = new AbortController();
      current = controller;
      checkHealth(controller.signal).then(
        () => { if (!controller.signal.aborted) setState("connected"); },
        () => { if (!controller.signal.aborted) setState("offline"); },
      );
    }
    refresh();
    const timer = window.setInterval(refresh, 30000);
    return () => {
      clearInterval(timer);
      current.abort();
    };
  }, [attempt]);

  return (
    <div className="connection" data-state={state}>
      <span role="status"><i />{labels[state]}</span>
      {state === "offline" && (
        <button onClick={() => {
          setState("checking");
          setAttempt(attempt + 1);
        }}>Retry connection</button>
      )}
    </div>
  );
}
