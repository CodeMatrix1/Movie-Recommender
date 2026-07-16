"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import LogoutButton from "./LogoutButton";
import { apiFetch } from "@/services/backend";

function NavBar() {
    const pathname = usePathname();
    const [user, setUser] = useState(null);
    const [loading, setLoading] = useState(true);

    useEffect(() => {
        setLoading(true);
        let active = true;

        async function loadUser() {
            try {
                const response = await apiFetch("/api/auth/me");

                if (!response.ok) {
                    if (active) setUser(null);
                    return;
                }

                const data = await response.json();
                if (active) setUser(data.user);
            } finally {
                if (active) setLoading(false);
            }
        }

        loadUser();

        return () => {
            active = false;
        };
    }, [pathname]);

    return <nav className="navbar">
        <div className="navbar-brand">
            <Link href="/">Movie App</Link>
        </div>
        <div className="navbar-links">
            <Link href="/" className="nav-link">Home</Link>
            <Link href="/favorites" className="nav-link">Favorites</Link>
            {!loading && user ? (
                <>
                    <span className="nav-user">Hi, {user.name}</span>
                    <LogoutButton />
                </>
            ) : null}
            {!loading && !user ? (
                <>
                    <Link href="/login" className="nav-link">Login</Link>
                    <Link href="/register" className="nav-link nav-cta">Register</Link>
                </>
            ) : null}
        </div>
    </nav>
}

export default NavBar
