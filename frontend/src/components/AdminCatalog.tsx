import { useEffect, useState } from "react";

type Item = {
  id: number; kind: string; name: string; price: number;
  photo_url: string | null; sort_order: number; is_visible: boolean;
};
type Draft = { id?: number; kind: string; name: string; price: string; sort_order: string; is_visible: boolean };

const EMPTY: Draft = { kind: "carabiner", name: "", price: "0", sort_order: "0", is_visible: true };

export default function AdminCatalog({ token }: { token: string }) {
  const [items, setItems] = useState<Item[]>([]);
  const [draft, setDraft] = useState<Draft>(EMPTY);
  const [error, setError] = useState("");

  const auth = { "X-Admin-Token": token };

  async function load() {
    const r = await fetch("/api/admin/catalog", { headers: auth });
    if (!r.ok) return setError("Нет доступа к каталогу");
    setItems(await r.json());
  }

  useEffect(() => {
    if (token) load();
  }, [token]);

  async function save() {
    setError("");
    if (!draft.name.trim()) return setError("Укажите название");
    const body = {
      kind: draft.kind,
      name: draft.name.trim(),
      price: Math.max(0, Number(draft.price) || 0),
      sort_order: Number(draft.sort_order) || 0,
      is_visible: draft.is_visible,
    };
    const r = await fetch(draft.id ? `/api/admin/catalog/${draft.id}` : "/api/admin/catalog", {
      method: draft.id ? "PATCH" : "POST",
      headers: { ...auth, "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    if (!r.ok) return setError("Не удалось сохранить");
    setDraft(EMPTY);
    load();
  }

  async function uploadPhoto(id: number, file: File) {
    const fd = new FormData();
    fd.append("file", file);
    const r = await fetch(`/api/admin/catalog/${id}/photo`, { method: "POST", headers: auth, body: fd });
    if (!r.ok) {
      const body = await r.json().catch(() => ({}));
      return setError(body.detail ?? "Ошибка загрузки фото");
    }
    load();
  }

  async function hide(item: Item) {
    if (!confirm(`Скрыть «${item.name}» из конструктора?`)) return;
    await fetch(`/api/admin/catalog/${item.id}`, { method: "DELETE", headers: auth });
    load();
  }

  return (
    <section className="card">
      <h2>Каталог</h2>
      <div className="row wrap">
        <select value={draft.kind} onChange={(e) => setDraft({ ...draft, kind: e.target.value })}>
          <option value="carabiner">Карабин</option>
          <option value="charm">Подвес</option>
        </select>
        <input placeholder="Название" value={draft.name} onChange={(e) => setDraft({ ...draft, name: e.target.value })} />
        <input type="number" min={0} placeholder="Цена ₸" value={draft.price} onChange={(e) => setDraft({ ...draft, price: e.target.value })} />
        <input type="number" placeholder="Порядок" value={draft.sort_order} onChange={(e) => setDraft({ ...draft, sort_order: e.target.value })} />
        <label className="row check">
          <input type="checkbox" checked={draft.is_visible} onChange={(e) => setDraft({ ...draft, is_visible: e.target.checked })} />
          Показывать
        </label>
        <button type="button" className="primary" onClick={save}>{draft.id ? "Сохранить" : "Добавить"}</button>
        {draft.id && <button type="button" onClick={() => setDraft(EMPTY)}>Отмена</button>}
      </div>
      {error && <div className="error">{error}</div>}

      <table className="table">
        <thead>
          <tr><th>Фото</th><th>Тип</th><th>Название</th><th>Цена</th><th>Порядок</th><th>Видно</th><th></th></tr>
        </thead>
        <tbody>
          {items.map((i) => (
            <tr key={i.id} style={{ opacity: i.is_visible ? 1 : 0.5 }}>
              <td>
                {i.photo_url ? <img src={i.photo_url} alt="" className="thumb" /> : <span className="muted">нет</span>}
                <label className="file-btn">
                  Фото
                  <input type="file" accept="image/jpeg,image/png,image/webp" hidden
                    onChange={(e) => { const f = e.target.files?.[0]; if (f) uploadPhoto(i.id, f); e.target.value = ""; }} />
                </label>
              </td>
              <td>{i.kind === "carabiner" ? "Карабин" : "Подвес"}</td>
              <td>{i.name}</td>
              <td>{i.price} ₸</td>
              <td>{i.sort_order}</td>
              <td>{i.is_visible ? "да" : "нет"}</td>
              <td className="row">
                <button type="button" onClick={() => setDraft({
                  id: i.id, kind: i.kind, name: i.name, price: String(i.price),
                  sort_order: String(i.sort_order), is_visible: i.is_visible,
                })}>Изменить</button>
                <button type="button" onClick={() => hide(i)}>Скрыть</button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}
