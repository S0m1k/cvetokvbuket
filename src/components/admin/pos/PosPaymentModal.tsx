'use client';

import { useEffect, useMemo, useRef, useState } from 'react';
import type { CartLine } from './PosTerminal';

const fmt = (n: number) => new Intl.NumberFormat('ru-RU').format(Math.round(n * 100) / 100) + ' ₽';

// Как часто планшет спрашивает кассу, оплачен ли отложенный заказ.
const AQSI_POLL_MS = 2500;

export interface FiscalStatus {
  id: string;
  status: 'pending' | 'registered' | 'failed' | 'skipped';
  error: string | null;
}

interface Props {
  storeId: string;
  cart: CartLine[];
  total: number;
  // Ключи aQsi настроены: карта идёт отложенным заказом через кассу
  // (эквайринг + чек делает сам терминал). Без ключей — прежний ручной режим.
  aqsiEnabled: boolean;
  onClose: () => void;
  onSold: (change: number | null, fiscal: FiscalStatus | null) => void;
}

// Модал оплаты: нал (с подсказкой сдачи) или карта. Сервер сам считает сумму
// по каталогу — total здесь только для отображения.
export default function PosPaymentModal({ storeId, cart, total, aqsiEnabled, onClose, onSold }: Props) {
  const [method, setMethod] = useState<'cash' | 'card'>('cash');
  const [received, setReceived] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  // Отложенный заказ, отправленный на кассу: пока он существует, модал в
  // режиме «примите оплату на терминале» с поллингом статуса.
  const [aqsiOrder, setAqsiOrder] = useState<{ id: string; number: string } | null>(null);
  const finishingRef = useRef(false);

  const change = useMemo(() => {
    const r = Number(received);
    return method === 'cash' && received !== '' && r >= total ? r - total : null;
  }, [method, received, total]);

  const itemsPayload = () =>
    cart.map((l) =>
      l.kind === 'bouquet' ? { bouquetId: l.id } : { inventoryItemId: l.id, quantity: l.qty },
    );

  const handleAuthExpired = (status: number): boolean => {
    if (status !== 401) return false;
    // Сессия кассы истекла — увести на вход, иначе кассир будет жать кнопку по кругу.
    window.location.href = '/admin/login';
    return true;
  };

  // Записать продажу в CRM. При карте через кассу вызывается только после
  // статуса «Оплачен» — сервер ещё раз сверяет статус и сумму заказа у aQsi.
  const recordSale = async (payment: Record<string, unknown>) => {
    const res = await fetch('/admin/api/pos/sales', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ storeId, items: itemsPayload(), payment }),
    });
    const json = await res.json().catch(() => ({}));
    if (handleAuthExpired(res.status)) return;
    if (!res.ok) {
      throw new Error(typeof json.detail === 'string' ? json.detail : 'Не удалось провести продажу');
    }
    onSold(
      typeof json.meta?.change === 'number' ? json.meta.change : null,
      json.meta?.fiscal ?? null,
    );
  };

  const submit = async () => {
    setBusy(true);
    setError(null);
    try {
      if (method === 'card' && aqsiEnabled) {
        // Шаг 1 карточного флоу: заказ уходит на кассу, продажи ещё нет.
        const res = await fetch('/admin/api/pos/aqsi-orders', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ storeId, items: itemsPayload() }),
        });
        const json = await res.json().catch(() => ({}));
        if (handleAuthExpired(res.status)) return;
        if (!res.ok) {
          throw new Error(typeof json.detail === 'string' ? json.detail : 'Касса не приняла заказ');
        }
        setAqsiOrder({ id: json.data.id, number: json.data.attributes.number });
        setBusy(false);
        return;
      }
      const payment: Record<string, unknown> = { method };
      if (method === 'cash' && received !== '') payment.cashReceived = Number(received);
      await recordSale(payment);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Ошибка');
      setBusy(false);
    }
  };

  // Шаг 2: поллинг статуса заказа. «Оплачен» → записываем продажу с пометкой,
  // что чек уже пробит кассой; «Отменен» (с самой кассы) → выходим из режима.
  useEffect(() => {
    if (!aqsiOrder) return;
    const timer = setInterval(async () => {
      if (finishingRef.current) return;
      try {
        const res = await fetch(`/admin/api/pos/aqsi-orders/${aqsiOrder.id}`);
        const json = await res.json().catch(() => ({}));
        if (handleAuthExpired(res.status)) return;
        if (!res.ok) return; // касса моргнула — следующий тик повторит
        const state = json.data?.attributes?.state;
        if (state === 'paid') {
          finishingRef.current = true;
          try {
            await recordSale({
              method: 'card',
              fiscalizedByDevice: true,
              aqsiOrderId: aqsiOrder.id,
            });
          } catch (err) {
            // Оплата на кассе уже прошла — не теряем её молча: показываем
            // ошибку записи, поллинг продолжит попытки на следующих тиках.
            setError(err instanceof Error ? err.message : 'Ошибка записи продажи');
            finishingRef.current = false;
          }
        } else if (state === 'cancelled') {
          setAqsiOrder(null);
          setError('Заказ отменён на кассе');
        }
      } catch {
        // сеть моргнула — просто ждём следующий тик
      }
    }, AQSI_POLL_MS);
    return () => clearInterval(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [aqsiOrder]);

  const cancelAqsiOrder = async () => {
    if (!aqsiOrder) return;
    setBusy(true);
    try {
      await fetch(`/admin/api/pos/aqsi-orders/${aqsiOrder.id}`, { method: 'DELETE' });
    } catch {
      // заказ мог быть уже снят с самой кассы — не блокируем выход
    }
    setAqsiOrder(null);
    setBusy(false);
  };

  // Режим ожидания оплаты на терминале.
  if (aqsiOrder) {
    return (
      <div className="pos-modal" role="dialog" aria-modal="true" aria-label="Оплата на кассе">
        <div className="pos-modal__card">
          <h2>Оплата на кассе — {fmt(total)}</h2>
          <p style={{ margin: '10px 0 4px' }}>
            Заказ <strong>№{aqsiOrder.number}</strong> отправлен на кассу.
          </p>
          <p style={{ margin: '0 0 12px', color: 'var(--admin-text-2, #555)' }}>
            Откройте его на терминале aQsi и примите оплату картой — чек пробьёт
            сама касса. Экран закроется автоматически.
          </p>
          <div className="pos-modal__waiting" aria-live="polite">
            Ожидаем оплату на терминале…
          </div>
          {error && <div className="pos__error">{error}</div>}
          <div className="pos-modal__actions">
            <button type="button" className="admin-btn" onClick={cancelAqsiOrder} disabled={busy}>
              Отменить заказ
            </button>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="pos-modal" role="dialog" aria-modal="true" aria-label="Оплата">
      <div className="pos-modal__card">
        <h2>Оплата — {fmt(total)}</h2>

        <div className="pos-modal__methods">
          <button
            type="button"
            className={`admin-chip ${method === 'cash' ? 'admin-chip--active' : ''}`}
            onClick={() => setMethod('cash')}
          >
            Наличные
          </button>
          <button
            type="button"
            className={`admin-chip ${method === 'card' ? 'admin-chip--active' : ''}`}
            onClick={() => setMethod('card')}
          >
            Карта
          </button>
        </div>

        {method === 'cash' && (
          <div className="pos-modal__cash">
            <input
              type="number"
              min={0}
              placeholder="Получено, ₽"
              value={received}
              onChange={(e) => setReceived(e.target.value)}
              autoFocus
            />
            {change != null && <span className="pos-modal__change">Сдача: <strong>{fmt(change)}</strong></span>}
          </div>
        )}

        {method === 'card' && aqsiEnabled && (
          <p style={{ margin: '4px 0 8px', color: 'var(--admin-text-2, #555)', fontSize: 14 }}>
            Заказ уйдёт на кассу aQsi — примите оплату картой на терминале,
            чек пробьётся автоматически.
          </p>
        )}

        {error && <div className="pos__error">{error}</div>}

        <div className="pos-modal__actions">
          <button type="button" className="admin-btn" onClick={onClose} disabled={busy}>
            Отмена
          </button>
          <button
            type="button"
            className="admin-btn admin-btn--primary"
            onClick={submit}
            disabled={busy || (method === 'cash' && received !== '' && Number(received) < total)}
          >
            {busy
              ? 'Проводим…'
              : method === 'card' && aqsiEnabled
                ? 'Отправить на кассу'
                : 'Провести продажу'}
          </button>
        </div>
      </div>
    </div>
  );
}
