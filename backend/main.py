import base64
import hashlib
import hmac
import json
import os
import pickle
import secrets
import time
from datetime import datetime, timezone
import re

import numpy as np
import pandas as pd
from bson import ObjectId
from dotenv import load_dotenv
from fastapi import Cookie, FastAPI, HTTPException, Query, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, EmailStr, Field
from pymongo import MongoClient


load_dotenv()

AUTH_COOKIE_NAME = "movie_recommender_session"
AUTH_COOKIE_MAX_AGE = 60 * 60 * 24 * 7
AUTH_SECRET = os.getenv("AUTH_SECRET")

mongo_uri = os.getenv("MONGODB_URI")
mongo_db = os.getenv("MONGODB_DB")
frontend_origins = [
    origin.strip()
    for origin in os.getenv(
        "FRONTEND_ORIGINS",
        "http://localhost:3000,http://127.0.0.1:3000",
    ).split(",")
    if origin.strip()
]

client = MongoClient(mongo_uri)
db = client[mongo_db]
users = db["users"]
movies = db["movies"]
favorites = db["favorites"]
top_movies = db["top_movies"]

users.create_index("email", unique=True)
try:
    movies.drop_index("tmdbId_1")
except Exception:
    pass
movies.create_index(
    "tmdbId",
    name="tmdbId_unique_non_null",
    unique=True,
    partialFilterExpression={"tmdbId": {"$type": "number"}},
)
favorites.create_index([("userId", 1), ("movieId", 1)], unique=True)
top_movies.create_index("title")

app = FastAPI(title="Movie Recommender API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=frontend_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class RegisterPayload(BaseModel):
    name: str = Field(min_length=1)
    email: EmailStr
    password: str = Field(min_length=8)


class LoginPayload(BaseModel):
    email: EmailStr
    password: str


class FavoritePayload(BaseModel):
    movie: dict


class RemoveFavoritePayload(BaseModel):
    movieId: int


BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODELS_DIR = os.path.join(BASE_DIR, "backend", "models")
NOTEBOOK_DATA_DIR = os.path.join(BASE_DIR, "Notebooks", "data")

_recommendation_state = None


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def b64url_encode(data):
    if isinstance(data, dict):
        data = json.dumps(data, separators=(",", ":")).encode()

    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def b64url_decode(value):
    padding = "=" * (-len(value) % 4)
    return base64.urlsafe_b64decode(value + padding)


def sign(value):
    return b64url_encode(hmac.new(AUTH_SECRET.encode(), value.encode(), hashlib.sha256).digest())


def sign_token(payload):
    header = b64url_encode({"alg": "HS256", "typ": "JWT"})
    body = b64url_encode(
        {
            **payload,
            "exp": int(time.time()) + AUTH_COOKIE_MAX_AGE,
        }
    )
    signature = sign(f"{header}.{body}")
    return f"{header}.{body}.{signature}"


def verify_token(token):
    if not token:
        return None

    try:
        header, body, signature = token.split(".")
    except ValueError:
        return None

    expected_signature = sign(f"{header}.{body}")
    if not hmac.compare_digest(signature, expected_signature):
        return None

    payload = json.loads(b64url_decode(body))
    if payload.get("exp", 0) < int(time.time()):
        return None

    return payload


def hash_password(password):
    iterations = 100000
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha512", password.encode(), salt.encode(), iterations, dklen=64)
    return f"{iterations}:{salt}:{digest.hex()}"


def verify_password(password, stored_password):
    try:
        iterations, salt, expected_hash = stored_password.split(":")
    except ValueError:
        return False

    digest = hashlib.pbkdf2_hmac(
        "sha512",
        password.encode(),
        salt.encode(),
        int(iterations),
        dklen=64,
    ).hex()
    return hmac.compare_digest(digest, expected_hash)


def serialize_user(user):
    return {
        "_id": str(user["_id"]),
        "name": user["name"],
        "email": user["email"],
        "role": user.get("role", "user"),
        "createdAt": user.get("createdAt"),
    }


def current_user(session_token):
    payload = verify_token(session_token)
    if not payload or not ObjectId.is_valid(payload.get("sub", "")):
        return None

    user = users.find_one({"_id": ObjectId(payload["sub"])})
    return serialize_user(user) if user else None


def require_user(session_token):
    user = current_user(session_token)
    if not user:
        raise HTTPException(status_code=401, detail="Authentication required")
    return user


def set_auth_cookie(response, token):
    response.set_cookie(
        AUTH_COOKIE_NAME,
        token,
        max_age=AUTH_COOKIE_MAX_AGE,
        httponly=True,
        secure=os.getenv("ENV") == "production",
        samesite="lax",
        path="/",
    )


def normalize_movie(movie):
    movie_id = movie.get("id") or movie.get("tmdbId") or movie.get("movieId")
    if movie_id in [None, ""]:
        raise ValueError("Movie is missing an id")

    return {
        "tmdbId": int(float(movie_id)),
        "title": movie.get("title"),
        "originalTitle": movie.get("original_title") or movie.get("originalTitle") or "",
        "overview": movie.get("overview") or "",
        "posterPath": movie.get("poster_path") or movie.get("posterPath"),
        "backdropPath": movie.get("backdrop_path") or movie.get("backdropPath"),
        "releaseDate": movie.get("release_date") or movie.get("releaseDate") or "",
        "voteAverage": movie.get("vote_average") or movie.get("voteAverage") or 0,
        "voteCount": movie.get("vote_count") or movie.get("voteCount") or 0,
        "runtime": movie.get("runtime"),
        "genres": movie.get("genres") or [],
        "popularity": movie.get("popularity") or 0,
        "genreIds": movie.get("genre_ids") or movie.get("genreIds") or [],
        "originalLanguage": movie.get("original_language") or movie.get("originalLanguage") or "",
        "updatedAt": utc_now(),
    }


def client_movie(movie):
    return {
        "id": movie.get("tmdbId"),
        "title": movie.get("title"),
        "original_title": movie.get("originalTitle"),
        "overview": movie.get("overview"),
        "poster_path": movie.get("posterPath"),
        "backdrop_path": movie.get("backdropPath"),
        "release_date": movie.get("releaseDate"),
        "vote_average": movie.get("voteAverage"),
        "vote_count": movie.get("voteCount"),
        "runtime": movie.get("runtime"),
        "genres": movie.get("genres") or [],
        "popularity": movie.get("popularity"),
        "genre_ids": movie.get("genreIds"),
        "original_language": movie.get("originalLanguage"),
    }


def upsert_movie(movie):
    normalized = normalize_movie(movie)
    movies.update_one(
        {"tmdbId": normalized["tmdbId"]},
        {"$set": normalized, "$setOnInsert": {"createdAt": utc_now()}},
        upsert=True,
    )
    return normalized


def parse_number(value, default=0):
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def parse_int(value, default=0):
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return default


def parse_genres(value):
    if isinstance(value, list):
        return value
    if not value:
        return []
    return [genre.strip() for genre in str(value).split(",") if genre.strip()]


def top_movie_to_client_movie(movie):
    movie_id = movie.get("id") or movie.get("tmdbId") or movie.get("movieId")
    genres = parse_genres(movie.get("genres"))

    return {
        "id": parse_int(movie_id),
        "title": movie.get("title", ""),
        "original_title": movie.get("original_title") or movie.get("title", ""),
        "overview": movie.get("overview", ""),
        "poster_path": movie.get("poster_path") or movie.get("posterPath"),
        "backdrop_path": movie.get("backdrop_path") or movie.get("backdropPath"),
        "release_date": movie.get("release_date") or movie.get("releaseDate") or "",
        "vote_average": parse_number(movie.get("vote_average") or movie.get("voteAverage")),
        "vote_count": parse_int(movie.get("vote_count") or movie.get("voteCount")),
        "runtime": parse_int(movie.get("runtime"), None),
        "genres": genres,
        "genre_ids": movie.get("genre_ids") or movie.get("genreIds") or [],
        "original_language": movie.get("original_language") or movie.get("originalLanguage") or "",
    }


def valid_top_movie_query():
    return {
        "title": {"$nin": [None, ""]},
        "overview": {"$nin": [None, ""]},
        "status": {"$in": ["Released", None, ""]},
    }


def load_pickle(filename):
    with open(os.path.join(MODELS_DIR, filename), "rb") as model_file:
        return pickle.load(model_file)


def load_recommendation_state():
    global _recommendation_state

    if _recommendation_state:
        return _recommendation_state

    df_merged = pd.DataFrame(list(
        db.movies.find({}, {"_id": 0}).sort("_id", 1)
    ))

    cos_sim = load_pickle("cos_sim.pkl")
    svd = load_pickle("svd.pkl")
    indices_map = load_pickle("indices_map.pkl")

    movie_indices = pd.Series(
        df_merged.index,
        index=df_merged["title"].str.lower(),
    )

    _recommendation_state = {
        "df_merged": df_merged,
        "cos_sim": cos_sim,
        "svd": svd,
        "indices_map": indices_map,
        "movie_indices": movie_indices,
    }
    return _recommendation_state


def get_sorted_similar_movies(title: str, cos_sim: np.ndarray, df_merged: pd.DataFrame, movie_indices) -> pd.DataFrame | None:
    try:
        movie_index = movie_indices[title.lower()]

        if isinstance(movie_index, pd.Series):
            movie_index = movie_index.iloc[0]
    except KeyError:
        return None

    sim_scores = list(enumerate(cos_sim[movie_index]))
    sim_scores = sorted(sim_scores, key=lambda x: x[1], reverse=True)[1:]
    sorted_movie_indices = [sim_score[0] for sim_score in sim_scores]
    sorted_similarity_scores = [format(sim_score[1], ".1f") for sim_score in sim_scores]

    movie_details = [
        "id",
        "title",
        "genres",
        "original_language",
        "production_countries",
        "release_date",
        "runtime",
        "weighted_rating",
    ]
    sorted_similar_movies = df_merged.loc[sorted_movie_indices, movie_details].copy()
    sorted_similar_movies["similarity_scores"] = sorted_similarity_scores
    return sorted_similar_movies


def get_qualified_movies(
    df_merged: pd.DataFrame,
    sorted_similar_movies: pd.DataFrame,
    percentile: float = 0.9,
) -> pd.DataFrame:
    m = df_merged["vote_count"].quantile(percentile)
    qualified_ids = set(df_merged[df_merged["vote_count"] >= m]["id"])
    qualified_movies = sorted_similar_movies[sorted_similar_movies["id"].isin(qualified_ids)].copy()
    qualified_movies = qualified_movies.sort_values(
        by=["similarity_scores", "weighted_rating"],
        ascending=False,
    )
    return qualified_movies


def predict_user_rating(
    user_id: int,
    qualified_movies: pd.DataFrame,
    indices_map: pd.DataFrame,
    svd,
) -> pd.DataFrame:
    qualified_movies = qualified_movies.copy()
    qualified_movies["predicted_user_rating"] = qualified_movies["id"].apply(
        lambda movie_id: round(svd.predict(user_id, indices_map.loc[movie_id]["movieId"]).est, 1)
    )
    return qualified_movies.sort_values(
        by=["similarity_scores", "predicted_user_rating", "weighted_rating"],
        ascending=False,
    )


def recommendation_row_to_client_movie(row):
    return {
        "id": parse_int(row["ID"]),
        "title": row["Title"],
        "genres": parse_genres(row["Genres"]),
        "original_language": row["Language"],
        "production_countries": row["Production Countries"],
        "release_date": row["Release Date"],
        "runtime": parse_int(row["Runtime"], None),
        "poster_path": None,
        "vote_average": None,
        "similarity_score": parse_number(row["Similarity Score"]),
        "predicted_user_rating": parse_number(row["Predicted User Rating"]),
        "weighted_rating": parse_number(row["Weighted Rating"]),
    }


def get_movie_recommendations_hybrid(title: str, user_id: int):
    state = load_recommendation_state()
    start_time = time.time()
    sorted_similar_movies = get_sorted_similar_movies(
        title,
        state["cos_sim"],
        state["df_merged"],
        state["movie_indices"],
    )

    if sorted_similar_movies is None:
        raise HTTPException(status_code=404, detail=f"Movie '{title}' not found")

    qualified_movies = get_qualified_movies(state["df_merged"], sorted_similar_movies)
    recommended_movies = predict_user_rating(
        user_id,
        qualified_movies,
        state["indices_map"],
        state["svd"],
    ).head(5)
    latency = time.time() - start_time

    recommended_movies.columns = [
        "ID",
        "Title",
        "Genres",
        "Language",
        "Production Countries",
        "Release Date",
        "Runtime",
        "Weighted Rating",
        "Similarity Score",
        "Predicted User Rating",
    ]
    recommendation_criteria = recommended_movies[
        ["ID", "Title", "Predicted User Rating", "Similarity Score", "Weighted Rating"]
    ]
    return latency, recommended_movies, recommendation_criteria


@app.get("/health")
def health():
    return {"success": True}


@app.post("/api/auth/register")
def register(payload: RegisterPayload, response: Response):
    email = payload.email.lower()
    if users.find_one({"email": email}):
        raise HTTPException(status_code=409, detail="An account already exists for this email")

    user = {
        "name": payload.name.strip(),
        "email": email,
        "passwordHash": hash_password(payload.password),
        "role": "user",
        "createdAt": utc_now(),
    }
    result = users.insert_one(user)
    user["_id"] = result.inserted_id
    token = sign_token({"sub": str(user["_id"]), "email": user["email"], "role": user["role"]})
    set_auth_cookie(response, token)
    return {"success": True, "user": serialize_user(user)}


@app.post("/api/auth/login")
def login(payload: LoginPayload, response: Response):
    user = users.find_one({"email": payload.email.lower()})
    if not user or not verify_password(payload.password, user["passwordHash"]):
        raise HTTPException(status_code=401, detail="Invalid email or password")

    token = sign_token({"sub": str(user["_id"]), "email": user["email"], "role": user.get("role", "user")})
    set_auth_cookie(response, token)
    return {"success": True, "user": serialize_user(user)}


@app.get("/api/auth/me")
def me(movie_recommender_session: str | None = Cookie(default=None)):
    user = current_user(movie_recommender_session)
    if not user:
        raise HTTPException(status_code=401, detail="Authentication required")

    return {"success": True, "user": user}


@app.post("/api/auth/logout")
def logout(response: Response):
    response.delete_cookie(AUTH_COOKIE_NAME, path="/")
    return {"success": True}


@app.get("/api/movies/popular")
def popular_movies():
    docs = list(
        top_movies.find(valid_top_movie_query(), {"_id": 0})
        .sort([("vote_count", -1), ("vote_average", -1)])
        .limit(30)
    )
    return {"success": True, "results": [top_movie_to_client_movie(movie) for movie in docs]}


@app.get("/api/movies/search")
def search_movies(query: str = Query(min_length=1)):
    search_filter = {
        **valid_top_movie_query(),
        "title": {"$regex": re.escape(query), "$options": "i"},
    }
    docs = list(
        movies.find(
            {
                "title": {"$regex": re.escape(query), "$options": "i"}
            },
            {"_id": 0},
        )
        .sort([("voteCount", -1), ("voteAverage", -1)])
        .limit(30)
    )
    return {"success": True, "results": [top_movie_to_client_movie(movie) for movie in docs]}


@app.get("/api/movies/titles")
def movie_titles(query: str = Query(default="", max_length=100)):
    filter_query = {"title": {"$nin": [None, ""]}}
    if query.strip():
        filter_query["title"] = {"$regex": re.escape(query.strip()), "$options": "i"}

    docs = list(
        movies.find(filter_query, {"_id": 0, "title": 1})
        .sort("title", 1)
        .limit(20)
    )
    seen = set()
    titles = []

    for doc in docs:
        title = doc.get("title")
        normalized_title = title.lower() if title else ""
        if title and normalized_title not in seen:
            seen.add(normalized_title)
            titles.append(title)

    return {"success": True, "titles": titles}


@app.get("/api/recommendations/hybrid")
def hybrid_recommendations(
    title: str = Query(min_length=1),
    user_id: int = Query(default=1, alias="userId"),
):
    latency, recommended_movies, recommendation_criteria = get_movie_recommendations_hybrid(
        title,
        user_id,
    )
    rows = recommended_movies.to_dict(orient="records")
    criteria = recommendation_criteria.to_dict(orient="records")

    return {
        "success": True,
        "latency": round(latency, 4)*1000,
        "results": [recommendation_row_to_client_movie(row) for row in rows],
        "criteria": criteria,
    }


@app.get("/api/favorites")
def get_favorites(
    idsOnly: bool = False,
    movie_recommender_session: str | None = Cookie(default=None),
):
    user = require_user(movie_recommender_session)
    docs = list(favorites.find({"userId": ObjectId(user["_id"])}).sort("createdAt", -1))

    if idsOnly:
        return {"success": True, "favoriteIds": [doc["movieId"] for doc in docs]}

    return {"success": True, "movies": [client_movie(doc["movie"]) for doc in docs]}


@app.post("/api/favorites")
def add_favorite(
    payload: FavoritePayload,
    movie_recommender_session: str | None = Cookie(default=None),
):
    user = require_user(movie_recommender_session)
    movie = upsert_movie(payload.movie)
    favorites.update_one(
        {"userId": ObjectId(user["_id"]), "movieId": movie["tmdbId"]},
        {
            "$set": {"movie": movie, "updatedAt": utc_now()},
            "$setOnInsert": {"createdAt": utc_now()},
        },
        upsert=True,
    )
    return {"success": True, "movie": client_movie(movie)}


@app.delete("/api/favorites")
def remove_favorite(
    payload: RemoveFavoritePayload,
    movie_recommender_session: str | None = Cookie(default=None),
):
    user = require_user(movie_recommender_session)
    favorites.delete_one({"userId": ObjectId(user["_id"]), "movieId": payload.movieId})
    return {"success": True}
