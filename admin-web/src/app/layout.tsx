import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Baby Shark Admin: Weeks 0–52",
  description: "Step-by-step weekly path builder for the 0–12 month curriculum",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
