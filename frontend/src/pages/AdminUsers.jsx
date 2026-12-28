import { useEffect, useState } from "react";
import Navbar from "../components/layout/Navbar";
import client from "../api/client";
import { useAuth } from "../context/AuthContext";

export default function AdminUsers() {
  const [users, setUsers] = useState([]);
  const [error, setError] = useState("");

  const { user: me } = useAuth();

  const update = async (id, changes) => {
    setError("");
    try {
      const { data } = await client.patch(`/api/auth/users/${id}/`, changes);
      setUsers((list) => list.map((u) => (u.id === id ? data : u)));
    } catch {
      setError("Could not update that user.");
    }
  };

  useEffect(() => {
    client
      .get("/api/auth/users/")
      .then((res) => setUsers(res.data))
      .catch(() => setError("Could not load users."));
  }, []);

  return (
    <div className="min-h-screen bg-ink">
      <Navbar />
      <main className="mx-auto max-w-6xl px-6 py-10">
        <h1 className="text-3xl font-extrabold">Users</h1>
        {error && <p className="mt-4 text-red-400">{error}</p>}
        <div className="mt-6 overflow-x-auto rounded-3xl border border-white/10 bg-surface">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-white/10 text-white/50">
              <tr>
                <th className="px-5 py-4">Name</th>
                <th className="px-5 py-4">Email</th>
                <th className="px-5 py-4">Role</th>
                <th className="px-5 py-4">Active</th>
              </tr>
            </thead>
            <tbody>
              {users.map((u) => (
                <tr key={u.id} className="border-b border-white/5 last:border-0">
                  <td className="px-5 py-4">{`${u.first_name} ${u.last_name}`.trim() || "-"}</td>
                  <td className="px-5 py-4">{u.email}</td>
                  <td className="px-5 py-4">
                    <select
                      aria-label={`Role of ${u.email}`}
                      className="rounded-lg border border-white/10 bg-surface px-2 py-1 capitalize disabled:opacity-50"
                      value={u.role}
                      disabled={u.id === me?.id}
                      onChange={(e) => window.confirm(`Make ${u.email} a ${e.target.value}?`) && update(u.id, { role: e.target.value })}
                    >
                      {["candidate", "recruiter", "admin"].map((r) => <option key={r} value={r}>{r}</option>)}
                    </select>
                  </td>
                  <td className="px-5 py-4">
                    <button
                      className="rounded-lg border border-white/10 px-3 py-1 disabled:opacity-50"
                      disabled={u.id === me?.id}
                      onClick={() => update(u.id, { is_active: !u.is_active })}
                    >
                      {u.is_active ? "Deactivate" : "Reactivate"}
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </main>
    </div>
  );
}