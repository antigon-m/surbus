import { BusFront } from "lucide-react";
import type { ReactNode } from "react";

export function Brand({
  subtitle = "Карта Сургута",
  children,
}: {
  subtitle?: string;
  children?: ReactNode;
}) {
  return (
    <div className="map-brand">
      <span className="map-brand-icon">
        <BusFront size={21} aria-hidden="true" />
      </span>
      <div>
        <h1>Surbus</h1>
        <p>{subtitle}</p>
      </div>
      {children}
    </div>
  );
}
