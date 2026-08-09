'use client';

import { useMemo, useState } from 'react';
import { PosProduct, fmtMoney } from './PosTerminal';

interface Props {
  storeId: string;
  // Каталог товаров точки — тот же, что на вкладке «Товары».
  items: PosProduct[];
  onAssembled: (title: string) => void;
  onError: (message: string | null) => void;
  busy: boolean;
  setBusy: (v: boolean) => void;
}

interface CompLine {
  id: string;
  title: string;
  price: number;
  qty: number;
}

// «Свободная сборка» — букет из товаров склада без рецепта, на витрину.
// Флорист набирает состав, сумма считается сама по розничным ценам; цену
// продажи можно поднять (работа флориста). Сервер пересчитает состав по
// своим ценам — цифры здесь только для отображения.
export default function PosCustomBouquetForm({
  storeId,
  items,
  onAssembled,
  onError,
  busy,
  setBusy,
}: Props) {
  const [query, setQuery] = useState('');
  const [lines, setLines] = useState<CompLine[]>([]);
  const [title, setTitle] = useState('');
  const [salePrice, setSalePrice] = useState('');

  const compositionTotal = useMemo(
    () => lines.reduce((sum, l) => sum + l.price * l.qty, 0),
    [lines],
  );

  const q = query.trim().toLowerCase();
  const shown = q ? items.filter((p) => p.title.toLowerCase().includes(q)) : items;

  const add = (p: PosProduct) => {
    setLines((prev) => {
      const existing = prev.find((l) => l.id === p.id);
      if (existing) return prev.map((l) => (l === existing ? { ...l, qty: l.qty + 1 } : l));
      return [...prev, { id: p.id, title: p.title, price: p.price, qty: 1 }];
    });
  };

  const changeQty = (line: CompLine, delta: number) => {
    setLines((prev) =>
      prev
        .map((l) => (l === line ? { ...l, qty: Math.max(0, l.qty + delta) } : l))
        .filter((l) => l.qty > 0),
    );
  };

  const submit = async () => {
    setBusy(true);
    onError(null);
    try {
      const res = await fetch('/admin/api/pos/bouquets/custom', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          storeId,
          title: title.trim() || undefined,
          items: lines.map((l) => ({ inventoryItemId: l.id, quantity: l.qty })),
          ...(salePrice !== '' ? { salePrice: Number(salePrice) } : {}),
        }),
      });
      const json = await res.json().catch(() => ({}));
      if (res.status === 401) {
        window.location.href = '/admin/login';
        return;
      }
      if (!res.ok) {
        throw new Error(typeof json.detail === 'string' ? json.detail : 'Не удалось собрать букет');
      }
      onAssembled(json.data?.attributes?.title || 'Букет');
    } catch (err) {
      onError(err instanceof Error ? err.message : 'Ошибка');
      setBusy(false);
    }
  };

  return (
    <div className="pos-custom-bouquet">
      <input
        type="text"
        className="pos__search"
        placeholder="Поиск цветка или товара…"
        value={query}
        onChange={(e) => setQuery(e.target.value)}
      />

      {shown.length === 0 ? (
        <div className="pos__empty">
          Товары не найдены — добавьте их в «Учёт и финансы → Каталог»
        </div>
      ) : (
        <ul className="pos-recipe-list pos-custom-bouquet__catalog">
          {shown.slice(0, 30).map((p) => (
            <li key={p.id}>
              <button
                type="button"
                className="pos-recipe-list__row"
                onClick={() => add(p)}
                disabled={busy}
              >
                <span className="pos-recipe-list__title">{p.title}</span>
                <span className="pos-recipe-list__price">{fmtMoney(p.price)} +</span>
              </button>
            </li>
          ))}
        </ul>
      )}

      {lines.length > 0 && (
        <div className="pos-custom-bouquet__composition">
          <p className="pos-custom-bouquet__label">Состав букета</p>
          {lines.map((l) => (
            <div key={l.id} className="pos-custom-bouquet__line">
              <span className="pos-custom-bouquet__line-title">{l.title}</span>
              <span className="pos-custom-bouquet__line-controls">
                <button type="button" className="admin-btn" onClick={() => changeQty(l, -1)} disabled={busy}>−</button>
                <span className="pos-custom-bouquet__qty">{l.qty}</span>
                <button type="button" className="admin-btn" onClick={() => changeQty(l, +1)} disabled={busy}>+</button>
                <span className="pos-custom-bouquet__line-sum">{fmtMoney(l.price * l.qty)}</span>
              </span>
            </div>
          ))}

          <div className="pos-custom-bouquet__total">
            Состав: <strong>{fmtMoney(compositionTotal)}</strong>
          </div>

          <input
            type="text"
            className="pos__search"
            placeholder="Название букета (необязательно)"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
          />
          <input
            type="number"
            min={0}
            className="pos__search"
            placeholder={`Цена продажи, ₽ (по составу: ${Math.round(compositionTotal)})`}
            value={salePrice}
            onChange={(e) => setSalePrice(e.target.value)}
          />

          <button
            type="button"
            className="admin-btn admin-btn--primary pos-custom-bouquet__submit"
            onClick={submit}
            disabled={busy || lines.length === 0}
          >
            {busy ? 'Собираем…' : `На витрину · ${fmtMoney(salePrice !== '' ? Number(salePrice) || 0 : compositionTotal)}`}
          </button>
        </div>
      )}
    </div>
  );
}
