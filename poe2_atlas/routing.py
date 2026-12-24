"""A deterministic first-action policy. No side effects or tool execution."""
import re
from . import catalog


_ALIASES = (
    (r"\b(?:хо[иi]|hoi)\b", "herald of ice"),
    (r"\b(?:хот|hot)\b(?=.*(?:herald|герольд|молни|шок|shock))", "herald of thunder"),
    (r"\b(?:лич[ауе]?|похищени\w*) (?:хп|лайф\w*|жизн\w*)\b", "life leech"),
    (r"\b(?:лич[ауе]?|похищени\w*) ман\w*\b", "mana leech"),
    (r"\b(?:блок|блокировк\w*)\b", "blocking"),
    (r"\b(?:цепн\w* реакци\w*|чейн\w*)\b", "chain"),
    (r"\b(?:тремор\w*|афтершок\w*)\b", "aftershocks"),
    (r"\b(?:камен\w* поддержк\w*|камн\w* поддержк\w*|сап гем\w*)\b", "support gems"),
    (r"\b(?:эндуранс|выносливост\w*) заряд\w*\b", "endurance charges"),
    (r"\bкомбо\b", "combo"),
    (r"\b(?:блид\w*|кровотеч\w*)\b", "bleeding"),
    (r"\b(?:фриз\w*|заморозк\w*)\b", "freeze"),
    (r"\b(?:шок\w*|электрошок)\b", "shock"),
    (r"\b(?:пойзон\w*|яд[ауыом]?|отравлени\w*)\b", "poison"),
    (r"\b(?:поджог\w*|игнайт\w*)\b", "ignite"),
    (r"\b(?:лич(?:а|ить|у|ем)?|похищени\w*)\b", "leech"),
    (r"\b(?:ман[ауыойе]+|мп)\b", "mana"),
    (r"\b(?:хп|жизн\w*|лайф)\b", "life"),
    (r"\b(?:уклон\w*|эвага|эвейжн)\b", "evasion"),
    (r"\b(?:брон[яеюи]|армор\w*)\b", "armour"),
    (r"\b(?:щит энерги\w*|энерг\w* щит\w*|энергощит\w*|ес)\b", "energy shield"),
    (r"\b(?:резы|резист\w*)\b", "resistances"),
    (r"\b(?:меткост\w*|аккураси)\b", "accuracy"),
    (r"\b(?:стан(?:а|ом|ы|ить)?|оглушени\w*)\b", "stun"),
    (r"\b(?:крит\w*)\b", "critical hits"),
    (r"\b(?:прокол\w*|имп[еэ]йл\w*)\b", "impale"),
    (r"\b(?:триггер\w*)\b", "triggered skills"),
    (r"\b(?:кувыр\w*|додж ролл\w*|перекат\w*)\b", "dodge roll"),
    (r"\b(?:тотем\w*)\b", "totems"),
    (r"\b(?:миньон\w*|приспешник\w*)\b", "minions"),
    (r"\b(?:прокляти\w*|к[ау]рс[аыуеой]*)\b", "curses"),
    (r"\b(?:чарм\w*|оберег\w*)\b", "charms"),
    (r"\b(?:заряд[аыоуе]?в?)\b", "charges"),
    (r"\bшип[ыаов]*\b", "thorns"),
    (r"\b(?:вепон|впн|виапон) сет\w*\b", "weapon sets"),
    (r"\b(?:перма)?эклипс\w*\b", "eclipse"),
    (r"\bвешк[аиуеой]+\b", "blade of night"),
    (r"\bш[еэ]д[ао]у ассаулт\w*\b", "shadow assault"),
    (r"\b(?:херальд|геральд|герольд) (?:оф )?айс\w*\b", "herald of ice"),
    (r"\b(?:херальд|геральд|герольд) (?:оф )?тандер\w*\b", "herald of thunder"),
    (r"\bдух[уаеом]*\b", "spirit"),
    (r"\bдаркнес\w*\b", "darkness"),
    (r"\bрейдж\w*\b", "rage"),
    (r"\b(?:eth?ernal|ethereal) kni(?:ve|fe)s\b", "ethereal knives"),
)


def expand(normalized):
    """Keep the original text for lexical recall and extract separate entity mentions."""
    for pattern, replacement in _ALIASES:
        normalized = re.sub(pattern, replacement, normalized)
    return normalized


# Order matters. Questions about live prices cannot be resolved from an XML.
_RULES = (
    ("external", r"трейд|на рынок|цен[ауые]|стоят|стоит ли обменять|сколько стоит|обменя|хаосах|патч|сервера|уже есть инфа|market price|price check|trade site|new patch"),
    ("clarify", r"^(?:а )?(?:сюда|туда|это|в сторону чего|как тебе|или лучше это|what about this)\b"),
    ("guides", r"гайд|готовые билды|build guide"),
    ("craft", r"крафт|какие моды|craft|affix"),
    ("paths", r"очк\w* (?:до|в дерев|пассив)|пересобрать дерево|сколько (?:надо|нужно) до|passive points|shortest path"),
    ("simulate", r"вторую пару|другой комплект|вместо|заменить|сильнее|по урону|проверь в побе|сравни|перейти|swap|compare|dps"),
    ("brief", r"поб|pob|по резист|выключен|отключения|у нас.*источник|у меня теперь два|my build|snapshot"),
    ("support_check", r"(?:подойд[её]т|стоит ли|стоит).*(?:воткнуть|положить| в )|supportable|compatible"),
    ("synergies", r"сап гем|какие гем|поменять|поставить|перма|как.*(?:босс|прокол)|без маны|что то похожее|какую ауру|synerg|recommend"),
)


def socket_count(query):
    """Only treat a number as a socket constraint in a gem context."""
    if not re.search(r"\b(?:скил\w*|камн\w*|умени\w*|гем\w*|skills?|gems?)\b", query):
        return None
    match = re.search(r"\b([1-6]) (?:support gem )?(?:sockets?|слот\w*|дыр\w*|гн[её]зд\w*)\b", query)
    return match[1] if match else None


def route(question):
    """Predict the first useful capability, never an assertion of compatibility."""
    query = catalog.normalize(question)
    if re.search(r"\b(?:how much (?:is|are) .{1,110} worth|worth (?:selling|buying)|current (?:market|exchange rate)|"
                 r"сколько (?:дают|просят) за|по ч[её]м|актуальн\w* курс)\b", query):
        return "external"
    if re.fullmatch(r"(?:а )?(?:это норм|и куда это|что с этим|вот так|is this (?:good|better)|which one|and this one|what now)",query):
        return "clarify"
    if re.search(r"\b(?:prices?|cost on trade|buy on trade|sell for|продать|поч[её]м|торговать|на бирже|на рынке|сколько золота)\b", query):
        return "external"
    if re.search(r"\b(?:куда (?:его|е[её]|их)|вместо чего (?:его |е[её] |их )?(?:вставить|поставить)(?: купленн\w*)?)$", query):
        return "clarify"
    if re.search(r"\b(?:сменить|поменять|изменить) (?:класс )?восхождени\w*", query):
        return "rag"
    if re.search(r"\b(?:улучшить|докрутить|дороллить) (?:син\w*|редк\w*|бел\w*|магическ\w*) ", query):
        return "craft"
    if re.fullmatch(r"(?:а )?(?:этот|эту|это|так|вот так|правильно делаю|куда ид[её]м|и что дальше|что лучше|а теперь|ну как|как тебе)(?: \w+)?", query):
        return "clarify"
    if len(query.split()) <= 3 and re.search(r"\b(?:or|или|крафтить|брать)\b", query):
        return "clarify"
    if re.search(r"\b(?:will|does|can) .*\bomen\b", query) and "craft" not in query:
        return "rag"
    # Weapon-swap mechanics are a lookup unless a comparison is requested.
    if re.search(r"\b(?:on swap|after a swap|swap back)\b",query) and not re.search(
            r"\b(?:dps|compare|should i swap|trade|price|better)\b",query):
        return "rag"
    if re.search(r"пассивк\w*|passives?", query) and re.search(
            r"ненужн|не нужн|снять|убрать|refund|drop", query):
        return "clarify"
    return next((action for action, pattern in _RULES if re.search(pattern, query)), "rag")


ELEMENT = r"cold|lightning|fire|physical|chaos"
CONVERSION = re.compile(
    rf"\b({ELEMENT}) (?:damage )?converted (?:in)?to ({ELEMENT}) damage\b", re.I
)


def conversion(query):
    """Extract ordered elements only for an explicit conversion request."""
    if not re.search(r"перевод|перенос|конвер|превращ|convert|->|→", query, re.I):
        return None
    elements = re.findall(r"\b(?:холод\w*|молни\w*|огн\w*|огонь|физ\w*|хаос\w*|" + ELEMENT + r")\b",
                          query.casefold())
    def normal(word):
        return next((en for ru, en in (("холод", "cold"), ("молни", "lightning"),
                                        ("ог", "fire"), ("физ", "physical"), ("хаос", "chaos"))
                     if word.startswith(ru)), word)
    pair = tuple(dict.fromkeys(map(normal, elements)))
    if len(pair) == 2 and not re.search(r"\b(?:from|из)\b", query.casefold().split(elements[0], 1)[-1]):
        return pair
    return None


def hints(query):
    """Return a soft kind preference, directed conversion and extra search terms."""
    q = query.casefold()
    kind = None
    if re.search(r"\b(?:кольц\w*|ring)\b", q):
        kind = "unique"
    elif re.search(r"\b(?:пассивк\w*|passive|notable)\b", q):
        kind = "passive"
    elif re.search(r"\b(?:кинжал\w*|даггер\w*|dagger)\b", q):
        kind = "base"
    extra = set()
    for pattern, term in [(r"цеп[иьям]|цепоч|chain", "chain"), (r"раскол|раскал|shatter", "shatter"),
                          (r"извлеч|вытаск|extract", "extract")]:
        if kind and re.search(pattern, q):
            extra.add(term)
    pair = conversion(query)
    # A slot mentioned as context (e.g. "with this ring") is not a request
    # to list items. Require a search cue or a specific mechanical constraint.
    if not (pair or extra or re.search(r"\b(?:како\w*|найти|найди|which|find|what)\b", q)):
        kind = None
    return kind, pair, extra


def preference(row, hints):
    kind, pair, extra = hints
    body = row["body"].casefold()
    type_match = kind == row["kind"]
    bonus = 0.095 if type_match else 0
    if pair:
        conversions = set(CONVERSION.findall(body))
        if pair in conversions:
            bonus += 0.35
        elif pair[::-1] in conversions:
            bonus -= 0.35
    for term in extra:
        if re.search(r"\b" + term, body):
            bonus += 0.18 if type_match else 0.09
    return bonus
