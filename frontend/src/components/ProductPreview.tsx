import type { CSSProperties } from "react";
import { uploadUrl } from "../lib/api";
import { cropStyle } from "../lib/crop";
import type { Crop } from "../lib/types";

const W = 260; // ширина развёртки в превью
const H = Math.round((W * 36) / 96);
const D = 110; // диаметр круга в превью

type Props = { crops: Record<string, Crop>; carabinerName?: string };

// Превью повторяет физический брелок: развёртка со сгибом по центру и два круга
export default function ProductPreview({ crops, carabinerName }: Props) {
  return (
    <div className="product">
      <div className="product-title">Как будет выглядеть</div>
      <div className="product-row">
        <div className="spread-col">
          <Spread crop={crops["rect.front"]} label="Лицевая" />
          <Spread crop={crops["rect.back"]} label="Обратная" />
        </div>
        <div className="discs">
          <Disc crop={crops["circle.1"]} />
          <Disc crop={crops["circle.2"]} />
        </div>
      </div>
      <div className="muted">
        {carabinerName ? `Карабин: ${carabinerName}` : "Карабин не выбран"}
      </div>
    </div>
  );
}

function Spread({ crop, label }: { crop?: Crop; label: string }) {
  const box: CSSProperties = { width: W, height: H, position: "relative", overflow: "hidden", borderRadius: 6 };
  return (
    <div className="spread" style={box}>
      {crop ? (
        <img src={uploadUrl(crop.file_id, 600)} alt="" draggable={false} style={cropStyle(crop, W, H)} />
      ) : (
        <div className="spread-empty">{label}</div>
      )}
      <div className="fold" />
    </div>
  );
}

function Disc({ crop }: { crop?: Crop }) {
  return (
    <div className="disc" style={{ width: D, height: D, position: "relative", overflow: "hidden" }}>
      {crop ? (
        <img src={uploadUrl(crop.file_id, 600)} alt="" draggable={false} style={cropStyle(crop, D, D)} />
      ) : (
        <div className="spread-empty">Ø38</div>
      )}
    </div>
  );
}
