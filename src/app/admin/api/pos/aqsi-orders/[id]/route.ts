import { NextRequest, NextResponse } from 'next/server';
import { adminMutate } from '@/lib/adminApi';

interface Params {
  params: { id: string };
}

// GET — поллинг статуса отложенного заказа на кассе (paid/cancelled/pending).
export async function GET(_request: NextRequest, { params }: Params) {
  const res = await adminMutate(
    `/api/v1/pos/aqsi-orders/${encodeURIComponent(params.id)}`,
    'GET',
    undefined,
  );
  const json = await res.json().catch(() => ({}));
  return NextResponse.json(json, { status: res.status });
}

// DELETE — снять неоплаченный заказ с кассы (покупатель передумал).
export async function DELETE(_request: NextRequest, { params }: Params) {
  const res = await adminMutate(
    `/api/v1/pos/aqsi-orders/${encodeURIComponent(params.id)}`,
    'DELETE',
    undefined,
  );
  if (res.status === 204) return new NextResponse(null, { status: 204 });
  const json = await res.json().catch(() => ({}));
  return NextResponse.json(json, { status: res.status });
}
