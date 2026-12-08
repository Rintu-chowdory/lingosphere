import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { useAuth } from "../store";

const NAV = [
  { to: "/", label: "Dashboard", icon: "🏠", end: true },
  { to: "/courses", label: "Courses", icon: "📚" },
  { to: "/progress", label: "Progress", icon: "📈" },
  { to: "/achievements", label: "Achievements", icon: "🏆" },
  { to: "/community", label: "Community", icon: "💬" },
];

export default function Layout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="brand" onClick={() => navigate("/")}>
          <span className="brand-mark">◍</span>
          <span className="brand-name">LingoSphere</span>
        </div>
        <nav className="mainnav">
          {NAV.map((n) => (
            <NavLink key={n.to} to={n.to} end={n.end} className={({ isActive }) => `navlink${isActive ? " active" : ""}`}>
              <span className="nav-ico">{n.icon}</span>
              <span className="nav-label">{n.label}</span>
            </NavLink>
          ))}
        </nav>
        <div className="userarea">
          <div className="stat-chip" title="Total XP">⭐ {user?.xp ?? 0}</div>
          <div className="stat-chip" title="Day streak">🔥 {user?.streak ?? 0}</div>
          <NavLink to="/profile" className="avatar-btn" title="Profile">{user?.avatar || "🙂"}</NavLink>
          <button className="ghost-btn small" onClick={() => { logout(); navigate("/login"); }}>Log out</button>
        </div>
      </header>
      <main className="content">
        <Outlet />
      </main>
    </div>
  );
}
