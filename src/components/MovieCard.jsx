"use client";

import { useRouter } from "next/navigation"
import { useState } from "react"
import { apiFetch } from "../services/backend"

function MovieCard({movie, initialFavorite = false, onFavoriteChange}) {
    const router = useRouter()
    const [favorite, setFavorite] = useState(initialFavorite)
    const [saving, setSaving] = useState(false)

    async function onFavoriteClick(e) {
        e.preventDefault()
        if (saving) return

        setSaving(true)

        try {
            const response = await apiFetch("/api/favorites", {
                method: favorite ? "DELETE" : "POST",
                headers: {
                    "Content-Type": "application/json",
                },
                body: JSON.stringify(favorite ? { movieId: movie.id } : { movie }),
            })

            if (response.status === 401) {
                router.push("/login")
                return
            }

            if (!response.ok) {
                throw new Error("Failed to update favorite")
            }

            const nextFavorite = !favorite
            setFavorite(nextFavorite)
            onFavoriteChange?.(movie, nextFavorite)
            router.refresh()
        } finally {
            setSaving(false)
        }
    }

    return <div className="movie-card">
  <div className="movie-poster">
    {movie.poster_path ? (
      <img
        src={`https://image.tmdb.org/t/p/w500${movie.poster_path}`}
        alt={movie.title}
      />
    ) : (
      <div className="movie-poster-placeholder">
        No Poster
      </div>
    )}

    <button
      className={`favorite-btn ${favorite ? "active" : ""}`}
      onClick={onFavoriteClick}
      disabled={saving}
    >
      ♥
    </button>

    <div className="movie-gradient" />
  </div>

  <div className="movie-info">
    <h3>{movie.title}</h3>

    <div className="movie-meta">
      <span>{movie.release_date?.split("-")[0]}</span>

      {movie.runtime && (
        <span>{movie.runtime} min</span>
      )}

      {movie.vote_average && (
        <span>⭐ {movie.vote_average.toFixed(1)}</span>
      )}
    </div>

    {(movie.predicted_user_rating || movie.similarity_score || movie.weighted_rating) && (
      <div className="movie-meta recommendation-meta">
        {movie.predicted_user_rating && (
          <span>Predicted: {movie.predicted_user_rating.toFixed(1)}</span>
        )}
        {movie.similarity_score && (
          <span>Similarity: {movie.similarity_score.toFixed(1)}</span>
        )}
        {movie.weighted_rating && (
          <span>WR: {movie.weighted_rating.toFixed(1)}</span>
        )}
      </div>
    )}

    {movie.genres?.length > 0 && (
      <div className="movie-genres">
        {movie.genres.slice(0, 3).map((genre) => (
          <span key={genre} className="genre-tag">
            {genre}
          </span>
        ))}
      </div>
    )}
  </div>
</div>
}

export default MovieCard
