"use client";

import { useRouter } from "next/navigation";
import { apiFetch } from "@/services/backend";

export default function LogoutButton() {
  const router = useRouter();

  async function handleLogout() {
    await apiFetch("/api/auth/logout", { method: "POST" });
    router.push("/");
    router.refresh();
  }

  return (
    <button className="nav-link nav-button" onClick={handleLogout}>
      Logout
    </button>
  );
}
