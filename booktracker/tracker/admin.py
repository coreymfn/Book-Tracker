from django.contrib import admin
from .models import Book, Comment, LibraryEntry, BookGroup, Profile, Post, Reply, Review
# Register your models here.

for model in (Book, BookGroup, LibraryEntry, Review, Comment, Profile, Post, Reply):
    admin.site.register(model)