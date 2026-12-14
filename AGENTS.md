# Teach Me
Django + SQLite жобасы: конспект → «Сабақ жасау» → сызба, карточкалар, шағын тест, кейс.
- Генератор: study/services.py (build_lesson, validate_lesson). Тесттерде провайдер TEACHME_PROVIDER арқылы ауыстырылады, Gemini шақырылмайды.
- Шаблондар: study/templates/study/. Бар модельдер мен маршруттарды сақта.
- Өзгерістен кейін manage.py тұрған қалтада орында: `.\.venv\Scripts\python.exe manage.py test study` және нәтижесін жаз.
- `.env` мазмұнын, кілттерді көрсетпе және git-ке салма.
- Визуализация (лаба 12): Gemini жауабындағы `visualization {title, html}` services.check_visualization арқылы тексеріледі; жарамсыз болса сабақ интерактивсіз ашылады. Рамка: `<iframe sandbox="allow-scripts">` (allow-same-origin жоқ) + CSP мета.
- Сабақ соңында жинақ бетінде көрінетін карточкалар санын («Көрсетілген карточка: X / Y») көрсетуді сұра; X — таңдалған сүзгідегі карточкалар.
- Сүзгіні (all/new/checked) өзгерткенде views.source_detail пен tests.OldFeaturesTests-ті бірге жаңарт.
