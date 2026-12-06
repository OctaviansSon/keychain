import { useEffect, useState } from "react";

type Row = {
  id: number; code: string; name: string; is_active: boolean; link: string;
  orders: number; paid: number; revenue: number;
};

export default function AdminReferrers({ token }: { token: string }) {
  const [rows, setRows] = useState<Row[]>([]);
  const [code, setCode] = useState("");
  const [name, setName] = useState("");
  const [error, setError] = useState("");
  const [copied, setCopied] = useState<string | null>(null);

  const auth = { "X-Admin-Token": token };

  async function load() {
    const r = await fetch("/api/admin/referrers", { headers: auth });
    if (r.ok) setRows(await r.json());
  }

  useEffect(() => {
    if (token) load();
  }, [token]);

  async function add() {
    setError("");
    const r = await fetch("/api/admin/referrers", {
      method: "POST",
      headers: { ...auth, "Content-Type": "application/json" },
      body: JSON.stringify({ code: code.trim().toLowerCase(), name: name.trim() }),
    });
    if (!r.ok) {
      const body = await r.json().catch(() => ({}));
      const msg = r.status === 409 ? "Такой код уже есть" :
        "Код: 3–40 символов, латиница, цифры, _ или -";
      return setError(typeof body.detail === "string" ? body.detail : msg);
    }
    setCode("");
    setName("");
    load();
  }

  async function toggle(row: Row) {
    await fetch(`/api/admin/referrers/${row.id}`, {
      method: "PATCH",
      headers: { ...auth, "Content-Type": "application/json" },
      body: JSON.stringify({ is_active: !row.is_active }),
    });
    load();
  }

  async function copy(row: Row) {
    await navigator.clipboard.writeText(window.location.origin + row.link);
    setCopied(row.code);
    setTimeout(() => setCopied(null), 1500);
  }

  const totals = rows.reduce(
    (t, r) => ({ orders: t.orders + r.orders, paid: t.paid + r.paid, revenue: t.revenue + r.revenue }),
    { orders: 0, paid: 0, revenue: 0 }
  );

  return (
    <section className="card">
      <h2>Рекламодатели</h2>
      <div className="row wrap">
        <input placeholder="код, например blog_anna" value={code} onChange={(e) => setCode(e.target.value)} />
        <input placeholder="Имя или канал" value={name} onChange={(e) => setName(e.target.value)} />
        <button type="button" className="primary" onClick={add} disabled={!code || !name}>Создать ссылку</button>
      </div>
      {error && <div className="error">{error}</div>}

      <table className="table">
        <thead>
          <tr>
            <th>Имя</th><th>Ссылка</th><th>Заказов</th><th>Оплачено</th><th>Сумма, ₸</th><th></th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.id} style={{ opacity: r.is_active ? 1 : 0.5 }}>
              <td>
                <b>{r.name}</b>
                <div className="muted">{r.code}{r.is_active ? "" : " · выключен"}</div>
              </td>
              <td className="mono">{window.location.origin}{r.link}</td>
              <td>{r.orders}</td>
              <td>{r.paid}</td>
              <td>{r.revenue.toLocaleString("ru-RU")}</td>
              <td className="row">
                <button type="button" onClick={() => copy(r)}>{copied === r.code ? "Скопировано" : "Копировать"}</button>
                <button type="button" className="ghost" onClick={() => toggle(r)}>{r.is_active ? "Выключить" : "Включить"}</button>
              </td>
            </tr>
          ))}
          {rows.length > 0 && (
            <tr className="totals">
              <td><b>Итого</b></td><td></td>
              <td><b>{totals.orders}</b></td><td><b>{totals.paid}</b></td>
              <td><b>{totals.revenue.toLocaleString("ru-RU")}</b></td><td></td>
            </tr>
          )}
        </tbody>
      </table>
      {rows.length === 0 && <p className="muted">Пока нет ни одной ссылки.</p>}
    </section>
  );
}
