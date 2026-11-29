import { readFileSync } from "node:fs";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const ts = require("typescript");

async function importTypeScript(path) {
  const source = readFileSync(new URL(path, import.meta.url), "utf8");
  const { outputText } = ts.transpileModule(source, {
    fileName: path,
    compilerOptions: {
      module: ts.ModuleKind.ESNext,
      target: ts.ScriptTarget.ES2022,
    },
  });
  return import(
    `data:text/javascript;base64,${Buffer.from(outputText).toString("base64")}`
  );
}

const { heatTones } = await importTypeScript("../src/map/heatTones.ts");
const { contrastRatio, mixHex, perceptualLightness, relativeLuminance } =
  await importTypeScript("../src/map/contrast.ts");

const white = "#ffffff";
const mapBackground = "#edf1ee";

// Дублируют значения из canvas.css, чтобы проверка шла по тем же цветам.
const stopFillBase = "#142944";
const stopFillWeight = 0.9;
const stopMutedBase = "#7e8b9d";
const stopMutedWeight = 0.55;
const focusRing = "#2f6fae";
const cluster = { ink: "#15385c", fill: "#e8f1fd", ring: "#376d9e" };
const mutedCluster = { ink: "#5b6b7f", fill: "#eef3f8", ring: "#6a7b8d" };
const tooltip = { ink: "#162e4d", fill: white };

const tones = [
  ...Object.entries(heatTones),
  ["default", { color: "#24588c", label: "Схема" }],
];

const rows = tones.map(([tone, { color, label }]) => {
  const fill = mixHex(color, stopFillBase, stopFillWeight);
  const mutedFill = mixHex(color, stopMutedBase, stopMutedWeight);
  return {
    Тон: tone,
    Подпись: label,
    Цвет: color,
    L: relativeLuminance(color).toFixed(4),
    "L*": perceptualLightness(color).toFixed(1),
    "цвет/белый": contrastRatio(color, white).toFixed(2),
    Заливка: fill,
    "значок/заливка": contrastRatio(white, fill).toFixed(2),
    "заливка/карта": contrastRatio(fill, mapBackground).toFixed(2),
    Приглушение: mutedFill,
    "значок/приглушение": contrastRatio(white, mutedFill).toFixed(2),
    "приглушение/карта": contrastRatio(mutedFill, mapBackground).toFixed(2),
  };
});

console.log(
  "WCAG 2.2: L = 0.2126R + 0.7152G + 0.0722B; CR = (Lmax + 0.05) / (Lmin + 0.05)\n" +
    "CIE L* = 116·Y^(1/3) − 16 для Y > 216/24389.\n",
);
console.table(rows);

let checks = 0;
const failures = [];

function expect(name, value, minimum) {
  checks++;
  if (value + Number.EPSILON < minimum) {
    failures.push(`${name}: ${value.toFixed(2)}:1 < ${minimum}:1`);
  }
}

for (const [tone, { color }] of tones) {
  const fill = mixHex(color, stopFillBase, stopFillWeight);
  const mutedFill = mixHex(color, stopMutedBase, stopMutedWeight);
  expect(`«${tone}» · цвет на белом`, contrastRatio(color, white), 4.5);
  expect(`«${tone}» · пиктограмма`, contrastRatio(white, fill), 4.5);
  expect(`«${tone}» · маркер на карте`, contrastRatio(fill, mapBackground), 3);
  expect(
    `«${tone}» · приглушённая пиктограмма`,
    contrastRatio(white, mutedFill),
    3,
  );
  expect(
    `«${tone}» · приглушённый маркер на карте`,
    contrastRatio(mutedFill, mapBackground),
    3,
  );
}

const interfaceRows = [
  {
    Элемент: "Счётчик группы",
    Пара: `${cluster.ink} на ${cluster.fill}`,
    Контраст: contrastRatio(cluster.ink, cluster.fill).toFixed(2),
    Минимум: "4.5",
  },
  {
    Элемент: "Приглушённый счётчик",
    Пара: `${mutedCluster.ink} на ${mutedCluster.fill}`,
    Контраст: contrastRatio(mutedCluster.ink, mutedCluster.fill).toFixed(2),
    Минимум: "4.5",
  },
  {
    Элемент: "Обводка группы",
    Пара: `${cluster.ring} на ${mapBackground}`,
    Контраст: contrastRatio(cluster.ring, mapBackground).toFixed(2),
    Минимум: "3",
  },
  {
    Элемент: "Приглушённая обводка группы",
    Пара: `${mutedCluster.ring} на ${mapBackground}`,
    Контраст: contrastRatio(mutedCluster.ring, mapBackground).toFixed(2),
    Минимум: "3",
  },
  {
    Элемент: "Кольцо фокуса",
    Пара: `${focusRing} на ${mapBackground}`,
    Контраст: contrastRatio(focusRing, mapBackground).toFixed(2),
    Минимум: "3",
  },
  {
    Элемент: "Подсказка остановки",
    Пара: `${tooltip.ink} на ${tooltip.fill}`,
    Контраст: contrastRatio(tooltip.ink, tooltip.fill).toFixed(2),
    Минимум: "4.5",
  },
];
console.table(interfaceRows);

expect("Счётчик группы", contrastRatio(cluster.ink, cluster.fill), 4.5);
expect(
  "Приглушённый счётчик",
  contrastRatio(mutedCluster.ink, mutedCluster.fill),
  4.5,
);
expect("Обводка группы", contrastRatio(cluster.ring, mapBackground), 3);
expect(
  "Приглушённая обводка группы",
  contrastRatio(mutedCluster.ring, mapBackground),
  3,
);
expect("Кольцо фокуса", contrastRatio(focusRing, mapBackground), 3);
expect("Подсказка остановки", contrastRatio(tooltip.ink, tooltip.fill), 4.5);

if (failures.length) {
  console.error(`Не прошли ${failures.length} из ${checks} проверок:`);
  for (const failure of failures) console.error(` - ${failure}`);
  process.exitCode = 1;
} else {
  console.log(`Все ${checks} проверок контраста пройдены.`);
}
