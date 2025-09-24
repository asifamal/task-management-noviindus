from django.db import models
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError


class Profile(models.Model):
    ROLE_CHOICES = [
        ('superadmin', 'Super Admin'),
        ('admin', 'Admin'),
        ('user', 'User'),
    ]
    
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='user')
    managed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, 
                                 related_name='managed_users')
    
    def __str__(self):
        return f"{self.user.username} ({self.role})"
    
    def is_superadmin(self):
        return self.role == 'superadmin'
    
    def is_admin(self):
        return self.role == 'admin'
    
    def is_user(self):
        return self.role == 'user'
    
    def clean(self):
        if self.role == 'superadmin' and self.managed_by is not None:
            raise ValidationError("Super admins cannot be managed by anyone.")
        
        if self.managed_by is not None:
            try:
                manager_profile = self.managed_by.profile
                if manager_profile.role not in ['admin', 'superadmin']:
                    raise ValidationError("Only admins and super admins can manage users.")
            except Profile.DoesNotExist:
                raise ValidationError("Manager must have a profile.")


class Task(models.Model):
    STATUS_CHOICES = [
        ('Pending', 'Pending'),
        ('In Progress', 'In Progress'),
        ('Completed', 'Completed'),
    ]
    
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    assigned_to = models.ForeignKey(User, on_delete=models.CASCADE, related_name='tasks')
    due_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='Pending')
    completion_report = models.TextField(null=True, blank=True)
    worked_hours = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    def __str__(self):
        return f"{self.title} - {self.assigned_to.username} ({self.status})"
    
    def clean(self):
        if self.status == 'Completed':
            if not self.completion_report:
                raise ValidationError("Completion report is required when status is Completed.")
            if self.worked_hours is None:
                raise ValidationError("Worked hours are required when status is Completed.")
    
    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)