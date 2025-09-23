import "../styles/globals.css";
import type { Metadata } from "next";
import { ThemeProvider } from "@/components/theme-provider"
import { Header } from "@/components/Layout/Header"
import { Sidebar } from "@/components/Layout/Sidebar"
import { Footer } from "@/components/Layout/Footer"
import { Toaster } from "@/components/ui/toaster"

export const metadata: Metadata = {
  title: "Nova Forge",
  description: "AI Orchestration Platform for coordinating multiple AI agents",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body>
        <ThemeProvider
          attribute="class"
          defaultTheme="system"
          enableSystem
          disableTransitionOnChange
        >
          <div className="min-h-screen bg-background font-sans antialiased">
            <Header />
            <div className="flex h-[calc(100vh-4rem)]">
              <aside className="hidden border-r bg-background/50 lg:block lg:w-64 lg:shrink-0 overflow-y-auto">
                <Sidebar />
              </aside>
              <main className="flex-1 overflow-auto">
                <div className="container max-w-none">
                  {children}
                </div>
              </main>
            </div>
            <Footer />
          </div>
          <Toaster />
        </ThemeProvider>
      </body>
    </html>
  );
}