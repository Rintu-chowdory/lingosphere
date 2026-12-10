import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { useAuth } from "../store";
import { useTheme } from "../theme";

const NAV = [
  { to: "/", label: "Dashboard", icon: "🏠", end: true },
  { to: "/courses", label: "Courses", icon: "📚" },
  { to: "/review", label: "Review", icon: "🔁", badge: true },
  { to: "/progress", label: "Progress", icon: "📈" },
  { to: "/achievements", label: "Achievements", icon: "🏆" },
  { to: "/community", label: "Community", icon: "💬" },
];

export default function Layout() {
  const { user, logout, reviewDue } = useAuth();
  const { theme, toggle } = useTheme();
  const navigate = useNavigate();

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="brand" onClick={() => navigate("/")} role="link" tabIndex={0}
             onKeyDown={(event) => { if (event.key === "Enter") navigate("/"); }}>
          <span className="brand-mark">◍</span>
          <span className="brand-name">LingoSphere</span>
        </div>
        <nav className="mainnav" aria-label="Main">
          {NAV.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              className={({ isActive }) => `navlink${isActive ? " active" : ""}`}
            >
              <span className="nav-ico">{item.icon}</span>
              <span className="nav-label">{item.label}</span>
              {item.badge && reviewDue > 0 ? <span className="nav-badge">{reviewDue > 99 ? "99+" : reviewDue}</span> : null}
            </NavLink>
          ))}
        </nav>
        <div className="userarea">
          <div className="stat-chip" title="Total XP">⭐ {user?.xp ?? 0}</div>
          <div className="stat-chip" title="Day streak">🔥 {user?.streak ?? 0}</div>
          <button
            className="ghost-btn small theme-toggle"
            onClick={toggle}
            title={theme === "dark" ? "Switch to light mode" : "Switch to dark mode"}
            aria-label={theme === "dark" ? "Switch to light mode" : "Switch to dark mode"}
          >
            {theme === "dark" ? "☀️" : "🌙"}
          </button>
          <NavLink to="/profile" className="avatar-btn" title="Profile">{user?.avatar || "🙂"}</NavLink>
          <button className="ghost-btn small" onClick={() => { logout(); navigate("/login"); }}>Log out</button>
        </div>
      </header>
      <main className="content">
        <Outlet />
      </main>
      <nav className="bottomnav" aria-label="Main">
        {NAV.slice(0, 5).map((item) => (
          <NavLink key={item.to} to={item.to} end={item.end} className={({ isActive }) => `bottomlink${isActive ? " active" : ""}`}>
            <span className="nav-ico">{item.icon}</span>
            <span>{item.label}</span>
            {item.badge && reviewDue > 0 ? <span className="nav-badge">{reviewDue > 99 ? "99+" : reviewDue}</span> : null}
          </NavLink>
        ))}
      </nav>
    </div>
  );
}
