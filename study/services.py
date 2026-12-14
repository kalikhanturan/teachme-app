"""Конспект -> сабақ. Провайдер: Gemini (live) немесе тестте ауыстырылатын функция."""
import json
import os
import time

from django.conf import settings

MIN_TEXT = 80


class LessonError(Exception):
    """Пайдаланушыға көрсетуге болатын түсінікті қате."""


SYSTEM = (
    "Сен оқу көмекшісісің. Тек берілген конспектке сүйен, өз білімінді қоспа. "
    "Жауап тек JSON болсын, мәтін қазақ тілінде. Әр картаның quote өрісі — конспекттен "
    "сөзбе-сөз көшірілген үзінді."
)

SCHEMA = {
    "type": "object",
    "properties": {
        "outline": {"type": "array", "items": {"type": "object", "properties": {
            "title": {"type": "string"}, "points": {"type": "array", "items": {"type": "string"}}},
            "required": ["title", "points"]}},
        "cards": {"type": "array", "items": {"type": "object", "properties": {
            "front": {"type": "string"}, "back": {"type": "string"}, "quote": {"type": "string"}},
            "required": ["front", "back", "quote"]}},
        "quiz": {"type": "array", "items": {"type": "object", "properties": {
            "question": {"type": "string"},
            "options": {"type": "array", "items": {"type": "object", "properties": {
                "text": {"type": "string"}, "correct": {"type": "boolean"}, "explanation": {"type": "string"}},
                "required": ["text", "correct", "explanation"]}}},
            "required": ["question", "options"]}},
        "case": {"type": "object", "properties": {
            "scenario": {"type": "string"}, "question": {"type": "string"}, "analysis": {"type": "string"}},
            "required": ["scenario", "question", "analysis"]},
        "visualization": {"type": "object", "properties": {
            "title": {"type": "string"}, "html": {"type": "string"}}, "required": ["title", "html"]},
    },
    "required": ["outline", "cards", "quiz", "case"],
}


def _norm(s: str) -> str:
    return " ".join(s.split()).lower()


def validate_lesson(data, text: str) -> dict:
    """Генератор жауабын тексереді. Қате болса LessonError көтереді."""
    if not isinstance(data, dict):
        raise LessonError("Генератор жауабы JSON нысаны емес.")
    for key in ("outline", "cards", "quiz", "case"):
        if key not in data or not data[key]:
            raise LessonError(f"Жауапта «{key}» бөлімі жоқ немесе бос.")
    if len(data["outline"]) < 2:
        raise LessonError("Сызбада кемінде 2 бөлім болуы керек.")
    for sec in data["outline"]:
        if not str(sec.get("title", "")).strip() or not sec.get("points"):
            raise LessonError("Сызба бөлімінің атауы немесе тармақтары жоқ.")
    cards = data["cards"]
    if not 3 <= len(cards) <= 8:
        raise LessonError(f"Карточка саны 3–8 аралығында болуы керек, келгені: {len(cards)}.")
    src = _norm(text)
    for c in cards:
        if not all(str(c.get(k, "")).strip() for k in ("front", "back", "quote")):
            raise LessonError("Карточканың бір өрісі бос.")
        if _norm(c["quote"]) not in src:
            raise LessonError(f"Дәйексөз конспектте табылмады: «{c['quote'][:60]}».")
    if len(data["quiz"]) < 1:
        raise LessonError("Шағын тест сұрағы жоқ.")
    for q in data["quiz"]:
        opts = q.get("options", [])
        if not 3 <= len(opts) <= 4:
            raise LessonError("Тест сұрағында 3–4 нұсқа болуы керек.")
        if sum(1 for o in opts if o.get("correct")) != 1:
            raise LessonError("Әр сұрақта дәл бір дұрыс нұсқа болуы керек.")
        if any(not str(o.get("explanation", "")).strip() for o in opts):
            raise LessonError("Әр нұсқаның түсіндірмесі болуы керек.")
    case = data["case"]
    if not all(str(case.get(k, "")).strip() for k in ("scenario", "question", "analysis")):
        raise LessonError("Кейстің бір өрісі бос.")
    return data


def _gemini(text: str) -> dict:
    from google import genai
    from google.genai import types

    key = os.getenv("GEMINI_API_KEY")
    if not key:
        raise LessonError("LIVE режимі үшін GEMINI_API_KEY керек (.env).")
    client = genai.Client(api_key=key, http_options={"timeout": 40000})
    cfg = types.GenerateContentConfig(system_instruction=SYSTEM, response_mime_type="application/json",
                                      response_schema=SCHEMA, temperature=0.4)
    prompt = (
        "Мына конспектіден сабақ жаса: 1) outline — 2–5 бөлімді сызба; 2) cards — 3–6 карточка "
        "(front, back, quote=конспектен дәл үзінді); 3) quiz — 2 сұрақ, әрқайсысында 3 нұсқа, "
        "дәл біреуі дұрыс, әр нұсқаға түсіндірме; 4) case — жаңа жағдай, сұрақ және талдау; "
        "5) visualization — {title, html}: тақырыпқа сай ШАҒЫН ИНТЕРАКТИВТІ қолданба (бір HTML құжат, ішінде <style> және "
        "міндетті түрде <script>; түймелер, жүгірткі немесе сан енгізу; сыртқы сайттарсыз, интернетсіз жұмыс істейді).\n\n"
        f"КОНСПЕКТ:\n{text}"
    )
    last = None
    for model in (os.getenv("GEMINI_MODEL", "gemini-3.1-flash-lite"), "gemini-3.1-flash-lite"):
        for attempt in range(3):
            try:
                r = client.models.generate_content(model=model, contents=prompt, config=cfg)
                return json.loads(r.text)
            except Exception as exc:
                last = exc
                if "503" in str(exc) or "429" in str(exc) or "504" in str(exc):
                    time.sleep(2 * (attempt + 1))
                    continue
                break
    raise LessonError("Gemini қазір жауап бермеді (жүктеме). Кейінірек қайталаңыз.")


MAX_VIZ = 20000
EXTERNAL = ("http://", "https://", "//cdn", "fetch(", "XMLHttpRequest", "import(", "WebSocket")


def check_visualization(viz):
    """Интерактивті бөлікті тексереді: (viz, None) немесе (None, себеп)."""
    if not isinstance(viz, dict):
        return None, "visualization өрісі жоқ немесе нысан емес"
    title, html = viz.get("title"), viz.get("html")
    if not isinstance(title, str) or not title.strip():
        return None, "visualization.title бос"
    if not isinstance(html, str) or not html.strip():
        return None, "visualization.html бос немесе мәтін емес"
    if len(html) > MAX_VIZ:
        return None, "visualization.html тым үлкен"
    if "<script" not in html.lower():
        return None, "visualization.html ішінде скрипт жоқ"
    low = html.lower()
    for bad in EXTERNAL:
        if bad.lower() in low:
            return None, f"visualization.html сыртқы ресурс/сұрау қолданады ({bad})"
    return {"title": title.strip(), "html": html}, None


def get_provider():
    """settings.TEACHME_PROVIDER (тест) бар болса — сол, әйтпесе Gemini."""
    return getattr(settings, "TEACHME_PROVIDER", None) or _gemini


def build_lesson(text: str) -> dict:
    if len(text.strip()) < MIN_TEXT:
        raise LessonError(f"Конспект тым қысқа: кемінде {MIN_TEXT} таңба керек.")
    provider = get_provider()
    for attempt in (1, 2):  # жарамсыз жауапқа бір рет қайта сұраймыз
        raw = provider(text)
        try:
            data = validate_lesson(raw, text)  # қате болса тапсырмалар ашылмайды (LessonError)
            break
        except LessonError:
            if attempt == 2:
                raise
    viz_raw = raw.get("visualization") if isinstance(raw, dict) else None
    viz, why = check_visualization(viz_raw)
    data["visualization"] = viz
    data["viz_error"] = why
    return data
