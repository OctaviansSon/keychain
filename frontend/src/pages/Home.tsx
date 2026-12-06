import { useEffect, useRef, useState, type FormEvent } from "react";
import KitEditor from "../components/KitEditor";
import { createOrder, getCatalog, uploadReceipt, type Catalog } from "../lib/api";
import { ELEMENTS, REQUISITES } from "../lib/config";
import { captureRef, getRef } from "../lib/ref";
import type { Kit } from "../lib/types";

const newId = () => Math.random().toString(36).slice(2) + Date.now().toString(36);
const emptyKit = (name: string): Kit => ({
  id: newId(), name, copies: 1, carabinerId: null, charmIds: [], link: "", crops: {},
});

type Form = { full_name: string; post_office: string; contact: string; comment: string };
type Result = { id: number; total: number; hasReceipt: boolean };

export default function Home() {
  const [catalog, setCatalog] = useState<Catalog | null>(null);
  const [catalogError, setCatalogError] = useState("");
  const [kits, setKits] = useState<Kit[]>([emptyKit("Комплект №1")]);
  const [form, setForm] = useState<Form>({ full_name: "", post_office: "", contact: "", comment: "" });
  const [receipt, setReceipt] = useState<File | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState("");
  const [result, setResult] = useState<Result | null>(null);
  const lock = useRef(false); // защита от двойного клика

  useEffect(() => {
    captureRef();
  }, []);

  useEffect(() => {
    getCatalog().then(setCatalog).catch((e) => setCatalogError((e as Error).message));
  }, []);

  const kitPrice = (k: Kit) => {
    if (!catalog) return 0;
    const carab = catalog.carabiners.find((c) => c.id === k.carabinerId)?.price ?? 0;
    const charms = catalog.charms.filter((c) => k.charmIds.includes(c.id)).reduce((s, c) => s + c.price, 0);
    return (carab + charms) * k.copies;
  };
  const total = kits.reduce((s, k) => s + kitPrice(k), 0);

  const updateKit = (id: string, patch: Partial<Kit>) =>
    setKits((ks) => ks.map((k) => (k.id === id ? { ...k, ...patch } : k)));
  const addKit = () => setKits((ks) => [...ks, emptyKit(`Комплект №${ks.length + 1}`)]);
  const duplicateKit = (k: Kit) =>
    setKits((ks) => [...ks, { ...k, id: newId(), name: `${k.name} (копия)`, crops: { ...k.crops } }]);
  const removeKit = (k: Kit) => {
    if (!confirm(`Удалить «${k.name}»?`)) return;
    setKits((ks) => (ks.length === 1 ? [emptyKit("Комплект №1")] : ks.filter((x) => x.id !== k.id)));
  };

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (lock.current) return;
    setFormError("");
    if (!form.full_name.trim() || !form.post_office.trim() || !form.contact.trim()) {
      return setFormError("Заполните имя, отделение Казпочты и контакт");
    }
    const incomplete = kits.some(
      (k) => !k.carabinerId || ELEMENTS.some((el) => el.slots.some((s) => !k.crops[s.key]))
    );
    if (incomplete && !confirm("В некоторых комплектах не выбран карабин или не заполнены все рамки. Отправить как есть?")) {
      return;
    }

    lock.current = true;
    setSubmitting(true);
    try {
      const receiptId = receipt ? (await uploadReceipt(receipt)).id : undefined;
      const res = await createOrder({
        full_name: form.full_name,
        post_office: form.post_office,
        contact: form.contact,
        comment: form.comment.trim() || null,
        receipt_file_id: receiptId ?? null,
        ref: getRef(),
        kits: kits.map((k) => ({
          name: k.name,
          copies: k.copies,
          carabiner_id: k.carabinerId,
          charm_ids: k.charmIds,
          link: k.link.trim() || null,
          crops: k.crops,
        })),
      });
      setResult({ id: res.id, total: res.total, hasReceipt: !!receiptId });
    } catch (err) {
      setFormError((err as Error).message);
    } finally {
      lock.current = false;
      setSubmitting(false);
    }
  }

  if (result) {
    return (
      <main className="page">
        <div className="card success">
          <div className="badge">✓</div>
          <h2>{result.hasReceipt ? "Заказ принят, чек получен" : "Заявка зафиксирована"}</h2>
          <p>Номер заказа: <b>#{result.id}</b></p>
          <p>Сумма: {result.total.toLocaleString("ru-RU")} ₸</p>
          {!result.hasReceipt && (
            <>
              <p>Оплатите по реквизитам ниже и напишите менеджеру, указав номер заказа.</p>
              <pre className="requisites">{REQUISITES}</pre>
            </>
          )}
        </div>
      </main>
    );
  }

  const scrollTo = (id: string) => document.getElementById(id)?.scrollIntoView({ behavior: "smooth" });

  return (
    <>
    <header className="topbar">
      <div className="topbar-inner">
        <span className="brand">Photo Keychain</span>
        <a className="nav" href="#order" onClick={(e) => { e.preventDefault(); scrollTo("order"); }}>Заказать</a>
      </div>
    </header>
    <main className="page">
      <section className="hero">
        <h1>Фото-брелоки</h1>
        <p>Свои фото, свой карабин и ссылка на трек или соцсеть внутри.</p>
        <div className="features">
          <span>Фото на обе стороны</span>
          <span>Mini-CD вкладыши</span>
          <span>Ссылка на трек</span>
        </div>
        <button type="button" className="primary" onClick={() => scrollTo("constructor")}>
          Собрать брелок
        </button>
      </section>

      <section id="constructor">
        <h2>Конструктор</h2>
        {catalogError && <div className="error">Не удалось загрузить каталог: {catalogError}</div>}
        {!catalog && !catalogError && <p>Загрузка каталога...</p>}
        {catalog &&
          kits.map((k) => (
            <KitEditor
              key={k.id}
              kit={k}
              catalog={catalog}
              onChange={(p) => updateKit(k.id, p)}
              onDuplicate={() => duplicateKit(k)}
              onRemove={() => removeKit(k)}
            />
          ))}
        <button type="button" onClick={addKit}>+ Добавить комплект</button>
        <div className="total big">Итого: {total.toLocaleString("ru-RU")} ₸</div>
      </section>

      <section id="order">
        <h2>Оформление заказа</h2>
        <form onSubmit={submit} className="card">
          <label>
            Имя и фамилия получателя
            <input required value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} />
          </label>
          <label>
            Отделение Казпочты (город, номер или индекс)
            <input required value={form.post_office} onChange={(e) => setForm({ ...form, post_office: e.target.value })} />
          </label>
          <label>
            Контакт (телефон или Telegram / Instagram)
            <input required value={form.contact} onChange={(e) => setForm({ ...form, contact: e.target.value })} />
          </label>
          <label>
            Комментарий (необязательно)
            <textarea value={form.comment} onChange={(e) => setForm({ ...form, comment: e.target.value })} />
          </label>
          <label>
            Чек об оплате (необязательно, JPG, PNG, WEBP или PDF)
            <input
              type="file"
              accept="image/jpeg,image/png,image/webp,application/pdf"
              onChange={(e) => setReceipt(e.target.files?.[0] ?? null)}
            />
          </label>
          {formError && <div className="error">{formError}</div>}
          <button type="submit" className="primary" disabled={submitting}>
            {submitting ? "Отправляем..." : "Оформить заказ"}
          </button>
        </form>
      </section>
    </main>
    <div className="sticky-bar">
      <div className="sticky-bar-inner">
        <div className="amount"><small>Итого за {kits.reduce((n, k) => n + k.copies, 0)} шт.</small>{total.toLocaleString("ru-RU")} ₸</div>
        <button type="button" className="primary" onClick={() => scrollTo("order")}>Оформить</button>
      </div>
    </div>
    </>
  );
}
