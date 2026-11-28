export const months = [
  {
    id: "2026-06",
    label: "Июнь",
    temperature: 17,
    condition: "Без снега",
    variation: 5,
  },
  {
    id: "2026-07",
    label: "Июль",
    temperature: 21,
    condition: "Без снега",
    variation: 7,
  },
  {
    id: "2026-08",
    label: "Август",
    temperature: 16,
    condition: "Без снега",
    variation: 4,
  },
  {
    id: "2026-09",
    label: "Сентябрь",
    temperature: 9,
    condition: "Без снега",
    variation: 1,
  },
  {
    id: "2026-10",
    label: "Октябрь",
    temperature: 1,
    condition: "Гололёд",
    variation: -4,
  },
  {
    id: "2026-11",
    label: "Ноябрь",
    temperature: -11,
    condition: "Снегопад",
    variation: -1,
  },
];

export const defaultMonthId = months[months.length - 1].id;
export type DemoMonth = (typeof months)[number];
