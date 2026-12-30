import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "MediVault AI | Your health history, securely connected.",
  description: "Explore the planned patient-controlled health record platform for India.",
  icons: { icon: "/mark.svg" },
};

export default function Layout({ children }: { children: React.ReactNode }) {
  return <html lang="en"><body>{children}</body></html>;
}
