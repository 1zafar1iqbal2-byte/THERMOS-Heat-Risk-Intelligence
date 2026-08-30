import "./globals.css";
import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "THERMOS — Heat Risk Intelligence",
  description: "Hyperlocal heat intelligence & decision platform (FortyGuard hackathon).",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
