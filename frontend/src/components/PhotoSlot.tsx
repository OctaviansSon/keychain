import { useRef, useState, type DragEvent, type PointerEvent } from "react";
import { uploadPhoto, uploadUrl } from "../lib/api";
import { clamp, cropStyle, dpiFor, maxShift } from "../lib/crop";
import type { Crop } from "../lib/types";

const TYPES = ["image/jpeg", "image/png", "image/webp"];
const MAX_MB = 15;

type Props = {
  label: string;
  mm: { w: number; h: number };
  width: number;
  crop?: Crop;
  onChange: (crop: Crop | undefined) => void;
};

export default function PhotoSlot({ label, mm, width, crop, onChange }: Props) {
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);
  const dragStart = useRef<{ px: number; py: number; x: number; y: number } | null>(null);
  const pw = width;
  const ph = Math.round((width * mm.h) / mm.w);

  async function handleFile(file: File) {
    setError("");
    if (!TYPES.includes(file.type)) return setError("Только JPG, PNG или WEBP");
    if (file.size > MAX_MB * 1024 * 1024) return setError(`Файл больше ${MAX_MB} МБ`);
    setBusy(true);
    try {
      const { id, w, h } = await uploadPhoto(file);
      onChange({ file_id: id, x: 0, y: 0, z: 100, iw: w, ih: h });
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  function onPointerDown(e: PointerEvent<HTMLDivElement>) {
    if (!crop) return;
    e.currentTarget.setPointerCapture(e.pointerId);
    dragStart.current = { px: e.clientX, py: e.clientY, x: crop.x, y: crop.y };
  }

  function onPointerMove(e: PointerEvent<HTMLDivElement>) {
    if (!crop || !dragStart.current) return;
    const { dx, dy } = maxShift(crop, pw, ph);
    const s = dragStart.current;
    const x = dx > 0 ? clamp(s.x + ((e.clientX - s.px) / dx) * 100, -100, 100) : 0;
    const y = dy > 0 ? clamp(s.y + ((e.clientY - s.py) / dy) * 100, -100, 100) : 0;
    onChange({ ...crop, x: Math.round(x), y: Math.round(y) });
  }

  const set = (patch: Partial<Crop>) => crop && onChange({ ...crop, ...patch });
  const dpi = crop ? dpiFor(crop, mm.w, mm.h) : 0;
  const lowDpi = !!crop && dpi < 150;

  return (
    <div className="slot">
      <div className="slot-title">
        {label} <span className="muted">{mm.w}×{mm.h} мм</span>
      </div>

      {!crop ? (
        <div
          className="drop"
          style={{ width: pw, height: ph }}
          onDragOver={(e: DragEvent) => e.preventDefault()}
          onDrop={(e: DragEvent) => {
            e.preventDefault();
            const f = e.dataTransfer.files[0];
            if (f) handleFile(f);
          }}
          onClick={() => inputRef.current?.click()}
        >
          {busy ? "Загрузка..." : "+ Выбрать фото"}
        </div>
      ) : (
        <>
          <div
            className="preview"
            style={{ width: pw, height: ph, touchAction: "none" }}
            onPointerDown={onPointerDown}
            onPointerMove={onPointerMove}
            onPointerUp={() => (dragStart.current = null)}
            onPointerCancel={() => (dragStart.current = null)}
          >
            <img src={uploadUrl(crop.file_id, 800)} alt="" draggable={false} style={cropStyle(crop, pw, ph)} />
          </div>
          <div className="row between">
            <span className={lowDpi ? "warn" : "muted"}>
              ≈ {dpi} dpi{lowDpi ? " — низкое качество" : ""}
            </span>
            <span className="row">
              <button type="button" onClick={() => inputRef.current?.click()}>Заменить</button>
              <button type="button" onClick={() => onChange(undefined)}>Удалить</button>
            </span>
          </div>
          <details className="adjust">
            <summary>Настроить кадр</summary>
            <Slider label="X" value={crop.x} min={-100} max={100} onChange={(v) => set({ x: v })} />
            <Slider label="Y" value={crop.y} min={-100} max={100} onChange={(v) => set({ y: v })} />
            <Slider label="Z %" value={crop.z} min={100} max={300} onChange={(v) => set({ z: v })} />
            <button type="button" onClick={() => set({ x: 0, y: 0, z: 100 })}>Сбросить кадр</button>
          </details>
        </>
      )}

      <input
        ref={inputRef}
        type="file"
        accept="image/jpeg,image/png,image/webp"
        hidden
        onChange={(e) => {
          const f = e.target.files?.[0];
          if (f) handleFile(f);
          e.target.value = "";
        }}
      />
      {error && <div className="error">{error}</div>}
    </div>
  );
}

function Slider({
  label, value, min, max, onChange,
}: { label: string; value: number; min: number; max: number; onChange: (v: number) => void }) {
  return (
    <label className="slider">
      <span>{label}</span>
      <input type="range" min={min} max={max} value={value} onChange={(e) => onChange(Number(e.target.value))} />
      <input
        type="number"
        min={min}
        max={max}
        value={value}
        onChange={(e) => onChange(clamp(Number(e.target.value) || 0, min, max))}
      />
    </label>
  );
}
