import { useEffect, useState } from "react";
import { Navigate, Route, Routes, useLocation } from "react-router-dom";
import Navbar from "./components/Navbar";
import Sidebar from "./components/Sidebar";
import ProtectedRoute from "./components/ProtectedRoute";
import { useAuth } from "./context/AuthContext";
import Landing from "./pages/Landing";
import Login from "./pages/Login";
import Register from "./pages/Register";
import Home from "./pages/Home";
import Dashboard from "./pages/Dashboard";
import Admin from "./pages/Admin";
import Watchlist from "./pages/Watchlist";
import Crises from "./pages/Crises";
import Advisor from "./pages/Advisor";
import Investors from "./pages/Investors";
import Leaders from "./pages/Leaders";
import ChatAssistant from "./components/ChatAssistant";

export default function App() {
  const { user } = useAuth();
  const location = useLocation();
  const [menuOpen, setMenuOpen] = useState(false);
  useEffect(() => setMenuOpen(false), [location.pathname]);

  const routes = (
    <Routes>
      <Route path="/" element={user ? <Navigate to="/home" replace /> : <Landing />} />
      <Route path="/login" element={user ? <Navigate to="/home" replace /> : <Login />} />
      <Route path="/register" element={user ? <Navigate to="/home" replace /> : <Register />} />
      <Route path="/home" element={<ProtectedRoute><Home /></ProtectedRoute>} />
      <Route path="/dashboard" element={<ProtectedRoute><Dashboard /></ProtectedRoute>} />
      <Route path="/advisor" element={<ProtectedRoute adminOnly><Advisor /></ProtectedRoute>} />
      <Route path="/investors" element={<ProtectedRoute><Investors /></ProtectedRoute>} />
      <Route path="/leaders" element={<ProtectedRoute><Leaders /></ProtectedRoute>} />
      <Route path="/crises" element={<ProtectedRoute><Crises /></ProtectedRoute>} />
      <Route path="/watchlist" element={<ProtectedRoute><Watchlist /></ProtectedRoute>} />
      <Route path="/admin" element={<ProtectedRoute adminOnly><Admin /></ProtectedRoute>} />
      <Route path="*" element={<Navigate to={user ? "/home" : "/"} replace />} />
    </Routes>
  );

  // Signed in: side navigation (right in Arabic, left in English).
  if (user) {
    return (
      <div className="min-h-screen bg-basira-navy text-basira-cream transition-colors duration-300">
        <Sidebar open={menuOpen} onOpen={() => setMenuOpen(true)} onClose={() => setMenuOpen(false)} />
        <main className="lg:ps-72 print:ps-0">{routes}</main>
        <ChatAssistant />
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-basira-navy text-basira-cream transition-colors duration-300">
      <Navbar />
      {routes}
    </div>
  );
}
