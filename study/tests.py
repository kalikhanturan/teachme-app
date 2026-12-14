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
        self._bad(lambda d: d.update(outline=d["outline"][:2]), "3 бөлім")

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
