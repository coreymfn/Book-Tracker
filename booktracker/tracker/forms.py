from django import forms
from django.core.exceptions import ValidationError

from .models import Book, BookGroup, Comment, LibraryEntry, Post, Profile, Reply, Review

class EntryForm(forms.ModelForm):
    # Only the person who first added a book can change its title and cover.
    title = forms.CharField(max_length=255)
    cover = forms.ImageField(required=False)
    rating = forms.TypedChoiceField(
        choices=[(i, i) for i in range(1, 6)], coerce=int, empty_value=None, required=False
    )
    review = forms.CharField(
        required=False, max_length=2000, label="Your review", widget=forms.Textarea(attrs={"rows": 5})
    )
    new_group = forms.CharField(
        max_length=60, required=False, label="Or start a new group",
        help_text="Type a name to create a group and put this book in it.",
    )

    class Meta:
        model = LibraryEntry
        fields = ["url", "current_chapter", "total_chapters", "groups", "is_public"]
        labels = {
            "url": "Where you read it (optional)",
            "current_chapter": "Current chapter",
            "total_chapters": "Total chapters (optional)",
            "is_public": "Show this book on my profile",
        }
        help_texts = {"url": "Only you can change this. Leave it blank if you'd rather not say."}
        widgets = {
            "url": forms.URLInput(attrs={"placeholder": "https://"}),
            "current_chapter": forms.NumberInput(attrs={"min": 0}),
            "total_chapters": forms.NumberInput(attrs={"min": 1}),
            "groups": forms.CheckboxSelectMultiple(),
        }

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        self.fields["groups"].queryset = user.book_groups.all()
        book = self.instance.book if self.instance.pk else None
        self.can_edit_book = book is None or book.created_by_id == user.id
        if self.can_edit_book:
            if book:
                self.initial["title"] = book.title
        else:
            del self.fields["title"]
            del self.fields["cover"]
        if book:
            mine = Review.objects.filter(book=book, user=user).first()
            if mine:
                self.initial["rating"] = mine.rating
                self.initial["review"] = mine.text

    def clean_title(self):
        title = " ".join(self.cleaned_data["title"].split())
        clash = Book.objects.filter(title__iexact=title)
        if self.instance.pk:
            clash = clash.exclude(pk=self.instance.book_id)
        if clash.exists():
            raise ValidationError(
                "A book with this title is already on M Tracker. Find it on the Community page and choose Add to my library."
            )
        return title

    def clean(self):
        data = super().clean()
        current, total = data.get("current_chapter"), data.get("total_chapters")
        if current and total and current > total:
            self.add_error("current_chapter", "Current chapter can't be higher than the total.")
        if (data.get("review") or "").strip() and not data.get("rating"):
            self.add_error("rating", "Pick a star rating to post a review.")
        return data

    def save(self, commit=True):
        entry = super().save(commit=False)
        entry.user = self.user

        if self.can_edit_book:
            book = entry.book if entry.book_id else Book(created_by=self.user)
            book.title = self.cleaned_data["title"]
            cover = self.cleaned_data.get("cover")
            if cover is False:      # "Remove this cover" was ticked
                book.cover = ""
            elif cover:
                book.cover = cover
            book.save()
            entry.book = book

        entry.save()
        self.save_m2m()

        name = " ".join((self.cleaned_data.get("new_group") or "").split())
        if name:
            group = self.user.book_groups.filter(name__iexact=name).first() \
                or BookGroup.objects.create(user=self.user, name=name)
            entry.groups.add(group)

        rating = self.cleaned_data.get("rating")
        if rating:
            Review.objects.update_or_create(
                book=entry.book, user=self.user,
                defaults={"rating": rating, "text": (self.cleaned_data.get("review") or "").strip()},
            )
        else:
            Review.objects.filter(book=entry.book, user=self.user).delete()
        return entry

class ReviewForm(forms.ModelForm):
    class Meta:
        model = Review
        fields = ["rating", "text"]

class CommentForm(forms.ModelForm):
    class Meta:
        model = Comment
        fields = ["text"]
        labels = {"text": ""}
        widgets = {"text": forms.Textarea(attrs={"rows": 3, "placeholder": "Add a comment"})}

class ProfileForm(forms.ModelForm):
    class Meta:
        model = Profile
        fields = ["display_name", "avatar", "bio", "favorite_genre", "color"]
        labels = {"display_name": "Display name", "favorite_genre": "Favorite genre", "bio": "About you"}
        help_texts = {"display_name": "Shown on your profile and next to your posts."}
        widgets = {"bio": forms.Textarea(attrs={"rows": 4, "placeholder": "What do you like to read?"})}

class LibraryStyleForm(forms.ModelForm):
    class Meta:
        model = Profile
        fields = ["library_title", "library_tagline", "library_color", "library_size", "library_sort"]
        labels = {
            "library_title": "Library name",
            "library_tagline": "Tagline",
            "library_size": "Card size",
            "library_sort": "Default sort",
        }
        widgets = {
            "library_title": forms.TextInput(attrs={"placeholder": "My library"}),
            "library_tagline": forms.TextInput(attrs={"placeholder": "A line about your shelf"}),
        }

class PostForm(forms.ModelForm):
    class Meta:
        model = Post
        fields = ["title", "body"]

class ReplyForm(forms.ModelForm):
    class Meta:
        model = Reply
        fields = ["text"]