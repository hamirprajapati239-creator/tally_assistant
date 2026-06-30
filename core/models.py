from django.db import models


class DataFile(models.Model):
    name = models.CharField(max_length=255)
    file = models.FileField(upload_to='uploads/')
    uploaded_at = models.DateTimeField(auto_now_add=True)
    row_count = models.IntegerField(default=0)
    columns = models.TextField(default='')  # comma-separated column names

    def __str__(self):
        return self.name

    def column_list(self):
        return [c.strip() for c in self.columns.split(',') if c.strip()]


class QueryLog(models.Model):
    data_file = models.ForeignKey(DataFile, on_delete=models.CASCADE, related_name='queries')
    question = models.TextField()
    answer = models.TextField()
    asked_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-asked_at']

    def __str__(self):
        return self.question[:60]
