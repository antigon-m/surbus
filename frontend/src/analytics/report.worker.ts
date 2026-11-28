import { calculateReport, type ReportInput } from "./report";

self.onmessage = (event: MessageEvent<ReportInput>) => {
  self.postMessage(calculateReport(event.data));
};
