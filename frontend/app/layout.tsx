import type { Metadata, Viewport } from "next";
import "@fontsource-variable/plus-jakarta-sans";
import "@fontsource/noto-sans-ethiopic/ethiopic-400.css";
import "@fontsource/noto-sans-ethiopic/ethiopic-600.css";
import "@fontsource/noto-sans-ethiopic/ethiopic-700.css";
import "./globals.css";
import { AuthProvider } from "@/lib/auth";
import Shell from "@/components/Shell";

export const metadata: Metadata = {
  title: { default: "Tele Dev: discover, build, connect", template: "%s · Tele Dev" },
  description: "Jobs, hackathons and collaborators from Ethiopia's Telegram developer community, in one place.",
  applicationName: "Tele Dev",
};
export const viewport: Viewport = { width: "device-width", initialScale: 1, themeColor: "#0f0f12", colorScheme: "dark" };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <AuthProvider>
          <Shell>{children}</Shell>
        </AuthProvider>
      </body>
    </html>
  );
}
