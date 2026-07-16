# Movie Recommender

A movie search and recommendation app built with Next.js and FastAPI. Users can browse popular movies, search by title, get hybrid recommendations, and save favorites.

## How It Works



https://github.com/user-attachments/assets/09ec2aaf-8221-4ab5-b291-e8ae13c55a7d


The recommendation engine combines two approaches:

- **Content-based filtering** — each movie is embedded into a 384-dimensional vector using a Sentence Transformer model (`all-MiniLM-L6-v2`). Cosine similarity between these vectors finds movies with similar plots, genres, and keywords.
- **Collaborative filtering** — an SVD matrix factorization model (trained on the MovieLens 100K ratings dataset) predicts how a user would rate each candidate movie.

A search for a movie title retrieves its similar movies via cosine similarity, filters by popularity (vote count above the 90th percentile), then ranks by predicted user rating, similarity score, and weighted rating.

## Tech Stack

| Layer | |
|---|---|
| Frontend | Next.js 14 (App Router), React 18, vanilla CSS |
| Backend | Python FastAPI, Uvicorn |
| Database | MongoDB Atlas (collections: `users`, `movies`, `favorites`, `top_movies`) |
| ML | sentence-transformers, scikit-surprise (SVD), scikit-learn |
| External | TMDB API (poster images) |
| Auth | Custom JWT via HTTP-only cookies (PBKDF2 password hashing) |

## Features

- **Movie search** — type-ahead autocomplete with a datalist dropdown
- **Popular movies** — browse a curated feed of top-rated movies
- **Hybrid recommendations** — search any movie title to get 5 personalized recommendations with scores (predicted rating, similarity, weighted rating)
- **Favorites** — registered users can save and manage a list of favorite movies
- **Authentication** — register, login, and persistent sessions

## Project Structure

```
backend/              # FastAPI API (main.py) + pre-trained ML models
Notebooks/            # Jupyter notebooks for data preprocessing and model training
src/
├── app/              # Next.js App Router pages (/, /login, /register, /favorites)
├── components/       # NavBar, MovieCard, LogoutButton
├── views/            # Home and Favorites page components
├── services/         # API client layer (backend.js, api.js)
└── css/              # Modular CSS files
```

## Running Locally

```bash
# Install dependencies
npm install
python -m pip install -r backend/requirements.txt

# Copy .env.example to .env and fill in values, then run both:
npm run dev:backend   # FastAPI on :8000
npm run dev:frontend  # Next.js on :3000
```
