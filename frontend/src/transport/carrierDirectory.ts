// Municipal carrier directory published in April 2026. See the frontend README.
const assignments: [carrier: string, routes: string[]][] = [
  [
    "АО «СПОПАТ»",
    ["13", "18", "28", "28А", "43", "45", "47", "61", "68", "88", "99"],
  ],
  ["ОАО «СПАТО»", ["29", "77", "112", "117", "119"]],
  [
    "ООО «Центр»",
    ["17", "26", "32", "49", "107", "110", "113", "114", "115", "118"],
  ],
  ["ООО «РТС-Мед»", ["10", "16", "22", "36"]],
  ["ООО «СургутАвтолайн»", ["116"]],
  ["ООО «Сургутское пассажирское автотранспортное предприятие»", ["111"]],
  ["ООО «Сургутгазсервис»", ["27", "37"]],
  ["ООО ТК «Алсу»", ["31"]],
  ["ООО ТНК «Транссиб»", ["40"]],
];

const byRouteNumber = new Map(
  assignments.flatMap(([carrier, routes]) =>
    routes.map((number) => [number, carrier] as const),
  ),
);

export function listedCarrier(number: string) {
  return byRouteNumber.get(number.trim().toUpperCase().replace(/A$/, "А"));
}
