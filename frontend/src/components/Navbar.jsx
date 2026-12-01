import React from 'react'
import { Link, NavLink } from 'react-router-dom'
import { useAuth } from '../context/AuthContext.jsx'

export default function Navbar() {
  const { user, logout } = useAuth()

  return (
    <header className="navbar">
      <Link to="/" className="navbar-brand" style={{ textDecoration: 'none' }}>
        <svg width="24" height="24" viewBox="0 0 40 40" fill="none">
          <polygon points="20,4 36,32 4,32" stroke="#C25E34" strokeWidth="2.5" fill="rgba(194,94,52,0.15)" strokeLinejoin="round" />
          <circle cx="20" cy="22" r="3" fill="#C25E34" />
        </svg>
        <span>Refactro</span>
      </Link>
      <nav className="navbar-links">
        <NavLink to="/" end className={({ isActive }) => isActive ? 'active' : ''}>Home</NavLink>
        <NavLink to="/dashboard" className={({ isActive }) => isActive ? 'active' : ''}>Dashboard</NavLink>
        <NavLink to="/upload" className={({ isActive }) => isActive ? 'active' : ''}>Upload</NavLink>
        <NavLink to="/history" className={({ isActive }) => isActive ? 'active' : ''}>History</NavLink>
      </nav>
      <div className="navbar-user">
        <span className="navbar-user-email">{user?.email}</span>
        <button className="btn btn-ghost" onClick={logout}>Log out</button>
      </div>
    </header>
  )
}
