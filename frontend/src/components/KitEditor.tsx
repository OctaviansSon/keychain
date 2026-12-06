import { useState } from "react";
import { ELEMENTS } from "../lib/config";
import type { CatalogItem, Catalog } from "../lib/api";
import type { Crop, Kit } from "../lib/types";
import PhotoSlot from "./PhotoSlot";
import ProductPreview from "./ProductPreview";

type Props = {
  kit: Kit;
  catalog: Catalog;
  onChange: (patch: Partial<Kit>) => void;
  onDuplicate: () => void;
  onRemove: () => void;
};

export default function KitEditor({ kit, catalog, onChange, onDuplicate, onRemove }: Props) {
  const [sameBack, setSameBack] = useState(false);
  const carabiner = catalog.carabiners.find((c) => c.id === kit.carabinerId);
  const charms = catalog.charms.filter((c) => kit.charmIds.includes(c.id));
  const unit = (carabiner?.price ?? 0) + charms.reduce((s, c) => s + c.price, 0);

  const setCrop = (slot: string, crop?: Crop) => {
    const crops = { ...kit.crops };
    if (crop) crops[slot] = crop;
    else delete crops[slot];
    // Одно фото на обе стороны: лицевая копируется на обратную
    if (sameBack && slot === "rect.front") {
      if (crop) crops["rect.back"] = crop;
      else delete crops["rect.back"];
    }
    onChange({ crops });
  };

  const toggleSameBack = (on: boolean) => {
    setSameBack(on);
    if (on && kit.crops["rect.front"]) {
      onChange({ crops: { ...kit.crops, "rect.back": kit.crops["rect.front"] } });
    }
  };

  const toggleCharm = (id: number) =>
    onChange({
      charmIds: kit.charmIds.includes(id)
        ? kit.charmIds.filter((x) => x !== id)
        : [...kit.charmIds, id],
    });

  return (
    <section className="card">
      <div className="row between">
        <input
          className="name"
          value={kit.name}
          maxLength={200}
          onChange={(e) => onChange({ name: e.target.value })}
        />
        <div className="row">
          <button type="button" onClick={onDuplicate}>Дублировать</button>
          <button type="button" onClick={onRemove}>Удалить</button>
        </div>
      </div>

      <ProductPreview crops={kit.crops} carabinerName={carabiner?.name} />

      <label className="row">
        Тираж
        <input
          type="number"
          min={1}
          max={100}
          value={kit.copies}
          onChange={(e) => onChange({ copies: Math.min(100, Math.max(1, Number(e.target.value) || 1)) })}
        />
      </label>

      <h3>Фото</h3>
      {ELEMENTS.map((el) => (
        <div key={el.id} className="element">
          <div className="muted">{el.title}</div>
          {el.id === "rect" && (
            <label className="row check">
              <input type="checkbox" checked={sameBack} onChange={(e) => toggleSameBack(e.target.checked)} />
              Одно фото на обе стороны
            </label>
          )}
          <div className="grid-slots">
            {el.slots.map((s) => (
              <PhotoSlot
                key={s.key}
                label={s.label}
                mm={s.mm}
                width={el.id === "rect" ? 260 : 150}
                crop={kit.crops[s.key]}
                onChange={(c) => setCrop(s.key, c)}
              />
            ))}
          </div>
        </div>
      ))}

      <h3>Карабин</h3>
      <div className="cards">
        {catalog.carabiners.map((item) => (
          <ItemCard
            key={item.id}
            item={item}
            selected={kit.carabinerId === item.id}
            onClick={() => onChange({ carabinerId: item.id })}
          />
        ))}
      </div>

      <h3>Подвесы</h3>
      <div className="cards">
        <button
          type="button"
          className={`card-btn ${kit.charmIds.length === 0 ? "selected" : ""}`}
          onClick={() => onChange({ charmIds: [] })}
        >
          Без подвесов
        </button>
        {catalog.charms.map((item) => (
          <ItemCard
            key={item.id}
            item={item}
            selected={kit.charmIds.includes(item.id)}
            onClick={() => toggleCharm(item.id)}
          />
        ))}
      </div>

      <label>
        Ссылка для вшивки
        <input
          value={kit.link}
          placeholder="https://..."
          onChange={(e) => onChange({ link: e.target.value })}
        />
      </label>
      <div className="total">
        Комплект: {(unit * kit.copies).toLocaleString("ru-RU")} ₸ ({kit.copies} шт.)
      </div>
    </section>
  );
}

function ItemCard({ item, selected, onClick }: { item: CatalogItem; selected: boolean; onClick: () => void }) {
  return (
    <button type="button" className={`card-btn ${selected ? "selected" : ""}`} onClick={onClick}>
      {item.photo_url && <img src={item.photo_url} alt="" />}
      <span>{item.name}</span>
      <span className="muted">{item.price.toLocaleString("ru-RU")} ₸</span>
    </button>
  );
}
