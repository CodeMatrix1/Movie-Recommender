"use client";

import { apiFetch } from "@/services/backend";

export default function LogoutButton() {
  async function handleLogout() {
    await apiFetch("/api/auth/logout", { method: "POST" });
    window.location.href = "/";
  }

  return (
    <button className="nav-link nav-button" onClick={handleLogout}>
      Logout
    </button>
  );
}
