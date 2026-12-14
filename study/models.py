import json

from django.db import models


class Source(models.Model):
    title = models.CharField(max_length=160)
    text = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title


class Card(models.Model):
    source = models.ForeignKey(Source, on_delete=models.CASCADE, related_name="cards")
    front = models.CharField(max_length=300)
    back = models.TextField()
    quote = models.TextField()
    checked = models.BooleanField(default=False)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return self.front


class Lesson(models.Model):
    """Конспектіден жасалған сабақ: сызба, карточкалар, тест, кейс (JSON)."""

    source = models.OneToOneField(Source, on_delete=models.CASCADE, related_name="lesson")
    payload = models.TextField()
    mode = models.CharField(max_length=20, default="live")
    created_at = models.DateTimeField(auto_now=True)

    @property
    def data(self):
        return json.loads(self.payload)
