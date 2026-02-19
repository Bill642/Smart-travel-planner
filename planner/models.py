from django.db import models

class Trip(models.Model):
    destination = models.CharField(max_length=100)
    start_date = models.DateField()
    end_date = models.DateField()
    budget = models.DecimalField(max_digits=10, decimal_places=2)
    itinerary = models.TextField(blank=True)  # Store JSON or text plan


    def __str__(self):
        return f"Trip to {self.destination}"

# Create your models here.
