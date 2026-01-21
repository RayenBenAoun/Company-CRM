from django.contrib import admin
from .models import Department, Employee, Task, Meeting, NewsItem, Event

admin.site.register(Department)
admin.site.register(Employee)
admin.site.register(Task)
admin.site.register(Meeting)
admin.site.register(Event)

@admin.register(NewsItem)
class NewsItemAdmin(admin.ModelAdmin):
    list_display = ("title", "source", "published_date")
    list_filter = ("published_date",)
    search_fields = ("title", "summary")
