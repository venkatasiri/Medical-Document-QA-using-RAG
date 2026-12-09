import { useLocation } from "react-router-dom";
import { Menu } from "lucide-react";
import { useUIStore } from "@/store/uiStore";

const pageTitles: Record<string, string> = {
  "/":              "Dashboard",
  "/documents":     "Document Library",
  "/chat":          "Chat",
  "/conversations": "Conversation History",
  "/settings":      "Settings",
};

export function TopBar() {
  const { pathname } = useLocation();
  const toggleSidebar = useUIStore((s) => s.toggleSidebar);

  // Match on prefix for nested routes like /documents/:id
  const title =
    Object.entries(pageTitles).find(([path]) =>
      path === "/" ? pathname === "/" : pathname.startsWith(path)
    )?.[1] ?? "MedRAG";

  return (
    <header className="flex h-16 items-center gap-4 border-b border-gray-200 bg-white px-6">
      <button
        onClick={toggleSidebar}
        className="rounded-lg p-1.5 text-gray-500 hover:bg-gray-100 lg:hidden"
        aria-label="Toggle sidebar"
      >
        <Menu className="h-5 w-5" />
      </button>
      <h1 className="text-lg font-semibold text-gray-900">{title}</h1>
    </header>
  );
}
