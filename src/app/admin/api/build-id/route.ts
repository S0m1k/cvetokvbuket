import { NextResponse } from 'next/server';
import { readFileSync } from 'fs';
import { join } from 'path';

// Планшет-касса держит вкладку открытой днями. После деплоя старая страница
// шлёт запросы (Server Actions, чанки), которых новый сервер не знает, —
// кнопки «молча» перестают работать. POS сравнивает этот id со своим и
// перезагружается, когда вышла новая версия.
export const dynamic = 'force-dynamic';

function currentBuildId(): string {
  try {
    return readFileSync(join(process.cwd(), '.next', 'BUILD_ID'), 'utf8').trim();
  } catch {
    // dev-сервер без BUILD_ID: подойдёт время старта процесса.
    return String(process.pid);
  }
}

export async function GET() {
  return NextResponse.json({ buildId: currentBuildId() });
}
