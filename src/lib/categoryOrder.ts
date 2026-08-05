import { RecipeCategory } from '@/types';

// Порядок категорий «Цветок в букет». Матчим по корню слова (регистронезависимая
// подстрока), а не по точному названию — переживёт переименования в CRM
// («Букеты» → «Букеты и композиции», «Шары» → «Шары гелиевые», …).
const CATEGORY_ORDER_KEYWORDS = [
  'букет', //  Букеты и композиции
  'шар', //    Шары гелиевые
  'ваз', //    Вазы и декор
];

function rankOf(title: string): number {
  const normalized = title.trim().toLowerCase();
  const index = CATEGORY_ORDER_KEYWORDS.findIndex((kw) => normalized.includes(kw));
  return index === -1 ? Number.MAX_SAFE_INTEGER : index;
}

// Return a sorted copy: known categories in CATEGORY_ORDER_KEYWORDS order, any
// unknown title kept in its original API order at the end (sort is stable).
export function orderCategories(cats: RecipeCategory[]): RecipeCategory[] {
  return [...cats].sort((a, b) => rankOf(a.attributes.title) - rankOf(b.attributes.title));
}

// Полные названия категорий как офлайн-фолбэк (API недоступен), в нужном
// порядке отображения.
export const FALLBACK_CATEGORY_TITLES = [
  'Букеты и композиции',
  'Шары гелиевые',
  'Вазы и декор',
];
