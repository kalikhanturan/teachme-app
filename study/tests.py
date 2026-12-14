"""Желісіз тесттер: Gemini орнына тестілік провайдер (settings.TEACHME_PROVIDER)."""
import copy

from django.test import TestCase, override_settings
from django.urls import reverse

from . import services
from .models import Card, Lesson, Source

TEXT_A = ("Фотосинтез — өсімдік жарық энергиясын химиялық энергияға айналдыратын процесс. "
          "Ол хлоропластарда өтеді. Нәтижесінде глюкоза мен оттегі түзіледі. "
          "Процесс үшін су, көмірқышқыл газы және күн сәулесі қажет.")
TEXT_B = ("Бұлттар су буының конденсациясынан пайда болады. Ауа жоғары көтерілгенде салқындайды. "
          "Салқын ауада бу тамшыларға айналып, бұлт құрайды. Тамшылар ірілегенде жаңбыр жауады.")


def good(text):
    first = text.split(".")[0] + "."
    return {
        "outline": [{"title": "Анықтама", "points": ["Не екені"]},
                    {"title": "Қайда өтеді", "points": ["Орны"]},
                    {"title": "Нәтиже", "points": ["Өнім"]}],
        "cards": [{"front": f"Сұрақ {i}", "back": f"Жауап {i}", "quote": first} for i in range(3)],
        "quiz": [{"question": "Бір сұрақ?", "options": [
            {"text": "А", "correct": True, "explanation": "А түсіндірмесі"},
            {"text": "Б", "correct": False, "explanation": "Б түсіндірмесі"},
            {"text": "В", "correct": False, "explanation": "В түсіндірмесі"}]}],
        "case": {"scenario": "Жаңа жағдай", "question": "Не болады?", "analysis": "Талдау мәтіні"},
    }


class ValidateTests(TestCase):
    def test_good_answer_passes(self):
        self.assertIn("outline", services.validate_lesson(good(TEXT_A), TEXT_A))

    def _bad(self, mutate, needle):
        d = copy.deepcopy(good(TEXT_A))
        mutate(d)
        with self.assertRaises(services.LessonError) as cm:
            services.validate_lesson(d, TEXT_A)
        self.assertIn(needle, str(cm.exception))

    def test_missing_quiz_rejected(self):
        self._bad(lambda d: d.pop("quiz"), "quiz")

    def test_outline_too_short_rejected(self):
        self._bad(lambda d: d.update(outline=d["outline"][:1]), "2 бөлім")

    def test_two_cards_rejected(self):
        self._bad(lambda d: d.update(cards=d["cards"][:2]), "3–8")

    def test_nine_cards_rejected(self):
        self._bad(lambda d: d.update(cards=d["cards"] * 3), "3–8")

    def test_quote_not_in_text_rejected(self):
        self._bad(lambda d: d["cards"][0].update(quote="Бұл мәтінде жоқ сөйлем"), "Дәйексөз")

    def test_two_correct_options_rejected(self):
        self._bad(lambda d: d["quiz"][0]["options"][1].update(correct=True), "бір дұрыс")

    def test_missing_explanation_rejected(self):
        self._bad(lambda d: d["quiz"][0]["options"][0].update(explanation=""), "түсіндірме")


class ButtonFlowTests(TestCase):
    def setUp(self):
        self.a = Source.objects.create(title="Фотосинтез", text=TEXT_A)
        self.b = Source.objects.create(title="Бұлттар", text=TEXT_B)

    def test_post_passes_exact_text_of_chosen_source(self):
        seen = []

        def provider(text):
            seen.append(text)
            return good(text)

        with override_settings(TEACHME_PROVIDER=provider):
            self.client.post(reverse("lesson", args=[self.a.pk]))
            self.client.post(reverse("lesson", args=[self.b.pk]))
        self.assertEqual(seen, [TEXT_A, TEXT_B])  # әр жазба өз мәтінін жіберді

    def test_four_formats_on_lesson_page(self):
        with override_settings(TEACHME_PROVIDER=good):
            r = self.client.post(reverse("lesson", args=[self.b.pk]), follow=True)
        html = r.content.decode()
        for marker in ("id=\"outline\"", "id=\"cards\"", "id=\"quiz\"", "id=\"case\""):
            self.assertIn(marker, html)
        self.assertIn("Талдау мәтіні", html)
        self.assertIn("Б түсіндірмесі", html)  # қате нұсқаның түсіндірмесі data-exp ішінде

    def test_generator_error_keeps_cards(self):
        Card.objects.create(source=self.a, front="Ескі", back="б", quote="q")

        def broken(text):
            raise services.LessonError("Gemini жауап бермеді")

        with override_settings(TEACHME_PROVIDER=broken):
            r = self.client.post(reverse("lesson", args=[self.a.pk]), follow=True)
        self.assertContains(r, "Gemini жауап бермеді")
        self.assertEqual(list(self.a.cards.values_list("front", flat=True)), ["Ескі"])
        self.assertFalse(Lesson.objects.filter(source=self.a).exists())

    def test_invalid_answer_keeps_cards(self):
        Card.objects.create(source=self.a, front="Ескі", back="б", quote="q")
        with override_settings(TEACHME_PROVIDER=lambda t: {"outline": []}):
            self.client.post(reverse("lesson", args=[self.a.pk]))
        self.assertEqual(self.a.cards.count(), 1)

    def test_short_text_rejected_before_provider(self):
        s = Source.objects.create(title="қысқа", text="тым қысқа")
        called = []
        with override_settings(TEACHME_PROVIDER=lambda t: called.append(t)):
            self.client.post(reverse("lesson", args=[s.pk]))
        self.assertEqual(called, [])


class OldFeaturesTests(TestCase):
    def setUp(self):
        self.s = Source.objects.create(title="Ескі жинақ", text=TEXT_A)
        self.c1 = Card.objects.create(source=self.s, front="1", back="б", quote="q", checked=True)
        self.c2 = Card.objects.create(source=self.s, front="2", back="б", quote="q")

    def test_old_source_opens(self):
        self.assertEqual(self.client.get(reverse("source", args=[self.s.pk])).status_code, 200)

    def test_filters(self):
        url = reverse("source", args=[self.s.pk])
        self.assertEqual(len(self.client.get(url + "?f=checked").context["cards"]), 1)
        self.assertEqual(len(self.client.get(url + "?f=new").context["cards"]), 1)
        self.assertEqual(len(self.client.get(url).context["cards"]), 2)

    def test_check_card_toggles(self):
        self.client.post(reverse("check_card", args=[self.c2.pk]))
        self.c2.refresh_from_db()
        self.assertTrue(self.c2.checked)

    def test_short_form_shows_error_and_keeps_input(self):
        r = self.client.post(reverse("home"), {"title": "Т", "text": "қысқа мәтін"})
        self.assertContains(r, "кемінде 80 таңба")
        self.assertContains(r, "қысқа мәтін")


# ---------------- Лаба 12: интерактивті визуализация ----------------
SORT_TEXT = ("Көпіршікті сұрыптау көршілес сандарды салыстырады. Сол жақтағы сан үлкен болса, екі санның орны ауысады. "
             "Әр өтуден кейін қалған сандардың ең үлкені оң жақта қалады.")
WAVE_TEXT = ("Толқын ұзындығы — көршілес екі төбенің арақашықтығы. Толқын ұзындығы артса, төбелер бір-бірінен алыстайды. "
             "Ұзындығы тұрақты кесіндіге азырақ толық толқын сыяды.")

COUNTER_HTML = ('<p>Есептегіш: <b id="n">0</b></p><button id="b" onclick="n.textContent=+n.textContent+1">+1</button>'
                '<script>document.title="ok"</script>')
SLIDER_HTML = ('<input id="r" type="range" min="1" max="10" value="5"><p id="v">5</p>'
               '<script>r.oninput=function(){v.textContent=r.value}</script>')


def with_viz(text, viz):
    d = good(text)
    if viz is not None:
        d["visualization"] = viz
    return d


class VisualizationTests(TestCase):
    def make(self, title, text):
        return Source.objects.create(title=title, text=text)

    def lesson_page(self, src, provider):
        with override_settings(TEACHME_PROVIDER=provider):
            self.client.post(reverse("lesson", args=[src.pk]))
        return self.client.get(reverse("lesson", args=[src.pk]))

    def test_provider_gets_exact_lecture_and_viz_kept(self):
        seen = []

        def provider(text):
            seen.append(text)
            return with_viz(text, {"title": "Толқындар", "html": SLIDER_HTML})

        src = self.make("Толқындар", WAVE_TEXT)
        page = self.lesson_page(src, provider)
        self.assertEqual(seen, [WAVE_TEXT])
        d = Lesson.objects.get(source=src).data
        self.assertEqual(d["visualization"]["title"], "Толқындар")
        self.assertIn("<script", d["visualization"]["html"])
        self.assertContains(page, 'id="vizframe"')

    def test_iframe_is_sandboxed_without_same_origin(self):
        src = self.make("Сұрыптау", SORT_TEXT)
        page = self.lesson_page(src, lambda t: with_viz(t, {"title": "Сұрыптау", "html": COUNTER_HTML}))
        html = page.content.decode()
        self.assertIn('sandbox="allow-scripts"', html)
        self.assertNotIn("allow-same-origin", html)
        self.assertIn("Content-Security-Policy", html)  # srcdoc ішінде сыртқы сұрауға тыйым

    def test_two_lectures_two_different_interactives_same_code(self):
        a = self.make("Сұрыптау", SORT_TEXT)
        b = self.make("Толқындар", WAVE_TEXT)
        pa = self.lesson_page(a, lambda t: with_viz(t, {"title": "Сұрыптау", "html": COUNTER_HTML}))
        pb = self.lesson_page(b, lambda t: with_viz(t, {"title": "Толқындар", "html": SLIDER_HTML}))
        self.assertContains(pa, "onclick")  # батырмасы бар
        self.assertContains(pb, "type=&quot;range&quot;")  # жүгірткісі бар
        self.assertNotContains(pa, "type=&quot;range&quot;")

    def test_missing_viz_opens_tasks_with_message(self):
        src = self.make("Жоқ", SORT_TEXT)
        page = self.lesson_page(src, lambda t: with_viz(t, None))
        self.assertContains(page, 'id="cards"')
        self.assertContains(page, 'id="quiz"')
        self.assertNotContains(page, 'id="vizframe"')
        self.assertContains(page, "Интерактив жоқ")

    def test_invalid_viz_variants_rejected_but_lesson_opens(self):
        bad = [
            {"title": "T", "html": 123},
            {"title": "T", "html": "<p>скрипт жоқ</p>"},
            {"title": "", "html": COUNTER_HTML},
            {"title": "T", "html": COUNTER_HTML + '<script src="https://evil.example/x.js"></script>'},
            {"title": "T", "html": "<script>fetch('/x')</script>"},
            "мәтін",
        ]
        for i, viz in enumerate(bad):
            src = self.make(f"Қате {i}", SORT_TEXT)
            page = self.lesson_page(src, lambda t, v=viz: with_viz(t, v))
            self.assertNotContains(page, 'id="vizframe"', msg_prefix=str(viz))
            self.assertContains(page, 'id="quiz"')

    def test_post_with_broken_viz_does_not_wipe_old_cards(self):
        src = self.make("Ескі карточкалар", SORT_TEXT)
        with override_settings(TEACHME_PROVIDER=lambda t: with_viz(t, {"title": "A", "html": COUNTER_HTML})):
            self.client.post(reverse("lesson", args=[src.pk]))
        n = src.cards.count()
        with override_settings(TEACHME_PROVIDER=lambda t: {"outline": []}):
            self.client.post(reverse("lesson", args=[src.pk]))
        self.assertEqual(src.cards.count(), n)
        self.assertTrue(Lesson.objects.get(source=src).data["visualization"])


class RetryTests(TestCase):
    def test_invalid_first_answer_is_retried_once(self):
        calls = []

        def provider(text):
            calls.append(1)
            return {"outline": []} if len(calls) == 1 else good(text)

        src = Source.objects.create(title="Қайта", text=TEXT_A)
        with override_settings(TEACHME_PROVIDER=provider):
            self.client.post(reverse("lesson", args=[src.pk]))
        self.assertEqual(len(calls), 2)
        self.assertTrue(Lesson.objects.filter(source=src).exists())

    def test_two_invalid_answers_stop_after_two_calls(self):
        calls = []
        src = Source.objects.create(title="Екі қате", text=TEXT_A)
        with override_settings(TEACHME_PROVIDER=lambda t: calls.append(1) or {"outline": []}):
            self.client.post(reverse("lesson", args=[src.pk]))
        self.assertEqual(len(calls), 2)
        self.assertFalse(Lesson.objects.filter(source=src).exists())


class ShownCounterTests(TestCase):
    def test_counter_follows_filter(self):
        s = Source.objects.create(title="Санауыш", text=TEXT_A)
        for i in range(3):
            Card.objects.create(source=s, front=str(i), back="б", quote="q", checked=(i == 0))
        url = reverse("source", args=[s.pk])
        self.assertContains(self.client.get(url), "<b>3 / 3</b>")
        self.assertContains(self.client.get(url + "?f=checked"), "<b>1 / 3</b>")
        self.assertContains(self.client.get(url + "?f=new"), "<b>2 / 3</b>")
