"use client";

import { useEffect, useState } from "react";
import MovieCard from "../components/MovieCard";
import { apiFetch } from "../services/backend";

function Favorites() {
  const [favorites, setFavorites] = useState([]);
  const [loading, setLoading] = useState(true);
  const [needsLogin, setNeedsLogin] = useState(false);

  useEffect(() => {
    async function loadFavorites() {
      try {
        const response = await apiFetch("/api/favorites");

        if (response.status === 401) {
          setNeedsLogin(true);
          return;
        }

        const data = await response.json();
        setFavorites(data.movies ?? []);
      } finally {
        setLoading(false);
      }
    }

    loadFavorites();
  }, []);

  if (loading) {
    return <div className="loading">Loading...</div>;
  }

  if (needsLogin) {
    return (
      <div className="favorites-empty">
        <h2>Log in to see favorites</h2>
        <p>Create an account or log in to save movies under your profile.</p>
      </div>
    );
  }

  if (favorites.length > 0) {
    return (
      <div className="favorites">
        <h2>Your Favorites</h2>
        <div className="movies-grid">
          {favorites.map((movie) => (
            <MovieCard
              movie={movie}
              key={movie.id}
              initialFavorite
              onFavoriteChange={(changedMovie, isFavorite) => {
                if (!isFavorite) {
                  setFavorites((current) =>
                    current.filter((movie) => movie.id !== changedMovie.id)
                  );
                }
              }}
            />
          ))}
        </div>
      </div>
    );
  }

  return (
    <div className="favorites-empty">
      <h2>No Favorite Movies Yet</h2>
      <p>Start adding movies to your favorites and they will appear here!</p>
    </div>
  );
}

export default Favorites;
