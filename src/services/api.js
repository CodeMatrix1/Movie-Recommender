import { apiFetch } from "./backend";

export const getPopularMovies = async () => {
  const response = await apiFetch("/api/movies/popular");
  if (!response.ok) throw new Error("Failed to load popular movies");
  const data = await response.json();
  return data.results ?? [];
};

export const searchMovies = async (query) => {
  const response = await apiFetch(`/api/movies/search?query=${encodeURIComponent(query)}`);
  if (!response.ok) throw new Error("Failed to search movies");
  const data = await response.json();
  return data.results ?? [];
};

export const searchMovieTitles = async (query) => {
  const response = await apiFetch(`/api/movies/titles?query=${encodeURIComponent(query)}`);
  if (!response.ok) throw new Error("Failed to search movie titles");
  const data = await response.json();
  return data.titles ?? [];
};

export const getHybridRecommendations = async (title) => {
  const response = await apiFetch(
    `/api/recommendations/hybrid?title=${encodeURIComponent(title)}&userId=1`
  );
  if (!response.ok) throw new Error("Failed to get recommendations");
  const data = await response.json();
  return data ?? {};
};
