# Teach Me
Django + SQLite жобасы: конспект → «Сабақ жасау» → сызба, карточкалар, шағын тест, кейс.
- Генератор: study/services.py (build_lesson, validate_lesson). Тесттерде провайдер TEACHME_PROVIDER арқылы ауыстырылады, Gemini шақырылмайды.
- Шаблондар: study/templates/study/. Бар модельдер мен маршруттарды сақта.
- Өзгерістен кейін manage.py тұрған қалтада орында: `.\.venv\Scripts\python.exe manage.py test study` және нәтижесін жаз.
- `.env` мазмұнын, кілттерді көрсетпе және git-ке салма.
