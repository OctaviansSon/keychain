import { useEffect, useState } from "react";
import AdminCatalog from "../components/AdminCatalog";
import AdminReferrers from "../components/AdminReferrers";

type OrderRow = { id: number; full_name: string; status: string; total: number; created_at: string };
type Detail = {
  id: number; full_name: string; post_office: string; contact: string; comment: string | null;
  status: string; total: number; has_receipt: boolean;
  kits: { name: string; copies: number; carabiner_id: number | null; charm_ids: number[];
          link: string | null; crops: Record<string, { file_id: string }> }[];
};

const STATUSES = ["new", "paid_receipt_attached", "done", "cancelled"];
const SLOTS = ["rect.front", "rect.back", "circle.1", "circle.2"];

export default function Admin() {
  const [token, setToken] = useState(sessionStorage.getItem("adminToken") ?? "");
  const [orders, setOrders] = useState<OrderRow[]>([]);
  const [selected, setSelected] = useState<Detail | null>(null);
  const [error, setError] = useState("");

  const headers = { "X-Admin-Token": token };

  async function load() {
    const r = await fetch("/api/admin/orders", { headers });
    if (!r.ok) return setError("Неверный токен");
    setError("");
    setOrders(await r.json());
  }

  async function open(id: number) {
    const r = await fetch(`/api/admin/orders/${id}`, { headers });
    if (r.ok) setSelected(await r.json());
  }

  async function download(path: string, filename: string) {
    const r = await fetch(`/api${path}`, { headers });
    if (!r.ok) return alert("Файл не найден");
    const url = URL.createObjectURL(await r.blob());
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    a.click();
    URL.revokeObjectURL(url);
  }

  async function setStatus(id: number, status: string) {
    await fetch(`/api/admin/orders/${id}/status?status=${status}`, { method: "PATCH", headers });
    await load();
    await open(id);
  }

  useEffect(() => {
    if (token) load();
  }, []);

  return (
    <main className="page wide">
      <h1>Заказы</h1>
      <div className="row">
        <input placeholder="Admin token" value={token} onChange={(e) => setToken(e.target.value)} />
        <button type="button" onClick={() => { sessionStorage.setItem("adminToken", token); load(); }}>Войти</button>
      </div>
      {error && <div className="error">{error}</div>}

      <table className="table">
        <thead><tr><th>#</th><th>Имя</th><th>Статус</th><th>Сумма</th><th>Дата</th></tr></thead>
        <tbody>
          {orders.map((o) => (
            <tr key={o.id} className="clickable" onClick={() => open(o.id)}>
              <td>{o.id}</td><td>{o.full_name}</td><td>{o.status}</td>
              <td>{o.total} ₸</td><td>{new Date(o.created_at).toLocaleString("ru-RU")}</td>
            </tr>
          ))}
        </tbody>
      </table>

      {selected && (
        <section className="card">
          <h2>Заказ #{selected.id}</h2>
          <p>{selected.full_name}, {selected.post_office}, {selected.contact}</p>
          {selected.comment && <p>Комментарий: {selected.comment}</p>}
          <div className="row">
            <label>Статус
              <select value={selected.status} onChange={(e) => setStatus(selected.id, e.target.value)}>
                {STATUSES.map((s) => <option key={s} value={s}>{s}</option>)}
              </select>
            </label>
          </div>

          {selected.has_receipt && (
            <button type="button" onClick={() => download(`/admin/orders/${selected.id}/receipt`, `order${selected.id}_receipt`)}>
              Скачать чек
            </button>
          )}
          {selected.kits.map((k, i) => (
            <div key={i} className="kit-admin">
              <h3>{k.name} × {k.copies}</h3>
              <p>Карабин: {k.carabiner_id ?? "—"} · Подвесы: {k.charm_ids.join(", ") || "—"}</p>
              {k.link && <p>Ссылка: <a href={k.link} target="_blank" rel="noreferrer">{k.link}</a></p>}
              <div className="row wrap">
                {SLOTS.filter((s) => k.crops[s]).map((s) => (
                  <div key={s} className="slot-dl">
                    <span>{s}</span>
                    <button type="button" onClick={() => download(`/admin/orders/${selected.id}/files/${i}/${s}?mode=original`, `order${selected.id}_k${i + 1}_${s}_original`)}>Оригинал</button>
                    <button type="button" onClick={() => download(`/admin/orders/${selected.id}/files/${i}/${s}?mode=print`, `order${selected.id}_k${i + 1}_${s}_print.png`)}>Для печати</button>
                  </div>
                ))}
              </div>
            </div>
          ))}
        </section>
      )}
      <AdminReferrers token={token} />
      <AdminCatalog token={token} />
    </main>
  );
}
