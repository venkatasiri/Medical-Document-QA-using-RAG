import { Outlet } from "react-router-dom";
import { Sidebar } from "./Sidebar";
import { TopBar } from "./TopBar";
import { MedicalDisclaimer } from "@/components/common/MedicalDisclaimer";

export function AppLayout() {
  return (
    <div className="flex h-screen overflow-hidden bg-gray-50">
      <Sidebar />

      <div className="flex flex-1 flex-col overflow-hidden">
        <TopBar />

        <main className="flex-1 overflow-y-auto p-6">
          <div className="mb-4">
            <MedicalDisclaimer />
          </div>
          <Outlet />
        </main>
      </div>
    </div>
  );
}
