from django.db import models

# Service type (Hospital, Bank, Office etc.)
class Service(models.Model):
    name = models.CharField(max_length=100)

    def __str__(self):
        return self.name


# Token generated for users
class Token(models.Model):
    service = models.ForeignKey(Service, on_delete=models.CASCADE)
    token_number = models.IntegerField()
    user_name = models.CharField(max_length=100)
    created_at = models.DateTimeField(auto_now_add=True)

    STATUS_CHOICES = [
        ('waiting', 'Waiting'),
        ('serving', 'Serving'),
        ('completed', 'Completed')
    ]

    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='waiting')

    def __str__(self):
        return f"{self.service.name} - Token {self.token_number}"