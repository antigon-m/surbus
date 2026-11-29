"""Справочник перевозчиков Сургута и их маршрутов.

Портал не отдаёт сведения о перевозчике: поле ``companyName`` в ответах
``getRoutes.php`` пустое. Чтобы на дашборде можно было показать компании, чьи
автобусы чаще отстают от графика, справочник задан статически — по данным
администрации города. Каждая компания закреплена за номерами маршрутов.

Маршрут определяется по номеру: сначала точное совпадение (например,
``28А``), затем — по базовому номеру без буквенного суффикса (``22А`` → ``22``).
Если номер не найден, используется название перевозчика из БД, если оно есть.
"""

import re
from dataclasses import dataclass

_BASE_NUMBER = re.compile(r"^\d+")


@dataclass(frozen=True, slots=True)
class CompanyProfile:
    """Карточка перевозчика для панели аналитики."""

    key: str
    name: str
    short: str
    director: str
    address: str
    phone: str
    email: str
    route_numbers: tuple[str, ...]


COMPANIES: tuple[CompanyProfile, ...] = (
    CompanyProfile(
        key="spopat",
        name="Акционерное общество «Сургутское производственное объединение "
        "пассажирского автотранспорта»",
        short="АО «СПОПАТ»",
        director="Цветков Сергей Сергеевич",
        address="628403, ХМАО-Югра, г. Сургут, ул. Производственная, 16",
        phone="8 (3462) 20-69-46",
        email="info@spopat.ru",
        route_numbers=("13", "18", "28", "28А", "43", "45", "47", "61", "68", "88", "99"),
    ),
    CompanyProfile(
        key="spato",
        name="Открытое акционерное общество «СПАТО»",
        short="ОАО «СПАТО»",
        director="Иванкив Любомир Михайлович",
        address="628404, ХМАО-Югра, г. Сургут, ул. Г. Кукуевицкого, 13",
        phone="8 (3462) 35-49-15",
        email="oaospato@mail.ru",
        route_numbers=("29", "77", "112", "117", "119"),
    ),
    CompanyProfile(
        key="centr",
        name="Общество с ограниченной ответственностью «Центр»",
        short="ООО «Центр»",
        director="Лупеев Андрей Владимирович",
        address="628426, ХМАО-Югра, г. Сургут, Индустриальная ул., д. 42/1",
        phone="8 (3462) 55-56-83",
        email="zentr777@mail.ru",
        route_numbers=("17", "26", "32", "49", "107", "110", "113", "114", "115", "118"),
    ),
    CompanyProfile(
        key="rts-med",
        name="Общество с ограниченной ответственностью «РТС-Мед»",
        short="ООО «РТС-Мед»",
        director="Фадин Иннокентий Анатольевич",
        address="625052, Тюменская область, г. Тюмень, ул. Дружбы, 113, стр. 2",
        phone="8 919 956-87-77",
        email="rts-med86@mail.ru",
        route_numbers=("10", "16", "22", "36"),
    ),
    CompanyProfile(
        key="surgutavtolain",
        name="Общество с ограниченной ответственностью «СургутАвтолайн»",
        short="ООО «СургутАвтолайн»",
        director="Кригер Евгений Николаевич",
        address="628406, ХМАО-Югра, г. Сургут, Нефтеюганское шоссе, 70",
        phone="8 922 009-28-57",
        email="surgutavtolain@mail.ru",
        route_numbers=("116",),
    ),
    CompanyProfile(
        key="spatp",
        name="Общество с ограниченной ответственностью «Сургутское пассажирское "
        "автотранспортное предприятие»",
        short="ООО «СПАТП»",
        director="Хабибуллин Дамир Ринатович",
        address="628404, ХМАО-Югра, г. Сургут, ул. Г. Кукуевицкого, 13",
        phone="8 929 243-62-22",
        email="ooospatp@mail.ru",
        route_numbers=("111",),
    ),
    CompanyProfile(
        key="surgutgazservice",
        name="Общество с ограниченной ответственностью «Сургутгазсервис»",
        short="ООО «Сургутгазсервис»",
        director="Николаенко Александр Иванович",
        address="628400, ХМАО-Югра, Сургутский район, пос. Белый Яр, ул. Таежная, 21",
        phone="8 (3462) 46-34-86",
        email="sgsauto@mail.ru",
        route_numbers=("27", "37"),
    ),
    CompanyProfile(
        key="alsu",
        name="Общество с ограниченной ответственностью транспортная компания «Алсу»",
        short="ООО ТК «Алсу»",
        director="Хуббатулин Инсаф Исхакович",
        address="628400, ХМАО-Югра, г. Сургут, ул. Сосновая, 50/2",
        phone="8 922 424-66-87",
        email="tkalsu@mail.ru",
        route_numbers=("31",),
    ),
    CompanyProfile(
        key="transsib",
        name="Общество с ограниченной ответственностью «ТНК «Транссиб»",
        short="ООО «ТНК «Транссиб»",
        director="Хуббатулин Инсаф Исхакович",
        address="628400, ХМАО-Югра, г. Сургут, ул. Тюменская, 1",
        phone="8 922 424-66-87",
        email="tnktranssib@mail.ru",
        route_numbers=("40",),
    ),
)

COMPANIES_BY_KEY: dict[str, CompanyProfile] = {company.key: company for company in COMPANIES}


def normalize_route_number(value: str | None) -> str:
    """Привести номер маршрута к виду ``28А``."""

    if not value:
        return ""
    return "".join(value.split()).upper()


ROUTE_COMPANY: dict[str, CompanyProfile] = {
    normalize_route_number(number): company
    for company in COMPANIES
    for number in company.route_numbers
}


def company_for_route(
    number: str | None,
    company_name: str | None = None,
) -> CompanyProfile | None:
    """Определить перевозчика по номеру маршрута или названию из БД."""

    normalized = normalize_route_number(number)
    if normalized:
        profile = ROUTE_COMPANY.get(normalized)
        if profile is not None:
            return profile
        base = _BASE_NUMBER.match(normalized)
        if base is not None:
            profile = ROUTE_COMPANY.get(base.group())
            if profile is not None:
                return profile

    if company_name:
        text = " ".join(company_name.casefold().split())
        if text:
            for company in COMPANIES:
                if (
                    company.short.casefold() in text
                    or company.name.casefold() in text
                    or text in company.name.casefold()
                ):
                    return company
    return None
