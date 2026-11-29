/**
 * Тепловая палитра. Каждый тон даёт не меньше 4.5:1 к белому
 * (WCAG 2.2, относительная яркость): белая пиктограмма на заливке
 * маркера и сам тон в легенде читаются на светлом фоне.
 * Проверка: npm run check:contrast.
 */
export const heatTones = {
  critical: { color: "#bd3844", label: "<65%" },
  low: { color: "#a8640a", label: "65–79%" },
  mid: { color: "#6c7a16", label: "80–89%" },
  high: { color: "#13856c", label: "90–100%" },
  missing: { color: "#6a7485", label: "Нет данных" },
};
