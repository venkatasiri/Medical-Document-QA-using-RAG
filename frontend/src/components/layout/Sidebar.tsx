import { NavLink } from "react-router-dom";
import {
  LayoutDashboard,
  FileText,
  MessageSquare,
  History,
  Settings,
  Activity,
} from "lucide-react";
import { cn } from "@/utils/cn";

const navItems = [
  { to: "/",              label: "Dashboard",  icon: LayoutDashboard },
  { to: "/documents",     label: "Documents",  icon: FileText },
  { to: "/chat",          label: "Chat",       icon: MessageSquare },
  { to: "/conversations", label: "History",    icon: History },
  { to: "/settings",      label: "Settings",   icon: Settings },
];

export function Sidebar() {
  return (
    <aside className="flex h-full w-64 flex-col border-r border-gray-200 bg-white">
      {/* Logo */}
      <div className="flex h-16 items-center gap-2 border-b border-gray-200 px-6">
        <Activity className="h-6 w-6 text-brand-600" aria-hidden="true" />
        <span className="text-xl font-bold text-gray-900">Med<span className="text-brand-600">RAG</span></span>
      </div>

      {/* Navigation */}
      <nav className="flex-1 space-y-1 px-3 py-4" aria-label="Main navigation">
        {navItems.map(({ to, label, icon: Icon }) => (
          <NavLink
            key={to}
            to={to}
            end={to === "/"}
            className={({ isActive }) =>
              cn(
                "flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors",
                isActive
                  ? "bg-brand-50 text-brand-700"
                  : "text-gray-600 hover:bg-gray-100 hover:text-gray-900"
              )
            }
          >
            <Icon className="h-5 w-5 shrink-0" aria-hidden="true" />
            {label}
          </NavLink>
        ))}
      </nav>

      {/* Version footer */}
      <div className="border-t border-gray-200 px-6 py-3 text-xs text-gray-400">
        MedRAG v0.1.0
      </div>
    </aside>
  );
}
