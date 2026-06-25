import "./globals.css";
import "../css/App.css";
import "../css/Navbar.css";
import "../css/Home.css";
import "../css/Favorites.css";
import "../css/MovieCard.css";
import "../css/Auth.css";
import NavBar from "@/components/NavBar";

export const metadata = {
  title: "Movie Recommender",
  description: "Search movies and save your favorites.",
};

export default function RootLayout({ children }) {
  return (
    <html lang="en">
      <body>
        <NavBar />
        <main className="main-content">{children}</main>
      </body>
    </html>
  );
}
