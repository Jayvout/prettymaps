import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "PathPoster",
  description: "Strava routes as PrettyMaps posters",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
