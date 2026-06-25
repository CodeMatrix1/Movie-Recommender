"use client";

import MovieCard from "../components/MovieCard";
import { useState, useEffect } from "react";
import {
  getHybridRecommendations,
  getPopularMovies,
  searchMovieTitles,
} from "../services/api";
import { apiFetch } from "../services/backend";

function Home() {
  const [searchQuery, setSearchQuery] = useState("");
  const [titleOptions, setTitleOptions] = useState([]);
  const [movies, setMovies] = useState([]);
  const [favoriteIds, setFavoriteIds] = useState([]);
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(true);
  const [latency, setLatency] = useState(null);

  useEffect(() => {
    const loadHomeData = async () => {
      try {
        const [popularMovies, favoritesResponse] = await Promise.all([
          getPopularMovies(),
          apiFetch("/api/favorites?idsOnly=true"),
        ]);
        setMovies(popularMovies);

        if (favoritesResponse.ok) {
          const data = await favoritesResponse.json();
          setFavoriteIds(data.favoriteIds ?? []);
        }
      } catch (err) {
        console.log(err);
        setError("Failed to load movies...");
      } finally {
        setLoading(false);
      }
    };

    loadHomeData();
  }, []);

  useEffect(() => {
    const trimmedQuery = searchQuery.trim();
    let active = true;

    if (!trimmedQuery) {
      setTitleOptions([]);
      return;
    }

    const timeoutId = setTimeout(async () => {
      try {
        const titles = await searchMovieTitles(trimmedQuery);
        if (active) setTitleOptions(titles);
      } catch (err) {
        console.log(err);
        if (active) setTitleOptions([]);
      }
    }, 250);

    return () => {
      active = false;
      clearTimeout(timeoutId);
    };
  }, [searchQuery]);

  const handleSearch = async (e) => {
    e.preventDefault();
    if (!searchQuery.trim()) return;
    if (loading) return;

    setLoading(true);
    try {
      const response = await getHybridRecommendations(searchQuery);
      setMovies(response.results ?? []);
      setLatency(response.latency);
      setError(null);
    } catch (err) {
      console.log(err);
      setError("Failed to get recommendations...");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="home">
      <form onSubmit={handleSearch} className="search-form">
        <input
          type="text"
          placeholder="Search for movies..."
          className="search-input"
          list="movie-title-options"
          value={searchQuery}
          onChange={(e) => setSearchQuery(e.target.value)}
        />
        {latency !== null && (
          <div className="latency">
            Recommendation latency: <span>{latency.toFixed(1)} ms</span>
          </div>
        )}
        <datalist id="movie-title-options">
          {titleOptions.map((title) => (
            <option key={title} value={title} />
          ))}
        </datalist>
        <button type="submit" className="search-button">
          Get Recommendations
        </button>
      </form>

      {error && <div className="error-message">{error}</div>}

      {loading ? (
        <div className="loading">Loading...</div>
      ) : (
        <div className="movies-grid">
          {movies.map((movie) => (
            <MovieCard
              movie={movie}
              key={movie.id}
              initialFavorite={favoriteIds.includes(movie.id)}
              onFavoriteChange={(_, isFavorite) => {
                setFavoriteIds((current) =>
                  isFavorite
                    ? [...new Set([...current, movie.id])]
                    : current.filter((movieId) => movieId !== movie.id),
                );
              }}
            />
          ))}
        </div>
      )}
    </div>
  );
}

export default Home;
