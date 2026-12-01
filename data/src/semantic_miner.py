import re
import json
import os

RAW_DIR = "data/raw_decrees"
SCHEMA_PATH = "data/schema_example.json"
OUT_PATH = "output/processes.json"

SENT_SPLIT = re.compile(r"(?<=[.!?;])\s+|\n+")

ACTOR_TOKENS = [
    "Правительство", "Президент", "Министерство", "Минздрав", "Минобр",
    "Минфин", "Минтруд", "Минэк", "Минцифры", "Минстрой", "Минпросвещения",
    "Администрация", "Департамент", "Комитет", "Комиссия", "Совет",
    "Служба", "Агентство", "Фонд", "Глава", "Губернатор", "Орган",
    "Уполномоченный", "Учреждение", "Организация", "Банк", "Центр",
    "Правительство РФ", "Правительство Российской Федерации",
]
ACTOR_RE = re.compile(
    r"\b(" + "|".join(re.escape(t) for t in ACTOR_TOKENS) + r")(?:\s+[А-ЯЁ][а-яё]+){0,3}\b"
)

ACTION_VERBS = [
    "утвердить", "утверждает", "утверждать", "обеспечить", "обеспечивает",
    "обеспечивать", "разработать", "разрабатывает", "разрабатывать",
    "представить", "представляет", "представлять", "создать", "создает",
    "создаёт", "внести", "вносит", "направить", "направляет", "определить",
    "определяет", "определять", "установить", "устанавливает",
    "устанавливать", "принять", "принимает", "принимать", "провести",
    "проводит", "осуществить", "осуществляет", "организовать", "организует",
    "реализовать", "реализует", "подготовить", "подготавливает",
    "согласовать", "согласовывает", "назначать", "назначает", "назначить",
    "рассмотреть", "рассматривает", "вводить", "вводит", "ввести",
    "формировать", "формирует", "сформировать", "предоставлять",
    "предоставляет", "предоставить", "выделить", "выделяет", "отменить",
    "отменяет", "изменить", "изменяет", "дополнить", "дополняет",
]
ACTION_RE = re.compile(
    r"\b(" + "|".join(re.escape(v) for v in ACTION_VERBS) + r")\b",
    re.IGNORECASE,
)
FALLBACK_VERB_RE = re.compile(
    r"\b([А-Яа-яЁё]{4,}(?:ться|тся|ть|ет|ит|ат|ят|ует|уют|ать|ять|ировать))\b"
)

TARGET_RE = re.compile(
    r"(?:в\s+отношении|для|на|касательно|касаемо|о|об)\s+"
    r"([А-ЯЁа-яё][А-ЯЁа-яё0-9\-]*(?:\s+[А-ЯЁа-яё0-9\-]+){0,4})",
    re.IGNORECASE,
)

DEADLINE_RE = re.compile(
    r"(?:в\s+течение|в\s+срок|срок|в)\s*"
    r"(\d{1,3})\s*"
    r"(?:рабочих|календарных|рабочие|календарные)?\s*"
    r"(?:дн(?:ей|я|и|ь)?|сут(?:ок|ки)?)",
    re.IGNORECASE,
)

COND_RE = re.compile(
    r"(?:если|при\s+условии|в\s+случае|при\s+наличии|при\s+отсутствии|при\s+необходимости)"
    r"\s+([^.!?;]{0,200})",
    re.IGNORECASE,
)

STOP_WORDS = {
    "в", "на", "и", "или", "для", "с", "по", "из", "от", "к", "о", "об",
    "не", "но", "а", "же", "бы", "ли", "это", "этот", "эта", "эти",
    "тот", "та", "те", "как", "что", "чем", "так",
}


def split_sentences(text):
    parts = SENT_SPLIT.split(text)
    return [p.strip() for p in parts if p and p.strip()]


def find_actor(sentence):
    m = ACTOR_RE.search(sentence)
    return m.group(1).strip() if m else None


def find_action(sentence):
    m = ACTION_RE.search(sentence)
    if m:
        return m.group(1).lower()
    m = FALLBACK_VERB_RE.search(sentence)
    return m.group(1).lower() if m else None


def find_target(sentence):
    m = TARGET_RE.search(sentence)
    if not m:
        return None
    cand = re.sub(r"\s+", " ", m.group(1)).strip()
    words = cand.split()
    keep = []
    for w in words:
        if w.lower() in STOP_WORDS:
            break
        keep.append(w)
    cand = " ".join(keep).strip(" ,;:.-")
    return cand if cand else None


def find_deadline(sentence):
    m = DEADLINE_RE.search(sentence)
    if not m:
        return None
    try:
        return int(m.group(1))
    except (TypeError, ValueError):
        return None


def find_condition(sentence):
    m = COND_RE.search(sentence)
    if not m:
        return None
    cond = m.group(1).strip().rstrip(",;: ")
    return cond if cond else None


def process_text(text, filename):
    records = []
    for sent in split_sentences(text):
        if len(sent) < 15:
            continue
        actor = find_actor(sent)
        action = find_action(sent)
        target = find_target(sent)
        deadline = find_deadline(sent)
        condition = find_condition(sent)
        if not (actor or action or target or deadline is not None or condition):
            continue
        records.append({
            "actor": actor,
            "action": action,
            "target": target,
            "deadline_days": deadline,
            "condition": condition,
            "ambiguity_flags": [] if actor else [sent],
            "source": filename,
        })
    return records


def load_schema():
    if not os.path.exists(SCHEMA_PATH):
        return None
    try:
        with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return None


def build_output(records, schema):
    if isinstance(schema, list):
        return records
    if isinstance(schema, dict):
        for key, value in schema.items():
            if isinstance(value, list):
                return {key: records}
    return {"processes": records}


def main():
    os.makedirs(os.path.dirname(OUT_PATH) or ".", exist_ok=True)
    os.makedirs(RAW_DIR, exist_ok=True)

    all_records = []
    for name in sorted(os.listdir(RAW_DIR)):
        if not name.lower().endswith(".txt"):
            continue
        path = os.path.join(RAW_DIR, name)
        try:
            with open(path, "r", encoding="utf-8", errors="ignore") as f:
                text = f.read()
        except OSError:
            continue
        all_records.extend(process_text(text, name))

    schema = load_schema()
    output = build_output(all_records, schema)
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
