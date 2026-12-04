import { Link, NavLink, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

export default function NavBar() {
  const { username, isLoggedIn, logout } = useAuth();
  const navigate = useNavigate();

  const handleLogout = () => {
    logout();
    navigate("/");
  };

  return (
    <nav className="navbar">
      <Link to="/" className="brand">
        <span className="brand-mark" aria-hidden="true">▲</span> StockLookup
      </Link>
      <div className="nav-links">
        <NavLink to="/" end>
          Search
        </NavLink>
        {isLoggedIn && <NavLink to="/favorites">My Favorites</NavLink>}
        {isLoggedIn ? (
          <>
            <span className="nav-user">Hi, {username}</span>
            <button className="btn btn-ghost" onClick={handleLogout}>
              Log out
            </button>
          </>
        ) : (
          <>
            <NavLink to="/login">Log in</NavLink>
            <NavLink to="/register" className="btn btn-primary nav-cta">
              Sign up
            </NavLink>
          </>
        )}
      </div>
    </nav>
  );
}
