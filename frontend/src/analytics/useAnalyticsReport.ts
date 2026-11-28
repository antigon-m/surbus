import { useEffect, useState } from "react";
import type { AnalyticsReport, ReportInput } from "./report";

export function useAnalyticsReport(input: ReportInput | null) {
  const [result, setResult] = useState<{
    input: ReportInput;
    report?: AnalyticsReport;
    error?: boolean;
  }>();
  useEffect(() => {
    if (!input) return;
    let active = true;
    let worker: Worker | undefined;
    const fallback = async () => {
      try {
        const { calculateReport } = await import("./report");
        if (active) setResult({ input, report: calculateReport(input) });
      } catch {
        if (active) setResult({ input, error: true });
      }
    };
    try {
      worker = new Worker(new URL("./report.worker.ts", import.meta.url), {
        type: "module",
      });
      worker.onmessage = (event: MessageEvent<AnalyticsReport>) => {
        if (active) setResult({ input, report: event.data });
        worker?.terminate();
      };
      worker.onerror = () => {
        worker?.terminate();
        void fallback();
      };
      worker.postMessage(input);
    } catch {
      worker?.terminate();
      void fallback();
    }
    return () => {
      active = false;
      worker?.terminate();
    };
  }, [input]);

  return result?.input === input ? result : undefined;
}
