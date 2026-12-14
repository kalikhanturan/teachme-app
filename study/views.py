from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from . import services
from .forms import SourceForm
from .models import Card, Lesson, Source


# Рамка ішінде сыртқа сұрау жіберуге тыйым: тек инлайн скрипт пен стиль.
FRAME_CSP = ('<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; '
             'script-src \'unsafe-inline\'; style-src \'unsafe-inline\'; img-src data:">')


def home(request):
    """Конспект қабылдайтын жер: форма -> Source сақтау."""
    if request.method == "POST":
        form = SourceForm(request.POST)  # bound form: енгізілген мәтін қатеде сақталады
        if form.is_valid():
            src = Source.objects.create(**form.cleaned_data)
            messages.success(request, "Жинақ сақталды. Енді «Сабақ жасау» батырмасын басыңыз.")
            return redirect("source", pk=src.pk)
    else:
        form = SourceForm()
    return render(request, "study/home.html", {"form": form, "sources": Source.objects.all()})


def source_detail(request, pk):
    src = get_object_or_404(Source, pk=pk)
    flt = request.GET.get("f", "all")
    cards = src.cards.all()
    if flt == "checked":
        cards = cards.filter(checked=True)
    elif flt == "new":
        cards = cards.filter(checked=False)
    return render(request, "study/source.html", {"src": src, "cards": cards, "flt": flt,
                                                 "total": src.cards.count(),
                                                 "done": src.cards.filter(checked=True).count()})


@require_POST
def check_card(request, pk):
    card = get_object_or_404(Card, pk=pk)
    card.checked = not card.checked
    card.save(update_fields=["checked"])
    return redirect("source", pk=card.source_id)


def lesson(request, pk):
    """POST: сабақ жасау (генераторды осында шақырады). GET: дайын сабақты көрсету."""
    src = get_object_or_404(Source, pk=pk)
    if request.method == "POST":
        try:
            data = services.build_lesson(src.text)
        except services.LessonError as exc:
            messages.error(request, str(exc))  # бұрынғы карточкалар өзгермейді
            return redirect("source", pk=src.pk)
        import json
        Lesson.objects.update_or_create(source=src, defaults={"payload": json.dumps(data, ensure_ascii=False)})
        # генератор карточкаларын тексерілген жиынға қосамыз (қайталамай)
        src.cards.filter(checked=False).delete()
        for c in data["cards"]:
            Card.objects.create(source=src, front=c["front"], back=c["back"], quote=c["quote"])
        if data.get("viz_error"):
            messages.warning(request, "Интерактивті бөлік қабылданбады: " + data["viz_error"] + ". Түсіндірме мен карточкалар ашылды.")
        return redirect("lesson", pk=src.pk)
    les = Lesson.objects.filter(source=src).first()
    if not les:
        messages.error(request, "Бұл жинақ үшін сабақ әлі жасалмаған.")
        return redirect("source", pk=src.pk)
    d = les.data
    srcdoc = None
    if d.get("visualization"):
        srcdoc = FRAME_CSP + d["visualization"]["html"]
    return render(request, "study/lesson.html", {"src": src, "d": d, "srcdoc": srcdoc})
