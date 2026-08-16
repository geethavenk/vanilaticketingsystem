import { Link, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { useAuth } from "./context/auth";
import AdminQueue from "./pages/AdminQueue";
import AdminTicket from "./pages/AdminTicket";
import Login from "./pages/Login";
import MyTickets from "./pages/MyTickets";
import NewTicket from "./pages/NewTicket";
import Register from "./pages/Register";
import TicketDetail from "./pages/TicketDetail";

function RequireAuth({ children, staffOnly = false }) {
  const { user, loading, isStaff } = useAuth();
  const location = useLocation();

  if (loading) return <p className="muted">Loading…</p>;
  if (!user) return <Navigate to="/login" state={{ from: location }} replace />;
  if (staffOnly && !isStaff) return <Navigate to="/" replace />;
  return children;
}

function Nav() {
  const { user, isStaff, signOut } = useAuth();
  if (!user) return null;

  return (
    <nav>
      <Link className="brand" to="/">
        Support
      </Link>
      <Link to="/">My tickets</Link>
      <Link to="/tickets/new">Raise a ticket</Link>
      {isStaff && <Link to="/admin">Queue</Link>}
      <span className="spacer" />
      <span className="muted">
        {user.name} · {user.role}
      </span>
      <button className="secondary" onClick={signOut}>
        Sign out
      </button>
    </nav>
  );
}

export default function App() {
  return (
    <>
      <Nav />
      <main>
        <Routes>
          <Route path="/login" element={<Login />} />
          <Route path="/register" element={<Register />} />

          <Route
            path="/"
            element={
              <RequireAuth>
                <MyTickets />
              </RequireAuth>
            }
          />
          <Route
            path="/tickets/new"
            element={
              <RequireAuth>
                <NewTicket />
              </RequireAuth>
            }
          />
          <Route
            path="/tickets/:id"
            element={
              <RequireAuth>
                <TicketDetail />
              </RequireAuth>
            }
          />

          <Route
            path="/admin"
            element={
              <RequireAuth staffOnly>
                <AdminQueue />
              </RequireAuth>
            }
          />
          <Route
            path="/admin/tickets/:id"
            element={
              <RequireAuth staffOnly>
                <AdminTicket />
              </RequireAuth>
            }
          />

          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
    </>
  );
}
